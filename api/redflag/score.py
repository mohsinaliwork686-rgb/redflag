"""An effort score from 1 to 5 from the facts alone: the baseline that needs no API key.

Written from first principles on 27 November 2026, before any ticket was scored, and not fitted to
``eval/labels.jsonl``: the backtest measures this rule as it stands. The reasoning is the usual
account of what makes support hard work for a customer, one signal at a time:

- **Coming back after "solved"** is the clearest sign: the customer was told it was done and had to
  start again. Each reopen is worth the most.
- **Writing again and again.** A question and one more message (often answering the agent's
  question) is a normal conversation; every customer message after the second is a point.
- **Being passed around.** Every agent after the first, and every group after the first, is a
  point: each handover is somebody new reading the history, or asking for it again.
- **Switching channel** usually means the first channel didn't work, so each switch is a point.
- **Repeating themselves**, by saying so or by restating an earlier message, is a point each.
- **Waiting** for a reply: a point for every full day since the first unanswered message, up to 3.
- **Age**: a point once three days have passed since first contact, and another after a week.

A chasing message can count twice, as a message and as a repeat; that is on purpose, because being
made to chase is the effort redflag exists to catch. Each signal is capped so one runaway fact
can't decide the score alone, and the total maps to an effort score through fixed bands.

Every signal only adds points and the bands only go up, so more effort in the facts never lowers
the score. A history with no customer messages isn't scored at all: it needs a human.

What it can't see is anything in the words: urgency, business impact, or a customer who is happy
after ten messages. That is what the model is for, and the backtest shows how much it adds.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from redflag.facts import Facts

# A question, plus one more message such as an answer to the agent's question, is normal.
NORMAL_CUSTOMER_MESSAGES = 2
POINTS_PER_EXTRA_MESSAGE = 1
MAX_MESSAGE_POINTS = 3

POINTS_PER_REOPEN = 2
MAX_REOPEN_POINTS = 4

POINTS_PER_HANDOVER = 1  # each agent, and each group, after the first
MAX_ASSIGNEE_POINTS = 2
MAX_GROUP_POINTS = 2

POINTS_PER_CHANNEL_SWITCH = 1
MAX_CHANNEL_SWITCH_POINTS = 2

POINTS_PER_REPEAT = 1
MAX_REPEAT_POINTS = 3

# A point at each of these, in hours.
WAITING_STEPS = (24.0, 48.0, 72.0)  # one, two and three full days without a reply
AGE_STEPS = (72.0, 168.0)  # three days and a week since first contact

# (lowest total points, effort score), highest first.
BANDS = ((7, 5), (5, 4), (3, 3), (1, 2), (0, 1))

# The order signals are named in the reason when they score the same.
SIGNALS = (
    "reopens",
    "customer_messages",
    "repeats",
    "hours_waiting",
    "assignees",
    "groups",
    "channel_switches",
    "hours_since_first_contact",
)
REASON_SIGNALS = 3


@dataclass(frozen=True)
class Score:
    # 1 (no effort) to 5; None when there is nothing to score and a person has to look.
    effort: int | None
    reason: str
    # The points each fact added; the effort score is the band their total falls in.
    points: Mapping[str, int] = field(default_factory=dict)

    @property
    def needs_human(self) -> bool:
        return self.effort is None


def _capped(count: int, per: int, cap: int) -> int:
    return min(cap, max(0, count) * per)


def _steps(hours: float | None, steps: tuple[float, ...]) -> int:
    return 0 if hours is None else sum(hours >= step for step in steps)


def points_for(facts: Facts) -> dict[str, int]:
    extra_messages = facts.customer_messages - NORMAL_CUSTOMER_MESSAGES
    return {
        "reopens": _capped(facts.reopens, POINTS_PER_REOPEN, MAX_REOPEN_POINTS),
        "customer_messages": _capped(extra_messages, POINTS_PER_EXTRA_MESSAGE, MAX_MESSAGE_POINTS),
        "repeats": _capped(facts.repeats, POINTS_PER_REPEAT, MAX_REPEAT_POINTS),
        "hours_waiting": _steps(facts.hours_waiting, WAITING_STEPS),
        "assignees": _capped(facts.assignees - 1, POINTS_PER_HANDOVER, MAX_ASSIGNEE_POINTS),
        "groups": _capped(facts.groups - 1, POINTS_PER_HANDOVER, MAX_GROUP_POINTS),
        "channel_switches": _capped(
            facts.channel_switches, POINTS_PER_CHANNEL_SWITCH, MAX_CHANNEL_SWITCH_POINTS
        ),
        "hours_since_first_contact": _steps(facts.hours_since_first_contact, AGE_STEPS),
    }


def effort_for(total: int) -> int:
    return next(effort for lowest, effort in BANDS if total >= lowest)


def score(facts: Facts) -> Score:
    if facts.customer_messages == 0:
        return Score(None, "needs a human: no messages from the customer in the history")
    points = points_for(facts)
    scoring = [name for name in SIGNALS if points[name] > 0]
    if not scoring:
        return Score(1, "no effort signals", points)
    scoring.sort(key=lambda name: -points[name])  # stable: ties keep the SIGNALS order
    reason = ", ".join(_DESCRIBE[name](facts) for name in scoring[:REASON_SIGNALS])
    return Score(effort_for(sum(points.values())), reason, points)


def _times(count: int, verb: str) -> str:
    return f"{verb} " + {1: "once", 2: "twice"}.get(count, f"{count} times")


def _days(hours: float | None) -> int:
    return int((hours or 0.0) // 24)


_DESCRIBE: dict[str, Callable[[Facts], str]] = {
    "reopens": lambda f: _times(f.reopens, "reopened"),
    "customer_messages": lambda f: f"{f.customer_messages} customer messages",
    "repeats": lambda f: _times(f.repeats, "repeated themselves"),
    "hours_waiting": lambda f: f"waiting {f.hours_waiting:.0f} hours for a reply",
    "assignees": lambda f: f"{f.assignees} agents",
    "groups": lambda f: f"{f.groups} groups",
    "channel_switches": lambda f: _times(f.channel_switches, "switched channel"),
    "hours_since_first_contact": lambda f: (
        f"{_days(f.hours_since_first_contact)} days since first contact"
    ),
}
