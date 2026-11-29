-- The decision log's schema as first released (28 November 2026), for the migration test.
-- Copied from redflag/log.py before the subject and token columns were added; don't edit.
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY,
    ticket_id TEXT NOT NULL,
    decided_at TEXT NOT NULL,
    source TEXT NOT NULL,
    history TEXT NOT NULL,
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

CREATE TRIGGER IF NOT EXISTS decisions_are_never_rewritten
BEFORE UPDATE OF ticket_id, decided_at, source, history, facts, evidence, topic, urgency, score,
    reason, summary, escalated, route, line, model, prompt_version, mode, scorer_error
ON decisions
BEGIN
    SELECT RAISE(ABORT, 'a decision is never rewritten: add a correction');
END;

CREATE TRIGGER IF NOT EXISTS corrections_are_never_rewritten
BEFORE UPDATE ON corrections
BEGIN
    SELECT RAISE(ABORT, 'a correction is never rewritten: add another');
END;
