"""The Zendesk source and write-back, over Zendesk's REST API with an email address and API token.

Reading a ticket takes five calls, each documented in Zendesk's API reference
(developer.zendesk.com/api-reference/ticketing/):

- ``GET /api/v2/tickets/{id}``: subject, created_at, tags, and updated_at for the safe update.
- ``GET /api/v2/tickets/{id}/comments``: the comments, with cursor pagination.
- ``GET /api/v2/tickets/{id}/audits``: the ``Create`` and ``Change`` events that set the status,
  assignee and group, each timed by its audit.
- ``GET /api/v2/users/show_many?ids=...``: each author's name and role, to tell the customer from
  the agents.
- ``GET /api/v2/tickets/{id}/metrics``: Zendesk's own count of reopens and replies. Facts are
  still counted from the history, so each one traces to a comment or event; the metrics are a
  cross-check, and a disagreement is logged.

How Zendesk's history becomes redflag's:

- An end-user's comment is the customer's; an agent's or admin's is an agent's. An author Zendesk
  doesn't return is the customer if they're the requester and an agent otherwise.
- The channel comes from the comment's ``via.channel``: email, a web page (forms, the help centre,
  the widget, the apps and the API), chat (chat, messaging and text messages) or the phone.
  Anything else counts as web.
- A phone call follows the convention in ``redflag.ticket``: what the customer said is a customer
  comment on the phone channel, and what they were told is an agent comment. Zendesk Talk records
  each call as a ``VoiceComment``. An inbound call or voicemail is the customer speaking, so it is
  a customer comment on the phone channel; an outbound call is an agent's. Its text is the
  transcription when Zendesk has one, and never Zendesk's own body for it, which carries the
  caller's number. The agent's write-up of the call is an ordinary agent comment.
- redflag's own private notes are left out, so writing one doesn't change the history it scored.

Writing back is one call, ``PUT /api/v2/tickets/{id}``: redflag's tags, the score in a custom
field, and a private note, together, so a ticket is never left half-written. The note is always
``public: false``; redflag never replies to a customer. It is a safe update: if the ticket changed
after it was read, Zendesk refuses with 409 and nothing is written, because that newer update will
arrive as its own webhook and be scored on the full history.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, cast
from urllib.parse import urlsplit

import httpx

from redflag.decide import Decision, merged_tags
from redflag.facts import Facts, extract_facts
from redflag.pipeline import Incoming
from redflag.ticket import STATUSES, Channel, Comment, Event, Field, Role, Ticket, TicketError

logger = logging.getLogger(__name__)

NOTE_PREFIX = "[redflag]"
TIMEOUT_SECONDS = 15.0
PAGE_SIZE = 100
MAX_PAGES = 50  # 5,000 comments or audits; a ticket longer than that isn't read to the end
USERS_PER_CALL = 100

_SUBDOMAIN = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")

# via.channel holds either a short channel name or a via type name, and sometimes its number.
# https://developer.zendesk.com/documentation/ticketing/reference-guides/via-types/
_EMAIL = {"email", "mail", 4}
_PHONE = {
    "voice",
    "phone_call_inbound",
    "phone_call_outbound",
    "voicemail",
    "api_phone_call_inbound",
    "api_phone_call_outbound",
    "api_voicemail",
    33,
    34,
    35,
    44,
    45,
    46,
}
_CHAT = {
    "chat",
    "chat_offline_message",
    "chat_transcript",
    "native_messaging",
    "messaging",
    "sms",
    "text_message",
    "whatsapp",
    "facebook_message",
    "instagram_dm",
    "twitter_dm",
    29,
    37,
    57,
    75,
}
_OUTBOUND = {"phone_call_outbound", "api_phone_call_outbound", 35, 46}
_FIELDS: dict[str, Field] = {"status": "status", "assignee_id": "assignee", "group_id": "group"}


class ZendeskError(RuntimeError):
    """Zendesk couldn't be read or written."""


class ZendeskConflict(ZendeskError):
    """The ticket changed after it was read, so the write-back was refused and nothing written."""


# ----------------------------------------------------------------------------- mapping


