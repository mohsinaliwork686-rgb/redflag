"""One ticket through the whole pipeline, with a scripted scorer and recording stand-ins for the
ticket write-back and Slack.
"""

from __future__ import annotations

import threading
from collections.abc import Collection
from dataclasses import replace
from types import SimpleNamespace

import pytest

from fakes import FakeClient
from history import agent, at, chased, empty, quiet
from redflag.decide import ESCALATED_TAG, FACTS_ONLY_LINE, MODEL_LINE, Decision
from redflag.log import DecisionLog
from redflag.model import Answer, ClaudeScorer, FactsOnlyScorer, FakeScorer
from redflag.pipeline import Incoming, Pipeline, history_key
from redflag.ticket import Ticket

ESCALATE = Answer(
    summary="An order hasn't arrived.",
    topic="delivery",
    urgency="high",
    reason="reopened twice",
    effort=5,
)
BELOW = ESCALATE.model_copy(update={"effort": 2, "reason": "one chase"})
CANT_TELL = ESCALATE.model_copy(update={"effort": None, "reason": "too little to go on"})


class Writer:
    def __init__(self, error: Exception | None = None, changed: bool = True) -> None:
        self.calls: list[tuple[str, Decision]] = []
        self._error = error
        self._changed = changed

    def write_back(self, incoming: Incoming, decision: Decision) -> bool:
        self.calls.append((incoming.ticket.id, decision))
        if self._error:
            raise self._error
        return self._changed


class Notifier:
    def __init__(self, routes: Collection[str] = ("delivery", "default"), error: bool = False):
        self.routes = routes
        self.posts: list[tuple[str, str | None]] = []
        self._error = error

    def notify(self, incoming: Incoming, decision: Decision) -> None:
        if self._error:
            raise RuntimeError("Slack said 404 no_service")
        self.posts.append((incoming.ticket.id, decision.route))


def pipeline(
    *script: Answer | Exception,
    shadow: bool = False,
    writer: Writer | None = None,
    notifier: Notifier | None = None,
) -> Pipeline:
    return Pipeline(
        FakeScorer(*script),
        DecisionLog(),
        line=4,
        shadow=shadow,
        writer=writer if writer is not None else Writer(),
        notifier=notifier if notifier is not None else Notifier(),
        now=lambda: at(200),
    )


def incoming(ticket_id: str = "4102", tags: tuple[str, ...] = ()) -> Incoming:
    return Incoming(chased(ticket_id), "zendesk", link="https://x/agent/tickets/4102", tags=tags)


def test_an_escalation_is_written_back_then_posted_then_logged() -> None:
    writer, notifier = Writer(), Notifier()
    run = pipeline(ESCALATE, writer=writer, notifier=notifier)

    outcome = run.handle(incoming())

    assert not outcome.duplicate
    logged = outcome.logged
    assert (logged.score, logged.escalated, logged.route, logged.mode) == (
        5,
        True,
        "delivery",
        "live",
    )
    assert (logged.written, logged.posted, logged.action_error) == (True, True, None)
    assert [ticket for ticket, _ in writer.calls] == ["4102"]
    assert notifier.posts == [("4102", "delivery")]
    assert run.log.decisions() == [logged]


def test_below_the_line_is_written_back_but_not_posted() -> None:
    writer, notifier = Writer(), Notifier()

    logged = pipeline(BELOW, writer=writer, notifier=notifier).handle(incoming()).logged

    assert (logged.score, logged.escalated, logged.written, logged.posted) == (
        2,
        False,
        True,
        False,
    )
    assert len(writer.calls) == 1
    assert notifier.posts == []


def test_the_same_update_twice_is_decided_and_posted_once() -> None:
    writer, notifier = Writer(), Notifier()
    run = pipeline(ESCALATE, writer=writer, notifier=notifier)

    first = run.handle(incoming())
    # The same history, read a minute later.
    later = replace(incoming(), ticket=replace(chased(), as_of=at(121)))
    second = run.handle(later)

    assert second.duplicate
    assert second.logged.id == first.logged.id
    assert len(writer.calls) == 1
    assert len(notifier.posts) == 1
    assert isinstance(run.scorer, FakeScorer) and run.scorer.calls == ["4102"]


