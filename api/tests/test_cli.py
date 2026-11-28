from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from redflag.cli import main
from redflag.log import DecisionLog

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


def write(tmp_path: Path, *records: dict[str, object]) -> Path:
    path = tmp_path / "tickets.jsonl"
    path.write_text("".join(json.dumps(record) + "\n" for record in records))
    return path


def test_run_prints_each_decision_and_what_was_done(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(tmp_path, QUESTION, EMPTY)

    assert main(["run", str(path), "--shadow"]) == 0

    header, question, empty, summary = capsys.readouterr().out.splitlines()
    assert header.split() == ["ticket", "decision", "effort", "topic", "urgency", "route", "reason"]
    assert question.split()[:6] == ["4101", "below", "1", "-", "-", "-"]
    assert question.endswith("no effort signals")
    assert empty.split()[:3] == ["4102", "human", "-"]
    assert empty.endswith("needs a human: no messages from the customer in the history")
    assert summary == (
        "2 tickets, scored by facts-only, shadow mode, line 4: 0 escalate, 1 below the line, "
        "1 need a human. Nothing was posted."
    )


def test_run_on_the_demo_file_needs_no_key_and_no_labels(
    eval_dir: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Copied alone, so a labels.jsonl next to it can't be what makes it work.
    path = tmp_path / "tickets.jsonl"
    shutil.copy(eval_dir / "tickets.jsonl", path)

    assert main(["run", str(path), "--shadow"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 102
    assert lines[-1].startswith("100 tickets, scored by facts-only, shadow mode, line 4: ")
    assert lines[-1].endswith(", 2 need a human. Nothing was posted.")


def test_run_logs_to_a_file_and_a_second_run_reads_the_log(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(tmp_path, QUESTION, EMPTY)
    database = tmp_path / "redflag.db"

    main(["run", str(path), "--shadow", "--db", str(database)])
    first = capsys.readouterr().out.splitlines()
    main(["run", str(path), "--shadow", "--db", str(database)])
    second = capsys.readouterr().out.splitlines()

    assert second[:-1] == first[:-1]
    assert second[-1].endswith(" 2 were decided already and are shown from the log.")
    with DecisionLog(database) as log:
        assert {d.ticket_id for d in log.decisions()} == {"4101", "4102"}
        assert {d.mode for d in log.decisions()} == {"shadow"}


def test_shadow_on_the_command_line_wins_over_live_in_the_environment(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("REDFLAG_SHADOW", "false")
    # A closed local port: if anything tried to post, it would fail, not reach Slack.
    monkeypatch.setenv("REDFLAG_SLACK_WEBHOOK_URL", "https://127.0.0.1:9/hook")
    monkeypatch.setenv("REDFLAG_LINE", "1")
    path = write(tmp_path, QUESTION)

    assert main(["run", str(path), "--shadow"]) == 0

    out = capsys.readouterr().out
    assert "shadow mode, line 1: 1 escalate" in out
    assert out.rstrip().endswith("Nothing was posted.")


def test_run_reports_a_setting_it_cant_use(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("REDFLAG_LINE", "9")

    assert main(["run", str(write(tmp_path, QUESTION))]) == 2
    assert capsys.readouterr().err.startswith("redflag: REDFLAG_LINE:")