def _time(value: Any, where: str) -> datetime:
    if not isinstance(value, str):
        raise TicketError(f"{where} has no time")
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        raise TicketError(f"{where}: {value!r} isn't an ISO 8601 time") from None
    return moment


def channel_for(via: Mapping[str, Any] | None) -> Channel:
    name = (via or {}).get("channel")
    if name in _EMAIL:
        return "email"
    if name in _PHONE:
        return "phone"
    if name in _CHAT:
        return "chat"
    return "web"


def _is_outbound(via: Mapping[str, Any] | None) -> bool:
    via = via or {}
    source = via.get("source") or {}
    return via.get("channel") in _OUTBOUND or source.get("rel") == "outbound"


def _role(author_id: Any, users: Mapping[int, Mapping[str, Any]], requester_id: Any) -> Role:
    user = users.get(author_id)
    if user is None:
        return "customer" if author_id == requester_id else "agent"
    return "customer" if user.get("role") == "end-user" else "agent"


def _name(user_id: Any, users: Mapping[int, Mapping[str, Any]]) -> str:
    name = (users.get(user_id) or {}).get("name")
    return name if isinstance(name, str) and name.strip() else f"user {user_id}"


def comment_from_zendesk(
    data: Mapping[str, Any], users: Mapping[int, Mapping[str, Any]], requester_id: Any
) -> Comment | None:
    """One Zendesk comment as a ``Comment``, or None for one of redflag's own notes."""
    where = f"comment {data.get('id', '?')}"
    at = _time(data.get("created_at"), where)
    author_id = data.get("author_id")
    via = data.get("via")
    if data.get("type") == "VoiceComment":
        call = data.get("data") or {}
        transcript = call.get("transcription_text")
        source = (via or {}).get("source") or {}
        kind = "Voicemail" if source.get("rel") == "voicemail" else "Phone call"
        body = transcript.strip() if isinstance(transcript, str) and transcript.strip() else ""
        if _is_outbound(via):
            role: Role = "agent"
            author = _name(author_id, users)
        else:
            role = "customer"
            author = _name(requester_id, users)
        return Comment(
            id=str(data["id"]),
            at=at,
            author=author,
            role=role,
            channel="phone",
            body=body or f"{kind} (no transcript).",
            # A call isn't an internal note: the customer was on the line.
            public=True,
        )
    body = data.get("plain_body") or data.get("body") or ""
    public = data.get("public", True) is not False
    role = _role(author_id, users, requester_id)
    if role == "agent" and not public and str(body).lstrip().startswith(NOTE_PREFIX):
        return None
    return Comment(
        id=str(data["id"]),
        at=at,
        author=_name(author_id, users),
        role=role,
        channel=channel_for(via),
        body=str(body),
        public=public,
    )


def events_from_audits(audits: Sequence[Mapping[str, Any]]) -> list[Event]:
    """The status, assignee and group changes in a ticket's audits, each timed by its audit."""
    events = []
    for audit in audits:
        at = _time(audit.get("created_at"), f"audit {audit.get('id', '?')}")
        for event in audit.get("events") or []:
            if event.get("type") not in ("Create", "Change"):
                continue
            field = _FIELDS.get(event.get("field_name"))
            if field is None:
                continue
            raw = event.get("value")
            value = None if raw in (None, "") else str(raw)
            if field == "status" and value not in STATUSES:
                logger.debug("audit %s sets an unknown status %r", audit.get("id"), raw)
                continue
            if value is None and event.get("type") == "Create":
                continue  # created without an assignee or group: nothing was set
            events.append(Event(id=str(event["id"]), at=at, field=field, value=value))
    return events


