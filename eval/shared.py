"""What the measurement scripts share: the labelled tickets, the cost rule, and the reports.

The rule was fixed in docs/IMPLEMENTATION_PLAN.md (4a) on Friday 27 November, before any scoring
code ran: a missed high-effort ticket costs 3, a needless escalation costs 1, and the line is the
middle of the widest run of lowest-cost values. The lines are the effort scores 1 to 5, and a ticket
escalates when its score is at or above the line.

Three details the plan leaves open were settled on Sunday 29 November, before the first scoring run:

- **Ties go to the lower line.** When two runs of lowest-cost lines are equally wide, or the widest
  run has an even number of lines and so two middles, the lower line wins. The cost can't separate
  them, and a miss is the costlier mistake, so lean towards catching.
- **A ticket handed to a person counts as not escalated.** Nothing is posted for it, so a
  high-effort ticket handed to a person is a miss, and a quiet one isn't a needless alert.
- **The two tickets with no history** are labelled ``high_effort: null``: the right answer is
  "needs a human", not a score. They are left out of the cost and reported on their own.

Every decision goes through redflag's own ``extract_facts`` and ``decide``, so what is measured is
what the app would do. Only these scripts open ``labels.jsonl``.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from redflag.decide import decide
from redflag.facts import Facts, extract_facts
from redflag.model import Assessment, Scorer
from redflag.ticket import Ticket

EVAL = Path(__file__).resolve().parent
ROOT = EVAL.parent
TICKETS = EVAL / "tickets.jsonl"
LABELS = EVAL / "labels.jsonl"
RESULTS = EVAL / "results"

LINES = (1, 2, 3, 4, 5)
MISS_COST = 3
NEEDLESS_COST = 1
RULE = (
    f"cost = {MISS_COST} x high-effort tickets missed + {NEEDLESS_COST} x needless escalations; "
    "the line is the middle of the widest run of lowest-cost lines; a tie goes to the lower line"
)

# The kinds of ticket that counting messages gets wrong on purpose (eval/README.md, "What's in it"),
# by id. Taken from the labels' notes and the README's descriptions on 29 November, before the
# first scoring run. Ids that aren't in the file being measured are skipped.
CASES: dict[str, tuple[str, ...]] = {
    # A delivery business a day late, a community nurse without her bike, a bakery's cracked
    # frame, £2,400 taken twice: one or two messages, but one more slip costs them dearly.
    "urgent, few messages": ("4174", "4181", "4188", "4194"),
    # A first road bike, a custom wheel build, a surprise birthday bike, a size swap: five
    # messages each, all answered quickly, and a happy customer.
    "happy, many messages": ("4154", "4165", "4166", "4183"),
    # Capitals and "worst service" in the first message, then a proper answer and it's settled.
    "angry, no real effort": ("4141", "4175", "4193", "4195"),
}


@dataclass(frozen=True)
class Label:
    id: str
    topic: str
    urgency: str
    # None when the history can't be judged and the right answer is "needs a human".
    high_effort: bool | None
    note: str


def load_labels(path: Path = LABELS) -> dict[str, Label]:
    labels = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        label = Label(
            id=str(row["id"]),
            topic=row["topic"],
            urgency=row["urgency"],
            high_effort=row["high_effort"],
            note=row["note"],
        )
        labels[label.id] = label
    return labels


@dataclass(frozen=True)
class Scored:
    """One ticket as a scorer saw it, ready to be decided at any line."""

    ticket: Ticket
    facts: Facts
    assessment: Assessment

    def verdict(self, line: int) -> str:
        return decide(self.facts, self.assessment, line=line, shadow=True).verdict

    def escalates(self, line: int) -> bool:
        return self.verdict(line) == "escalate"

    @property
    def effort(self) -> int | None:
        # What decide sees: a scorer's score for a history with no customer messages is dropped.
        return decide(self.facts, self.assessment, line=1, shadow=True).assessment.effort


def score_all(tickets: Iterable[Ticket], scorer: Scorer) -> list[Scored]:
    scored = []
    for ticket in tickets:
        facts = extract_facts(ticket)
        scored.append(Scored(ticket, facts, scorer.assess(ticket, facts)))
    return scored


@dataclass(frozen=True)
class Row:
    """What one line does to a set of tickets. Counts can be summed over several runs."""

    line: int
    caught: int
    missed: int
    needless: int
    # Every escalation, the tickets with no label included: it is what the people alerted see.
    alerts: int
    tickets: int

    @property
    def cost(self) -> int:
        return MISS_COST * self.missed + NEEDLESS_COST * self.needless

    @property
    def alerts_per_100(self) -> float:
        return 100 * self.alerts / self.tickets if self.tickets else 0.0

    def as_dict(self, runs: int = 1) -> dict[str, Any]:
        """The counts, averaged over ``runs`` when the row adds several runs together."""

        def each(value: int) -> float | int:
            return value if runs == 1 else round(value / runs, 2)

        return {
            "line": self.line,
            "caught": each(self.caught),
            "missed": each(self.missed),
            "needless": each(self.needless),
            "alerts": each(self.alerts),
            "alerts_per_100": round(self.alerts_per_100, 1),
            "cost": each(self.cost),
        }


def row_at(scored: Sequence[Scored], labels: Mapping[str, Label], line: int) -> Row:
    caught = missed = needless = alerts = 0
    for item in scored:
        escalates = item.escalates(line)
        alerts += escalates
        label = labels.get(item.ticket.id)
        if label is None or label.high_effort is None:
            continue
        if label.high_effort:
            caught += escalates
            missed += not escalates
        else:
            needless += escalates
    return Row(line, caught, missed, needless, alerts, len(scored))


def sweep(scored: Sequence[Scored], labels: Mapping[str, Label]) -> list[Row]:
    return [row_at(scored, labels, line) for line in LINES]


def add(rows: Sequence[Sequence[Row]]) -> list[Row]:
    """Rows for the same lines from several runs, added together line by line."""
    return [
        Row(
            line=same[0].line,
            caught=sum(r.caught for r in same),
            missed=sum(r.missed for r in same),
            needless=sum(r.needless for r in same),
            alerts=sum(r.alerts for r in same),
            tickets=sum(r.tickets for r in same),
        )
        for same in zip(*rows, strict=True)
    ]


@dataclass(frozen=True)
class Choice:
    line: int
    lowest_cost: int
    # The widest run of consecutive lowest-cost lines, and every lowest-cost line.
    run: tuple[int, ...]
    lowest: tuple[int, ...]
    how: str


def choose(rows: Sequence[Row]) -> Choice:
    """The middle of the widest run of lowest-cost lines; ties go to the lower line."""
    best = min(row.cost for row in rows)
    lowest = [row.line for row in rows if row.cost == best]
    runs: list[list[int]] = []
    for line in lowest:
        if runs and line == runs[-1][-1] + 1:
            runs[-1].append(line)
        else:
            runs.append([line])
    # max() keeps the first of equally wide runs, which is the lower one.
    widest = max(runs, key=len)
    # The lower middle when the run has two.
    line = widest[(len(widest) - 1) // 2]

    if len(lowest) == 1:
        how = f"line {line} alone has the lowest cost, {best}; no tie to break"
    else:
        named = ", ".join(str(n) for n in lowest)
        if len(runs) > 1 and sum(len(r) == len(widest) for r in runs) > 1:
            how = (
                f"lines {named} share the lowest cost, {best}, in runs of the same width; "
                f"the tie goes to the lower line, {line}"
            )
        elif len(widest) % 2 == 0:
            how = (
                f"lines {named} share the lowest cost, {best}; the widest run, {widest[0]} to "
                f"{widest[-1]}, has two middles, and the tie goes to the lower, {line}"
            )
        else:
            how = (
                f"lines {named} share the lowest cost, {best}; {line} is the middle of the "
                f"widest run, {widest[0]} to {widest[-1]}"
            )
    return Choice(line, best, tuple(widest), tuple(lowest), how)


def counts(labels: Mapping[str, Label], ids: Iterable[str]) -> tuple[int, int, int]:
    """High-effort, not high-effort and unlabelled (null) tickets among ``ids``."""
    high = quiet = unknown = 0
    for ticket_id in ids:
        label = labels.get(ticket_id)
        if label is None or label.high_effort is None:
            unknown += 1
        elif label.high_effort:
            high += 1
        else:
            quiet += 1
    return high, quiet, unknown


def by_topic(
    scored: Sequence[Scored], labels: Mapping[str, Label], line: int
) -> list[dict[str, Any]]:
    """The chosen line's caught, missed and needless alerts for each labelled topic."""
    topics = sorted({labels[s.ticket.id].topic for s in scored if s.ticket.id in labels})
    out = []
    for topic in topics:
        group = [s for s in scored if s.ticket.id in labels and labels[s.ticket.id].topic == topic]
        row = row_at(group, labels, line)
        high, _, _ = counts(labels, (s.ticket.id for s in group))
        out.append(
            {
                "topic": topic,
                "tickets": len(group),
                "high_effort": high,
                "caught": row.caught,
                "missed": row.missed,
                "needless": row.needless,
            }
        )
    return out


