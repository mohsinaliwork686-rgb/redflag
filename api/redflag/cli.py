"""``redflag score tickets.jsonl``: the facts and facts-only score of every ticket, for eyeballing.

It reads only the tickets. Labels live in a separate file and nothing here opens it.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from redflag.facts import extract_facts
from redflag.jsonfile import read_tickets
from redflag.score import score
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


def _row(values: list[str]) -> str:
    cells = [value.rjust(width) for value, (_, width) in zip(values, COLUMNS, strict=False)]
    return "  ".join([*cells, *values[len(COLUMNS) :]])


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="redflag")
    commands = parser.add_subparsers(dest="command", required=True)
    scorer = commands.add_parser("score", help="print each ticket's facts and facts-only score")
    scorer.add_argument("tickets", type=Path, help="a .jsonl file of ticket histories")
    args = parser.parse_args(argv)

    try:
        lines = score_file(args.tickets)
    except (OSError, TicketError) as error:
        print(f"redflag: {error}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
