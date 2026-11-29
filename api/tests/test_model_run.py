"""eval/model_run.py, with the Anthropic client replaced by a scripted fake. No test calls the API.

The run is checked for what it promises: it sends nothing without --yes, reads the key from the
environment, sends the app's own request, adds up tokens and cost from every response, stops
before the spending limit, and measures consistency the way the README will quote it.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from conftest import EVAL_DIR
from fakes import FakeClient
from history import chased, empty, quiet
from redflag.facts import extract_facts
from redflag.jsonfile import read_tickets
from redflag.model import Answer, ClaudeScorer
from redflag.ticket import Ticket

sys.path.insert(0, str(EVAL_DIR))

import model_run  # noqa: E402
import shared  # noqa: E402

HAIKU = model_run.Prices(*model_run.PRICES["claude-haiku-5-5"])
TICKET_ID = re.compile(r"^Ticket (\S+):", re.MULTILINE)


def response(
    effort: int | None, *, stop: str = "end_turn", tokens: tuple[int, int] = (1000, 200)
) -> Any:
    answer = Answer(
        summary="A delivery that hasn't arrived.",
        topic="delivery",
        urgency="normal",
        reason="reopened twice",
        effort=effort,  # type: ignore[arg-type]
    )
    return SimpleNamespace(
        stop_reason=stop,
        stop_details=None,
        parsed_output=answer if stop == "end_turn" else None,
        usage=SimpleNamespace(input_tokens=tokens[0], output_tokens=tokens[1]),
    )


def ticket_of(request: dict[str, Any]) -> str:
    match = TICKET_ID.search(request["messages"][0]["content"])
    assert match is not None
    return match.group(1)


class Script:
    """Answers by ticket id; a list of efforts is played out one per pass."""

    def __init__(self, efforts: dict[str, int | None | list[int | None]], **kw: Any) -> None:
        self.efforts = efforts
        self.seen: Counter[str] = Counter()
        self.kw = kw
        self.client = FakeClient(respond=self)

    def __call__(self, request: dict[str, Any]) -> Any:
        ticket_id = ticket_of(request)
        planned = self.efforts[ticket_id]
        if isinstance(planned, list):
            planned = planned[self.seen[ticket_id]]
        self.seen[ticket_id] += 1
        return response(planned, **self.kw)


def label(ticket_id: str, high: bool | None) -> shared.Label:
    return shared.Label(ticket_id, "delivery", "normal", high, "note")


TICKETS: list[Ticket] = [chased("1"), chased("2"), quiet("3"), quiet("4"), empty("5")]
LABELS = {
    "1": label("1", True),
    "2": label("2", True),
    "3": label("3", False),
    "4": label("4", False),
    "5": label("5", None),
}


def measure(script: Script, passes: list[model_run.Pass], **kw: Any) -> dict[str, Any]:
    return model_run.measure(TICKETS, LABELS, passes, script.client, prices=HAIKU, **kw)


# ----------------------------------------------------------------------------- the estimate


def test_the_full_run_is_estimated_well_under_the_budget() -> None:
    tickets = read_tickets(EVAL_DIR / "tickets.jsonl")

    est = model_run.estimate(tickets, model_run.plan(3, 1), HAIKU)

    # The two tickets with no customer messages are never sent.
    assert est.calls == 4 * 98
    assert est.expected_cost < est.worst_cost
    # The user has about $1.50 of credit; even if every call used all of max_tokens, it fits.
    assert est.worst_cost < 1.00
    assert est.worst_call < 0.01


def test_without_yes_nothing_is_sent(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_client(**_: Any) -> None:
        raise AssertionError("no client should be made without --yes")

    monkeypatch.setattr(model_run.anthropic, "Anthropic", no_client)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    assert model_run.main([]) == 0

    out = capsys.readouterr().out
    assert "about $" in out and "at most $" in out
    assert "Nothing was sent" in out


def test_yes_without_a_key_in_the_environment_refuses(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_client(**_: Any) -> None:
        raise AssertionError("no client should be made without a key")

    monkeypatch.setattr(model_run.anthropic, "Anthropic", no_client)

    assert model_run.main(["--yes"]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_the_key_comes_from_the_environment_and_the_report_is_written(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    made: list[dict[str, Any]] = []
    script = Script(dict.fromkeys(map(str, range(4101, 4201)), 2))

    def client(**kw: Any) -> FakeClient:
        made.append(kw)
        return script.client

    monkeypatch.setattr(model_run.anthropic, "Anthropic", client)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    out = tmp_path / "model.json"

    assert model_run.main(["--yes", "--limit", "4", "--out", str(out)]) == 0

    assert made[0]["api_key"] == "test-key"
    result = json.loads(out.read_text())
    assert [(p["effort"], p["run"]) for p in result["passes"]] == [
        ("medium", 1),
        ("medium", 2),
        ("medium", 3),
        ("low", 1),
    ]
    assert result["total"]["calls"] == 16
    assert result["estimate"]["calls"] == 16


# ----------------------------------------------------------------------------- the calls


def test_each_call_is_the_request_the_app_sends() -> None:
    script = Script({"1": 5, "2": 5, "3": 1, "4": 1})

    measure(script, model_run.plan(1, 1))

    requests = script.client.requests
    assert len(requests) == 8  # four tickets twice; the empty one is never sent
    for request, effort in zip(requests, ["medium"] * 4 + ["low"] * 4, strict=True):
        ticket = next(t for t in TICKETS if t.id == ticket_of(request))
        app = ClaudeScorer(effort=effort).request(ticket, extract_facts(ticket))  # type: ignore[arg-type]
        assert request == app
        assert request["model"] == "claude-haiku-5-5"
        assert request["output_config"] == {"effort": effort}


def test_tokens_and_cost_come_from_every_response_even_one_cut_off() -> None:
    script = Script({"1": 5, "2": 5, "3": 1, "4": 1})
    cut_off = Script({"1": 5, "2": 5, "3": 1, "4": 1}, stop="max_tokens", tokens=(1000, 4096))

    result = measure(script, model_run.plan(1, 0))
    stopped = measure(cut_off, model_run.plan(1, 0))

    assert result["total"]["input_tokens"] == 4000
    assert result["total"]["output_tokens"] == 800
    assert result["total"]["cost_usd"] == round(HAIKU.cost(4000, 800), 4)
    assert result["passes"][0]["mean_output_tokens"] == 200
    # Answers cut off at max_tokens need a human, and were still paid for.
    assert stopped["total"]["output_tokens"] == 4 * 4096
    assert stopped["passes"][0]["report"]["labelled_handed_to_a_person"] == 4


def test_the_run_stops_before_a_call_that_could_cross_the_spending_limit() -> None:
    script = Script({"1": 5, "2": 5, "3": 1, "4": 1})
    worst = model_run.estimate(TICKETS, model_run.plan(3, 1), HAIKU).worst_call
    each = HAIKU.cost(1000, 200)
    # Room for exactly five calls before the next one's worst case would cross the limit.
    limit = 5 * each + worst + each / 2

    result = measure(script, model_run.plan(3, 1), max_cost=limit)

    assert result["stopped"].startswith("stopped before a call")
    assert result["total"]["calls"] == 6
    assert result["total"]["cost_usd"] <= limit
    # The first pass finished; the second stopped after two tickets and isn't reported as a pass.
    assert [(p["effort"], p["run"]) for p in result["passes"]] == [("medium", 1)]
    assert result["incomplete_pass"]["tickets_scored"] == 2


# ----------------------------------------------------------------------------- what is measured


def test_consistency_is_the_same_decision_in_every_medium_run() -> None:
    # Ticket 2 is scored 5, then 3, then 5: escalated at line 4 in two runs of three.
    script = Script({"1": 5, "2": [5, 3, 5, 3], "3": 1, "4": [1, 2, 1, 1]})

    result = measure(script, model_run.plan(3, 1))

    medium = result["medium"]
    assert medium["runs"] == 3
    consistency = medium["consistency"]
    assert consistency["tickets"] == 4
    assert consistency["line"] == medium["chosen"]["line"]
    assert consistency["score_spread"] == {"0": 2, "1": 1, "2": 1}
    at_four = consistency["same_decision_by_line"]["4"]
    assert at_four == 3
    # Low (the fourth play of each script) against the first medium run.
    assert result["low_vs_medium"]["tickets"] == 4


def test_the_models_line_is_chosen_on_the_medium_runs_together() -> None:
    script = Script({"1": 4, "2": 4, "3": 2, "4": 2})

    result = measure(script, model_run.plan(3, 0))

    lines = {row["line"]: row for row in result["medium"]["lines"]}
    # Lines 3 and 4 both catch both and alert on nothing else: the tie goes to the lower, 3.
    assert lines[3]["cost"] == lines[4]["cost"] == 0
    assert result["medium"]["chosen"]["line"] == 3
    assert "two middles" in result["medium"]["chosen"]["how"]
    assert result["passes"][0]["agreement"] == {"tickets": 4, "topic": 4, "urgency": 4}


def test_the_empty_ticket_is_handed_to_a_person_without_a_call() -> None:
    script = Script({"1": 5, "2": 5, "3": 1, "4": 1})

    result = measure(script, model_run.plan(1, 0))

    assert "5" not in script.seen
    [no_history] = result["passes"][0]["report"]["needs_a_human"]
    assert (no_history["id"], no_history["handled"]) == ("5", True)
