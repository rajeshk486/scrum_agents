# Scrum Agents — PRD Hardening Pipeline

A two-agent AI system built on Claude Code that transforms raw Product Requirement Documents (PRDs) into developer-ready Tech PRDs. Built for AI agent learning and interview preparation.

---

## How It Works

Drop a raw PRD file into `prd/inbox/`, then run:

```bash
claude "process the PRD in inbox"
```

Two specialized agents collaborate through a state-machine pipeline to produce a structured, gap-free Tech PRD:

```
uploaded → extracting → writing → reviewing →
gap_resolution → re_reviewing → escalated →
pending_approval → approved | rejected
```

---

## Agents

| Agent | Role |
|-------|------|
| **SM-1** (Scrum Master) | Pipeline owner — orchestrates all steps, reviews for gaps, manages state transitions |
| **PO-1** (Product Owner) | Content writer — reads raw PRD, writes all 10 Tech PRD sections, addresses feedback |

---

## Project Structure

```
scrum_agents/
├── .claude/
│   ├── agents/
│   │   ├── scrum-master.md       # SM-1 agent definition
│   │   └── prd-writer.md         # PO-1 agent definition
│   ├── skills/
│   │   ├── common/               # Shared skills (any agent)
│   │   │   ├── log-event/
│   │   │   ├── prd-status/
│   │   │   └── transition-state/
│   │   └── specific/             # Role-specific skills
│   │       ├── run-pipeline/     # SM-1 only
│   │       └── write-tech-prd/   # PO-1 only
│   └── settings.json
├── db/
│   └── schema.sql                # SQLite schema (13 tables)
├── hooks/
│   ├── session-start/load-context.sh
│   ├── pre-tool-use/validate-state.sh
│   └── post-tool-use/audit-log.sh
├── prd/
│   ├── inbox/                    # Drop raw PRDs here
│   ├── extracted/                # Extracted text
│   ├── tech-prd/                 # Generated Tech PRDs
│   └── approved/                 # Final approved output
├── scripts/
│   └── init_db.py                # Bootstrap database & folders
├── state/
│   └── scrum.db                  # Runtime SQLite database
├── tools/
│   ├── db.py                     # All database operations (CLI)
│   └── prd_reader.py             # File extraction (PDF, DOCX, TXT, MD)
└── artifacts/
    ├── api/                      # Generated API docs
    ├── ui/                       # UI specs
    └── qa/                       # QA test plans
```

---

## Tech PRD Sections

PO-1 writes all 10 sections for every PRD:

1. Executive Summary
2. Scope
3. Stakeholders & Personas
4. Functional Requirements (`FR-001`, `FR-002` ...)
5. Non-Functional Requirements
6. Data Requirements
7. Integration Requirements
8. Constraints & Risks
9. Open Questions
10. Revision History

---

## Gap Severities

| Level | Meaning |
|-------|---------|
| **P0** | Blocks entire PRD — security, compliance, PII issues |
| **P1** | Must fix before dev starts |
| **P2** | Should fix, can parallelize |
| **P3** | Nice to have |

A PRD cannot be approved while any P0 or P1 gap remains open.

---

## Setup

```bash
# 1. Install Python dependencies
pip install pdfplumber python-docx

# 2. Bootstrap database and folders
python scripts/init_db.py

# 3. Configure environment
cp .env.example .env   # add your API keys
```

---

## Database CLI

All state is managed through `tools/db.py` — agents never write raw SQL.

```bash
python tools/db.py dashboard                # view all PRDs
python tools/db.py prd-status <prd_id>     # full detail on one PRD
python tools/db.py list-gaps <prd_id>      # open gaps
python tools/db.py list-sections <prd_id>  # sections written so far
```

---

## Skills Reference

### Common (any agent)
| Skill | Usage |
|-------|-------|
| `/prd-status` | Full PRD state |
| `/log-event` | Write to audit trail |
| `/transition-state` | Move pipeline to next state |

### Agent-Specific
| Skill | Agent |
|-------|-------|
| `/write-tech-prd <prd_id>` | PO-1 only |
| `/run-pipeline <prd_id>` | SM-1 only |

---

## Agent Rules

Every agent must follow these rules on every run:

1. Run `python tools/db.py prd-status <prd_id>` before any action
2. Log start and end via `python tools/db.py log-event`
3. Never write raw SQL — use `tools/db.py` commands only
4. Update pipeline state after every major action
5. Never approve a PRD with open P0 or P1 gaps
