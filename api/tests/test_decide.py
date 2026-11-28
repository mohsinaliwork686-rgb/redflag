from __future__ import annotations

import pytest

from history import chased, empty
from redflag.decide import (
    DEFAULT_LINE,
    ESCALATED_TAG,
    Decision,
    decide,
    merged_tags,
    route_for,
    tags_for,
)
from redflag.facts import extract_facts
from redflag.model import Assessment

FACTS = extract_facts(chased())
ROUTES = ("delivery", "default")


def scored(effort: int | None, topic: str | None = "delivery") -> Assessment:
    reason = "reopened twice" if effort else "needs a human: can't tell"
    return Assessment(effort, reason, "fake", "fake-1", topic=topic, urgency="normal")


def live(effort: int | None, *, line: int = 4, already_escalated: bool = False) -> Decision:
    return decide(
        FACTS,
        scored(effort),
        line=line,
        shadow=False,
        routes=ROUTES,
        already_escalated=already_escalated,
    )


def test_the_default_line_is_a_placeholder_score_from_1_to_5() -> None:
    assert 1 <= DEFAULT_LINE <= 5


@pytest.mark.parametrize(
    ("effort", "verdict"), [(5, "escalate"), (4, "escalate"), (3, "below_line")]
)
def test_escalates_at_or_above_the_line(effort: int, verdict: str) -> None:
    decision = live(effort, line=4)

    assert decision.verdict == verdict
    assert decision.write
    assert decision.post == (verdict == "escalate")
    assert decision.mode == "live"


def test_the_line_is_configurable() -> None:
    assert live(3, line=3).escalate
    assert not live(4, line=5).escalate


@pytest.mark.parametrize("line", [0, 6])
def test_a_line_outside_the_scale_is_refused(line: int) -> None:
    with pytest.raises(ValueError, match="from 1 to 5"):
        live(4, line=line)


@pytest.mark.parametrize("effort", [5, 2, None])
def test_shadow_mode_never_writes_or_posts(effort: int | None) -> None:
    decision = decide(FACTS, scored(effort), shadow=True, routes=ROUTES)

    assert (decision.write, decision.post) == (False, False)
    assert decision.mode == "shadow"
    if effort == 5:
        # It still says what it would have done.
        assert decision.escalate and decision.route == "delivery"


def test_no_score_needs_a_human_and_touches_nothing() -> None:
    decision = live(None)

    assert decision.needs_human
    assert (decision.write, decision.post, decision.route) == (False, False, None)
    assert tags_for(decision) == ()


def test_an_empty_history_needs_a_human_whatever_the_scorer_said() -> None:
    decision = decide(extract_facts(empty()), scored(5), shadow=False, routes=ROUTES)

    assert decision.needs_human
    assert decision.assessment.reason == (
        "needs a human: no messages from the customer in the history"
    )
    assert (decision.write, decision.post) == (False, False)


def test_a_ticket_already_escalated_is_updated_but_not_posted_again() -> None:
    decision = live(5, already_escalated=True)

    assert decision.escalate
    assert (decision.write, decision.post) == (True, False)


@pytest.mark.parametrize(
    ("topic", "routes", "route"),
    [
        ("delivery", ("delivery", "default"), "delivery"),
        ("repairs", ("delivery", "default"), "default"),
        (None, ("delivery", "default"), "default"),
        ("repairs", ("delivery",), None),
        ("delivery", (), None),
    ],
)
def test_the_topic_picks_the_route(topic: str | None, routes: tuple[str, ...], route: str) -> None:
    assert route_for(topic, routes) == route


def test_tags_name_the_score_topic_urgency_and_escalation() -> None:
    assert tags_for(live(5)) == (
        "redflag_effort_5",
        "redflag_topic_delivery",
        "redflag_urgency_normal",
        ESCALATED_TAG,
    )
    below = decide(FACTS, scored(2, topic=None), shadow=False)
    assert tags_for(below) == ("redflag_effort_2", "redflag_urgency_normal")


def test_merged_tags_keep_the_tickets_own_and_replace_redflags() -> None:
    current = ["vip", "redflag_effort_5", "redflag_escalated", "courier_dpd"]

    assert merged_tags(current, live(3)) == (
        "vip",
        "courier_dpd",
        "redflag_effort_3",
        "redflag_topic_delivery",
        "redflag_urgency_normal",
    )