def ticket_from_zendesk(
    ticket: Mapping[str, Any],
    comments: Sequence[Mapping[str, Any]],
    audits: Sequence[Mapping[str, Any]],
    users: Mapping[int, Mapping[str, Any]],
    *,
    as_of: datetime,
) -> Ticket:
    """A Zendesk ticket, its comments and audits, as redflag's ``Ticket``.

    ``as_of`` is when it was read; if Zendesk's clock is a little ahead of this one, it moves up to
    the latest comment or event, so nothing in the history comes after the moment it was read.
    """
    requester_id = ticket.get("requester_id")
    mapped = [comment_from_zendesk(c, users, requester_id) for c in comments]
    kept = tuple(c for c in mapped if c is not None)
    events = tuple(events_from_audits(audits))
    items: list[Comment | Event] = [*kept, *events]
    latest = max((item.at for item in items), default=as_of)
    subject = ticket.get("subject") or ticket.get("raw_subject") or ""
    return Ticket(
        id=str(ticket["id"]),
        subject=str(subject),
        created_at=_time(ticket.get("created_at"), f"ticket {ticket.get('id', '?')}"),
        as_of=max(as_of, latest),
        comments=kept,
        events=events,
    )


def metric_mismatches(facts: Facts, metrics: Mapping[str, Any]) -> list[str]:
    """Where Zendesk's own ticket metrics disagree with the facts counted from the history."""
    checks = (
        ("reopens", "reopens", facts.reopens),
        ("replies", "agent replies", facts.agent_replies),
    )
    found = []
    for key, label, counted in checks:
        theirs = metrics.get(key)
        if isinstance(theirs, int) and theirs != counted:
            found.append(f"{label}: counted {counted}, Zendesk says {theirs}")
    return found


# ----------------------------------------------------------------------------- the note


def note_for(decision: Decision) -> str:
    """The private note: what redflag decided, why, and which scorer and prompt decided it."""
    assessment = decision.assessment
    if decision.escalate:
        head = f"Effort {assessment.effort} of 5: escalated"
        if decision.route:
            head += f" to the {decision.route} Slack channel"
    else:
        head = f"Effort {assessment.effort} of 5, below the escalation line of {decision.line}"
    lines = [f"{NOTE_PREFIX} {head}.", f"Why: {assessment.reason}"]
    if assessment.topic or assessment.urgency:
        lines.append(f"Topic: {assessment.topic or '-'}. Urgency: {assessment.urgency or '-'}.")
    version = f" with prompt {assessment.prompt_version}" if assessment.prompt_version else ""
    lines.append(f"Scored by {assessment.scorer}{version}. The customer can't see this note.")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- the client


def _json(response: httpx.Response, what: str) -> dict[str, Any]:
    if response.status_code == 429:
        wait = response.headers.get("Retry-After", "?")
        raise ZendeskError(f"{what}: rate limited by Zendesk, retry after {wait}s")
    if response.status_code == 404:
        raise ZendeskError(f"{what}: not found")
    if not response.is_success:
        raise ZendeskError(f"{what}: Zendesk answered {response.status_code}")
    try:
        data = response.json()
    except ValueError:
        raise ZendeskError(f"{what}: Zendesk's answer wasn't JSON") from None
    if not isinstance(data, dict):
        raise ZendeskError(f"{what}: Zendesk's answer wasn't a JSON object")
    return cast(dict[str, Any], data)


