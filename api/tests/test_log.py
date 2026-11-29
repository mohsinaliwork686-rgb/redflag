from __future__ import annotations

import sqlite3
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from history import chased, empty, quiet
from redflag.decide import MODEL_LINE, Decision, decide
from redflag.facts import extract_facts
from redflag.log import DecisionLog, LogError, LoggedDecision
from redflag.model import Assessment

T = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)


def decision(effort: int | None, *, shadow: bool = False, empty_history: bool = False) -> Decision:
    facts = extract_facts(empty() if empty_history else chased())
    reason = "reopened twice, 4 customer messages" if effort else "needs a human: can't tell"
    assessment = Assessment(
        effort,
        reason,
        "claude-haiku-5-5",
        "score-1-abcdef12",
        topic="delivery",
        urgency="high",
        summary="An order that never arrived.",
    )
    return decide(facts, assessment, shadow=shadow, routes=("delivery",))


def record(
    log: DecisionLog,
    effort: int | None = 5,
    *,
    ticket_id: str = "4102",
    history: str = "h1",
    at: datetime = T,
    shadow: bool = False,
) -> int:
    logged = log.record(
        decision(effort, shadow=shadow),
        ticket_id=ticket_id,
        source="zendesk",
        history=history,
        facts=extract_facts(chased()),
        at=at,
    )
    assert logged is not None
    return logged.id


def test_a_decision_is_stored_with_what_it_saw_and_who_scored_it() -> None:
    log = DecisionLog()
    logged = log.get(record(log))

    assert logged is not None
    assert (logged.ticket_id, logged.source, logged.history) == ("4102", "zendesk", "h1")
    assert logged.decided_at == T
    assert (logged.topic, logged.urgency, logged.score) == ("delivery", "high", 5)
    assert logged.reason == "reopened twice, 4 customer messages"
    assert logged.summary == "An order that never arrived."
    assert (logged.escalated, logged.route, logged.line) == (True, "delivery", MODEL_LINE)
    assert logged.mode == "live"
    assert (logged.model, logged.prompt_version) == ("claude-haiku-5-5", "score-1-abcdef12")
    assert logged.facts == extract_facts(chased()).as_dict()
    assert logged.evidence["reopens"] == ["6", "10"]
    assert (logged.written, logged.posted, logged.action_error) == (False, False, None)
    assert not logged.needs_human


def test_needs_a_human_is_stored_with_no_score() -> None:
    log = DecisionLog()
    logged = log.get(record(log, None))

    assert logged is not None
    assert logged.score is None and logged.needs_human
    assert not logged.escalated
    assert logged.reason == "needs a human: can't tell"


def test_one_history_is_decided_once() -> None:
    log = DecisionLog()
    first = record(log)

    again = log.record(
        decision(2),
        ticket_id="4102",
        source="zendesk",
        history="h1",
        facts=extract_facts(chased()),
    )

    assert again is None
    found = log.find("4102", "h1")
    assert found is not None and found.id == first and found.score == 5
    assert len(log.decisions()) == 1
    # A new history for the same ticket is a new decision.
    record(log, 3, history="h2")
    assert len(log.decisions(ticket_id="4102")) == 2


def test_racing_copies_of_one_history_end_as_one_decision() -> None:
    log = DecisionLog()
    results: list[object] = []

    def race() -> None:
        results.append(
            log.record(
                decision(5),
                ticket_id="4102",
                source="zendesk",
                history="h1",
                facts=extract_facts(chased()),
            )
        )

    threads = [threading.Thread(target=race) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sum(result is not None for result in results) == 1
    assert len(log.decisions()) == 1


def test_marking_what_was_done() -> None:
    log = DecisionLog()
    decision_id = record(log)

    logged = log.mark(decision_id, written=True, posted=False, error="Slack said 404")

    assert (logged.written, logged.posted, logged.action_error) == (True, False, "Slack said 404")


def test_a_correction_is_kept_beside_the_original_and_never_overwrites_it() -> None:
    log = DecisionLog()
    decision_id = record(log, 5)

    first = log.correct(
        decision_id, who="Megan Hart", score=3, note="Customer was happy by the end.", at=T
    )
    second = log.correct(decision_id, who="Tom Bell", topic="orders", at=T + timedelta(hours=1))
    third = log.correct(decision_id, who="Tom Bell", score=4, at=T + timedelta(hours=2))

    logged = log.get(decision_id)
    assert logged is not None
    # What redflag said is still there.
    assert (logged.score, logged.topic) == (5, "delivery")
    assert (logged.current_score, logged.current_topic) == (4, "orders")
    assert logged.corrections == (first, second, third)
    assert (first.old_score, first.new_score, first.old_topic, first.new_topic) == (
        5,
        3,
        None,
        None,
    )
    assert first.note == "Customer was happy by the end."
    assert (second.old_topic, second.new_topic, second.old_score) == ("delivery", "orders", None)
    assert (third.old_score, third.new_score) == (3, 4)
    assert log.corrections(decision_id) == [first, second, third]


def test_the_database_refuses_to_rewrite_a_decision_or_a_correction() -> None:
    log = DecisionLog()
    decision_id = record(log)
    log.correct(decision_id, who="Megan Hart", score=2)

    with pytest.raises(sqlite3.IntegrityError, match="never rewritten"):
        log._db.execute("UPDATE decisions SET score = 1 WHERE id = ?", (decision_id,))
    with pytest.raises(sqlite3.IntegrityError, match="never rewritten"):
        log._db.execute("UPDATE corrections SET new_score = 1")


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"who": " ", "score": 3}, "who made it"),
        ({"who": "Megan"}, "score, the topic or both"),
        ({"who": "Megan", "score": 6}, "from 1 to 5"),
        ({"who": "Megan", "topic": "bikes"}, "unknown topic"),
    ],
)
def test_a_correction_must_make_sense(changes: dict[str, Any], message: str) -> None:
    log = DecisionLog()
    decision_id = record(log)

    with pytest.raises(LogError, match=message):
        log.correct(decision_id, **changes)
    assert log.corrections(decision_id) == []


