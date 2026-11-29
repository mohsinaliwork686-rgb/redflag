"""The command line, for eyeballing what redflag does with a file of tickets.

- ``redflag score tickets.jsonl``: each ticket's counted facts and its facts-only score.
- ``redflag run tickets.jsonl --shadow``: each ticket through the whole pipeline (score, decide,
  log) with the configured scorer, which is the facts-only rule when there's no API key, and the
  decision it came to. In shadow mode nothing is posted. A file has no helpdesk to write back to,
  so nothing is ever written to a ticket from here. The decisions go to an in-memory log unless
  ``--db`` names a file.

Both read only the tickets. Labels live in a separate file and nothing here opens it.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from redflag.config import ConfigError, Settings
from redflag.facts import extract_facts
from redflag.jsonfile import read_tickets
from redflag.log import DecisionLog, LoggedDecision
from redflag.model import get_scorer
from redflag.pipeline import Incoming, Pipeline
from redflag.score import score
from redflag.slack import SlackNotifier
from redflag.ticket import TicketError

COLUMNS = (
    ("ticket", 6),
    ("effort", 6),
    ("cust", 4),
    ("agent", 5),
    ("reopen", 6),
    ("agents", 6),
    ("groups", 6),
    ("switch", 6),
    ("repeat", 6),
    ("wait_h", 6),
    ("age_h", 6),
)
RUN_COLUMNS = (
    ("ticket", 6),
    ("decision", 10),
    ("effort", 6),
    ("topic", 8),
    ("urgency", 7),
    ("route", 8),
)
VERDICTS = {"escalate": "escalate", "below_line": "below", "needs_human": "human"}


def _row(values: list[str], columns: Sequence[tuple[str, int]] = COLUMNS) -> str:
    cells = [value.rjust(width) for value, (_, width) in zip(values, columns, strict=False)]
    return "  ".join([*cells, *values[len(columns) :]])


def score_file(path: Path) -> list[str]:
    lines = [_row([name for name, _ in COLUMNS] + ["reason"])]
    efforts: Counter[str] = Counter()
    tickets = read_tickets(path)
    for ticket in tickets:
        facts = extract_facts(ticket)
        result = score(facts)
        effort = "-" if result.effort is None else str(result.effort)
        age = facts.hours_since_first_contact
        efforts[effort] += 1
        lines.append(
            _row(
                [
                    ticket.id,
                    effort,
                    str(facts.customer_messages),
                    str(facts.agent_replies),
                    str(facts.reopens),
                    str(facts.assignees),
                    str(facts.groups),
                    str(facts.channel_switches),
                    str(facts.repeats),
                    f"{facts.hours_waiting:.1f}",
                    "-" if age is None else f"{age:.1f}",
                    result.reason,
                ]
            )
        )
    spread = ", ".join(f"{effort}: {efforts[effort]}" for effort in "12345" if efforts[effort])
    needs_human = f", needs a human: {efforts['-']}" if efforts["-"] else ""
    lines.append(f"{len(tickets)} tickets. Effort {spread}{needs_human}.")
    return lines


def _verdict(logged: LoggedDecision) -> str:
    if logged.needs_human:
        return "needs_human"
    return "escalate" if logged.escalated else "below_line"


def run_file(path: Path, settings: Settings, *, shadow: bool, database: str) -> list[str]:
    tickets = read_tickets(path)
    notifier = (
        SlackNotifier(settings.slack_webhooks, review_url=settings.review_url)
        if settings.slack_webhooks
        else None
    )
    pipeline = Pipeline(
        get_scorer(settings.model, effort=settings.effort),
        DecisionLog(database),
        line=settings.line,
        shadow=shadow,
        notifier=notifier,
    )
    lines = [_row([name for name, _ in RUN_COLUMNS] + ["reason"], RUN_COLUMNS)]
    verdicts: Counter[str] = Counter()
    seen = posted = 0
    for ticket in tickets:
        outcome = pipeline.handle(Incoming(ticket, "file"))
        logged = outcome.logged
        verdict = _verdict(logged)
        verdicts[verdict] += 1
        seen += outcome.duplicate
        posted += logged.posted and not outcome.duplicate
        lines.append(
            _row(
                [
                    ticket.id,
                    VERDICTS[verdict],
                    "-" if logged.score is None else str(logged.score),
                    logged.topic or "-",
                    logged.urgency or "-",
                    logged.route or "-",
                    logged.reason,
                ],
                RUN_COLUMNS,
            )
        )
    mode = "shadow" if shadow else "live"
    summary = (
        f"{len(tickets)} tickets, scored by {pipeline.scorer.name}, {mode} mode, line "
        f"{pipeline.line}: {verdicts['escalate']} escalate, {verdicts['below_line']} below the "
        f"line, {verdicts['needs_human']} need a human."
    )
    if shadow:
        summary += " Nothing was posted."
    else:
        summary += f" {posted} posted to Slack."
    if seen:
        summary += f" {seen} were decided already and are shown from the log."
    lines.append(summary)
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="redflag")
    commands = parser.add_subparsers(dest="command", required=True)
    scorer = commands.add_parser("score", help="print each ticket's facts and facts-only score")
    scorer.add_argument("tickets", type=Path, help="a .jsonl file of ticket histories")
    runner = commands.add_parser(
        "run", help="run each ticket through the whole pipeline and print the decisions"
    )
    runner.add_argument("tickets", type=Path, help="a .jsonl file of ticket histories")
    runner.add_argument(
        "--shadow",
        action="store_true",
        help="log only, never post, whatever REDFLAG_SHADOW says",
    )
    runner.add_argument(
        "--db",
        default=":memory:",
        help="the SQLite file to log decisions to (default: in memory, gone when it exits)",
    )
    args = parser.parse_args(argv)

    try:
        if args.command == "score":
            lines = score_file(args.tickets)
        else:
            settings = Settings.from_env()
            shadow = args.shadow or settings.shadow
            lines = run_file(args.tickets, settings, shadow=shadow, database=args.db)
    except (OSError, TicketError, ConfigError) as error:
        print(f"redflag: {error}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
