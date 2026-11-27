"""The ticket history redflag reads, whichever helpdesk it came from.

A source (the JSON file today, Zendesk next) builds these types, and everything after it reads only
them. They check themselves when built: every time carries a timezone, the values are ones redflag
knows, ids are unique within the ticket, and nothing happened after the moment the history was
read. A fact counted from a ticket that passed those checks can be traced back to it.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, get_args

Role = Literal["customer", "agent"]
Channel = Literal["email", "web", "chat", "phone"]
Field = Literal["status", "assignee", "group"]
Status = Literal["new", "open", "pending", "hold", "solved", "closed"]

ROLES: frozenset[str] = frozenset(get_args(Role))
CHANNELS: frozenset[str] = frozenset(get_args(Channel))
FIELDS: frozenset[str] = frozenset(get_args(Field))
STATUSES: frozenset[str] = frozenset(get_args(Status))


class TicketError(ValueError):
    """A history that can't be read safely: counting facts from it could mislead."""


def _require_timezone(what: str, moment: datetime) -> None:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise TicketError(f"{what} has no timezone: {moment.isoformat()}")


@dataclass(frozen=True)
class Comment:
    """Something said on the ticket.

    ``role`` is who said it and ``channel`` is how: ``email``, ``web`` (a form on the website),
    ``chat``, or ``phone``. A phone call is written up by the agent who took it: what the customer
    said is a customer comment on the phone channel, and what they were told is an agent comment.
    ``public`` is False for an internal note the customer never sees.
    """

    id: str
    at: datetime
    author: str
    role: Role
    channel: Channel
    body: str
    public: bool = True

    def __post_init__(self) -> None:
        _require_timezone(f"comment {self.id}", self.at)
        if self.role not in ROLES:
            raise TicketError(f"comment {self.id} has an unknown role: {self.role!r}")
        if self.channel not in CHANNELS:
            raise TicketError(f"comment {self.id} has an unknown channel: {self.channel!r}")


@dataclass(frozen=True)
class Event:
    """A change to the ticket's status, assignee or group, with the new value.

    ``value`` is None when the field was cleared, such as a ticket being unassigned.
    """

    id: str
    at: datetime
    field: Field
    value: str | None

    def __post_init__(self) -> None:
        _require_timezone(f"event {self.id}", self.at)
        if self.field not in FIELDS:
            raise TicketError(f"event {self.id} changes an unknown field: {self.field!r}")
        if self.field == "status" and self.value not in STATUSES:
            raise TicketError(f"event {self.id} sets an unknown status: {self.value!r}")


@dataclass(frozen=True)
class Ticket:
    """A ticket's history as it stood at ``as_of``, the moment it was read.

    Every "hours" fact is measured up to ``as_of``, not to the clock on the wall, so the same
    history always gives the same facts. Comments and events may come in any order.
    """

    id: str
    subject: str
    created_at: datetime
    as_of: datetime
    comments: tuple[Comment, ...] = ()
    events: tuple[Event, ...] = ()

    def __post_init__(self) -> None:
        _require_timezone(f"ticket {self.id} created_at", self.created_at)
        _require_timezone(f"ticket {self.id} as_of", self.as_of)
        items: list[Comment | Event] = [*self.comments, *self.events]
        counts = Counter(item.id for item in items)
        duplicates = sorted(i for i, count in counts.items() if count > 1)
        if duplicates:
            raise TicketError(f"ticket {self.id} repeats ids {', '.join(duplicates)}")
        for item in items:
            if item.at > self.as_of:
                raise TicketError(
                    f"ticket {self.id}: {item.id} at {item.at.isoformat()} is after as_of "
                    f"{self.as_of.isoformat()}"
                )
