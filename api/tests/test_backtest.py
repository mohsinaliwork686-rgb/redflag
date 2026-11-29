"""The backtest in eval/: the cost rule, its tie-break, and that the committed numbers reproduce.

The README quotes eval/results/backtest.json, so the script run today must give the same report.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from conftest import EVAL_DIR
from history import chased, empty, quiet
from redflag.decide import FACTS_ONLY_LINE
from redflag.model import Answer, FakeScorer

sys.path.insert(0, str(EVAL_DIR))

import backtest  # noqa: E402
import shared  # noqa: E402


def rows(costs: list[int]) -> list[shared.Row]:
    """Rows whose cost is all needless alerts, to test the choice on its own."""
    return [shared.Row(line, 0, 0, cost, cost, 100) for line, cost in enumerate(costs, start=1)]


@pytest.mark.parametrize(
    ("costs", "line", "run"),
    [
        ([9, 5, 3, 7, 9], 3, (3,)),
        ([9, 3, 3, 3, 9], 3, (2, 3, 4)),
        # Two middles: the lower line, because a miss costs more than a needless alert.
        ([9, 3, 3, 7, 9], 2, (2, 3)),
        # Two runs as wide as each other: the lower one.
        ([3, 9, 3, 9, 9], 1, (1,)),
        ([9, 9, 9, 9, 9], 3, (1, 2, 3, 4, 5)),
    ],
)
def test_the_line_is_the_middle_of_the_widest_lowest_cost_run(
    costs: list[int], line: int, run: tuple[int, ...]
) -> None:
    choice = shared.choose(rows(costs))

    assert (choice.line, choice.run) == (line, run)
    assert choice.lowest_cost == min(costs)


def test_the_choice_says_how_a_tie_was_broken() -> None:
    assert "no tie" in shared.choose(rows([9, 5, 3, 7, 9])).how
    assert "two middles" in shared.choose(rows([9, 3, 3, 7, 9])).how
    assert "same width" in shared.choose(rows([3, 9, 3, 9, 9])).how


def test_the_cost_is_three_per_miss_and_one_per_needless_alert() -> None:
    row = shared.Row(4, caught=23, missed=4, needless=1, alerts=24, tickets=100)

    assert row.cost == 13
    assert row.alerts_per_100 == 24.0


def labels(**high_effort: bool | None) -> dict[str, shared.Label]:
    return {
        ticket_id.removeprefix("t"): shared.Label(
            ticket_id.removeprefix("t"), "delivery", "normal", h, "x"
        )
        for ticket_id, h in high_effort.items()
    }


def test_a_ticket_handed_to_a_person_is_a_miss_if_high_effort_and_never_an_alert() -> None:
    scorer = FakeScorer(
        Answer(summary="s", topic="delivery", urgency="high", reason="can't tell", effort=None),
        Answer(summary="s", topic="delivery", urgency="low", reason="can't tell", effort=None),
    )
    scored = shared.score_all([chased("1"), quiet("2")], scorer)
    known = labels(t1=True, t2=False)

    row = shared.row_at(scored, known, 1)

    assert (row.caught, row.missed, row.needless, row.alerts) == (0, 1, 0, 0)


def test_tickets_with_no_label_are_out_of_the_cost_but_their_alerts_count() -> None:
    scorer = FakeScorer(
        Answer(summary="s", topic="delivery", urgency="high", reason="r", effort=5),
        Answer(summary="s", topic="delivery", urgency="high", reason="r", effort=5),
    )
    scored = shared.score_all([chased("1"), chased("2")], scorer)

    row = shared.row_at(scored, labels(t1=True, t2=None), 4)

    assert (row.caught, row.missed, row.needless, row.alerts, row.cost) == (1, 0, 0, 2, 0)


def test_a_history_with_no_customer_messages_needs_a_human_whatever_the_scorer_says() -> None:
    scorer = FakeScorer(Answer(summary="s", topic="orders", urgency="low", reason="r", effort=5))
    [scored] = shared.score_all([empty("1")], scorer)

    assert scored.verdict(1) == "needs_human"
    assert scored.effort is None
    assert shared.needs_a_human([scored], labels(t1=None), 4)[0]["handled"] is True


def test_the_backtest_reproduces_the_committed_results() -> None:
    committed: dict[str, Any] = json.loads((EVAL_DIR / "results" / "backtest.json").read_text())

    result = backtest.run()

    del committed["measured_on"], result["measured_on"]
    assert result == committed


def test_the_facts_only_default_line_is_the_measured_one() -> None:
    committed = json.loads((EVAL_DIR / "results" / "backtest.json").read_text())

    assert committed["chosen"]["line"] == FACTS_ONLY_LINE


def test_the_tricky_cases_and_the_tickets_with_no_history_are_reported() -> None:
    result = backtest.run()

    assert set(result["cases"]) == set(shared.CASES)
    for name, ids in shared.CASES.items():
        assert [e["id"] for e in result["cases"][name]["tickets"]] == list(ids)
    assert [n["id"] for n in result["needs_a_human"]] == ["4196", "4200"]
    assert sum(t["tickets"] for t in result["by_topic"]) == result["tickets"]


def test_the_backtest_prints_and_writes_only_where_told(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "backtest.json"

    assert backtest.main(["--out", str(out)]) == 0

    printed = capsys.readouterr().out
    assert "chosen line" in printed
    assert json.loads(out.read_text())["scorer"] == "facts-only"
