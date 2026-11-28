"""The signed webhook, end to end. Zendesk and Slack are recording stand-ins, the scorer is
scripted, and the decision log is in memory.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from fakes import FIXTURES, TICKET_ID, FakeSlack, FakeZendesk
from redflag.app import (
    SIGNATURE_HEADER,
    TIMESTAMP_HEADER,
    Services,
    build_services,
    create_app,
    signature,
    ticket_id_from,
    verify,
)
from redflag.config import Settings
from redflag.log import DecisionLog
from redflag.model import Answer, FakeScorer
from redflag.pipeline import Pipeline
from redflag.slack import SlackNotifier
from redflag.zendesk import Zendesk

# Zendesk's published static test secret, for checking signatures before a webhook exists. It is
# documentation, not a credential.
SECRET = "dGhpc19zZWNyZXRfaXNfZm9yX3Rlc3Rpbmdfb25seQ=="
TIMESTAMP = "2026-11-26T08:10:02Z"
CREATED = (FIXTURES / "webhook-ticket-created.json").read_bytes()
SLACK = {
    "delivery": "https://hooks.slack.com/services/T000/B001/delivery-secret",
    "default": "https://hooks.slack.com/services/T000/B002/default-secret",
}
ESCALATE = Answer(
    summary="Three cargo bikes for a delivery business are a day late.",
    topic="delivery",
    urgency="high",
    reason='reopened once, "I need those bikes tonight"',
    effort=5,
)


class World:
    """The app with everything around it replaced, and a way to see what happened."""

    def __init__(
        self,
        *script: Answer | Exception,
        shadow: bool = False,
        secret: str | None = SECRET,
        zendesk: FakeZendesk | None = None,
    ) -> None:
        self.zendesk = zendesk or FakeZendesk()
        self.slack = FakeSlack()
        self.scorer = FakeScorer(*script)
        client = Zendesk(
            "quillbrook",
            "agent@quillbrook.example",
            "test-token",
            score_field_id=360011,
            transport=httpx.MockTransport(self.zendesk),
        )
        self.log = DecisionLog()
        pipeline = Pipeline(
            self.scorer,
            self.log,
            line=4,
            shadow=shadow,
            writer=client,
            notifier=SlackNotifier(SLACK, transport=httpx.MockTransport(self.slack)),
        )
        self.client = TestClient(create_app(Services(pipeline, secret, client)))

    def post(self, body: bytes = CREATED, headers: dict[str, str] | None = None) -> httpx.Response:
        if headers is None:
            headers = signed(body)
        return self.client.post("/zendesk/webhook", content=body, headers=headers)


def signed(body: bytes, secret: str = SECRET, timestamp: str = TIMESTAMP) -> dict[str, str]:
    # Written out from Zendesk's description rather than calling redflag's own signature().
    digest = hmac.new(secret.encode(), timestamp.encode() + body, hashlib.sha256).digest()
    return {
        SIGNATURE_HEADER: base64.b64encode(digest).decode(),
        TIMESTAMP_HEADER: timestamp,
        "Content-Type": "application/json",
    }


def event(kind: str, ticket_id: str = TICKET_ID) -> bytes:
    payload = json.loads(CREATED)
    payload["type"] = f"zen:event-type:ticket.{kind}"
    payload["detail"]["id"] = ticket_id
    return json.dumps(payload).encode()


# ----------------------------------------------------------------------------- the signature


def test_health() -> None:
    assert World().client.get("/health").json() == {"status": "ok"}


def test_a_signed_webhook_is_fetched_scored_written_back_posted_and_logged() -> None:
    world = World(ESCALATE)

    response = world.post()

    assert response.status_code == 202
    assert response.json() == {"status": "accepted", "ticket": "5158"}
    assert world.scorer.calls == ["5158"]
    [update] = world.zendesk.updates
    assert update["ticket"]["comment"]["public"] is False
    assert "redflag_escalated" in update["ticket"]["tags"]
    [(url, payload)] = world.slack.posts
    assert url == SLACK["delivery"]
    assert "https://quillbrook.zendesk.com/agent/tickets/5158" in json.dumps(payload)
    [logged] = world.log.decisions()
    assert (logged.ticket_id, logged.score, logged.mode) == ("5158", 5, "live")
    assert (logged.written, logged.posted, logged.source) == (True, True, "zendesk")


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {TIMESTAMP_HEADER: TIMESTAMP},
        {SIGNATURE_HEADER: signed(CREATED)[SIGNATURE_HEADER]},
        signed(CREATED, secret="not-the-secret"),
        signed(CREATED, timestamp="2026-11-26T08:10:03Z") | {TIMESTAMP_HEADER: TIMESTAMP},
        {SIGNATURE_HEADER: "bm90IGEgc2lnbmF0dXJl", TIMESTAMP_HEADER: TIMESTAMP},
    ],
    ids=[
        "missing",
        "no signature",
        "no timestamp",
        "wrong secret",
        "wrong timestamp",
        "garbage",
    ],
)
def test_a_bad_or_missing_signature_is_refused_and_nothing_happens(headers: dict[str, str]) -> None:
    world = World(ESCALATE)

    response = world.post(headers=headers)

    assert response.status_code == 401
    assert response.json() == {"error": "missing or invalid Zendesk webhook signature"}
    assert world.zendesk.requests == [] and world.slack.requests == []
    assert world.scorer.calls == [] and world.log.decisions() == []


def test_a_body_changed_after_signing_is_refused() -> None:
    world = World(ESCALATE)
    tampered = CREATED.replace(b'"5158"', b'"5159"')

    assert world.post(tampered, headers=signed(CREATED)).status_code == 401
    assert world.zendesk.requests == []


def test_with_no_secret_configured_every_webhook_is_refused(
    caplog: pytest.LogCaptureFixture,
) -> None:
    world = World(ESCALATE, secret=None)

    with caplog.at_level(logging.ERROR, logger="redflag.app"):
        assert world.post().status_code == 401
    assert "REDFLAG_ZENDESK_WEBHOOK_SECRET isn't set" in caplog.text
    assert world.zendesk.requests == []


def test_the_signature_is_base64_hmac_sha256_of_timestamp_then_body() -> None:
    body = b'{"ticket_id": "5158"}'
    expected = base64.b64encode(
        hmac.new(SECRET.encode(), TIMESTAMP.encode() + body, hashlib.sha256).digest()
    ).decode()

    assert signature(SECRET, TIMESTAMP, body) == expected
    assert verify(SECRET, TIMESTAMP, body, expected)
    swapped = base64.b64encode(
        hmac.new(SECRET.encode(), body + TIMESTAMP.encode(), hashlib.sha256).digest()
    ).decode()
    assert not verify(SECRET, TIMESTAMP, body, swapped)
    assert not verify(None, TIMESTAMP, body, expected)
    assert not verify(SECRET, None, body, expected)


# ----------------------------------------------------------------------------- idempotency


def test_the_same_update_twice_is_written_and_posted_once() -> None:
    world = World(ESCALATE)

    first, second = world.post(), world.post()

    assert first.status_code == second.status_code == 202
    assert world.scorer.calls == ["5158"]
    assert len(world.zendesk.updates) == 1
    assert len(world.slack.posts) == 1
    assert len(world.log.decisions()) == 1


def test_redflags_own_write_back_coming_round_again_does_nothing() -> None:
    world = World(ESCALATE)
    world.post()

    # Zendesk tells us about the tags and note redflag just wrote.
    tags = world.post(event("tags_changed"))
    note = world.post(event("comment_added"))

    assert tags.json() == {
        "status": "ignored",
        "ticket": "5158",
        "event": "zen:event-type:ticket.tags_changed",
    }
    assert note.status_code == 202
    assert len(world.zendesk.updates) == 1 and len(world.slack.posts) == 1
    assert world.scorer.calls == ["5158"]


def test_a_new_message_on_an_escalated_ticket_is_scored_but_not_posted_again() -> None:
    world = World(ESCALATE, ESCALATE)
    world.post()
    world.zendesk.add_comment(
        {
            "id": 1020,
            "type": "Comment",
            "author_id": 9001,
            "body": "Any update? The riders are waiting.",
            "public": True,
            "via": {"channel": "email"},
            "created_at": "2026-11-26T19:50:00Z",
        },
        updated_at="2026-11-26T19:50:00Z",
    )

    world.post(event("comment_added"))

    assert world.scorer.calls == ["5158", "5158"]
    assert len(world.log.decisions()) == 2
    # The ticket already shows this decision, so there's nothing to write and no one to tell.
    assert len(world.zendesk.updates) == 1
    assert len(world.slack.posts) == 1


# ----------------------------------------------------------------------------- what's done


def test_shadow_mode_never_writes_or_posts() -> None:
    world = World(ESCALATE, shadow=True)

    assert world.post().status_code == 202

    assert world.zendesk.updates == []
    assert world.slack.requests == []
    [logged] = world.log.decisions()
    assert (logged.mode, logged.escalated, logged.route) == ("shadow", True, "delivery")
    assert (logged.written, logged.posted) == (False, False)


@pytest.mark.parametrize(
    "answer",
    [ESCALATE.model_copy(update={"effort": None}), RuntimeError("Anthropic API unreachable")],
    ids=["can't tell", "model error"],
)
def test_needs_a_human_writes_nothing_to_the_ticket_or_slack(answer: Answer | Exception) -> None:
    world = World(answer)

    world.post()

    assert world.zendesk.updates == [] and world.slack.requests == []
    [logged] = world.log.decisions()
    assert logged.needs_human and logged.reason.startswith("needs a human")


def test_zendesk_failing_is_logged_and_nothing_is_decided(
    caplog: pytest.LogCaptureFixture,
) -> None:
    world = World(ESCALATE)
    world.zendesk.responses["ticket"] = {"not": "a ticket"}

    with caplog.at_level(logging.ERROR, logger="redflag.app"):
        assert world.post().status_code == 202

    assert "couldn't read ticket 5158 from Zendesk" in caplog.text
    assert world.log.decisions() == [] and world.slack.requests == []


# ----------------------------------------------------------------------------- the body


def test_a_trigger_webhook_with_a_ticket_id_is_accepted() -> None:
    world = World(ESCALATE)
    body = b'{"ticket_id": "5158"}'

    assert world.post(body).json() == {"status": "accepted", "ticket": "5158"}
    assert len(world.log.decisions()) == 1


@pytest.mark.parametrize(
    ("body", "status", "error"),
    [
        (b"not json", 400, "the body isn't JSON"),
        (b'{"type": "zen:event-type:ticket.created", "detail": {}}', 400, "no ticket id"),
        (b'{"ticket_id": "../users/me"}', 400, "no ticket id"),
    ],
)
def test_a_signed_body_redflag_cant_use_is_refused(body: bytes, status: int, error: str) -> None:
    world = World(ESCALATE)

    response = world.post(body)

    assert response.status_code == status
    assert error in response.json()["error"]
    assert world.zendesk.requests == []


@pytest.mark.parametrize(
    ("payload", "ticket_id"),
    [
        ({"detail": {"id": "5158"}}, "5158"),
        ({"ticket_id": 5158}, "5158"),
        ({"ticket": {"id": "42"}}, "42"),
        ({"ticket_id": True}, None),
        ({"ticket_id": -3}, None),
        ([], None),
    ],
)
def test_finding_the_ticket_id(payload: Any, ticket_id: str | None) -> None:
    assert ticket_id_from(payload) == ticket_id


def test_without_zendesk_configured_the_webhook_says_so() -> None:
    pipeline = Pipeline(FakeScorer(), DecisionLog())
    client = TestClient(create_app(Services(pipeline, SECRET, None)))

    response = client.post("/zendesk/webhook", content=CREATED, headers=signed(CREATED))

    assert response.status_code == 503


def test_services_are_built_from_the_settings(tmp_path: Any) -> None:
    services = build_services(
        Settings(
            database=str(tmp_path / "redflag.db"),
            zendesk_subdomain="quillbrook",
            zendesk_email="agent@quillbrook.example",
            zendesk_api_token="test-token",
            zendesk_webhook_secret=SECRET,
            slack_webhooks=SLACK,
        )
    )

    assert services.pipeline.shadow is True
    assert services.pipeline.scorer.name == "facts-only"
    assert isinstance(services.zendesk, Zendesk)
    assert services.webhook_secret == SECRET


def test_the_app_starts_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    monkeypatch.setenv("REDFLAG_DATABASE", str(tmp_path / "redflag.db"))

    with TestClient(create_app()) as client:
        assert client.get("/health").status_code == 200
        # No secret in the environment: refused.
        assert client.post("/zendesk/webhook", content=CREATED).status_code == 401
