"""The model run: Claude scores the labelled tickets as the app does, measured like the backtest.

Each pass scores every ticket with redflag's own ``ClaudeScorer``: Claude Haiku 5.5, the prompt,
the schema and the request the app sends, at the app's effort level. Each pass then goes through
the backtest's report (``shared.py``): high-effort tickets caught and missed at each line, needless
escalations, alerts per 100 tickets, the cost, and the line the rule picks.

- **Three passes at effort medium**, the app's setting, for the consistency check in the plan (4b):
  the share of tickets that get the same escalation decision in all three, and how far apart their
  scores are. The model's line is picked by the same rule on the three passes together (their
  costs added up, which is the same as averaging them).
- **One pass at effort low**, to see what the cheaper setting changes.

It costs money, so without ``--yes`` it only prints an estimate. With ``--yes`` it needs
ANTHROPIC_API_KEY in the environment (it never reads a key from a file), and it stops before any
call that could take the spend past ``--max-cost``. Tokens and cost are added up from the ``usage``
of every response, so they are what was billed: adaptive thinking is billed as output tokens and is
included in ``output_tokens``. A ticket with no customer messages is never sent, as in the app.

    python eval/model_run.py                    # the estimate; nothing is sent
    python eval/model_run.py --yes              # 3 passes at medium and 1 at low
    python eval/model_run.py --yes --medium-runs 1 --low-runs 0    # one pass, a quarter of it
    python eval/model_run.py --yes --limit 5    # five tickets, to check the key works

A full run writes eval/results/model.json; a run with ``--limit`` writes results/model-sample.json.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anthropic
from shared import (
    LABELS,
    RESULTS,
    TICKETS,
    Label,
    Row,
    Scored,
    add,
    choice_dict,
    choose,
    load_labels,
    report,
    sweep,
    table,
    write_json,
)

from redflag.facts import extract_facts
from redflag.jsonfile import read_tickets
from redflag.model import (
    DEFAULT_EFFORT,
    DEFAULT_MODEL,
    MAX_TOKENS,
    SYSTEM_PROMPT,
    TIMEOUT_SECONDS,
    Answer,
    ClaudeScorer,
    Effort,
    render,
)
from redflag.ticket import Ticket

OUT = RESULTS / "model.json"
SAMPLE_OUT = RESULTS / "model-sample.json"

# USD per million tokens (input, output) for prompts up to 100,000 tokens, from
# platform.claude.com/docs/en/about-claude/pricing on 29 November 2026. Every request here is a few
# thousand tokens. Cache reads and writes don't happen here (nothing asks for caching), but they
# are priced in case: reads at 0.1 and 5-minute writes at 1.25 times the input price.
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}
CACHE_READ = 0.1
CACHE_WRITE = 1.25

# For the estimate only. Claude's newer tokenizer gives about 30% more tokens than the old rule of
# thumb of four characters per token, so three characters per token errs high.
CHARS_PER_TOKEN = 3.0
# The structured-output instructions and the message framing, on top of the text: generous.
REQUEST_OVERHEAD_TOKENS = 400
# A guess, not a measurement: medium adaptive thinking plus an answer of about 100 tokens. The
# worst case, every call using its whole max_tokens, is printed beside it.
EXPECTED_OUTPUT_TOKENS = 1000
DEFAULT_MAX_COST = 1.00


@dataclass(frozen=True)
class Pass:
    effort: Effort
    run: int

    @property
    def name(self) -> str:
        return f"{self.effort} {self.run}"


def plan(medium_runs: int, low_runs: int) -> list[Pass]:
    return [Pass("medium", n) for n in range(1, medium_runs + 1)] + [
        Pass("low", n) for n in range(1, low_runs + 1)
    ]


@dataclass(frozen=True)
class Prices:
    input: float
    output: float

    def cost(
        self, input_tokens: int, output_tokens: int, cache_read: int = 0, cache_write: int = 0
    ) -> float:
        dollars = (
            input_tokens * self.input
            + cache_read * self.input * CACHE_READ
            + cache_write * self.input * CACHE_WRITE
            + output_tokens * self.output
        )
        return dollars / 1_000_000


def reaches_model(ticket: Ticket) -> bool:
    """The app sends nothing for a history with no customer messages; neither does this."""
    return extract_facts(ticket).customer_messages > 0


def input_tokens_for(ticket: Ticket) -> int:
    schema = json.dumps(anthropic.transform_schema(Answer.model_json_schema()))
    text = SYSTEM_PROMPT + schema + render(ticket, extract_facts(ticket))
    return round(len(text) / CHARS_PER_TOKEN) + REQUEST_OVERHEAD_TOKENS


@dataclass(frozen=True)
class Estimate:
    passes: int
    calls: int
    input_tokens: int
    expected_output_tokens: int
    worst_output_tokens: int
    expected_cost: float
    worst_cost: float
    # The most one call can cost: the largest request and the whole max_tokens.
    worst_call: float


def estimate(tickets: Sequence[Ticket], passes: Sequence[Pass], prices: Prices) -> Estimate:
    sent = [input_tokens_for(t) for t in tickets if reaches_model(t)]
    calls = len(sent) * len(passes)
    input_tokens = sum(sent) * len(passes)
    expected = calls * EXPECTED_OUTPUT_TOKENS
    worst = calls * MAX_TOKENS
    return Estimate(
        passes=len(passes),
        calls=calls,
        input_tokens=input_tokens,
        expected_output_tokens=expected,
        worst_output_tokens=worst,
        expected_cost=prices.cost(input_tokens, expected),
        worst_cost=prices.cost(input_tokens, worst),
        worst_call=prices.cost(max(sent, default=0), MAX_TOKENS),
    )


def describe(
    est: Estimate, model: str, passes: Sequence[Pass], tickets: int, max_cost: float
) -> list[str]:
    efforts = Counter(p.effort for p in passes)
    names = ", ".join(f"{effort} x{n}" for effort, n in efforts.items()) or "none"
    reach = est.calls // est.passes if est.passes else 0
    return [
        f"model run: {model}, {tickets} tickets ({reach} reach the model), passes: {names} "
        f"= {est.calls} calls",
        f"  input:  about {est.input_tokens:,} tokens",
        f"  output: about {est.expected_output_tokens:,} tokens expected, at most "
        f"{est.worst_output_tokens:,} if every call used its {MAX_TOKENS:,}-token limit",
        f"  cost:   about ${est.expected_cost:.2f}, at most ${est.worst_cost:.2f}; the run stops "
        f"before any call that could take it past ${max_cost:.2f} (--max-cost)",
    ]


class MeteredClient:
    """An Anthropic client that passes every request through unchanged and adds up the usage.

    ``ClaudeScorer`` takes a client, so the run uses the app's own scorer and request. The usage
    comes from every response, including ones the scorer turns into "needs a human" (a refusal,
    or an answer cut off at max_tokens). A reply that fails the schema raises inside the SDK
    before its usage can be read; those calls are counted as ``unmetered`` and the spending check
    treats each as the worst case.
    """

    def __init__(self, client: Any) -> None:
        self._client = client
        self.calls = 0
        self.unmetered = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.cache_read = 0
        self.cache_write = 0
        self.messages = _Messages(self)

    def parse(self, **request: Any) -> Any:
        self.calls += 1
        try:
            response = self._client.messages.parse(**request)
        except anthropic.APIError:
            raise  # nothing was generated, so nothing was billed
        except Exception:
            self.unmetered += 1
            raise
        usage = getattr(response, "usage", None)
        self.input_tokens += getattr(usage, "input_tokens", 0) or 0
        self.output_tokens += getattr(usage, "output_tokens", 0) or 0
        self.cache_read += getattr(usage, "cache_read_input_tokens", 0) or 0
        self.cache_write += getattr(usage, "cache_creation_input_tokens", 0) or 0
        return response

    def spent(self, prices: Prices, worst_call: float) -> float:
        metered = prices.cost(
            self.input_tokens, self.output_tokens, self.cache_read, self.cache_write
        )
        return metered + self.unmetered * worst_call

    def snapshot(self) -> tuple[int, int, int, int, int]:
        return (
            self.calls,
            self.input_tokens,
            self.output_tokens,
            self.cache_read,
            self.cache_write,
        )


class _Messages:
    def __init__(self, meter: MeteredClient) -> None:
        self._meter = meter

    def parse(self, **request: Any) -> Any:
        return self._meter.parse(**request)


@dataclass
class PassResult:
    run: Pass
    scored: list[Scored] = field(default_factory=list)
    complete: bool = False
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read: int = 0
    cache_write: int = 0
    seconds: float = 0.0
    # Why the pass stopped before the last ticket, when it did.
    stopped: str | None = None


class OverBudget(Exception):
    """The next call could take the spend past --max-cost."""


def run_pass(
    run: Pass,
    tickets: Sequence[Ticket],
    scorer: ClaudeScorer,
    meter: MeteredClient,
    check: Callable[[], None],
    progress: Callable[[str], None],
) -> PassResult:
    result = PassResult(run)
    before = meter.snapshot()
    started = time.perf_counter()
    try:
        for number, ticket in enumerate(tickets, start=1):
            facts = extract_facts(ticket)
            if facts.customer_messages > 0:
                check()
            result.scored.append(Scored(ticket, facts, scorer.assess(ticket, facts)))
            progress(f"{run.name}: {number}/{len(tickets)}")
        result.complete = True
    except OverBudget as error:
        result.stopped = str(error)
    finally:
        result.seconds = round(time.perf_counter() - started, 1)
        after = meter.snapshot()
        (
            result.calls,
            result.input_tokens,
            result.output_tokens,
            result.cache_read,
            result.cache_write,
        ) = (a - b for a, b in zip(after, before, strict=True))
    return result


def agreement(scored: Sequence[Scored], labels: dict[str, Label]) -> dict[str, Any]:
    """How often the model's topic and urgency match the labels, on the tickets it scored."""
    judged = [
        s
        for s in scored
        if s.assessment.topic is not None
        and s.ticket.id in labels
        and labels[s.ticket.id].high_effort is not None
    ]
    topic = sum(s.assessment.topic == labels[s.ticket.id].topic for s in judged)
    urgency = sum(s.assessment.urgency == labels[s.ticket.id].urgency for s in judged)
    return {"tickets": len(judged), "topic": topic, "urgency": urgency}


