"""The Zendesk source and write-back, against hand-written responses in Zendesk's documented shapes
(tests/zendesk/README.md). Nothing here reaches Zendesk.
"""

from __future__ import annotations

import base64
import json
import logging
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from fakes import TICKET_ID, FakeZendesk, fixture
from redflag.decide import MODEL_LINE, Decision, decide, tags_for
from redflag.facts import extract_facts
from redflag.model import Assessment
from redflag.pipeline import Incoming
from redflag.zendesk import (
    NOTE_PREFIX,
    Zendesk,
    ZendeskConflict,
    ZendeskError,
    channel_for,
    comment_from_zendesk,
    note_for,
)

READ_AT = datetime(2026, 11, 26, 20, 0, tzinfo=UTC)
USERS = {user["id"]: user for user in fixture("users.json")["users"]}


def zendesk(fake: FakeZendesk, field: int | None = 360011) -> Zendesk:
    return Zendesk(
        "quillbrook",
        "agent@quillbrook.example",
        "test-token",
        score_field_id=field,
        transport=httpx.MockTransport(fake),
        now=lambda: READ_AT,
    )


def escalation(incoming: Incoming, effort: int | None = 5, *, shadow: bool = False) -> Decision:
    assessment = Assessment(
        effort,
        '"I need those bikes tonight or the riders can\'t work tomorrow"',
        "claude-haiku-5-5",
        "score-1-abcdef12",
        topic="delivery",
        urgency="high",
        summary="Three cargo bikes for a delivery business are a day late.",
    )
    return decide(
        extract_facts(incoming.ticket), assessment, shadow=shadow, routes=("delivery", "default")
    )


# ----------------------------------------------------------------------------- reading


def test_a_ticket_its_comments_and_audits_become_a_history() -> None:
    incoming = zendesk(FakeZendesk()).fetch(TICKET_ID)
    ticket = incoming.ticket

    assert (ticket.id, ticket.subject) == ("5158", "Three cargo bikes a day late")
    assert ticket.created_at == datetime(2026, 11, 26, 8, 10, tzinfo=UTC)
    assert ticket.as_of == READ_AT
    comments = [(c.id, c.role, c.author, c.channel, c.public) for c in ticket.comments]
    assert comments == [
        ("1001", "customer", "Priya Shah", "email", True),
        ("1004", "agent", "Jess Okoro", "web", True),
        ("1006", "agent", "Jess Okoro", "web", False),
        ("1008", "customer", "Priya Shah", "phone", True),
        ("1009", "agent", "Jess Okoro", "web", True),
        ("1011", "customer", "Priya Shah", "email", True),
    ]
    events = [(e.id, e.field, e.value) for e in ticket.events]
    assert events == [
        ("3001", "status", "new"),
        ("3007", "group", "360001"),
        ("3008", "assignee", "702"),
        ("3009", "status", "open"),
        ("3010", "status", "pending"),
        ("3011", "status", "open"),
        ("3012", "status", "solved"),
        ("3013", "status", "open"),
        ("3015", "group", "360002"),
        ("3016", "assignee", "705"),
    ]
    assert incoming.source == "zendesk"
    assert incoming.link == "https://quillbrook.zendesk.com/agent/tickets/5158"
    assert incoming.tags == ("business", "cargo")
    assert incoming.updated_stamp == "2026-11-26T19:30:00Z"


def test_the_facts_from_zendesk_agree_with_a_hand_count() -> None:
    facts = extract_facts(zendesk(FakeZendesk()).fetch(TICKET_ID).ticket)

    assert facts.as_dict() == {
        "customer_messages": 3,  # 1001, the call 1008, 1011
        "agent_replies": 2,  # 1004, 1009; 1006 is an internal note
        "reopens": 1,  # 3013, solved to open
        "assignees": 2,  # 702, 705
        "groups": 2,  # 360001, 360002
        "channel_switches": 2,  # email to phone, phone to email
        "hours_since_first_contact": 11.8,  # 08:10 to 20:00
        "hours_waiting": 1.0,  # since 1011 at 19:00, after the solve at 14:15
        "repeats": 2,  # "nobody has called me back", "As I said"
    }
    assert facts.evidence["repeats"] == ("1008", "1011")


def test_a_call_is_the_customer_speaking_with_its_transcript_and_never_their_number() -> None:
    ticket = zendesk(FakeZendesk()).fetch(TICKET_ID).ticket
    call = next(c for c in ticket.comments if c.id == "1008")

    assert call.body.startswith("It's gone two and nobody has called me back.")
    # Zendesk's own body for the call starts "Inbound call from" and the caller's number.
    assert "Inbound call" not in call.body and "+44 7700" not in call.body


def test_redflags_own_note_is_left_out_of_the_history() -> None:
    ticket = zendesk(FakeZendesk()).fetch(TICKET_ID).ticket

    assert "1013" not in {c.id for c in ticket.comments}
    assert not any(c.body.startswith(NOTE_PREFIX) for c in ticket.comments)


