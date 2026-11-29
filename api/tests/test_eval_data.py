"""The labelled set in eval/ holds together: one label per ticket, known values, no labels leaking.

It checks the file, not a score. The backtest tests read the labels too, through eval/shared.py;
nothing in redflag/ opens them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

TOPICS = {"orders", "delivery", "repairs", "warranty", "returns", "account"}
URGENCY = {"low", "normal", "high"}
LABEL_KEYS = {"id", "topic", "urgency", "high_effort", "note"}


def read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_every_ticket_has_exactly_one_label(eval_dir: Path) -> None:
    tickets = read(eval_dir / "tickets.jsonl")
    labels = read(eval_dir / "labels.jsonl")

    ticket_ids = [ticket["id"] for ticket in tickets]
    label_ids = [label["id"] for label in labels]
    assert len(ticket_ids) == len(set(ticket_ids))
    assert len(label_ids) == len(set(label_ids))
    assert set(ticket_ids) == set(label_ids)


def test_labels_use_known_values(eval_dir: Path) -> None:
    for label in read(eval_dir / "labels.jsonl"):
        assert set(label) == LABEL_KEYS, label["id"]
        assert label["topic"] in TOPICS, label["id"]
        assert label["urgency"] in URGENCY, label["id"]
        # null means the history can't be judged and the right answer is "needs a human".
        assert label["high_effort"] in (True, False, None), label["id"]
        assert label["note"].strip(), label["id"]


def test_tickets_carry_no_labels(eval_dir: Path) -> None:
    for ticket in read(eval_dir / "tickets.jsonl"):
        assert not set(ticket) & (LABEL_KEYS - {"id"}), ticket["id"]