def consistency(runs: Sequence[Sequence[Scored]], line: int) -> dict[str, Any]:
    """The same decision in every run, at ``line`` and at each line, and the spread of scores."""
    groups = [group for group in zip(*runs, strict=True) if group[0].facts.customer_messages > 0]

    def same_at(at: int) -> int:
        return sum(len({s.verdict(at) for s in group}) == 1 for group in groups)

    spreads: Counter[int] = Counter()
    partly_scored = 0
    for group in groups:
        efforts = [s.effort for s in group]
        scores = [e for e in efforts if e is not None]
        if len(scores) == len(efforts):
            spreads[max(scores) - min(scores)] += 1
        elif scores:
            partly_scored += 1
    tickets = len(groups)
    same = same_at(line)
    return {
        "runs": len(runs),
        "line": line,
        "tickets": tickets,
        "same_decision": same,
        "share": round(same / tickets, 3) if tickets else None,
        "same_decision_by_line": {str(at): same_at(at) for at in range(1, 6)},
        # Max minus min score across the runs: tickets with each spread, when every run scored it.
        "score_spread": {str(k): spreads[k] for k in sorted(spreads)},
        "scored_in_some_runs_only": partly_scored,
    }


def answers(scored: Sequence[Scored]) -> dict[str, dict[str, Any]]:
    """What the model said about each ticket, so a reader can check it against the history."""
    return {
        s.ticket.id: {
            "effort": s.effort,
            "topic": s.assessment.topic,
            "urgency": s.assessment.urgency,
            "reason": s.assessment.reason,
            "summary": s.assessment.summary,
            "input_tokens": s.assessment.input_tokens,
            "output_tokens": s.assessment.output_tokens,
        }
        for s in scored
    }