def test_it_reads_with_the_token_follows_the_cursor_and_looks_up_the_authors() -> None:
    fake = FakeZendesk()
    zendesk(fake).fetch(TICKET_ID)

    gets = [r for r in fake.requests if r.method == "GET"]
    assert [r.url.path.removesuffix(".json") for r in gets] == [
        "/api/v2/tickets/5158",
        "/api/v2/tickets/5158/comments",
        "/api/v2/tickets/5158/comments",
        "/api/v2/tickets/5158/audits",
        "/api/v2/users/show_many",
        "/api/v2/tickets/5158/metrics",
    ]
    assert all(r.url.host == "quillbrook.zendesk.com" for r in gets)
    token = base64.b64encode(b"agent@quillbrook.example/token:test-token").decode()
    assert all(r.headers["Authorization"] == f"Basic {token}" for r in fake.requests)
    first, second = gets[1], gets[2]
    assert first.url.params["page[size]"] == "100"
    assert second.url.params["page[after]"] == "xyz1006"
    assert gets[4].url.params["ids"] == "702,800,9001"


def test_disagreeing_with_zendesks_metrics_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    metrics = fixture("metrics.json")
    metrics["ticket_metric"]["reopens"] = 2

    with caplog.at_level(logging.WARNING, logger="redflag.zendesk"):
        zendesk(FakeZendesk(metrics=metrics)).fetch(TICKET_ID)

    assert "ticket 5158: reopens: counted 1, Zendesk says 2" in caplog.messages


def test_agreeing_metrics_log_nothing(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="redflag.zendesk"):
        zendesk(FakeZendesk()).fetch(TICKET_ID)

    assert caplog.messages == []