class Zendesk:
    """Reads tickets from one Zendesk account and writes redflag's decisions back to them."""

    def __init__(
        self,
        subdomain: str,
        email: str,
        api_token: str,
        *,
        score_field_id: int | None = None,
        transport: httpx.BaseTransport | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not _SUBDOMAIN.fullmatch(subdomain):
            raise ValueError(f"{subdomain!r} isn't a Zendesk subdomain")
        self.base_url = f"https://{subdomain}.zendesk.com"
        self.score_field_id = score_field_id
        self._now = now
        self._http = httpx.Client(
            base_url=self.base_url,
            # API token auth: "{email}/token" as the user name and the token as the password.
            auth=httpx.BasicAuth(f"{email}/token", api_token),
            headers={"Accept": "application/json"},
            timeout=TIMEOUT_SECONDS,
            transport=transport or httpx.HTTPTransport(retries=2),
        )

    def close(self) -> None:
        self._http.close()

    def link(self, ticket_id: str) -> str:
        return f"{self.base_url}/agent/tickets/{ticket_id}"

    def _get(self, url: str, what: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        return _json(self._http.get(url, params=params), what)

    def _pages(self, path: str, key: str, what: str) -> Iterator[Mapping[str, Any]]:
        """Every item across the pages of a list, following cursor or offset pagination."""
        url: str | None = path
        params: dict[str, Any] | None = {"page[size]": PAGE_SIZE}
        for _ in range(MAX_PAGES):
            if url is None:
                return
            data = self._get(url, what, params)
            params = None  # the next link carries its own
            yield from data.get(key) or []
            links = data.get("links") or {}
            if (data.get("meta") or {}).get("has_more") and links.get("next"):
                url = self._same_account(links["next"])
            else:
                url = self._same_account(data["next_page"]) if data.get("next_page") else None
        logger.warning("%s: stopped after %d pages", what, MAX_PAGES)

    def _same_account(self, url: str) -> str:
        # The next-page link is followed with our credentials, so it must stay on this account.
        if urlsplit(url).netloc != urlsplit(self.base_url).netloc:
            raise ZendeskError(f"a next-page link pointed away from {self.base_url}")
        return url

    def _users(self, ids: set[Any]) -> dict[int, Mapping[str, Any]]:
        wanted = sorted(i for i in ids if isinstance(i, int) and not isinstance(i, bool))
        users: dict[int, Mapping[str, Any]] = {}
        for start in range(0, len(wanted), USERS_PER_CALL):
            chunk = wanted[start : start + USERS_PER_CALL]
            data = self._get("/api/v2/users/show_many", "users", {"ids": ",".join(map(str, chunk))})
            for user in data.get("users") or []:
                users[user["id"]] = user
        return users

    def fetch(self, ticket_id: str) -> Incoming:
        """Read a ticket with its whole history, ready for the pipeline."""
        if not ticket_id.isdigit():
            raise ZendeskError(f"{ticket_id!r} isn't a Zendesk ticket id")
        what = f"ticket {ticket_id}"
        read_at = self._now()
        ticket = self._get(f"/api/v2/tickets/{ticket_id}", what).get("ticket") or {}
        comments = list(self._pages(f"/api/v2/tickets/{ticket_id}/comments", "comments", what))
        audits = list(self._pages(f"/api/v2/tickets/{ticket_id}/audits", "audits", what))
        people = {ticket.get("requester_id"), *(c.get("author_id") for c in comments)}
        history = ticket_from_zendesk(ticket, comments, audits, self._users(people), as_of=read_at)
        self._check_metrics(ticket_id, history)
        return Incoming(
            ticket=history,
            source="zendesk",
            link=self.link(ticket_id),
            tags=tuple(str(tag) for tag in ticket.get("tags") or ()),
            updated_stamp=ticket.get("updated_at"),
        )

    def _check_metrics(self, ticket_id: str, history: Ticket) -> None:
        try:
            data = self._get(f"/api/v2/tickets/{ticket_id}/metrics", f"ticket {ticket_id} metrics")
        except ZendeskError as error:  # a cross-check only; the history is what's scored
            logger.info("no metrics for ticket %s: %s", ticket_id, error)
            return
        for mismatch in metric_mismatches(extract_facts(history), data.get("ticket_metric") or {}):
            logger.warning("ticket %s: %s", ticket_id, mismatch)

    def write_back(self, incoming: Incoming, decision: Decision) -> bool:
        """Tags, the score field and a private note, in one safe update.

        False, with nothing written, when the ticket already carries this decision's tags: redflag
        has said this before, and a second note would only be noise.
        """
        if decision.assessment.effort is None:
            raise ZendeskError("a decision without a score is never written back")
        tags = merged_tags(incoming.tags, decision)
        if set(tags) == set(incoming.tags):
            return False
        update: dict[str, Any] = {
            "tags": list(tags),
            "comment": {"body": note_for(decision), "public": False},
        }
        if self.score_field_id is not None:
            update["custom_fields"] = [
                {"id": self.score_field_id, "value": decision.assessment.effort}
            ]
        if incoming.updated_stamp:
            update |= {"safe_update": True, "updated_stamp": incoming.updated_stamp}
        ticket_id = incoming.ticket.id
        response = self._http.put(f"/api/v2/tickets/{ticket_id}", json={"ticket": update})
        if response.status_code == 409:
            raise ZendeskConflict(
                f"ticket {ticket_id} changed after it was read; its newer update will be scored"
            )
        _json(response, f"updating ticket {ticket_id}")
        return True