def measure(
    tickets: Sequence[Ticket],
    labels: dict[str, Label],
    passes: Sequence[Pass],
    client: Any,
    *,
    model: str = DEFAULT_MODEL,
    prices: Prices,
    max_cost: float = DEFAULT_MAX_COST,
    progress: Callable[[str], None] = lambda _: None,
) -> dict[str, Any]:
    """Every pass, its report, the consistency check and the cost. ``client`` makes the calls."""
    meter = MeteredClient(client)
    est = estimate(tickets, passes, prices)

    def check() -> None:
        if meter.spent(prices, est.worst_call) + est.worst_call > max_cost:
            raise OverBudget(
                f"stopped before a call that could take the spend past ${max_cost:.2f}"
            )

    results: list[PassResult] = []
    stopped = None
    for run in passes:
        # The app's own scorer, as get_scorer builds it, with the metered client.
        scorer = ClaudeScorer(model, effort=run.effort, client=meter)
        result = run_pass(run, tickets, scorer, meter, check, progress)
        results.append(result)
        if result.stopped:
            stopped = result.stopped
            break

    done = [r for r in results if r.complete]
    out: dict[str, Any] = {
        "measured_on": datetime.now(UTC).date().isoformat(),
        "model": model,
        "max_tokens": MAX_TOKENS,
        "prices_per_million_tokens": {"input": prices.input, "output": prices.output},
        "tickets": len(tickets),
        "stopped": stopped,
        "passes": [pass_report(r, labels, prices) for r in done],
    }
    if stopped:
        incomplete = results[-1]
        out["incomplete_pass"] = {
            "effort": incomplete.run.effort,
            "run": incomplete.run.run,
            "tickets_scored": len(incomplete.scored),
            "calls": incomplete.calls,
            "cost_usd": round(cost_of(incomplete, prices), 4),
        }

    medium = [r.scored for r in done if r.run.effort == DEFAULT_EFFORT]
    if medium:
        combined = add([sweep(s, labels) for s in medium])
        choice = choose(combined)
        out["medium"] = {
            "runs": len(medium),
            "lines": [row.as_dict(len(medium)) for row in combined],
            "chosen": choice_dict(choice),
        }
        if len(medium) > 1:
            out["medium"]["consistency"] = consistency(medium, choice.line)
        low = [r.scored for r in done if r.run.effort == "low"]
        if low:
            first = medium[0]
            reached = [
                (m, lo) for m, lo in zip(first, low[0], strict=True) if m.facts.customer_messages
            ]
            same = sum(m.verdict(choice.line) == lo.verdict(choice.line) for m, lo in reached)
            out["low_vs_medium"] = {
                "line": choice.line,
                "tickets": len(reached),
                "same_decision": same,
                "share": round(same / len(reached), 3) if reached else None,
            }
    calls = sum(r.calls for r in results)
    out["total"] = {
        "calls": calls,
        "unmetered_calls": meter.unmetered,
        "input_tokens": meter.input_tokens,
        "output_tokens": meter.output_tokens,
        "cost_usd": round(meter.spent(prices, est.worst_call), 4),
    }
    return out