def test_missing_metrics_dont_stop_the_read() -> None:
    fake = FakeZendesk()
    fake.responses.pop("metrics")

    def no_metrics(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/metrics"):
            return httpx.Response(404, json={"error": "RecordNotFound"})
        return fake(request)

    client = Zendesk("quillbrook", "a@b.example", "t", transport=httpx.MockTransport(no_metrics))
    assert len(client.fetch(TICKET_ID).ticket.comments) == 6


@pytest.mark.parametrize(
    ("status", "message"),
    [(404, "ticket 5158: not found"), (429, "rate limited"), (500, "answered 500")],
)
def test_zendesk_errors_are_reported(status: int, message: str) -> None:
    def failing(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, headers={"Retry-After": "30"}, json={"error": "x"})

    client = Zendesk("quillbrook", "a@b.example", "t", transport=httpx.MockTransport(failing))
    with pytest.raises(ZendeskError, match=message):
        client.fetch(TICKET_ID)


def test_a_next_page_link_to_another_host_isnt_followed() -> None:
    fake = FakeZendesk()
    page = fake.responses["comments-1"]
    page["links"]["next"] = "https://attacker.example/api/v2/tickets/5158/comments.json"

    with pytest.raises(ZendeskError, match="pointed away from"):
        zendesk(fake).fetch(TICKET_ID)
    assert all(r.url.host == "quillbrook.zendesk.com" for r in fake.requests)


def test_only_numeric_ticket_ids_are_fetched() -> None:
    fake = FakeZendesk()

    with pytest.raises(ZendeskError, match="isn't a Zendesk ticket id"):
        zendesk(fake).fetch("../users/me")
    assert fake.requests == []


@pytest.mark.parametrize("subdomain", ["", "Quill Brook", "evil.example/x", "a" * 64])
def test_a_subdomain_must_be_a_subdomain(subdomain: str) -> None:
    with pytest.raises(ValueError, match="isn't a Zendesk subdomain"):
        Zendesk(subdomain, "a@b.example", "t")


@pytest.mark.parametrize(
    ("via", "channel"),
    [
        ({"channel": "email"}, "email"),
        ({"channel": "mail"}, "email"),
        ({"channel": "web"}, "web"),
        ({"channel": "web_widget"}, "web"),
        ({"channel": "api"}, "web"),
        ({"channel": "chat"}, "chat"),
        ({"channel": "native_messaging"}, "chat"),
        ({"channel": "sms"}, "chat"),
        ({"channel": "voice"}, "phone"),
        ({"channel": "phone_call_inbound"}, "phone"),
        ({"channel": 34}, "phone"),
        ({"channel": 4}, "email"),
        ({"channel": "rule"}, "web"),
        (None, "web"),
    ],
)
def test_via_channels_map_onto_redflags(via: dict[str, Any] | None, channel: str) -> None:
    assert channel_for(via) == channel


def voice(rel: str, transcript: str | None = None, author: int = 702) -> dict[str, Any]:
    return {
        "id": 77,
        "type": "VoiceComment",
        "author_id": author,
        "body": "Outbound call to +44 7700 900123",
        "public": False,
        "data": {"transcription_text": transcript},
        "via": {"channel": "voice", "source": {"rel": rel}},
        "created_at": "2026-11-26T10:00:00Z",
    }


def test_an_outbound_call_is_the_agent_and_a_voicemail_is_the_customer() -> None:
    outbound = comment_from_zendesk(voice("outbound"), USERS, 9001)
    voicemail = comment_from_zendesk(voice("voicemail", author=9001), USERS, 9001)

    assert outbound is not None and voicemail is not None
    assert (outbound.role, outbound.author, outbound.channel, outbound.public) == (
        "agent",
        "Jess Okoro",
        "phone",
        True,
    )
    assert outbound.body == "Phone call (no transcript)."
    assert (voicemail.role, voicemail.author, voicemail.body) == (
        "customer",
        "Priya Shah",
        "Voicemail (no transcript).",
    )


def test_an_author_zendesk_doesnt_return_is_the_customer_only_if_they_asked() -> None:
    comment = {
        "id": 5,
        "type": "Comment",
        "author_id": 4242,
        "body": "Hello?",
        "public": True,
        "via": {"channel": "email"},
        "created_at": "2026-11-26T10:00:00Z",
    }

    requester = comment_from_zendesk(comment, {}, 4242)
    stranger = comment_from_zendesk(comment, {}, 9001)

    assert requester is not None and requester.role == "customer"
    assert requester.author == "user 4242"
    assert stranger is not None and stranger.role == "agent"


# ----------------------------------------------------------------------------- writing


def test_the_write_back_is_one_safe_update_with_tags_the_score_and_a_private_note() -> None:
    fake = FakeZendesk()
    client = zendesk(fake)
    incoming = client.fetch(TICKET_ID)

    assert client.write_back(incoming, escalation(incoming)) is True

    [update] = fake.updates
    [put] = [r for r in fake.requests if r.method == "PUT"]
    assert put.url.path == "/api/v2/tickets/5158"
    assert update == {
        "ticket": {
            "tags": [
                "business",
                "cargo",
                "redflag_effort_5",
                "redflag_topic_delivery",
                "redflag_urgency_high",
                "redflag_escalated",
            ],
            "comment": {"body": note_for(escalation(incoming)), "public": False},
            "custom_fields": [{"id": 360011, "value": 5}],
            "safe_update": True,
            "updated_stamp": "2026-11-26T19:30:00Z",
        }
    }


def test_the_note_says_what_was_decided_and_why() -> None:
    incoming = zendesk(FakeZendesk()).fetch(TICKET_ID)

    note = note_for(escalation(incoming))

    assert note.splitlines() == [
        "[redflag] Effort 5 of 5: escalated to the delivery Slack channel.",
        'Why: "I need those bikes tonight or the riders can\'t work tomorrow"',
        "Topic: delivery. Urgency: high.",
        "Scored by claude-haiku-5-5 with prompt score-1-abcdef12. "
        "The customer can't see this note.",
    ]
    below = note_for(escalation(incoming, 2))
    assert below.startswith(f"[redflag] Effort 2 of 5, below the escalation line of {MODEL_LINE}.")


def test_nothing_is_ever_public() -> None:
    fake = FakeZendesk()
    client = zendesk(fake)
    incoming = client.fetch(TICKET_ID)
    for effort in (5, 2):
        client.write_back(incoming, escalation(incoming, effort))

    assert len(fake.updates) == 2
    for update in fake.updates:
        assert update["ticket"]["comment"]["public"] is False
        assert '"public": true' not in json.dumps(update)


def test_without_a_score_field_only_the_tags_and_note_are_written() -> None:
    fake = FakeZendesk()
    client = zendesk(fake, field=None)
    incoming = client.fetch(TICKET_ID)

    client.write_back(incoming, escalation(incoming))

    assert "custom_fields" not in fake.updates[0]["ticket"]


def test_a_ticket_already_showing_the_decision_isnt_written_again() -> None:
    fake = FakeZendesk()
    client = zendesk(fake)
    first = client.fetch(TICKET_ID)
    decision = escalation(first)
    tagged = Incoming(first.ticket, "zendesk", tags=(*first.tags, *tags_for(decision)))

    assert client.write_back(tagged, decision) is False
    assert fake.updates == []


def test_a_ticket_that_changed_since_it_was_read_is_refused_and_left_alone() -> None:
    fake = FakeZendesk(update_status=409)
    client = zendesk(fake)
    incoming = client.fetch(TICKET_ID)

    with pytest.raises(ZendeskConflict, match="changed after it was read"):
        client.write_back(incoming, escalation(incoming))


def test_a_decision_without_a_score_is_never_written() -> None:
    fake = FakeZendesk()
    client = zendesk(fake)
    incoming = client.fetch(TICKET_ID)

    with pytest.raises(ZendeskError, match="never written back"):
        client.write_back(incoming, escalation(incoming, None))
    assert fake.updates == []
