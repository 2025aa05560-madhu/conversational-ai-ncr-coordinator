-- Group 53 - Construction Inspection Non-Conformance Closure Coordinator
-- SQLite schema (owner: Member 4 - Data & Testing)
--
-- Tables
--   users              people who talk to the bot, with a role
--   ncr                one row per non-conformance report
--   corrective_action  actions proposed / completed for an NCR
--   evidence           photos, documents, test reports attached to an NCR
--   signoff            inspector decisions (APPROVED / REJECTED)
--   audit_log          every write, with its real outcome (for D4 evidence)
--
-- All timestamps are ISO-8601 UTC strings, e.g. 2026-12-06T10:15:00+00:00

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    username    TEXT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    role        TEXT NOT NULL
                CHECK (role IN ('site_engineer', 'inspector', 'project_manager'))
);

CREATE TABLE IF NOT EXISTS ncr (
    ncr_id          TEXT PRIMARY KEY,               -- e.g. NCR-001
    title           TEXT NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    block           TEXT,                           -- e.g. Block B
    location        TEXT,                           -- e.g. Level 2, Column C4
    severity        TEXT NOT NULL DEFAULT 'medium'
                    CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    spec_reference  TEXT,                           -- e.g. IS 456 Cl. 26.4
    status          TEXT NOT NULL DEFAULT 'OPEN'
                    CHECK (status IN ('OPEN', 'ACTION_PROPOSED', 'ACTION_COMPLETED',
                                      'PENDING_APPROVAL', 'CLOSED')),
    raised_by       TEXT NOT NULL REFERENCES users(username),
    raised_at       TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    closed_by       TEXT REFERENCES users(username),
    closed_at       TEXT
);

CREATE TABLE IF NOT EXISTS corrective_action (
    action_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    ncr_id        TEXT NOT NULL REFERENCES ncr(ncr_id) ON DELETE CASCADE,
    description   TEXT NOT NULL,
    proposed_by   TEXT NOT NULL REFERENCES users(username),
    proposed_at   TEXT NOT NULL,
    completed     INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1)),
    completed_by  TEXT REFERENCES users(username),
    completed_at  TEXT
);

CREATE TABLE IF NOT EXISTS evidence (
    evidence_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    ncr_id        TEXT NOT NULL REFERENCES ncr(ncr_id) ON DELETE CASCADE,
    kind          TEXT NOT NULL
                  CHECK (kind IN ('photo', 'document', 'test_report', 'note')),
    reference     TEXT NOT NULL,                    -- file name / URL / short note
    description   TEXT NOT NULL DEFAULT '',
    added_by      TEXT NOT NULL REFERENCES users(username),
    added_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS signoff (
    signoff_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    ncr_id        TEXT NOT NULL REFERENCES ncr(ncr_id) ON DELETE CASCADE,
    inspector     TEXT NOT NULL REFERENCES users(username),
    decision      TEXT NOT NULL CHECK (decision IN ('APPROVED', 'REJECTED')),
    remarks       TEXT NOT NULL DEFAULT '',
    signed_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    log_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ncr_id      TEXT,                               -- NULL for non-NCR events
    action      TEXT NOT NULL,                      -- e.g. CREATE_NCR, ADD_EVIDENCE
    actor       TEXT,
    outcome     TEXT NOT NULL
                CHECK (outcome IN ('SUCCESS', 'FAILED', 'BLOCKED', 'PENDING', 'SIMULATED')),
    details     TEXT NOT NULL DEFAULT '',
    logged_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ncr_status   ON ncr(status);
CREATE INDEX IF NOT EXISTS idx_ncr_block    ON ncr(block);
CREATE INDEX IF NOT EXISTS idx_action_ncr   ON corrective_action(ncr_id);
CREATE INDEX IF NOT EXISTS idx_evidence_ncr ON evidence(ncr_id);
CREATE INDEX IF NOT EXISTS idx_signoff_ncr  ON signoff(ncr_id);
CREATE INDEX IF NOT EXISTS idx_audit_ncr    ON audit_log(ncr_id);