def cost_of(result: PassResult, prices: Prices) -> float:
    return prices.cost(
        result.input_tokens, result.output_tokens, result.cache_read, result.cache_write
    )


def pass_report(result: PassResult, labels: dict[str, Label], prices: Prices) -> dict[str, Any]:
    reached = max(1, result.calls)
    return {
        "effort": result.run.effort,
        "run": result.run.run,
        "calls": result.calls,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "mean_input_tokens": round(result.input_tokens / reached),
        "mean_output_tokens": round(result.output_tokens / reached),
        "cost_usd": round(cost_of(result, prices), 4),
        "seconds": result.seconds,
        "agreement": agreement(result.scored, labels),
        "report": report(result.scored, labels),
        "answers": answers(result.scored),
    }


def summary(result: dict[str, Any]) -> list[str]:
    lines = []
    for p in result["passes"]:
        r = p["report"]
        lines += [
            "",
            f"{result['model']}, effort {p['effort']}, run {p['run']}: {p['calls']} calls, "
            f"{p['input_tokens']:,} input and {p['output_tokens']:,} output tokens, "
            f"${p['cost_usd']:.4f}, {p['seconds']}s",
            *[f"  {line}" for line in report_table(r)],
            f"  this run alone would pick line {r['chosen']['line']}: {r['chosen']['how']}",
        ]
    if "medium" in result:
        medium = result["medium"]
        lines += ["", f"medium, {medium['runs']} runs together (counts averaged per run):"]
        lines += [f"  {line}" for line in mean_table(medium["lines"])]
        lines.append(f"  the model's line: {medium['chosen']['line']}: {medium['chosen']['how']}")
        if "consistency" in medium:
            c = medium["consistency"]
            lines.append(
                f"  same decision at line {c['line']} in all {c['runs']} runs: "
                f"{c['same_decision']} of {c['tickets']} ({c['share']:.0%}); score spread "
                f"{c['score_spread']}"
            )
    if "low_vs_medium" in result:
        lvm = result["low_vs_medium"]
        lines.append(
            f"low and medium run 1 agree at line {lvm['line']} on {lvm['same_decision']} of "
            f"{lvm['tickets']} tickets"
        )
    total = result["total"]
    lines += [
        "",
        f"total: {total['calls']} calls, {total['input_tokens']:,} input and "
        f"{total['output_tokens']:,} output tokens, ${total['cost_usd']:.4f}",
    ]
    if result["stopped"]:
        lines.append(f"STOPPED EARLY: {result['stopped']}")
    return lines


