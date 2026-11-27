from __future__ import annotations

import dataclasses
import itertools
from pathlib import Path

import pytest

from redflag.facts import Facts, extract_facts
from redflag.jsonfile import read_tickets
from redflag.score import BANDS, Score, effort_for, points_for, score

QUIET = Facts(
    customer_messages=1,
    agent_replies=1,
    reopens=0,
    assignees=1,
    groups=1,
    channel_switches=0,
    hours_since_first_contact=2.0,
    hours_waiting=0.0,
    repeats=0,
)


def facts(**changes: int | float | None) -> Facts:
    return dataclasses.replace(QUIET, **changes)


def test_one_question_and_one_answer_scores_1() -> None:
    result = score(QUIET)

    assert result == Score(1, "no effort signals", points_for(QUIET))
    assert sum(result.points.values()) == 0


def test_a_short_conversation_is_still_normal() -> None:
    assert score(facts(customer_messages=2, agent_replies=2)).effort == 1


def test_no_customer_messages_needs_a_human() -> None:
    result = score(facts(customer_messages=0, hours_since_first_contact=None, assignees=0))

    assert result.effort is None
    assert result.needs_human
    assert result.reason.startswith("needs a human")
    assert result.points == {}


@pytest.mark.parametrize(
    ("changes", "fact", "points"),
    [
        ({"customer_messages": 3}, "customer_messages", 1),
        ({"customer_messages": 9}, "customer_messages", 3),
        ({"reopens": 1}, "reopens", 2),
        ({"reopens": 5}, "reopens", 4),
        ({"assignees": 2}, "assignees", 1),
        ({"assignees": 0}, "assignees", 0),
        ({"assignees": 6}, "assignees", 2),
        ({"groups": 3}, "groups", 2),
        ({"channel_switches": 1}, "channel_switches", 1),
        ({"channel_switches": 4}, "channel_switches", 2),
        ({"repeats": 2}, "repeats", 2),
        ({"repeats": 20}, "repeats", 3),
        ({"hours_waiting": 23.9}, "hours_waiting", 0),
        ({"hours_waiting": 24.0}, "hours_waiting", 1),
        ({"hours_waiting": 50.0}, "hours_waiting", 2),
        ({"hours_waiting": 500.0}, "hours_waiting", 3),
        ({"hours_since_first_contact": 71.9}, "hours_since_first_contact", 0),
        ({"hours_since_first_contact": 72.0}, "hours_since_first_contact", 1),
        ({"hours_since_first_contact": 400.0}, "hours_since_first_contact", 2),
    ],
)
def test_each_signal_adds_its_named_points(
    changes: dict[str, int | float], fact: str, points: int
) -> None:
    result = points_for(facts(**changes))

    assert result[fact] == points
    assert sum(result.values()) == points


@pytest.mark.parametrize(
    ("total", "effort"), [(0, 1), (1, 2), (2, 2), (3, 3), (4, 3), (5, 4), (6, 4), (7, 5), (20, 5)]
)
def test_the_bands(total: int, effort: int) -> None:
    assert effort_for(total) == effort


def test_a_ticket_that_went_wrong_scores_5_and_names_what_drove_it() -> None:
    result = score(
        facts(
            customer_messages=5,
            reopens=2,
            assignees=3,
            groups=2,
            channel_switches=2,
            repeats=3,
            hours_waiting=30.0,
            hours_since_first_contact=230.0,
        )
    )

    assert result.effort == 5
    assert result.reason == "reopened twice, 5 customer messages, repeated themselves 3 times"


def test_the_reason_names_at_most_three_facts_in_order_of_points() -> None:
    result = score(facts(assignees=2, channel_switches=1, hours_waiting=49.0, groups=2))

    # waiting scores 2; the three 1-point signals keep their fixed order and the last is left out.
    assert result.reason == "waiting 49 hours for a reply, 2 agents, 2 groups"
    assert result.effort == 4


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"reopens": 1}, "reopened once"),
        ({"reopens": 3}, "reopened 3 times"),
        ({"repeats": 1}, "repeated themselves once"),
        ({"channel_switches": 2}, "switched channel twice"),
        ({"customer_messages": 4}, "4 customer messages"),
        ({"hours_since_first_contact": 170.0}, "7 days since first contact"),
    ],
)
def test_the_reason_wording(changes: dict[str, int | float], reason: str) -> None:
    assert score(facts(**changes)).reason == reason


# Values on both sides of every step and cap, so the grid crosses each threshold.
GRID: dict[str, tuple[int | float, ...]] = {
    "customer_messages": (1, 2, 3, 6),
    "reopens": (0, 1, 3),
    "assignees": (0, 1, 2, 4),
    "groups": (0, 1, 3),
    "channel_switches": (0, 1, 3),
    "repeats": (0, 1, 4),
    "hours_waiting": (0.0, 24.0, 100.0),
    "hours_since_first_contact": (1.0, 72.0, 200.0),
}


def test_more_effort_never_lowers_the_score() -> None:
    names = list(GRID)
    checked = 0
    for values in itertools.product(*GRID.values()):
        base = facts(**dict(zip(names, values, strict=True)))
        before = score(base).effort
        assert before is not None
        for name, value in zip(names, values, strict=True):
            higher = [v for v in GRID[name] if v > value]
            if not higher:
                continue
            after = score(dataclasses.replace(base, **{name: higher[0]})).effort
            assert after is not None
            assert after >= before, (base, name, higher[0])
            checked += 1
    assert checked > 50_000


def test_every_band_is_reachable() -> None:
    efforts = {
        score(facts(reopens=r, customer_messages=m)).effort for r in range(4) for m in (1, 5)
    }

    assert efforts == {effort for _, effort in BANDS}


def test_every_demo_ticket_scores_or_asks_for_a_human(eval_dir: Path) -> None:
    for history in read_tickets(eval_dir / "tickets.jsonl"):
        facts_ = extract_facts(history)
        result = score(facts_)

        if facts_.customer_messages == 0:
            assert result.needs_human, history.id
        else:
            assert result.effort in {1, 2, 3, 4, 5}, history.id
            assert result.reason, history.id
