"""The decision log: every decision redflag makes, and every correction a person makes to one.

SQLite, with the two tables in the plan (section 5):

- ``decisions``: one row per ticket history decided. When, which source, the ticket's subject,
  the facts it saw and the comment and event ids behind them, the topic, urgency, score and
  reason, whether it escalated, the model, prompt version and line, the mode (live or shadow), and
  the input and output tokens the model call used (NULL for the facts-only rule, which makes no
  call). A score of NULL means it was handed to a person. After those, what was done about it:
  written back, posted, and any error.
- ``corrections``: a person's change to a decision's score or topic: who, the old and new values,
  a note and when.

A decision is never rewritten. A trigger refuses any update to the columns that say what was
decided, and a correction is a new row next to the original, so the log always shows what redflag
said as well as what people thought of it. The current score and topic are the latest
correction's, or the original's when nobody has corrected it. Only ``written``, ``posted`` and
``action_error`` are filled in afterwards, once the write-back and the Slack post have been tried.

``(ticket_id, history)`` is unique: one history is decided once, however many times it arrives.
``record`` returns None when it is already there, which is how two copies of the same webhook
racing each other end up as one decision.

A log written by an earlier version keeps working. Opening it adds any column it lacks
(``ADDED_COLUMNS``), NULL for the decisions already in it, and rebuilds the trigger so the new
columns can't be rewritten either, all in one transaction.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from redflag.decide import Decision
from redflag.facts import Facts
from redflag.model import TOPICS

SCHEMA = """
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY,
    ticket_id TEXT NOT NULL,
    decided_at TEXT NOT NULL,
    source TEXT NOT NULL,
    history TEXT NOT NULL,
    subject TEXT,
    facts TEXT NOT NULL,
    evidence TEXT NOT NULL,
    topic TEXT,
    urgency TEXT,
    score INTEGER CHECK (score BETWEEN 1 AND 5),
    reason TEXT NOT NULL,
    summary TEXT,
    escalated INTEGER NOT NULL CHECK (escalated IN (0, 1)),
    route TEXT,
    line INTEGER NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT,
    mode TEXT NOT NULL CHECK (mode IN ('live', 'shadow')),
    scorer_error TEXT,
    input_tokens INTEGER CHECK (input_tokens >= 0),
    output_tokens INTEGER CHECK (output_tokens >= 0),
    written INTEGER NOT NULL DEFAULT 0,
    posted INTEGER NOT NULL DEFAULT 0,
    action_error TEXT,
    UNIQUE (ticket_id, history)
);
CREATE INDEX IF NOT EXISTS decisions_by_time ON decisions (decided_at);

