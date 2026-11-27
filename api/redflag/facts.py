"""The facts that show customer effort, counted from a ticket's history rather than guessed.

Each fact comes from the comments and events of a ``Ticket`` by a rule written out below, and
``Facts.evidence`` lists the ids of the comments and events it was counted from, so any number can
be checked against the history by hand. Hours are measured up to the ticket's ``as_of``.

- ``customer_messages``: comments by the customer, on any channel.
- ``agent_replies``: public comments by an agent. Internal notes aren't replies.
- ``reopens``: status changes from solved or closed back to anything else.
- ``assignees`` and ``groups``: how many different agents and groups the ticket was assigned to.
  The same agent assigned twice counts once; being unassigned doesn't count.
- ``channel_switches``: customer messages sent on a different channel from their previous one.
  Only the customer's channels count, because switching is effort only when they do it.
- ``hours_since_first_contact``: from the customer's first message to ``as_of``; None when the
  customer hasn't written.
- ``hours_waiting``: how long the customer has been waiting on the business, from their first
  message after it last answered them. Answering is a public reply, or setting the ticket to
  pending, solved or closed; an internal note or putting it on hold doesn't stop the clock. It's
  measured from the first unanswered message, not the latest, so chasing never makes a wait look
  shorter.
- ``repeats``: customer messages, after their first, that repeat themselves: either they say so
  ("as I said", "still waiting", "third time", see ``REPEAT_PHRASES``), or most of the message's
  words were already in one of their earlier messages. Their first message can't be a repeat,
  because what it might repeat isn't in the history.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime
from itertools import pairwise

from redflag.ticket import Comment, Event, Ticket

SOLVED = frozenset({"solved", "closed"})
ANSWERED = frozenset({"pending", "solved", "closed"})

# Common ways customers say they're repeating themselves or chasing, written before looking at
# any scores. Matched case-insensitively on whole words.
REPEAT_PHRASES = re.compile(
    r"""\b(?:
        as\ (?:i|we)\ (?:said|mentioned|explained|wrote|told\ you)
      | as\ (?:previously|already)\ (?:said|mentioned|explained|stated)
      | like\ i\ said
      | already\ (?:told|sent|explained|given|gave|said|asked|called|rang|phoned|emailed|written)
      | (?:said|told\ you|mentioned|explained|asked)\ (?:this\ |that\ )?(?:before|earlier)
      | (?:second|third|fourth|fifth)\ (?:time|email|message|call)
      | twice | three\ times | four\ times | several\ times | many\ times | how\ many\ times
      | yet\ again | again\ and\ again
      | still\ (?:waiting|no|not|nothing|haven't|hasn't|have\ not|has\ not|isn't|is\ not
                 |doesn't|does\ not|don't|do\ not|can't|cannot|won't)
      | any\ (?:update|updates|news)
      | chasing | following\ up
      | (?:nobody|no\ one|no-one)\ (?:has|have|had)
      | no\ (?:reply|replies|response|answer)
      | (?:not|haven't|have\ not|hasn't|has\ not)\ heard
      | you\ (?:said\ (?:you'd|you\ would|it\ would|it'd)|promised)
      | i\ was\ (?:told|promised)
    )\b""",
    re.IGNORECASE | re.VERBOSE,
)

# A message without a repeat phrase still repeats an earlier one when at least this many of its
# content words, and at least this share of them, were in that one message.
MIN_SHARED_WORDS = 4
MIN_SHARED_SHARE = 0.5

_WORD = re.compile(r"[a-z0-9]+(?:['-][a-z0-9]+)*")
# Words too common to show a message is being repeated. A plain block is easier to read and
# extend than a 120-line literal.
_STOPWORDS = frozenset(
    """
    a about after again all also am an and any are as at be been before being but by can could
    did do does doing for from get got had has have having he her here hers him his how if in into
    is it its just me more most my no nor not now of off on once only or other our out over own
    same she should so some such than that the their them then there these they this those
    through to too under until up very was we were what when where which while who why will with
    would you your yours yes yet ok okay hi hello dear thanks thank cheers regards please sorry
    """.split()  # noqa: SIM905
)


@dataclass(frozen=True)
class Facts:
    customer_messages: int
    agent_replies: int
    reopens: int
    assignees: int
    groups: int
    channel_switches: int
    hours_since_first_contact: float | None
    hours_waiting: float
    repeats: int
    # Fact name -> ids of the comments and events it was counted from.
    evidence: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    def as_dict(self) -> dict[str, int | float | None]:
        values = asdict(self)
        del values["evidence"]
        return values


def extract_facts(ticket: Ticket) -> Facts:
    # Stable sorts: items with the same time keep the order the source gave them.
    comments = sorted(ticket.comments, key=lambda c: c.at)
    events = sorted(ticket.events, key=lambda e: e.at)

    customer = [c for c in comments if c.role == "customer"]
    replies = [c for c in comments if c.role == "agent" and c.public]
    reopened = _reopens(events)
    assignees = _first_appearances(events, "assignee")
    groups = _first_appearances(events, "group")
    switches = [later for earlier, later in pairwise(customer) if later.channel != earlier.channel]
    first = customer[0] if customer else None
    waiting_since = _waiting_since(customer, replies, events)
    repeats = _repeats(customer)

    return Facts(
        customer_messages=len(customer),
        agent_replies=len(replies),
        reopens=len(reopened),
        assignees=len(assignees),
        groups=len(groups),
        channel_switches=len(switches),
        hours_since_first_contact=_hours(first.at, ticket.as_of) if first else None,
        hours_waiting=_hours(waiting_since.at, ticket.as_of) if waiting_since else 0.0,
        repeats=len(repeats),
        evidence={
            "customer_messages": _ids(customer),
            "agent_replies": _ids(replies),
            "reopens": _ids(reopened),
            "assignees": _ids(assignees),
            "groups": _ids(groups),
            "channel_switches": _ids(switches),
            "hours_since_first_contact": _ids([first] if first else []),
            "hours_waiting": _ids([waiting_since] if waiting_since else []),
            "repeats": _ids(repeats),
        },
    )


def _hours(start: datetime, end: datetime) -> float:
    return round(max(0.0, (end - start).total_seconds() / 3600), 1)


def _ids(items: Sequence[Comment | Event]) -> tuple[str, ...]:
    return tuple(item.id for item in items)


def _reopens(events: Sequence[Event]) -> list[Event]:
    reopened = []
    previous: str | None = None
    for event in events:
        if event.field != "status" or event.value == previous:
            continue
        if previous in SOLVED and event.value not in SOLVED:
            reopened.append(event)
        previous = event.value
    return reopened


def _first_appearances(events: Sequence[Event], name: str) -> list[Event]:
    """The event that first gave the field each of its values; clearing it isn't a value."""
    seen: set[str] = set()
    firsts = []
    for event in events:
        if event.field == name and event.value is not None and event.value not in seen:
            seen.add(event.value)
            firsts.append(event)
    return firsts


