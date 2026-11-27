"""The JSON file source: one ticket history per line, in the format described in eval/README.md.

It is how the demo and the tests feed redflag. Ids may be numbers, as Zendesk's are, or strings;
they become strings either way. A ticket with no ``comments`` or ``events`` key has an empty
history, which is allowed: it's the scorer's job to say a human has to look at it.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from redflag.ticket import Channel, Comment, Event, Field, Role, Ticket, TicketError


def _get(data: Mapping[str, Any], key: str, where: str) -> Any:
    if key not in data:
        raise TicketError(f"{where} has no {key!r}")
    return data[key]


def _text(data: Mapping[str, Any], key: str, where: str) -> str:
    value = _get(data, key, where)
    if not isinstance(value, str):
        raise TicketError(f"{where}: {key!r} should be a string, not {value!r}")
    return value


def _id(data: Mapping[str, Any], where: str) -> str:
    value = _get(data, "id", where)
    if isinstance(value, bool) or not isinstance(value, int | str):
        raise TicketError(f"{where}: 'id' should be a number or a string, not {value!r}")
    return str(value)


def _time(data: Mapping[str, Any], key: str, where: str) -> datetime:
    value = _text(data, key, where)
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise TicketError(f"{where}: {key!r} isn't an ISO 8601 time: {value!r}") from None


def _items(data: Mapping[str, Any], key: str, where: str) -> list[Mapping[str, Any]]:
    value = data.get(key) or []
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise TicketError(f"{where}: {key!r} should be a list of objects")
    return cast(list[Mapping[str, Any]], value)


def comment_from_dict(data: Mapping[str, Any], where: str) -> Comment:
    where = f"{where} comment {data.get('id', '?')}"
    public = data.get("public", True)
    if not isinstance(public, bool):
        raise TicketError(f"{where}: 'public' should be true or false")
    return Comment(
        id=_id(data, where),
        at=_time(data, "at", where),
        author=_text(data, "author", where),
        role=cast(Role, _text(data, "role", where)),
        channel=cast(Channel, _text(data, "channel", where)),
        body=_text(data, "body", where),
        public=public,
    )


def event_from_dict(data: Mapping[str, Any], where: str) -> Event:
    where = f"{where} event {data.get('id', '?')}"
    value = _get(data, "value", where)
    if value is not None and not isinstance(value, str):
        raise TicketError(f"{where}: 'value' should be a string or null")
    return Event(
        id=_id(data, where),
        at=_time(data, "at", where),
        field=cast(Field, _text(data, "field", where)),
        value=value,
    )


def ticket_from_dict(data: Mapping[str, Any]) -> Ticket:
    where = f"ticket {data.get('id', '?')}"
    return Ticket(
        id=_id(data, where),
        subject=_text(data, "subject", where),
        created_at=_time(data, "created_at", where),
        as_of=_time(data, "as_of", where),
        comments=tuple(comment_from_dict(c, where) for c in _items(data, "comments", where)),
        events=tuple(event_from_dict(e, where) for e in _items(data, "events", where)),
    )


def read_tickets(path: Path) -> list[Ticket]:
    """Every ticket in a ``.jsonl`` file. A bad line stops the read, naming the line."""
    tickets = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            data = json.loads(line)
            if not isinstance(data, dict):
                raise TicketError("a line should hold one JSON object")
            tickets.append(ticket_from_dict(data))
        except (json.JSONDecodeError, TicketError) as error:
            raise TicketError(f"{path}:{number}: {error}") from None
    return tickets