def ticket_entry(item: Scored, labels: Mapping[str, Label], line: int) -> dict[str, Any]:
    label = labels.get(item.ticket.id)
    verdict = item.verdict(line)
    expected = None if label is None else label.high_effort
    # With no label, the right answer is to hand the ticket to a person.
    right = verdict == "needs_human" if expected is None else (verdict == "escalate") == expected
    return {
        "id": item.ticket.id,
        "subject": item.ticket.subject,
        "effort": item.effort,
        "high_effort": expected,
        "verdict": verdict,
        "right": right,
    }


def cases(scored: Sequence[Scored], labels: Mapping[str, Label], line: int) -> dict[str, Any]:
    by_id = {s.ticket.id: s for s in scored}
    out: dict[str, Any] = {}
    for name, ids in CASES.items():
        entries = [ticket_entry(by_id[i], labels, line) for i in ids if i in by_id]
        out[name] = {
            "right": sum(e["right"] for e in entries),
            "tickets": entries,
        }
    return out


def needs_a_human(
    scored: Sequence[Scored], labels: Mapping[str, Label], line: int
) -> list[dict[str, Any]]:
    """The tickets labelled with no high_effort, and whether they were handed to a person."""
    out = []
    for item in scored:
        label = labels.get(item.ticket.id)
        if label is not None and label.high_effort is None:
            entry = ticket_entry(item, labels, line)
            out.append({**entry, "handled": entry["verdict"] == "needs_human"})
    return out


