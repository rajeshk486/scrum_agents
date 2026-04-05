# Scrum Agents

A multi-agent AI system, built on Claude Code, that takes a raw Product Requirements Document and drives it through an end-to-end Scrum pipeline — from PRD hardening, to backlog generation, to engineering delivery and QA sign-off.

The system replaces the human Scrum Master, Product Owner, and (in later phases) the engineering pod, with specialized Claude agents that share state through a SQLite database and a Linear workspace.

---

## Table of Contents

1. [Architecture at a Glance](#architecture-at-a-glance)
2. [Agents](#agents)
3. [Pipeline Phases](#pipeline-phases)
4. [Quick Start](#quick-start)
5. [Skills Reference](#skills-reference)
6. [Database & State](#database--state)
7. [Linear Integration](#linear-integration)
8. [Story Point Scoring](#story-point-scoring)
9. [Gap Severities](#gap-severities)
10. [Golden Rules](#golden-rules)
11. [Project Structure](#project-structure)
12. [Diagrams](#diagrams)

---

## Architecture at a Glance

```
User drops PRD  →  SM-1 (Scrum Master)  ⇄  PO-1 (Product Owner)  →  Approved Tech PRD
                            ↓
                     /generate-stories
                            ↓
                  Sprint Backlog (Linear)
                            ↓
        UI-1 / BE-1 build  →  QA-1 tests  →  Signed-off story
```

- **SM-1** owns the pipeline end-to-end — orchestration, review, gap-raising, approval gates, Linear sync.
- **PO-1** owns all written content — 10 Tech PRD sections, gap revisions, user-story decomposition.
- **UI-1 / BE-1 / QA-1** (planned) deliver production code and tests against the approved backlog.

All agents share a single SQLite database (`state/scrum.db`) and never write raw SQL — they interact exclusively through `tools/db.py` and `tools/linear.py`.

---

## Agents

| Agent | Role | Status | Stack |
|-------|------|--------|-------|
| **SM-1** | Scrum Master — pipeline owner, orchestrator, gap reviewer, approval guard | ✅ Active | `.claude/agents/scrum-master.md` |
| **PO-1** | Product Owner — PRD author, story writer, bug triage | ✅ Active | `.claude/agents/prd-writer.md` |
| **UI-1** | UI Engineer — Next.js 14 + TypeScript + Tailwind + TanStack Query | 🔜 Phase 3 | `.claude/agents/ui-engineer.md` |
| **BE-1** | Backend Engineer — FastAPI + SQLAlchemy 2.0 + Alembic + Pydantic v2 | 🔜 Phase 3 | `.claude/agents/backend-engineer.md` |
| **QA-1** | QA Engineer — Playwright + axe-playwright, E2E & accessibility | 🔜 Phase 4 | `.claude/agents/qa-engineer.md` |

---

## Pipeline Phases

### Phase 1 — PRD Hardening

```
uploaded → extracting → writing → reviewing →
gap_resolution → re_reviewing → pending_approval →
approved | rejected | escalated
```

| Stage | Owner | What Happens |
|-------|-------|--------------|
| **uploaded / extracting** | SM-1 | Registers PRD, parses file (PDF / DOCX / MD), stores raw text |
| **writing** | PO-1 | Writes all 10 Tech PRD sections from source material |
| **reviewing** | SM-1 | Inspects each section, raises gaps (P0/P1/P2/P3) |
| **gap_resolution** | PO-1 | Addresses every OPEN gap (max 3 loops) |
| **re_reviewing** | SM-1 | Re-checks fixes, closes gaps |
| **pending_approval** | SM-1 | Guards: no approval with any open P0 or P1 gap |
| **approved** | SM-1 | Tech PRD locked; backlog unlocks |

### Phase 2 — Sprint Pipeline

```
backlog → sprint_planned → in_progress → in_review →
qa_testing → bug_raised → signed_off → done
```

| Stage | Owner | What Happens |
|-------|-------|--------------|
| **backlog** | PO-1 | Decomposes each FR into 1–3 user stories with acceptance criteria |
| **sprint_planned** | SM-1 | Auto-scores stories, flags 21-pt outliers, syncs to Linear |
| **in_progress** | UI-1 / BE-1 | Build against the approved contract |
| **in_review** | peer / SM-1 | Code review and merge |
| **qa_testing** | QA-1 | E2E + accessibility audit |
| **bug_raised** | QA-1 → PO-1 | Defects filed in Linear, routed for fix |
| **signed_off / done** | QA-1 | Story approved, artifact published |

---

## Quick Start

### 1. Install

```bash
pip install pdfplumber python-docx
python scripts/init_db.py        # bootstrap database & folders
cp .env.example .env             # add LINEAR_API_KEY, LINEAR_TEAM_ID
```

### 2. Process a PRD (Phase 1)

Drop the raw PRD into `prd/inbox/`, then:

```bash
claude "process the PRD in inbox"
```

SM-1 activates, runs the full hardening pipeline, and delegates writing to PO-1.

### 3. Generate the Sprint Backlog (Phase 2)

Once a PRD is approved:

```bash
claude "generate stories for PRD <prd_id>"
```

SM-1 + PO-1 decompose FRs into pointed, Linear-tracked user stories.

---

## Skills Reference

### Common (any agent)

| Skill | Usage |
|-------|-------|
| `/prd-status <prd_id>` | Full PRD state + gap & section counts |
| `/log-event <agent> <action> <prd_id>` | Write to audit trail |
| `/transition-state <prd_id> <state> <agent>` | Advance pipeline |
| `/render-section <prd_id> <n>` | Read a section before editing |

### SM-1 (Scrum Master)

| Skill | Purpose |
|-------|---------|
| `/run-pipeline <prd_id>` | Full PRD hardening pipeline |
| `/generate-stories <prd_id>` | Generate user-story backlog from approved PRD |

### PO-1 (Product Owner)

| Skill | Purpose |
|-------|---------|
| `/write-tech-prd <prd_id>` | Write all 10 Tech PRD sections |
| `/write-stories <prd_id>` | Decompose FRs into stories (delegated by SM-1) |

---

## Database & State

All state lives in `state/scrum.db`. Agents interact through `tools/db.py` CLI only.

```bash
# PRD pipeline
python tools/db.py dashboard                 # all PRDs at a glance
python tools/db.py prd-status <prd_id>       # single PRD detail
python tools/db.py list-gaps <prd_id> open   # open gaps only
python tools/db.py list-sections <prd_id>    # 10 sections status

# Sprint pipeline
python tools/db.py list-stories <prd_id>         # full backlog
python tools/db.py stories-dashboard <prd_id>    # backlog summary
python tools/db.py story-detail <story_code>     # single story
python tools/db.py score-story <story_code>      # auto-score points
python tools/db.py update-story-status <code> <status> <agent>
```

---

## Linear Integration

Every PRD gets a Linear project with 6 epics on registration. Stories, gaps, and bugs are synced automatically.

| Label | Meaning |
|-------|---------|
| `story` · `bug` · `task` · `blocker` · `epic` | Issue type |
| `frontend` · `backend` · `fullstack` · `qa` | Tech lane |
| `P0-blocker` · `P1-critical` · `P2-normal` · `P3-nice-to-have` | Priority |

Linear API failures are **non-blocking** — SM-1 logs a warning and continues the pipeline.

---

## Story Point Scoring

Automatic scoring performed by SM-1:

| Signal | Points |
|--------|--------|
| Per acceptance criterion | +0.5 |
| External integration (Stripe, S3, email) | +1.0 |
| Auth / security requirement | +1.0 |
| New page / route / dashboard | +1.0 |
| New DB entity / schema change | +1.0 |
| File operations (upload, PDF) | +0.5 |
| Complex algorithm (search, recommendation) | +0.5 |

Mapped to Fibonacci: **1, 2, 3, 5, 8, 13**. Raw score > 15 ⇒ 21 pts ⇒ human splits before sprint planning.

---

## Gap Severities

| Level | Meaning |
|-------|---------|
| **P0** | Blocks the entire PRD — security, compliance, PII |
| **P1** | Must fix before dev starts |
| **P2** | Should fix, can parallelize |
| **P3** | Nice to have |

A PRD **cannot be approved** while any P0 or P1 gap is open.

---

## Golden Rules

Every agent, every run, no exceptions:

1. Run `python tools/db.py prd-status <prd_id>` before any action.
2. Log start **and** end via `python tools/db.py log-event`.
3. Never write raw SQL — `tools/db.py` commands only.
4. Update pipeline state after every major action.
5. Never approve a PRD with any open P0 or P1 gap.
6. Never push to `main` — always use feature branches.
7. Revision loop capped at 3 — escalate on the 4th.

---

## Project Structure

```
scrum_agents/
├── .claude/
│   ├── agents/              # SM-1, PO-1 (+ future UI-1, BE-1, QA-1)
│   ├── skills/
│   │   ├── common/          # prd-status, log-event, transition-state, render-section
│   │   ├── specific/        # run-pipeline, generate-stories, write-tech-prd, write-stories
│   │   └── draw-io/         # diagram authoring skill
│   └── settings.json
├── artifacts/
│   ├── tech-prd/            # Generated Tech PRDs
│   └── code/                # api/ · ui/ · qa/  (Phase 3-4)
├── db/schema.sql            # 13-table SQLite schema
├── docs/diagrams/           # draw.io architecture diagrams
├── hooks/                   # session-start / pre-tool / post-tool hooks
├── prd/
│   ├── inbox/               # Drop raw PRDs here
│   └── approved/            # Final approved output
├── scripts/init_db.py       # Bootstrap database & folders
├── state/scrum.db           # Runtime SQLite database
├── tools/
│   ├── db.py                # All database operations
│   ├── linear.py            # Linear API client
│   └── prd_reader.py        # File extraction
└── CLAUDE.md                # Canonical agent instructions
```

---

## Diagrams

Architecture and agent-flow diagrams live in [`docs/diagrams/`](docs/diagrams/) as `.drawio` files (open with [draw.io](https://app.diagrams.net) or the VS Code extension).

| Diagram | Purpose |
|---------|---------|
| [`00-overall-pipeline.drawio`](docs/diagrams/00-overall-pipeline.drawio) | End-to-end Phase 1 + Phase 2 state machine |
| [`01-sm1-scrum-master.drawio`](docs/diagrams/01-sm1-scrum-master.drawio) | SM-1 skills + activity flow |
| [`02-po1-product-owner.drawio`](docs/diagrams/02-po1-product-owner.drawio) | PO-1 skills + activity flow |
| [`03-ui1-ui-engineer.drawio`](docs/diagrams/03-ui1-ui-engineer.drawio) | UI-1 planned flow (Phase 3) |
| [`04-be1-backend-engineer.drawio`](docs/diagrams/04-be1-backend-engineer.drawio) | BE-1 planned flow (Phase 3) |
| [`05-qa1-qa-engineer.drawio`](docs/diagrams/05-qa1-qa-engineer.drawio) | QA-1 planned flow (Phase 4) |

To render as PNG:

```bash
bash ~/.claude/skills/draw-io/scripts/convert-drawio-to-png.sh docs/diagrams/00-overall-pipeline.drawio
```

---

## License

Internal / educational project. See repository root.