def test_a_correction_needs_a_decision() -> None:
    with pytest.raises(LogError, match="no decision 7"):
        DecisionLog().correct(7, who="Megan", score=3)


def test_listing_and_querying_decisions() -> None:
    log = DecisionLog()
    a = record(log, 5, ticket_id="1", at=T)
    b = record(log, 2, ticket_id="2", at=T + timedelta(minutes=1))
    c = record(log, None, ticket_id="3", at=T + timedelta(minutes=2))
    d = record(log, 4, ticket_id="1", history="h2", at=T + timedelta(minutes=3), shadow=True)

    def ids(found: list[LoggedDecision]) -> list[int]:
        return [item.id for item in found]

    assert ids(log.decisions()) == [d, c, b, a]
    assert ids(log.decisions(limit=2)) == [d, c]
    assert ids(log.decisions(ticket_id="1")) == [d, a]
    assert ids(log.decisions(escalated=True)) == [d, a]
    assert ids(log.decisions(escalated=False)) == [c, b]
    assert ids(log.decisions(needs_human=True)) == [c]
    assert ids(log.decisions(mode="shadow")) == [d]
    assert ids(log.decisions(since=T + timedelta(minutes=2))) == [d, c]
    latest = log.latest("1")
    assert latest is not None and latest.id == d
    assert log.latest("nope") is None
    with pytest.raises(LogError, match="at least 1"):
        log.decisions(limit=0)


def test_the_log_survives_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "redflag.db"
    with DecisionLog(path) as log:
        decision_id = record(log)
        log.correct(decision_id, who="Megan Hart", score=3)

    with DecisionLog(path) as log:
        logged = log.get(decision_id)
        assert logged is not None
        assert (logged.score, logged.current_score) == (5, 3)


def test_a_quiet_ticket_is_logged_below_the_line() -> None:
    log = DecisionLog()
    quiet_facts = extract_facts(quiet())
    assessment = Assessment(1, "no effort signals", "facts-only")
    logged = log.record(
        decide(quiet_facts, assessment, shadow=True),
        ticket_id="4101",
        source="file",
        history="h",
        facts=quiet_facts,
    )

    assert logged is not None
    assert (logged.score, logged.escalated, logged.mode, logged.route) == (1, False, "shadow", None)
    assert logged.prompt_version is None and logged.topic is None


def test_the_subject_and_the_tokens_are_stored_with_the_decision() -> None:
    log = DecisionLog()
    facts = extract_facts(chased())
    assessment = Assessment(
        5,
        "reopened twice",
        "claude-haiku-5-5",
        "score-1-abcdef12",
        topic="delivery",
        urgency="high",
        input_tokens=2210,
        output_tokens=388,
    )

    logged = log.record(
        decide(facts, assessment, shadow=True),
        ticket_id="4102",
        source="zendesk",
        history="h",
        facts=facts,
        subject="Order never arrived",
    )

    assert logged is not None
    assert logged.subject == "Order never arrived"
    assert (logged.input_tokens, logged.output_tokens) == (2210, 388)


def test_the_facts_only_rule_makes_no_call_so_it_has_no_tokens() -> None:
    log = DecisionLog()
    logged = log.get(record(log))

    assert logged is not None
    assert (logged.input_tokens, logged.output_tokens) == (None, None)


def test_the_new_columns_cant_be_rewritten_either() -> None:
    log = DecisionLog()
    decision_id = record(log)

    for column, value in (("input_tokens", 1), ("output_tokens", 1), ("subject", "'x'")):
        with pytest.raises(sqlite3.IntegrityError, match="never rewritten"):
            log._db.execute(f"UPDATE decisions SET {column} = {value} WHERE id = ?", (decision_id,))
    # What was done about it can still be filled in.
    assert log.mark(decision_id, written=True, posted=True).posted


FIRST_SCHEMA = (Path(__file__).parent / "log-schema-28-november.sql").read_text()


def test_a_log_from_the_first_version_opens_and_keeps_its_decisions(tmp_path: Path) -> None:
    path = tmp_path / "redflag.db"
    old = sqlite3.connect(path)
    old.executescript(FIRST_SCHEMA)
    old.execute(
        "INSERT INTO decisions (ticket_id, decided_at, source, history, facts, evidence, score, "
        "reason, escalated, line, model, mode) VALUES ('4102', '2026-11-28T10:00:00+00:00', "
        "'zendesk', 'h1', '{}', '{}', 5, 'reopened twice', 1, 4, 'facts-only', 'shadow')"
    )
    old.commit()
    old.close()

    with DecisionLog(path) as log:
        [before] = log.decisions()
        assert (before.ticket_id, before.score, before.subject) == ("4102", 5, None)
        assert (before.input_tokens, before.output_tokens) == (None, None)
        # The rebuilt trigger guards the old columns and the new ones.
        for column in ("score", "input_tokens"):
            with pytest.raises(sqlite3.IntegrityError, match="never rewritten"):
                log._db.execute(f"UPDATE decisions SET {column} = 1 WHERE id = ?", (before.id,))
        log.correct(before.id, who="Megan Hart", score=3)
        record(log, history="h2")

    # Opening it again changes nothing.
    with DecisionLog(path) as log:
        assert [d.history for d in log.decisions()] == ["h2", "h1"]
        assert log.decisions()[1].current_score == 3