def report(scored: Sequence[Scored], labels: Mapping[str, Label]) -> dict[str, Any]:
    """Everything the README reports for one run of one scorer."""
    rows = sweep(scored, labels)
    choice = choose(rows)
    high, quiet, unknown = counts(labels, (s.ticket.id for s in scored))
    handed = sum(
        1
        for s in scored
        if s.verdict(choice.line) == "needs_human"
        and s.ticket.id in labels
        and labels[s.ticket.id].high_effort is not None
    )
    return {
        "tickets": len(scored),
        "high_effort": high,
        "not_high_effort": quiet,
        "no_label": unknown,
        "rule": RULE,
        "lines": [row.as_dict() for row in rows],
        "chosen": choice_dict(choice),
        # Labelled tickets the scorer couldn't score; each counts as not escalated.
        "labelled_handed_to_a_person": handed,
        "needs_a_human": needs_a_human(scored, labels, choice.line),
        "by_topic": by_topic(scored, labels, choice.line),
        "cases": cases(scored, labels, choice.line),
        "efforts": {s.ticket.id: s.effort for s in scored},
    }


def choice_dict(choice: Choice) -> dict[str, Any]:
    return {
        "line": choice.line,
        "lowest_cost": choice.lowest_cost,
        "lowest_cost_lines": list(choice.lowest),
        "widest_run": list(choice.run),
        "how": choice.how,
    }


def table(rows: Sequence[Row], high: int, quiet: int, runs: int = 1) -> list[str]:
    """The sweep as printed: one line per escalation line."""
    lines = ["line  caught  missed  needless  alerts/100  cost"]
    for row in rows:
        d = row.as_dict(runs)
        lines.append(
            f"{row.line:>4}  {d['caught']:>3}/{high:<2}  {d['missed']:>3}/{high:<2}  "
            f"{d['needless']:>5}/{quiet:<2}  {d['alerts_per_100']:>10}  {d['cost']:>4}"
        )
    return lines


def write_json(path: Path, data: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