def _waiting_since(
    customer: Sequence[Comment], replies: Sequence[Comment], events: Sequence[Event]
) -> Comment | None:
    answers = [reply.at for reply in replies]
    answers += [e.at for e in events if e.field == "status" and e.value in ANSWERED]
    last_answer = max(answers, default=None)
    for message in customer:
        if last_answer is None or message.at > last_answer:
            return message
    return None


def _content_words(comment: Comment) -> frozenset[str]:
    own_name = set(_WORD.findall(comment.author.lower()))
    words = _WORD.findall(comment.body.lower().replace("’", "'"))
    return frozenset(
        word
        for word in words
        if word not in _STOPWORDS
        and word not in own_name
        and "'" not in word
        and (len(word) >= 3 or any(ch.isdigit() for ch in word))
    )


def _repeats(customer: Sequence[Comment]) -> list[Comment]:
    repeats = []
    earlier_words: list[frozenset[str]] = []
    for index, message in enumerate(customer):
        words = _content_words(message)
        if index > 0:
            says_so = REPEAT_PHRASES.search(message.body.replace("’", "'")) is not None
            if says_so or any(_restates(words, before) for before in earlier_words):
                repeats.append(message)
        earlier_words.append(words)
    return repeats


def _restates(words: frozenset[str], earlier: frozenset[str]) -> bool:
    shared = len(words & earlier)
    return shared >= MIN_SHARED_WORDS and shared >= MIN_SHARED_SHARE * len(words)