def report_table(r: dict[str, Any]) -> list[str]:
    rows = [
        Row(x["line"], x["caught"], x["missed"], x["needless"], x["alerts"], r["tickets"])
        for x in r["lines"]
    ]
    return table(rows, r["high_effort"], r["not_high_effort"])


def mean_table(lines: list[dict[str, Any]]) -> list[str]:
    out = ["line  caught  missed  needless  alerts/100   cost"]
    for x in lines:
        out.append(
            f"{x['line']:>4}  {x['caught']:>6}  {x['missed']:>6}  {x['needless']:>8}  "
            f"{x['alerts_per_100']:>10}  {x['cost']:>5}"
        )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--yes", action="store_true", help="call the API; without it, estimate")
    parser.add_argument("--medium-runs", type=int, default=3, help="passes at effort medium")
    parser.add_argument("--low-runs", type=int, default=1, help="passes at effort low")
    parser.add_argument("--limit", type=int, help="only the first N tickets")
    parser.add_argument("--max-cost", type=float, default=DEFAULT_MAX_COST, help="USD")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--prices", help="input,output USD per million tokens, for a model not in PRICES"
    )
    parser.add_argument("--tickets", type=Path, default=TICKETS)
    parser.add_argument("--labels", type=Path, default=LABELS)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    if args.medium_runs < 0 or args.low_runs < 0 or args.medium_runs + args.low_runs == 0:
        parser.error("ask for at least one pass")
    if args.prices:
        given = [float(x) for x in args.prices.split(",")]
        if len(given) != 2:
            parser.error("--prices is input,output, such as 0.10,0.50")
        prices = Prices(given[0], given[1])
    elif args.model in PRICES:
        prices = Prices(*PRICES[args.model])
    else:
        parser.error(f"no price for {args.model}: pass --prices input,output per million tokens")

    tickets = read_tickets(args.tickets)
    if args.limit is not None:
        tickets = tickets[: args.limit]
    passes = plan(args.medium_runs, args.low_runs)
    est = estimate(tickets, passes, prices)
    print("\n".join(describe(est, args.model, passes, len(tickets), args.max_cost)))
    if not args.yes:
        print("\nNothing was sent. Add --yes to run it, with ANTHROPIC_API_KEY in the environment.")
        return 0
    # From the environment only: the SDK could otherwise find credentials in a file.
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        print("model_run: set ANTHROPIC_API_KEY in the environment first", file=sys.stderr)
        return 2

    client = anthropic.Anthropic(api_key=key, timeout=TIMEOUT_SECONDS)

    def progress(message: str) -> None:
        print(f"\r  {message}   ", end="", file=sys.stderr, flush=True)

    result = measure(
        tickets,
        load_labels(args.labels),
        passes,
        client,
        model=args.model,
        prices=prices,
        max_cost=args.max_cost,
        progress=progress,
    )
    result["estimate"] = {
        "calls": est.calls,
        "input_tokens": est.input_tokens,
        "expected_cost_usd": round(est.expected_cost, 4),
        "worst_cost_usd": round(est.worst_cost, 4),
    }
    print(file=sys.stderr)
    print("\n".join(summary(result)))
    out = args.out or (SAMPLE_OUT if args.limit is not None else OUT)
    print(f"\nwrote {write_json(out, result)}")
    return 1 if result["stopped"] else 0


if __name__ == "__main__":
    sys.exit(main())
