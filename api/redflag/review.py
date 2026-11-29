"""The review page: recent decisions, what they rest on, and a form to correct each (plan, 4d).

Server-rendered HTML from Jinja2 templates with autoescaping on, so anything that came from a
ticket (a subject, a reason quoting the customer) is shown as text and never run as markup. No
JavaScript and no build step: one stylesheet that follows the reader's light or dark setting.

**Off unless a token is set.** Without ``REDFLAG_REVIEW_TOKEN`` every review URL is a 404, as if
the page didn't exist; there is no open mode. With it, a request gets in with either:

- ``Authorization: Bearer <token>``, for scripts and curl; or
- the cookie the one-field login form sets. It holds an HMAC of the token rather than the token,
  and is HttpOnly, SameSite=Strict, Secure over https, and good for 12 hours. Changing the token
  signs everyone out.

A correction is a POST to ``/review/decisions/{id}/corrections``. With the cookie it must carry the
page's form token too, so another site can't post one in a reader's name; a browser can't forge a
bearer header, so a bearer request needs none. Corrections go through ``DecisionLog.correct``,
which keeps them beside the original, and the page shows both. There are no accounts, so who made
a correction is the name typed on the form; the page remembers it for next time.

Every review response says not to cache it, not to be framed, and to load nothing but its own
stylesheet.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC
from importlib.resources import files
from typing import Any, Literal
from urllib.parse import parse_qs, quote, unquote, urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from jinja2 import Environment, PackageLoader

from redflag.log import Correction, DecisionLog, LogError, LoggedDecision
from redflag.model import TOPICS

SESSION_COOKIE = "redflag_review"
NAME_COOKIE = "redflag_reviewer"
SESSION_SECONDS = 12 * 3600
NAME_SECONDS = 180 * 24 * 3600
MIN_TOKEN_LENGTH = 16
MAX_FORM_BYTES = 16_384
MAX_NAME = 80
MAX_NOTE = 500
DEFAULT_LIMIT = 50
MAX_LIMIT = 500
# A failed sign-in waits this long, which slows down guessing without bothering a person.
FAILED_LOGIN_SECONDS = 0.5

Show = Literal["all", "escalated", "human", "below"]
FILTERS: tuple[tuple[Show, str], ...] = (
    ("all", "All"),
    ("escalated", "Escalated"),
    ("human", "Needs a human"),
    ("below", "Below the line"),
)
VERDICTS = {"escalate": "Escalated", "below_line": "Below the line", "needs_human": "Needs a human"}
FACTS = (
    ("customer_messages", "Customer messages"),
    ("agent_replies", "Agent replies"),
    ("reopens", "Reopens"),
    ("repeats", "Repeats"),
    ("assignees", "Agents"),
    ("groups", "Groups"),
    ("channel_switches", "Channel switches"),
    ("hours_waiting", "Hours waiting"),
    ("hours_since_first_contact", "Hours since first contact"),
)
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; "
        "base-uri 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}

_templates = Environment(
    loader=PackageLoader("redflag", "templates"),
    autoescape=True,
    trim_blocks=True,
    lstrip_blocks=True,
)
CSS = files("redflag").joinpath("templates/review.css").read_text(encoding="utf-8")

router = APIRouter(prefix="/review")


@dataclass(frozen=True)
class Review:
    """What the page needs: the log, the token (None turns the page off), and ticket links."""

    log: DecisionLog
    token: str | None
    zendesk_subdomain: str | None = None

    def link(self, decision: LoggedDecision) -> str | None:
        if decision.source == "zendesk" and self.zendesk_subdomain:
            ticket = quote(decision.ticket_id, safe="")
            return f"https://{self.zendesk_subdomain}.zendesk.com/agent/tickets/{ticket}"
        return None


def _mac(token: str, purpose: str) -> str:
    message = f"redflag review {purpose}".encode()
    return hmac.new(token.encode(), message, hashlib.sha256).hexdigest()


def session_value(token: str) -> str:
    return _mac(token, "session")


def form_token(token: str) -> str:
    return _mac(token, "form")


def _same(given: str, expected: str) -> bool:
    return hmac.compare_digest(given.encode(), expected.encode())


Auth = Literal["bearer", "cookie"]


def authenticated(request: Request, token: str) -> Auth | None:
    """How the request proved it has the token, or None. A wrong bearer header is refused."""
    scheme, _, given = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() == "bearer":
        return "bearer" if _same(given.strip(), token) else None
    cookie = request.cookies.get(SESSION_COOKIE)
    if cookie and _same(cookie, session_value(token)):
        return "cookie"
    return None


def _review(request: Request) -> Review | None:
    review: Review | None = getattr(request.app.state, "review", None)
    return review if review is not None and review.token else None


def _not_found() -> Response:
    # The same answer as a URL that doesn't exist: an unconfigured page gives nothing away.
    return JSONResponse({"detail": "Not Found"}, status_code=404)


def _html(name: str, status: int = 200, **context: Any) -> HTMLResponse:
    page = _templates.get_template(name).render(**context)
    return HTMLResponse(page, status_code=status, headers=HEADERS)


def _secure(request: Request) -> bool:
    return request.url.scheme == "https"


class FormError(ValueError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


async def _form(request: Request) -> dict[str, str]:
    """A small urlencoded form, read without a multipart parser."""
    kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if kind != "application/x-www-form-urlencoded":
        raise FormError(415, "send the form as application/x-www-form-urlencoded")
    body = await request.body()
    if len(body) > MAX_FORM_BYTES:
        raise FormError(413, "the form is too large")
    try:
        fields = parse_qs(body.decode("utf-8"), keep_blank_values=True, max_num_fields=20)
    except (UnicodeDecodeError, ValueError):
        raise FormError(400, "the form couldn't be read") from None
    return {key: values[-1] for key, values in fields.items()}


# ----------------------------------------------------------------------------- what's shown


def _when(decision_or_correction: LoggedDecision | Correction) -> tuple[str, str]:
    moment = (
        decision_or_correction.decided_at
        if isinstance(decision_or_correction, LoggedDecision)
        else decision_or_correction.corrected_at
    ).astimezone(UTC)
    return moment.isoformat(), f"{moment.day} {moment:%b %Y, %H:%M} UTC"


def _fact(value: Any) -> str:
    if value is None:
        return "–"
    if value == 0:
        return "0"
    if isinstance(value, float):
        return f"{value:.0f}" if value >= 10 else f"{value:.1f}"
    return str(value)


def _verdict(decision: LoggedDecision) -> str:
    if decision.needs_human:
        return "needs_human"
    return "escalate" if decision.escalated else "below_line"


def _change(correction: Correction) -> str:
    parts = []
    if correction.new_score is not None:
        parts.append(f"score {correction.old_score or 'none'} → {correction.new_score}")
    if correction.new_topic is not None:
        parts.append(f"topic {correction.old_topic or 'none'} → {correction.new_topic}")
    return ", ".join(parts)


def _view(decision: LoggedDecision, review: Review) -> dict[str, Any]:
    iso, when = _when(decision)
    verdict = _verdict(decision)
    corrections = []
    for correction in decision.corrections:
        c_iso, c_when = _when(correction)
        corrections.append(
            {
                "who": correction.who,
                "iso": c_iso,
                "when": c_when,
                "change": _change(correction),
                "note": correction.note,
            }
        )
    tokens = None
    if decision.input_tokens is not None or decision.output_tokens is not None:
        tokens = f"{decision.input_tokens or 0:,} tokens in, {decision.output_tokens or 0:,} out"
    done = []
    if decision.written:
        done.append("written back to the ticket")
    if decision.posted:
        done.append(f"posted to Slack ({decision.route or 'default'})")
    return {
        "id": decision.id,
        "ticket_id": decision.ticket_id,
        "subject": decision.subject,
        "link": review.link(decision),
        "iso": iso,
        "when": when,
        "source": decision.source,
        "mode": decision.mode,
        "verdict": verdict,
        "verdict_text": VERDICTS[verdict],
        "score": decision.score,
        "current_score": decision.current_score,
        "topic": decision.topic,
        "current_topic": decision.current_topic,
        "urgency": decision.urgency,
        "reason": decision.reason,
        "summary": decision.summary,
        "facts": [(label, _fact(decision.facts.get(name))) for name, label in FACTS],
        "model": decision.model,
        "prompt_version": decision.prompt_version,
        "line": decision.line,
        "tokens": tokens,
        "done": ", ".join(done),
        "action_error": decision.action_error,
        "corrections": corrections,
    }


def _query(show: Show, ticket: str | None, limit: int) -> str:
    params: dict[str, str | int] = {}
    if show != "all":
        params["show"] = show
    if ticket:
        params["ticket"] = ticket
    if limit != DEFAULT_LIMIT:
        params["limit"] = limit
    return urlencode(params)


def _url(show: Show, ticket: str | None, limit: int, anchor: str = "") -> str:
    query = _query(show, ticket, limit)
    return f"/review{'?' + query if query else ''}{anchor}"


def _show(value: str | None) -> Show:
    for key, _ in FILTERS:
        if value == key:
            return key
    return "all"


def _limit(value: str | int | None) -> int:
    try:
        number = int(value) if value is not None else DEFAULT_LIMIT
    except ValueError:
        return DEFAULT_LIMIT
    return max(1, min(MAX_LIMIT, number))


def _ticket(value: str | None) -> str | None:
    value = (value or "").strip()
    return value[:64] or None


def _list(
    request: Request,
    review: Review,
    auth: Auth,
    *,
    show: Show,
    ticket: str | None,
    limit: int,
    errors: dict[int, str] | None = None,
    status: int = 200,
) -> HTMLResponse:
    filters: dict[str, Any] = {}
    if show == "escalated":
        filters["escalated"] = True
    elif show == "human":
        filters["needs_human"] = True
    elif show == "below":
        filters.update(escalated=False, needs_human=False)
    found = review.log.decisions(ticket_id=ticket, limit=limit + 1, **filters)
    more = len(found) > limit
    decisions = [_view(d, review) for d in found[:limit]]
    for view in decisions:
        view["error"] = (errors or {}).get(view["id"])
    if ticket:
        lede = f"Decisions for ticket {ticket}, newest first."
    elif more:
        lede = f"The {limit} most recent decisions, newest first."
    else:
        lede = f"{len(decisions)} decision{'s' if len(decisions) != 1 else ''}, newest first."
    return _html(
        "review.html",
        status,
        decisions=decisions,
        filters=[(key, name, _url(key, ticket, limit)) for key, name in FILTERS],
        show=show,
        ticket=ticket,
        limit=limit,
        lede=lede,
        more_url=_url(show, ticket, min(MAX_LIMIT, limit * 2)) if more else None,
        all_url=_url(show, None, limit) if ticket else None,
        topics=TOPICS,
        csrf=form_token(review.token or ""),
        auth=auth,
        reviewer=unquote(request.cookies.get(NAME_COOKIE, ""))[:MAX_NAME],
    )


# ----------------------------------------------------------------------------- the routes


@router.get("/style.css")
def stylesheet(request: Request) -> Response:
    if _review(request) is None:
        return _not_found()
    headers = {"Cache-Control": "max-age=3600", "X-Content-Type-Options": "nosniff"}
    return Response(CSS, media_type="text/css", headers=headers)


@router.get("")
def page(
    request: Request, show: str | None = None, ticket: str | None = None, limit: str | None = None
) -> Response:
    review = _review(request)
    if review is None:
        return _not_found()
    auth = authenticated(request, review.token or "")
    if auth is None:
        return _login_page(status=401)
    return _list(
        request, review, auth, show=_show(show), ticket=_ticket(ticket), limit=_limit(limit)
    )


def _login_page(*, status: int = 200, error: str | None = None) -> HTMLResponse:
    response = _html("login.html", status, error=error)
    if status == 401:
        response.headers["WWW-Authenticate"] = 'Bearer realm="redflag review"'
    return response


@router.get("/login")
def login_page(request: Request) -> Response:
    review = _review(request)
    if review is None:
        return _not_found()
    if authenticated(request, review.token or ""):
        return RedirectResponse("/review", status_code=303)
    return _login_page()


@router.post("/login")
async def login(request: Request) -> Response:
    review = _review(request)
    if review is None:
        return _not_found()
    try:
        given = (await _form(request)).get("token", "").strip()
    except FormError as error:
        return _login_page(status=error.status, error=str(error))
    if not given or not _same(given, review.token or ""):
        await asyncio.sleep(FAILED_LOGIN_SECONDS)
        return _login_page(status=401, error="That isn't the review token.")
    response = RedirectResponse("/review", status_code=303)
    response.set_cookie(
        SESSION_COOKIE,
        session_value(review.token or ""),
        max_age=SESSION_SECONDS,
        path="/review",
        httponly=True,
        samesite="strict",
        secure=_secure(request),
    )
    return response


@router.post("/logout")
def logout(request: Request) -> Response:
    if _review(request) is None:
        return _not_found()
    response = RedirectResponse("/review/login", status_code=303)
    response.delete_cookie(
        SESSION_COOKIE, path="/review", httponly=True, samesite="strict", secure=_secure(request)
    )
    return response


@router.post("/decisions/{decision_id}/corrections")
async def correct(request: Request, decision_id: int) -> Response:
    review = _review(request)
    if review is None:
        return _not_found()
    token = review.token or ""
    auth = authenticated(request, token)
    if auth is None:
        return _login_page(status=401)
    try:
        form = await _form(request)
    except FormError as error:
        return HTMLResponse(str(error), status_code=error.status, headers=HEADERS)
    if auth == "cookie" and not _same(form.get("csrf", ""), form_token(token)):
        return HTMLResponse(
            "This form is out of date. Go back, reload the page and try again.",
            status_code=403,
            headers=HEADERS,
        )
    if review.log.get(decision_id) is None:
        return _not_found()

    show, ticket, limit = (
        _show(form.get("show")),
        _ticket(form.get("ticket")),
        _limit(form.get("limit")),
    )
    who = form.get("who", "").strip()[:MAX_NAME]
    note = form.get("note", "").strip()[:MAX_NOTE]
    topic = form.get("topic", "").strip() or None
    score_text = form.get("score", "").strip()
    try:
        score = int(score_text) if score_text else None
        review.log.correct(decision_id, who=who, score=score, topic=topic, note=note)
    except ValueError as error:  # LogError is a ValueError, and so is a score that isn't a number
        message = str(error) if isinstance(error, LogError) else "the score is a number from 1 to 5"
        return _list(
            request,
            review,
            auth,
            show=show,
            ticket=ticket,
            limit=limit,
            errors={decision_id: message[0].upper() + message[1:] + "."},
            status=400,
        )
    response = RedirectResponse(_url(show, ticket, limit, f"#decision-{decision_id}"), 303)
    response.set_cookie(
        NAME_COOKIE,
        quote(who),
        max_age=NAME_SECONDS,
        path="/review",
        httponly=True,
        samesite="strict",
        secure=_secure(request),
    )
    return response
