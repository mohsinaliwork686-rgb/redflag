from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from redflag.jsonfile import read_tickets, ticket_from_dict
from redflag.ticket import TicketError

RECORD: dict[str, Any] = {
    "id": 4101,
    "subject": "Where is my order?",
    "created_at": "2026-11-20T09:00:00Z",
    "as_of": "2026-11-20T12:00:00Z",
    "comments": [
        {
            "id": 2,
            "at": "2026-11-20T09:00:00Z",
            "author": "Ada Quill",
            "role": "customer",
            "channel": "email",
            "public": True,
            "body": "Where is order QC-1?",
        }
    ],
    "events": [{"id": 1, "at": "2026-11-20T09:00:00Z", "field": "status", "value": "new"}],
}


def record(**changes: Any) -> dict[str, Any]:
    data = copy.deepcopy(RECORD)
    data.update(changes)
    return data


def comment(**changes: Any) -> dict[str, Any]:
    data = copy.deepcopy(RECORD["comments"][0])
    data.update(changes)
    return data


def test_a_record_becomes_a_ticket_with_string_ids() -> None:
    ticket = ticket_from_dict(RECORD)

    assert ticket.id == "4101"
    assert ticket.as_of == datetime(2026, 11, 20, 12, tzinfo=UTC)
    [only] = ticket.comments
    assert (only.id, only.role, only.channel, only.public) == ("2", "customer", "email", True)
    assert ticket.events[0].id == "1"
    assert ticket.events[0].value == "new"


def test_missing_history_is_an_empty_history() -> None:
    data = record()
    del data["comments"], data["events"]

    ticket = ticket_from_dict(data)

    assert ticket.comments == ()
    assert ticket.events == ()


def test_public_defaults_to_true() -> None:
    data = comment()
    del data["public"]

    assert ticket_from_dict(record(comments=[data])).comments[0].public is True


def test_a_time_without_a_timezone_is_refused() -> None:
    with pytest.raises(TicketError, match="no timezone"):
        ticket_from_dict(record(comments=[comment(at="2026-11-20T09:00:00")]))
    with pytest.raises(TicketError, match="no timezone"):
        ticket_from_dict(record(as_of="2026-11-20T12:00:00"))


def test_a_time_that_isnt_iso_8601_is_refused() -> None:
    with pytest.raises(TicketError, match="ISO 8601"):
        ticket_from_dict(record(created_at="20/11/2026 09:00"))


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"comments": [comment(role="bot")]}, "unknown role"),
        ({"comments": [comment(channel="sms")]}, "unknown channel"),
        (
            {
                "events": [
                    {"id": 1, "at": "2026-11-20T09:00:00Z", "field": "priority", "value": "high"}
                ]
            },
            "unknown field",
        ),
        (
            {
                "events": [
                    {"id": 1, "at": "2026-11-20T09:00:00Z", "field": "status", "value": "done"}
                ]
            },
            "unknown status",
        ),
        ({"comments": [comment(public="yes")]}, "'public'"),
        ({"comments": [comment(id=True)]}, "'id'"),
        ({"comments": "none"}, "list of objects"),
    ],
)
def test_values_redflag_doesnt_know_are_refused(changes: dict[str, Any], message: str) -> None:
    with pytest.raises(TicketError, match=message):
        ticket_from_dict(record(**changes))


def test_nothing_may_happen_after_as_of() -> None:
    with pytest.raises(TicketError, match="after as_of"):
        ticket_from_dict(record(comments=[comment(at="2026-11-20T12:01:00Z")]))


def test_ids_are_unique_across_comments_and_events() -> None:
    with pytest.raises(TicketError, match="repeats ids 1"):
        ticket_from_dict(record(comments=[comment(id=1)]))


def test_a_bad_line_is_named(tmp_path: Path) -> None:
    path = tmp_path / "tickets.jsonl"
    bad = record(id=4102, comments=[comment(at="yesterday")])
    path.write_text(json.dumps(RECORD) + "\n\n" + json.dumps(bad) + "\n")

    with pytest.raises(TicketError, match=r"tickets\.jsonl:3: ticket 4102 comment 2"):
        read_tickets(path)


def test_a_line_that_isnt_an_object_is_named(tmp_path: Path) -> None:
    path = tmp_path / "tickets.jsonl"
    path.write_text("[1, 2]\n")

    with pytest.raises(TicketError, match=r"tickets\.jsonl:1: a line should hold one JSON object"):
        read_tickets(path)


def test_the_demo_tickets_all_read(eval_dir: Path) -> None:
    tickets = read_tickets(eval_dir / "tickets.jsonl")

    assert len(tickets) == 100
    assert len({ticket.id for ticket in tickets}) == 100
