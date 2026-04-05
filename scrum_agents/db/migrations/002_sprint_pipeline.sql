-- ─────────────────────────────────────────────────────────────────────────────
-- Migration 002 — Sprint Pipeline Tables
-- Scrum Agent Ecosystem — Phase 1
-- Adds all sprint pipeline tables. Safe to re-run (CREATE TABLE IF NOT EXISTS).
-- ─────────────────────────────────────────────────────────────────────────────

PRAGMA foreign_keys = ON;
PRAGMA journal_mode  = WAL;

-- ── Linear Labels ─────────────────────────────────────────────────────────────
-- Cache of Linear label IDs so we don't re-create them on every run.
-- Populated by `python tools/linear.py setup-labels <prd_id>`.
CREATE TABLE IF NOT EXISTS linear_labels (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL UNIQUE,
    color      TEXT    NOT NULL,
    linear_id  TEXT    NOT NULL UNIQUE,
    created_at TEXT    DEFAULT (datetime('now'))
);

-- ── User Stories ──────────────────────────────────────────────────────────────
-- Core user story record. One row per story.
-- Story code is auto-generated as US-{prd_id}-{seq:03d}.
-- Story points use Fibonacci mapping computed by score-story command.
CREATE TABLE IF NOT EXISTS user_stories (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id           INTEGER NOT NULL,
    story_code       TEXT    NOT NULL UNIQUE,           -- US-{prd_id}-{seq:03d}
    fr_ref           TEXT,                              -- which FR this derives from e.g. FR-001
    title            TEXT    NOT NULL,                  -- short verb phrase
    as_a             TEXT    NOT NULL,                  -- persona
    i_want           TEXT    NOT NULL,                  -- action
    so_that          TEXT    NOT NULL,                  -- benefit
    tech_label       TEXT    NOT NULL CHECK (tech_label IN ('frontend', 'backend', 'fullstack')),
    epic_num         INTEGER NOT NULL,                  -- 1-6
    raw_complexity   REAL    DEFAULT 0,                 -- computed score before Fibonacci mapping
    story_points     INTEGER DEFAULT 0,                 -- Fibonacci: 1,2,3,5,8,13
    status           TEXT    DEFAULT 'backlog'          -- backlog|sprint_planned|in_progress|
                                                        -- in_review|qa_testing|bug_raised|signed_off|done
                             CHECK (status IN (
                                 'backlog', 'sprint_planned', 'in_progress',
                                 'in_review', 'qa_testing', 'bug_raised',
                                 'signed_off', 'done'
                             )),
    linear_issue_id  TEXT,
    linear_url       TEXT,
    sprint_id        INTEGER,                           -- set when assigned to a sprint
    created_by       TEXT    NOT NULL,
    created_at       TEXT    DEFAULT (datetime('now')),
    updated_at       TEXT    DEFAULT (datetime('now')),
    FOREIGN KEY (prd_id)    REFERENCES prd_documents(id),
    FOREIGN KEY (sprint_id) REFERENCES sprints(id)
);

-- ── Story Acceptance Criteria ─────────────────────────────────────────────────
-- Each row is one AC line for a story.
-- AC lines are ordered by order_num within a story.
CREATE TABLE IF NOT EXISTS story_acceptance_criteria (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id   INTEGER NOT NULL,
    story_code TEXT    NOT NULL,
    criterion  TEXT    NOT NULL,
    order_num  INTEGER DEFAULT 0,
    FOREIGN KEY (story_id) REFERENCES user_stories(id)
);

-- ── Sprints ───────────────────────────────────────────────────────────────────
-- One row per sprint. Velocity is calculated by SM-1 based on committed points.
-- sprint_number is scoped per PRD (UNIQUE on prd_id + sprint_number).
CREATE TABLE IF NOT EXISTS sprints (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id           INTEGER NOT NULL,
    sprint_number    INTEGER NOT NULL,
    sprint_name      TEXT,
    status           TEXT    DEFAULT 'planned'         -- planned|active|closed
                             CHECK (status IN ('planned', 'active', 'closed')),
    velocity_cap     INTEGER DEFAULT 40,
    points_committed INTEGER DEFAULT 0,
    points_completed INTEGER DEFAULT 0,
    start_date       TEXT,
    end_date         TEXT,
    linear_cycle_id  TEXT,
    retrospective    TEXT,
    created_by       TEXT,
    created_at       TEXT    DEFAULT (datetime('now')),
    closed_at        TEXT,
    UNIQUE (prd_id, sprint_number),
    FOREIGN KEY (prd_id) REFERENCES prd_documents(id)
);

-- ── Sprint Items ──────────────────────────────────────────────────────────────
-- Links stories to sprints. One row per story-sprint assignment.
-- A story can only appear once per sprint (UNIQUE on sprint_id + story_id).
CREATE TABLE IF NOT EXISTS sprint_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    sprint_id  INTEGER NOT NULL,
    story_id   INTEGER NOT NULL,
    story_code TEXT    NOT NULL,
    points     INTEGER NOT NULL DEFAULT 0,
    status     TEXT    DEFAULT 'planned',
    added_by   TEXT,
    added_at   TEXT    DEFAULT (datetime('now')),
    UNIQUE (sprint_id, story_id),
    FOREIGN KEY (sprint_id) REFERENCES sprints(id),
    FOREIGN KEY (story_id)  REFERENCES user_stories(id)
);

