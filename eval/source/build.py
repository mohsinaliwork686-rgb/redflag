"""Turns the hand-written timelines in the spec modules into eval/tickets.jsonl and labels.jsonl.

Times are written as "DD HH:MM" in November 2026, UTC (the UK is on GMT in November).
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

SPECS: list[dict] = []

TOPICS = {"orders", "delivery", "repairs", "warranty", "returns", "account"}
URGENCY = {"low", "normal", "high"}
CHANNELS = {"email", "web", "chat", "phone"}
STATUSES = {"new", "open", "pending", "hold", "solved", "closed"}
# Monday=0 ... Sunday=6: opening hours from the grounded handbook.
HOURS = {d: (9, 18) for d in range(6)} | {6: (10, 16)}
LATEST = datetime(2026, 11, 27, 10, 0, tzinfo=UTC)


def t(when: str) -> datetime:
    day, hm = when.split()
    h, m = hm.split(":")
    if day.startswith("O"):
        return datetime(2026, 10, int(day[1:]), int(h), int(m), tzinfo=UTC)
    return datetime(2026, 11, int(day), int(h), int(m), tzinfo=UTC)


def c(when: str, channel: str, body: str) -> tuple:
    return ("comment", t(when), {"role": "customer", "channel": channel, "public": True, "body": body})


def a(when: str, agent: str, channel: str, body: str) -> tuple:
    return (
        "comment",
        t(when),
        {"author": agent, "role": "agent", "channel": channel, "public": True, "body": body},
    )


def n(when: str, agent: str, body: str) -> tuple:
    return (
        "comment",
        t(when),
        {"author": agent, "role": "agent", "channel": "web", "public": False, "body": body},
    )


def s(when: str, status: str) -> tuple:
    assert status in STATUSES, status
    return ("status", t(when), status)


def g(when: str, agent: str | None, group: str | None) -> tuple:
    return ("assign", t(when), (agent, group))


def T(
    subject: str,
    who: str | None,
    label: tuple[str, str, bool | None, str],
    steps: list[tuple],
    *,
    created: str | None = None,
    as_of: str | None = None,
    omit_history: bool = False,
) -> None:
    SPECS.append(
        {
            "subject": subject,
            "who": who,
            "label": label,
            "steps": steps,
            "created": created,
            "as_of": as_of,
            "omit_history": omit_history,
        }
    )


def iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def in_hours(d: datetime) -> bool:
    start, end = HOURS[d.weekday()]
    return start <= d.hour < end or (d.hour == end and d.minute == 0)


def build(out: Path) -> None:
    warnings: list[str] = []
    built = []
    for spec in SPECS:
        subject = spec["subject"]
        steps = spec["steps"]
        topic, urgency, high, note = spec["label"]
        assert topic in TOPICS, (subject, topic)
        assert urgency in URGENCY, (subject, urgency)
        assert high in (True, False, None), subject
        times = [step[1] for step in steps]
        assert times == sorted(times), f"steps out of order: {subject}"
        created = t(spec["created"]) if spec["created"] else times[0]
        assert not times or created <= times[0], subject
        last = max([created, *times])
        as_of = t(spec["as_of"]) if spec["as_of"] else last + timedelta(minutes=5)
        assert as_of >= last, f"as_of before last step: {subject}"
        assert as_of <= LATEST, f"as_of after the export: {subject}"

        timeline: list[tuple] = [("status", created, "new")] if steps else []
        timeline += steps
        comments, events = [], []
        assignee = group = None
        next_id = 1
        for kind, at, data in timeline:
            if kind == "comment":
                data = dict(data)
                if data["role"] == "customer":
                    data["author"] = spec["who"]
                assert data["channel"] in CHANNELS, (subject, data["channel"])
                if data["role"] == "agent" and data["channel"] != "phone" and not in_hours(at):
                    warnings.append(f"agent outside hours: {subject} {iso(at)}")
                comments.append(
                    {
                        "id": next_id,
                        "at": iso(at),
                        "author": data["author"],
                        "role": data["role"],
                        "channel": data["channel"],
                        "public": data["public"],
                        "body": data["body"],
                    }
                )
                next_id += 1
            elif kind == "status":
                events.append({"id": next_id, "at": iso(at), "field": "status", "value": data})
                next_id += 1
            elif kind == "assign":
                agent, grp = data
                if grp is not None and grp != group:
                    events.append({"id": next_id, "at": iso(at), "field": "group", "value": grp})
                    next_id += 1
                    group = grp
                if agent is not None and agent != assignee:
                    events.append(
                        {"id": next_id, "at": iso(at), "field": "assignee", "value": agent}
                    )
                    next_id += 1
                    assignee = agent
        built.append((created, spec, comments, events, as_of))

    built.sort(key=lambda item: item[0])
    tickets, labels = [], []
    for number, (created, spec, comments, events, as_of) in enumerate(built, start=4101):
        record: dict = {
            "id": number,
            "subject": spec["subject"],
            "created_at": iso(created),
            "as_of": iso(as_of),
        }
        if not spec["omit_history"]:
            record["comments"] = comments
            record["events"] = events
        tickets.append(record)
        topic, urgency, high, note = spec["label"]
        labels.append(
            {"id": number, "topic": topic, "urgency": urgency, "high_effort": high, "note": note}
        )

    out.mkdir(parents=True, exist_ok=True)
    with (out / "tickets.jsonl").open("w") as f:
        for record in tickets:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    with (out / "labels.jsonl").open("w") as f:
        for record in labels:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    for w in warnings:
        print("warning:", w, file=sys.stderr)
    print(f"{len(tickets)} tickets")
    print("topics:", dict(Counter(lab["topic"] for lab in labels)))
    print("high_effort:", dict(Counter(str(lab["high_effort"]) for lab in labels)))
    print("urgency:", dict(Counter(lab["urgency"] for lab in labels)))
    last_status = Counter()
    for record in tickets:
        statuses = [e["value"] for e in record.get("events", []) if e["field"] == "status"]
        last_status[statuses[-1] if statuses else "none"] += 1
    print("status at as_of:", dict(last_status))
    names = Counter(spec["who"] for spec in SPECS if spec["who"])
    dupes = [name for name, count in names.items() if count > 1]
    if dupes:
        print("repeated customer names:", dupes, file=sys.stderr)


if __name__ == "__main__":
    import account  # noqa: F401
    import build as registry
    import delivery  # noqa: F401
    import orders  # noqa: F401
    import repairs  # noqa: F401
    import returns  # noqa: F401
    import warranty  # noqa: F401

    registry.build(Path(sys.argv[1]))