CREATE TABLE IF NOT EXISTS corrections (
    id INTEGER PRIMARY KEY,
    decision_id INTEGER NOT NULL REFERENCES decisions (id),
    corrected_at TEXT NOT NULL,
    who TEXT NOT NULL,
    old_score INTEGER,
    new_score INTEGER CHECK (new_score BETWEEN 1 AND 5),
    old_topic TEXT,
    new_topic TEXT,
    note TEXT NOT NULL DEFAULT '',
    CHECK (new_score IS NOT NULL OR new_topic IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS corrections_by_decision ON corrections (decision_id);

CREATE TRIGGER IF NOT EXISTS corrections_are_never_rewritten
BEFORE UPDATE ON corrections
BEGIN
    SELECT RAISE(ABORT, 'a correction is never rewritten: add another');
END;
"""

# Columns added since the first version of the log, with their types. An older database gets them
# when it opens, NULL for the decisions it already holds.
ADDED_COLUMNS = (
    ("subject", "TEXT"),
    ("input_tokens", "INTEGER CHECK (input_tokens >= 0)"),
    ("output_tokens", "INTEGER CHECK (output_tokens >= 0)"),
)

# Everything a decision says. Only written, posted and action_error may change after it's logged.
DECIDED = (
    "ticket_id",
    "decided_at",
    "source",
    "history",
    "subject",
    "facts",
    "evidence",
    "topic",
    "urgency",
    "score",
    "reason",
    "summary",
    "escalated",
    "route",
    "line",
    "model",
    "prompt_version",
    "mode",
    "scorer_error",
    "input_tokens",
    "output_tokens",
)
DECISIONS_TRIGGER = f"""
CREATE TRIGGER decisions_are_never_rewritten
BEFORE UPDATE OF {", ".join(DECIDED)}
ON decisions
BEGIN
    SELECT RAISE(ABORT, 'a decision is never rewritten: add a correction');
END
"""


class LogError(ValueError):
    """A correction or query the log can't accept."""


@dataclass(frozen=True)
class Correction:
    id: int
    decision_id: int
    corrected_at: datetime
    who: str
    old_score: int | None
    new_score: int | None
    old_topic: str | None
    new_topic: str | None
    note: str


@dataclass(frozen=True)
class LoggedDecision:
    id: int
    ticket_id: str
    decided_at: datetime
    source: str
    history: str
    subject: str | None
    facts: dict[str, Any]
    evidence: dict[str, list[str]]
    topic: str | None
    urgency: str | None
    score: int | None
    reason: str
    summary: str | None
    escalated: bool
    route: str | None
    line: int
    model: str
    prompt_version: str | None
    mode: str
    scorer_error: str | None
    input_tokens: int | None
    output_tokens: int | None
    written: bool
    posted: bool
    action_error: str | None
    corrections: tuple[Correction, ...] = ()

    @property
    def needs_human(self) -> bool:
        return self.score is None

    @property
    def current_score(self) -> int | None:
        changed = [c.new_score for c in self.corrections if c.new_score is not None]
        return changed[-1] if changed else self.score

    @property
    def current_topic(self) -> str | None:
        changed = [c.new_topic for c in self.corrections if c.new_topic is not None]
        return changed[-1] if changed else self.topic


def _time(moment: datetime) -> str:
    if moment.tzinfo is None:
        raise LogError(f"a time without a timezone: {moment.isoformat()}")
    return moment.astimezone(UTC).isoformat(timespec="seconds")


def _now() -> datetime:
    return datetime.now(UTC)


class DecisionLog:
    """The log in one SQLite file, or in memory with ``":memory:"`` (the default, for tests).

    One connection is shared behind a lock, so the webhook's worker threads can share it.
    """

    def __init__(self, path: str | Path = ":memory:") -> None:
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        # Reentrant, so a correction can read the decision inside its own transaction.
        self._lock = threading.RLock()
        self._db.execute("PRAGMA foreign_keys = ON")
        with self._write() as db:
            db.executescript(SCHEMA)
        self._migrate()

    def _migrate(self) -> None:
        """Bring an older log up to this version, in one transaction, and the trigger with it.

        The trigger is rebuilt every time, so the columns it guards always match ``DECIDED``; inside
        the transaction there is no moment when a decision could be rewritten.
        """
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                have = {row["name"] for row in self._db.execute("PRAGMA table_info(decisions)")}
                for name, kind in ADDED_COLUMNS:
                    if name not in have:
                        self._db.execute(f"ALTER TABLE decisions ADD COLUMN {name} {kind}")
                self._db.execute("DROP TRIGGER IF EXISTS decisions_are_never_rewritten")
                self._db.execute(DECISIONS_TRIGGER)
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> DecisionLog:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        with self._lock, self._db:
            yield self._db

    def _rows(self, sql: str, params: Sequence[Any] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._db.execute(sql, params).fetchall()

    # ------------------------------------------------------------------------- decisions

    def record(
        self,
        decision: Decision,
        *,
        ticket_id: str,
        source: str,
        history: str,
        facts: Facts,
        at: datetime | None = None,
        subject: str | None = None,
    ) -> LoggedDecision | None:
        """Log a decision, or return None if this ticket history has been decided already."""
        assessment = decision.assessment
        row = {
            "ticket_id": ticket_id,
            "decided_at": _time(at or _now()),
            "source": source,
            "history": history,
            "subject": subject,
            "facts": json.dumps(facts.as_dict()),
            "evidence": json.dumps({k: list(v) for k, v in facts.evidence.items()}),
            "topic": assessment.topic,
            "urgency": assessment.urgency,
            "score": assessment.effort,
            "reason": assessment.reason,
            "summary": assessment.summary,
            "escalated": int(decision.escalate),
            "route": decision.route,
            "line": decision.line,
            "model": assessment.scorer,
            "prompt_version": assessment.prompt_version,
            "mode": decision.mode,
            "scorer_error": assessment.error,
            "input_tokens": assessment.input_tokens,
            "output_tokens": assessment.output_tokens,
        }
        columns = ", ".join(row)
        values = ", ".join(f":{name}" for name in row)
        with self._write() as db:
            cursor = db.execute(
                f"INSERT INTO decisions ({columns}) VALUES ({values}) "
                "ON CONFLICT (ticket_id, history) DO NOTHING",
                row,
            )
            if cursor.rowcount == 0:
                return None
            decision_id = cursor.lastrowid
        assert decision_id is not None
        return self._get(decision_id)

    def mark(
        self, decision_id: int, *, written: bool, posted: bool, error: str | None = None
    ) -> LoggedDecision:
        """What was done about a decision: written back, posted, or the error that stopped it."""
        with self._write() as db:
            db.execute(
                "UPDATE decisions SET written = ?, posted = ?, action_error = ? WHERE id = ?",
                (int(written), int(posted), error, decision_id),
            )
        return self._get(decision_id)

    def get(self, decision_id: int) -> LoggedDecision | None:
        found = self._load("WHERE id = ?", [decision_id], limit=1)
        return found[0] if found else None

    def _get(self, decision_id: int) -> LoggedDecision:
        found = self.get(decision_id)
        if found is None:
            raise LogError(f"no decision {decision_id}")
        return found

    def find(self, ticket_id: str, history: str) -> LoggedDecision | None:
        """The decision already made for this ticket history, if there is one."""
        found = self._load("WHERE ticket_id = ? AND history = ?", [ticket_id, history], limit=1)
        return found[0] if found else None

    def latest(self, ticket_id: str) -> LoggedDecision | None:
        found = self.decisions(ticket_id=ticket_id, limit=1)
        return found[0] if found else None

    def decisions(
        self,
        *,
        ticket_id: str | None = None,
        mode: str | None = None,
        escalated: bool | None = None,
        needs_human: bool | None = None,
        since: datetime | None = None,
        limit: int = 50,
    ) -> list[LoggedDecision]:
        """Decisions, newest first, filtered by whichever of the arguments are given."""
        where: list[str] = []
        params: list[Any] = []
        if ticket_id is not None:
            where.append("ticket_id = ?")
            params.append(ticket_id)
        if mode is not None:
            where.append("mode = ?")
            params.append(mode)
        if escalated is not None:
            where.append("escalated = ?")
            params.append(int(escalated))
        if needs_human is not None:
            where.append("score IS NULL" if needs_human else "score IS NOT NULL")
        if since is not None:
            where.append("decided_at >= ?")
            params.append(_time(since))
        clause = f"WHERE {' AND '.join(where)}" if where else ""
        return self._load(clause, params, limit=limit)

    def _load(self, clause: str, params: list[Any], *, limit: int) -> list[LoggedDecision]:
        if limit < 1:
            raise LogError("limit should be at least 1")
        rows = self._rows(
            f"SELECT * FROM decisions {clause} ORDER BY decided_at DESC, id DESC LIMIT ?",
            [*params, limit],
        )
        corrections = self._corrections_for([row["id"] for row in rows])
        return [_decision(row, corrections.get(row["id"], ())) for row in rows]

    # ------------------------------------------------------------------------- corrections

    def correct(
        self,
        decision_id: int,
        *,
        who: str,
        score: int | None = None,
        topic: str | None = None,
        note: str = "",
        at: datetime | None = None,
    ) -> Correction:
        """Add a person's correction beside the decision. The decision itself is left as it was."""
        if not who.strip():
            raise LogError("a correction needs the name of who made it")
        if score is None and topic is None:
            raise LogError("a correction changes the score, the topic or both")
        if score is not None and not 1 <= score <= 5:
            raise LogError(f"a score is from 1 to 5, not {score}")
        if topic is not None and topic not in TOPICS:
            raise LogError(f"unknown topic {topic!r}; topics are {', '.join(TOPICS)}")
        with self._write() as db:
            original = self.get(decision_id)
            if original is None:
                raise LogError(f"no decision {decision_id}")
            cursor = db.execute(
                "INSERT INTO corrections (decision_id, corrected_at, who, old_score, new_score, "
                "old_topic, new_topic, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    decision_id,
                    _time(at or _now()),
                    who.strip(),
                    original.current_score if score is not None else None,
                    score,
                    original.current_topic if topic is not None else None,
                    topic,
                    note.strip(),
                ),
            )
            correction_id = cursor.lastrowid
        return next(c for c in self.corrections(decision_id) if c.id == correction_id)

    def corrections(self, decision_id: int) -> list[Correction]:
        return list(self._corrections_for([decision_id]).get(decision_id, ()))

    def _corrections_for(self, ids: Sequence[int]) -> dict[int, tuple[Correction, ...]]:
        if not ids:
            return {}
        marks = ", ".join("?" for _ in ids)
        rows = self._rows(
            f"SELECT * FROM corrections WHERE decision_id IN ({marks}) ORDER BY corrected_at, id",
            list(ids),
        )
        found: dict[int, list[Correction]] = {}
        for row in rows:
            found.setdefault(row["decision_id"], []).append(_correction(row))
        return {key: tuple(value) for key, value in found.items()}


def _decision(row: sqlite3.Row, corrections: tuple[Correction, ...]) -> LoggedDecision:
    return LoggedDecision(
        id=row["id"],
        ticket_id=row["ticket_id"],
        decided_at=datetime.fromisoformat(row["decided_at"]),
        source=row["source"],
        history=row["history"],
        subject=row["subject"],
        facts=json.loads(row["facts"]),
        evidence=json.loads(row["evidence"]),
        topic=row["topic"],
        urgency=row["urgency"],
        score=row["score"],
        reason=row["reason"],
        summary=row["summary"],
        escalated=bool(row["escalated"]),
        route=row["route"],
        line=row["line"],
        model=row["model"],
        prompt_version=row["prompt_version"],
        mode=row["mode"],
        scorer_error=row["scorer_error"],
        input_tokens=row["input_tokens"],
        output_tokens=row["output_tokens"],
        written=bool(row["written"]),
        posted=bool(row["posted"]),
        action_error=row["action_error"],
        corrections=corrections,
    )


def _correction(row: sqlite3.Row) -> Correction:
    return Correction(
        id=row["id"],
        decision_id=row["decision_id"],
        corrected_at=datetime.fromisoformat(row["corrected_at"]),
        who=row["who"],
        old_score=row["old_score"],
        new_score=row["new_score"],
        old_topic=row["old_topic"],
        new_topic=row["new_topic"],
        note=row["note"],
    )