def test_racing_copies_of_one_update_post_once() -> None:
    notifier = Notifier()
    run = pipeline(ESCALATE, notifier=notifier)
    threads = [threading.Thread(target=run.handle, args=(incoming(),)) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert notifier.posts == [("4102", "delivery")]
    assert len(run.log.decisions()) == 1


def test_a_new_message_is_a_new_decision() -> None:
    run = pipeline(BELOW, ESCALATE)
    run.handle(incoming())
    newer = chased()
    newer = replace(
        newer, comments=(*newer.comments, agent("12", 121, "Looking now.")), as_of=at(122)
    )

    outcome = run.handle(Incoming(newer, "zendesk"))

    assert not outcome.duplicate
    assert len(run.log.decisions(ticket_id="4102")) == 2


@pytest.mark.parametrize("answer", [ESCALATE, BELOW, CANT_TELL])
def test_shadow_mode_logs_and_never_writes_or_posts(answer: Answer) -> None:
    writer, notifier = Writer(), Notifier()

    logged = pipeline(answer, shadow=True, writer=writer, notifier=notifier).handle(incoming())

    assert logged.logged.mode == "shadow"
    assert (logged.logged.written, logged.logged.posted) == (False, False)
    assert writer.calls == [] and notifier.posts == []
    if answer is ESCALATE:
        assert logged.logged.escalated and logged.logged.route == "delivery"


@pytest.mark.parametrize(
    ("script", "history", "reason"),
    [
        ((CANT_TELL,), chased(), "needs a human: too little to go on"),
        ((RuntimeError("API down"),), chased(), "needs a human: the scorer failed (RuntimeError)"),
        ((ESCALATE,), empty(), "needs a human: no messages from the customer in the history"),
    ],
)
def test_needs_a_human_writes_nothing_and_posts_nothing(
    script: tuple[Answer | Exception, ...], history: Ticket, reason: str
) -> None:
    writer, notifier = Writer(), Notifier()

    logged = (
        pipeline(*script, writer=writer, notifier=notifier)
        .handle(Incoming(history, "zendesk"))
        .logged
    )

    assert logged.needs_human and logged.score is None
    assert logged.reason == reason
    assert (logged.written, logged.posted, logged.action_error) == (False, False, None)
    assert writer.calls == [] and notifier.posts == []


def test_a_scorer_failure_is_kept_in_the_log() -> None:
    logged = pipeline(RuntimeError("API down")).handle(incoming()).logged

    assert logged.scorer_error == "API down"
    assert (logged.model, logged.prompt_version) == ("fake", "fake-1")


def test_a_failed_write_back_means_no_post() -> None:
    notifier = Notifier()
    run = pipeline(ESCALATE, writer=Writer(error=RuntimeError("409 Conflict")), notifier=notifier)

    logged = run.handle(incoming()).logged

    assert notifier.posts == []
    assert (logged.written, logged.posted) == (False, False)
    assert logged.action_error == "write-back failed, so nothing was posted: 409 Conflict"
    # The decision itself stands.
    assert logged.score == 5 and logged.escalated


def test_a_failed_post_is_kept_on_the_decision() -> None:
    logged = pipeline(ESCALATE, notifier=Notifier(error=True)).handle(incoming()).logged

    assert (logged.written, logged.posted) == (True, False)
    assert logged.action_error == "Slack post failed: Slack said 404 no_service"


def test_a_ticket_already_escalated_isnt_posted_again() -> None:
    writer, notifier = Writer(), Notifier()

    logged = (
        pipeline(ESCALATE, writer=writer, notifier=notifier)
        .handle(incoming(tags=("vip", ESCALATED_TAG)))
        .logged
    )

    assert logged.escalated and (logged.written, logged.posted) == (True, False)
    assert notifier.posts == []


def test_an_escalation_with_nowhere_to_go_says_so() -> None:
    logged = pipeline(ESCALATE, notifier=Notifier(routes=("repairs",))).handle(incoming()).logged

    assert logged.route is None and not logged.posted
    assert logged.action_error == "no Slack webhook for this topic and no default"


def test_a_file_source_with_no_writer_still_posts_in_live_mode() -> None:
    notifier = Notifier()
    run = Pipeline(FakeScorer(ESCALATE), DecisionLog(), shadow=False, notifier=notifier)

    logged = run.handle(Incoming(chased(), "file")).logged

    assert notifier.posts == [("4102", "delivery")]
    assert (logged.written, logged.posted, logged.source) == (False, True, "file")


def test_the_history_key_ignores_when_it_was_read_but_not_what_happened() -> None:
    history = quiet()

    assert history_key(history) == history_key(replace(history, as_of=at(50)))
    more = replace(history, comments=(*history.comments, agent("9", 3)), as_of=at(4))
    assert history_key(more) != history_key(history)
    assert history_key(empty()) != history_key(history)


def test_the_model_calls_tokens_and_the_subject_reach_the_log() -> None:
    reply = SimpleNamespace(
        stop_reason="end_turn",
        stop_details=None,
        parsed_output=ESCALATE,
        usage=SimpleNamespace(input_tokens=2210, output_tokens=388),
    )
    run = Pipeline(ClaudeScorer(client=FakeClient(reply)), DecisionLog(), shadow=True)

    logged = run.handle(incoming()).logged

    assert logged.subject == "Order never arrived"
    assert (logged.input_tokens, logged.output_tokens) == (2210, 388)


def test_without_a_line_each_scorer_uses_its_own() -> None:
    facts_only = Pipeline(FactsOnlyScorer(), DecisionLog())
    model = Pipeline(ClaudeScorer(client=FakeClient()), DecisionLog())
    chosen = Pipeline(FactsOnlyScorer(), DecisionLog(), line=2)

    assert (facts_only.line, model.line, chosen.line) == (FACTS_ONLY_LINE, MODEL_LINE, 2)
    assert facts_only.handle(incoming()).logged.line == FACTS_ONLY_LINE
