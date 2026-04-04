-- ─────────────────────────────────────────
-- SCRUM AGENT ECOSYSTEM
-- SQLite Schema — Milestone 1
-- PRD Hardening Pipeline
-- ─────────────────────────────────────────

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- ── Users ─────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    role        TEXT NOT NULL,
    created_at  TEXT DEFAULT (datetime('now'))
);

-- ── PRD Upload Log ────────────────────────
CREATE TABLE IF NOT EXISTS prd_uploads (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    original_name    TEXT NOT NULL,
    stored_path      TEXT NOT NULL,
    checksum         TEXT NOT NULL,
    file_size_bytes  INTEGER DEFAULT 0,
    uploaded_by      TEXT NOT NULL,
    status           TEXT DEFAULT 'received',
    rejection_reason TEXT,
    created_at       TEXT DEFAULT (datetime('now'))
);

-- ── PRD Documents ─────────────────────────
CREATE TABLE IF NOT EXISTS prd_documents (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    upload_id      INTEGER,
    file_name      TEXT NOT NULL,
    file_path      TEXT NOT NULL,
    format         TEXT NOT NULL,
    submitted_by   TEXT NOT NULL,
    status         TEXT DEFAULT 'draft',
    revision_count INTEGER DEFAULT 0,
    word_count     INTEGER DEFAULT 0,
    checksum       TEXT,
    created_at     TEXT DEFAULT (datetime('now')),
    updated_at     TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (upload_id) REFERENCES prd_uploads(id)
);

-- ── Pipeline State Machine ────────────────
CREATE TABLE IF NOT EXISTS pipeline_state (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id          INTEGER NOT NULL UNIQUE,
    current_state   TEXT NOT NULL DEFAULT 'uploaded',
    previous_state  TEXT,
    revision_loop   INTEGER DEFAULT 0,
    p0_count        INTEGER DEFAULT 0,
    p1_count        INTEGER DEFAULT 0,
    p2_count        INTEGER DEFAULT 0,
    p3_count        INTEGER DEFAULT 0,
    blocking_reason TEXT,
    transitioned_by TEXT,
    transitioned_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (prd_id) REFERENCES prd_documents(id)
);

-- ── PRD Extractions ───────────────────────
CREATE TABLE IF NOT EXISTS prd_extractions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id          INTEGER NOT NULL,
    raw_text        TEXT NOT NULL,
    word_count      INTEGER DEFAULT 0,
    extraction_tool TEXT,
    created_at      TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (prd_id) REFERENCES prd_documents(id)
);

-- ── PRD Sections ──────────────────────────
CREATE TABLE IF NOT EXISTS prd_sections (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id            INTEGER NOT NULL,
    section_number    INTEGER NOT NULL,
    section_name      TEXT NOT NULL,
    content           TEXT,
    word_count        INTEGER DEFAULT 0,
    status            TEXT DEFAULT 'draft',
    revision          INTEGER DEFAULT 1,
    has_open_feedback INTEGER DEFAULT 0,
    created_at        TEXT DEFAULT (datetime('now')),
    updated_at        TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (prd_id) REFERENCES prd_documents(id)
);

-- ── Gap Items ─────────────────────────────
CREATE TABLE IF NOT EXISTS prd_gaps (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id           INTEGER NOT NULL,
    section_id       INTEGER,
    gap_code         TEXT NOT NULL,
    title            TEXT NOT NULL,
    description      TEXT NOT NULL,
    severity         TEXT NOT NULL,
    category         TEXT,
    raised_by        TEXT DEFAULT 'prd-reviewer',
    status           TEXT DEFAULT 'open',
    linear_issue_id  TEXT,
    resolution_notes TEXT,
    resolved_by      TEXT,
    created_at       TEXT DEFAULT (datetime('now')),
    resolved_at      TEXT,
    FOREIGN KEY (prd_id)     REFERENCES prd_documents(id),
    FOREIGN KEY (section_id) REFERENCES prd_sections(id)
);

