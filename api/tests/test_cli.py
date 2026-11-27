from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from redflag.cli import main

QUESTION = {
    "id": 4101,
    "subject": "Where is my order?",
    "created_at": "2026-11-20T09:00:00Z",
    "as_of": "2026-11-20T12:00:00Z",
    "comments": [
        {
            "id": 1,
            "at": "2026-11-20T09:00:00Z",
            "author": "Ada Quill",
            "role": "customer",
            "channel": "email",
            "body": "Where is order QC-1?",
        }
    ],
}
EMPTY = {
    "id": 4102,
    "subject": "Re: your order",
    "created_at": "2026-11-20T09:00:00Z",
    "as_of": "2026-11-20T09:05:00Z",
}


def test_one_line_per_ticket_with_its_facts_and_score(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "tickets.jsonl"
    path.write_text(json.dumps(QUESTION) + "\n" + json.dumps(EMPTY) + "\n")

    assert main(["score", str(path)]) == 0

    header, question, empty, summary = capsys.readouterr().out.splitlines()
    assert header.split() == [
        "ticket",
        "effort",
        "cust",
        "agent",
        "reopen",
        "agents",
        "groups",
        "switch",
        "repeat",
        "wait_h",
        "age_h",
        "reason",
    ]
    assert question.split()[:11] == ["4101", "1", "1", "0", "0", "0", "0", "0", "0", "3.0", "3.0"]
    assert question.endswith("no effort signals")
    assert empty.split()[:2] == ["4102", "-"]
    assert "needs a human" in empty
    assert summary == "2 tickets. Effort 1: 1, needs a human: 1."


def test_the_demo_file_scores_without_the_labels_beside_it(
    eval_dir: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Copied alone, so a labels.jsonl next to it can't be what makes it work.
    path = tmp_path / "tickets.jsonl"
    shutil.copy(eval_dir / "tickets.jsonl", path)

    assert main(["score", str(path)]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 102
    assert lines[-1].startswith("100 tickets. Effort 1: ")
    assert lines[-1].endswith(", needs a human: 2.")


def test_a_bad_file_is_reported_not_raised(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "tickets.jsonl"
    path.write_text("{not json\n")

    assert main(["score", str(path)]) == 2
    assert capsys.readouterr().err.startswith(f"redflag: {path}:1:")


def test_a_missing_file_is_reported(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["score", str(tmp_path / "nope.jsonl")]) == 2
    assert "redflag:" in capsys.readouterr().err
