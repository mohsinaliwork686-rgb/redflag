"""The HTTP API: ``POST /zendesk/webhook`` for Zendesk's webhooks, the review page under
``/review`` (``redflag.review``, off unless ``REDFLAG_REVIEW_TOKEN`` is set), and ``GET /health``.

The webhook, in order:

1. **Checks Zendesk's signature before reading anything else.** Zendesk signs every webhook
   request with the webhook's signing secret: ``X-Zendesk-Webhook-Signature`` is the base64 of an
   HMAC-SHA256 over the ``X-Zendesk-Webhook-Signature-Timestamp`` header followed by the raw
   request body (developer.zendesk.com/documentation/webhooks/verifying/). A missing or wrong
   signature is a 401, and so is every request when no secret is configured. Zendesk documents no
   freshness window for the timestamp, so none is enforced; replaying a signed request does no
   harm, because a ticket history is only ever decided once.
2. **Finds the ticket.** ``detail.id`` in a ticket event (``zen:event-type:ticket.*``), or
   ``ticket_id`` in the body of a trigger's webhook, such as ``{"ticket_id": "{{ticket.id}}"}``.
   A ticket event that can't change the history redflag reads, such as tags or a custom field
   changing (which is what redflag's own write-back causes), is acknowledged and skipped.
3. **Answers 202 at once and does the work in a background task**: fetch the ticket, score,
   decide, write back, notify and log. A slow model call never holds up Zendesk's request, and a
   failure is logged here instead of being handed back to Zendesk to retry.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Protocol

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.responses import JSONResponse

from redflag.config import Settings
from redflag.log import DecisionLog
from redflag.model import get_scorer
from redflag.pipeline import Incoming, Pipeline
from redflag.review import Review
from redflag.review import router as review_router
from redflag.slack import SlackNotifier
from redflag.zendesk import Zendesk

logger = logging.getLogger(__name__)

SIGNATURE_HEADER = "X-Zendesk-Webhook-Signature"
TIMESTAMP_HEADER = "X-Zendesk-Webhook-Signature-Timestamp"
TICKET_EVENT = "zen:event-type:ticket."
# The ticket events that can change the comments, status, assignee or group redflag reads.
HISTORY_EVENTS = frozenset(
    {
        "created",
        "comment_added",
        "comment_made_private",
        "status_changed",
        "agent_assignment_changed",
        "group_assignment_changed",
    }
)


def signature(secret: str, timestamp: str, body: bytes) -> str:
    digest = hmac.new(secret.encode("utf-8"), timestamp.encode("utf-8") + body, hashlib.sha256)
    return base64.b64encode(digest.digest()).decode("ascii")


def verify(secret: str | None, timestamp: str | None, body: bytes, received: str | None) -> bool:
    if not secret or not timestamp or not received:
        return False
    return hmac.compare_digest(signature(secret, timestamp, body), received)


def ticket_id_from(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    detail = payload.get("detail")
    ticket = payload.get("ticket")
    candidates = (
        detail.get("id") if isinstance(detail, dict) else None,
        payload.get("ticket_id"),
        ticket.get("id") if isinstance(ticket, dict) else None,
    )
    for value in candidates:
        if isinstance(value, int) and not isinstance(value, bool) and value > 0:
            return str(value)
        if isinstance(value, str) and value.strip().isdigit():
            return value.strip()
    return None


class Source(Protocol):
    def fetch(self, ticket_id: str) -> Incoming: ...


@dataclass
class Services:
    pipeline: Pipeline
    webhook_secret: str | None
    zendesk: Source | None
    # The review page's token; None turns the page off.
    review_token: str | None = None
    # For links from the review page to the tickets.
    zendesk_subdomain: str | None = None

    @property
    def review(self) -> Review:
        return Review(self.pipeline.log, self.review_token, self.zendesk_subdomain)

    def handle(self, ticket_id: str) -> None:
        """Fetch and decide one ticket. Runs after the webhook has been answered."""
        if self.zendesk is None:
            return
        try:
            incoming = self.zendesk.fetch(ticket_id)
        except Exception as error:  # Zendesk down, rate limited, or a history redflag can't read
            logger.error("couldn't read ticket %s from Zendesk: %s", ticket_id, error)
            return
        try:
            self.pipeline.handle(incoming)
        except Exception:
            logger.exception("deciding ticket %s failed", ticket_id)


def build_services(settings: Settings) -> Services:
    zendesk = None
    if settings.zendesk_configured:
        assert settings.zendesk_subdomain and settings.zendesk_email
        assert settings.zendesk_api_token
        zendesk = Zendesk(
            settings.zendesk_subdomain,
            settings.zendesk_email,
            settings.zendesk_api_token,
            score_field_id=settings.zendesk_score_field_id,
        )
    notifier = (
        SlackNotifier(settings.slack_webhooks, review_url=settings.review_url)
        if settings.slack_webhooks
        else None
    )
    pipeline = Pipeline(
        get_scorer(settings.model, effort=settings.effort),
        DecisionLog(settings.database),
        line=settings.line,
        shadow=settings.shadow,
        writer=zendesk,
        notifier=notifier,
    )
    return Services(
        pipeline,
        settings.zendesk_webhook_secret,
        zendesk,
        review_token=settings.review_token,
        zendesk_subdomain=settings.zendesk_subdomain,
    )


def log_to_stderr() -> None:
    """Show redflag's own log lines beside uvicorn's, which only sets up its own loggers."""
    package = logging.getLogger("redflag")
    if not package.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s: %(message)s"))
        package.addHandler(handler)
        package.setLevel(logging.INFO)


def _error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


def install(app: FastAPI, services: Services) -> None:
    app.state.services = services
    app.state.review = services.review


def create_app(services: Services | None = None) -> FastAPI:
    """With ``services`` (tests), use them; without, build them from the environment."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if services is None:
            log_to_stderr()
            parts = build_services(Settings.from_env())
            install(app, parts)
            logger.info(
                "redflag up: %s mode, scored by %s, line %d; the review page is %s",
                "shadow" if parts.pipeline.shadow else "live",
                parts.pipeline.scorer.name,
                parts.pipeline.line,
                "at /review" if parts.review_token else "off (set REDFLAG_REVIEW_TOKEN)",
            )
        yield

    app = FastAPI(title="redflag", lifespan=lifespan)
    app.include_router(review_router)
    if services is not None:
        install(app, services)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/zendesk/webhook", status_code=202)
    async def zendesk_webhook(request: Request, background: BackgroundTasks) -> JSONResponse:
        parts: Services = request.app.state.services
        body = await request.body()
        timestamp = request.headers.get(TIMESTAMP_HEADER)
        if not verify(parts.webhook_secret, timestamp, body, request.headers.get(SIGNATURE_HEADER)):
            if not parts.webhook_secret:
                logger.error("a webhook arrived but REDFLAG_ZENDESK_WEBHOOK_SECRET isn't set")
            return _error(401, "missing or invalid Zendesk webhook signature")
        try:
            payload = json.loads(body)
        except ValueError:
            return _error(400, "the body isn't JSON")
        ticket_id = ticket_id_from(payload)
        if ticket_id is None:
            return _error(400, "no ticket id in the webhook")
        event = payload.get("type")
        if (
            isinstance(event, str)
            and event.startswith(TICKET_EVENT)
            and event.removeprefix(TICKET_EVENT) not in HISTORY_EVENTS
        ):
            return JSONResponse({"status": "ignored", "ticket": ticket_id, "event": event})
        if parts.zendesk is None:
            return _error(503, "Zendesk isn't configured")
        background.add_task(parts.handle, ticket_id)
        return JSONResponse({"status": "accepted", "ticket": ticket_id}, status_code=202)

    return app


app = create_app()