-- ── PRD Feedback Annotations ──────────────
CREATE TABLE IF NOT EXISTS prd_feedback (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id          INTEGER NOT NULL,
    section_id      INTEGER NOT NULL,
    gap_id          INTEGER NOT NULL,
    gap_code        TEXT NOT NULL,
    feedback_text   TEXT NOT NULL,
    expected        TEXT,
    status          TEXT DEFAULT 'open',
    revision_loop   INTEGER DEFAULT 1,
    created_by      TEXT DEFAULT 'prd-reviewer',
    addressed_by    TEXT,
    addressed_notes TEXT,
    verified_by     TEXT,
    created_at      TEXT DEFAULT (datetime('now')),
    addressed_at    TEXT,
    verified_at     TEXT,
    FOREIGN KEY (prd_id)     REFERENCES prd_documents(id),
    FOREIGN KEY (section_id) REFERENCES prd_sections(id),
    FOREIGN KEY (gap_id)     REFERENCES prd_gaps(id)
);

-- ── Revision Loops ────────────────────────
CREATE TABLE IF NOT EXISTS prd_revisions (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id             INTEGER NOT NULL,
    loop_number        INTEGER NOT NULL,
    triggered_by       TEXT,
    gaps_open_at_start INTEGER DEFAULT 0,
    gaps_resolved      INTEGER DEFAULT 0,
    gaps_remaining     INTEGER DEFAULT 0,
    status             TEXT DEFAULT 'in_progress',
    created_at         TEXT DEFAULT (datetime('now')),
    completed_at       TEXT,
    FOREIGN KEY (prd_id) REFERENCES prd_documents(id)
);

-- ── Human Approvals ───────────────────────
CREATE TABLE IF NOT EXISTS prd_approvals (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id      INTEGER NOT NULL,
    approved_by TEXT NOT NULL,
    decision    TEXT NOT NULL,
    notes       TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (prd_id) REFERENCES prd_documents(id)
);

-- ── Agent Audit Trail ─────────────────────
CREATE TABLE IF NOT EXISTS agent_events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    agent       TEXT NOT NULL,
    action      TEXT NOT NULL,
    prd_id      INTEGER,
    payload     TEXT,
    result      TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);

-- ── Output Versions ───────────────────────
CREATE TABLE IF NOT EXISTS prd_output_versions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id        INTEGER NOT NULL,
    version_type  TEXT NOT NULL,
    file_path     TEXT NOT NULL,
    generated_by  TEXT DEFAULT 'scrum-master',
    generated_at  TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (prd_id) REFERENCES prd_documents(id)
);

-- ── Linear Tracking ──────────────────────
CREATE TABLE IF NOT EXISTS linear_tracking (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id        INTEGER NOT NULL,
    resource_type TEXT    NOT NULL,  -- 'project' | 'epic' | 'ticket' | 'gap_ticket'
    resource_key  TEXT    NOT NULL,  -- 'project' | 'epic-1'..'epic-6' | gap_code
    linear_id     TEXT    NOT NULL,  -- Linear UUID
    linear_url    TEXT,              -- Linear web URL
    status        TEXT    DEFAULT 'active',
    created_at    TEXT    DEFAULT (datetime('now')),
    UNIQUE(prd_id, resource_key),
    FOREIGN KEY (prd_id) REFERENCES prd_documents(id)
);

-- ── Indexes ───────────────────────────────
CREATE INDEX IF NOT EXISTS idx_pipeline_prd    ON pipeline_state(prd_id);
CREATE INDEX IF NOT EXISTS idx_sections_prd    ON prd_sections(prd_id);
CREATE INDEX IF NOT EXISTS idx_gaps_prd        ON prd_gaps(prd_id);
CREATE INDEX IF NOT EXISTS idx_gaps_status     ON prd_gaps(status);
CREATE INDEX IF NOT EXISTS idx_gaps_severity   ON prd_gaps(severity);
CREATE INDEX IF NOT EXISTS idx_feedback_prd    ON prd_feedback(prd_id);
CREATE INDEX IF NOT EXISTS idx_feedback_status ON prd_feedback(status);
CREATE INDEX IF NOT EXISTS idx_events_agent    ON agent_events(agent);
CREATE INDEX IF NOT EXISTS idx_events_prd      ON agent_events(prd_id);