-- ── Dev Tasks ─────────────────────────────────────────────────────────────────
-- Sub-tasks created by UI-1 or BE-1 under a story.
-- task_code is globally unique: TASK-UI-001 or TASK-API-001.
-- artifact_path points to the generated code file (if any).
CREATE TABLE IF NOT EXISTS dev_tasks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id        INTEGER NOT NULL,
    story_code      TEXT    NOT NULL,
    task_code       TEXT    NOT NULL UNIQUE,           -- TASK-UI-001 or TASK-API-001
    agent           TEXT    NOT NULL,                  -- UI-1 | BE-1
    title           TEXT    NOT NULL,
    artifact_path   TEXT,                              -- path to generated code file
    status          TEXT    DEFAULT 'todo'             -- todo|in_progress|done
                            CHECK (status IN ('todo', 'in_progress', 'done')),
    linear_issue_id TEXT,
    linear_url      TEXT,
    created_at      TEXT    DEFAULT (datetime('now')),
    completed_at    TEXT,
    FOREIGN KEY (story_id) REFERENCES user_stories(id)
);

-- ── Bugs ──────────────────────────────────────────────────────────────────────
-- Bugs raised by QA-1. Parent is a user story.
-- bug_code is globally unique: BUG-{sprint}-{seq:03d}.
-- test_file records which Playwright test file caught the bug.
CREATE TABLE IF NOT EXISTS bugs (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id            INTEGER NOT NULL,
    story_code          TEXT    NOT NULL,
    bug_code            TEXT    NOT NULL UNIQUE,       -- BUG-{sprint}-{seq:03d}
    title               TEXT    NOT NULL,
    description         TEXT    NOT NULL,
    severity            TEXT    NOT NULL               -- P0|P1|P2|P3
                                CHECK (severity IN ('P0', 'P1', 'P2', 'P3')),
    tech_label          TEXT    NOT NULL               -- frontend|backend
                                CHECK (tech_label IN ('frontend', 'backend')),
    steps_to_reproduce  TEXT,
    expected            TEXT,
    actual              TEXT,
    test_file           TEXT,                          -- which Playwright test caught it
    status              TEXT    DEFAULT 'open'         -- open|assigned|fixed|retesting|closed
                                CHECK (status IN ('open', 'assigned', 'fixed', 'retesting', 'closed')),
    assigned_to         TEXT,                          -- UI-1 | BE-1
    raised_by           TEXT    DEFAULT 'QA-1',
    linear_issue_id     TEXT,
    linear_url          TEXT,
    created_at          TEXT    DEFAULT (datetime('now')),
    resolved_at         TEXT,
    FOREIGN KEY (story_id) REFERENCES user_stories(id)
);

-- ── QA Runs ───────────────────────────────────────────────────────────────────
-- One row per QA execution on a story.
-- Tracks test counts, pass rates, accessibility violations, and bugs raised.
CREATE TABLE IF NOT EXISTS qa_runs (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id                INTEGER NOT NULL,
    story_code              TEXT    NOT NULL,
    sprint_id               INTEGER,
    run_number              INTEGER DEFAULT 1,
    ui_tests_total          INTEGER DEFAULT 0,
    ui_tests_passed         INTEGER DEFAULT 0,
    api_tests_total         INTEGER DEFAULT 0,
    api_tests_passed        INTEGER DEFAULT 0,
    accessibility_violations INTEGER DEFAULT 0,
    status                  TEXT    DEFAULT 'running'  -- running|passed|failed
                                    CHECK (status IN ('running', 'passed', 'failed')),
    bugs_raised             INTEGER DEFAULT 0,
    report_path             TEXT,
    run_by                  TEXT    DEFAULT 'QA-1',
    created_at              TEXT    DEFAULT (datetime('now')),
    completed_at            TEXT,
    FOREIGN KEY (story_id)  REFERENCES user_stories(id),
    FOREIGN KEY (sprint_id) REFERENCES sprints(id)
);

-- ── Indexes ───────────────────────────────────────────────────────────────────

-- user_stories
CREATE INDEX IF NOT EXISTS idx_stories_prd_id     ON user_stories(prd_id);
CREATE INDEX IF NOT EXISTS idx_stories_status      ON user_stories(status);
CREATE INDEX IF NOT EXISTS idx_stories_story_code  ON user_stories(story_code);

-- story_acceptance_criteria
CREATE INDEX IF NOT EXISTS idx_ac_story_id    ON story_acceptance_criteria(story_id);
CREATE INDEX IF NOT EXISTS idx_ac_story_code  ON story_acceptance_criteria(story_code);

-- sprint_items
CREATE INDEX IF NOT EXISTS idx_sprint_items_sprint_id  ON sprint_items(sprint_id);
CREATE INDEX IF NOT EXISTS idx_sprint_items_story_id   ON sprint_items(story_id);

-- dev_tasks
CREATE INDEX IF NOT EXISTS idx_dev_tasks_story_id  ON dev_tasks(story_id);
CREATE INDEX IF NOT EXISTS idx_dev_tasks_agent      ON dev_tasks(agent);

-- bugs
CREATE INDEX IF NOT EXISTS idx_bugs_story_id  ON bugs(story_id);
CREATE INDEX IF NOT EXISTS idx_bugs_status    ON bugs(status);
CREATE INDEX IF NOT EXISTS idx_bugs_severity  ON bugs(severity);

-- qa_runs
CREATE INDEX IF NOT EXISTS idx_qa_runs_story_id   ON qa_runs(story_id);
CREATE INDEX IF NOT EXISTS idx_qa_runs_sprint_id  ON qa_runs(sprint_id);
