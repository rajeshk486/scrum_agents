# Scrum Agent Ecosystem

## What This Is
A multi-agent Scrum pipeline that takes a raw PRD all the way to
production-ready code via a structured sprint process.

**Phase 1 (complete):** PRD hardening — SM-1 + PO-1 produce an approved Tech PRD.
**Phase 2 (in progress):** Sprint pipeline — SM-1 + PO-1 generate user stories;
  UI-1, BE-1, QA-1 develop and test in 1-week sprints.

---

## Agents

| Agent | File | Role | Status |
|---|---|---|---|
| SM-1 | `.claude/agents/scrum-master.md` | Pipeline owner, orchestrates everything | ✅ Active |
| PO-1 | `.claude/agents/prd-writer.md` | PRD writing, story generation, bug triage | ✅ Active |
| UI-1 | `.claude/agents/ui-engineer.md` | Next.js/React production code | 🔜 Phase 3 |
| BE-1 | `.claude/agents/backend-engineer.md` | FastAPI/SQLite production code | 🔜 Phase 3 |
| QA-1 | `.claude/agents/qa-engineer.md` | Playwright tests, bug reports, sign-off | 🔜 Phase 4 |

---

## Entry Points

### Process a new PRD (Phase 1)
Drop PRD into `prd/inbox/` then:
```
claude "process the PRD in inbox"
```
SM-1 activates and runs the full hardening pipeline.

### Generate user stories from approved PRD (Phase 2)
```
claude "generate stories for PRD <prd_id>"
```
SM-1 + PO-1 decompose FRs into pointed, Linear-tracked user stories.

---

## Tech Stack (Sprint Pipeline)

| Layer | Tech |
|---|---|
| Backend | FastAPI (async) + SQLAlchemy 2.0 + aiosqlite + Alembic + Pydantic v2 |
| Frontend | Next.js 14 (App Router) + TypeScript + Tailwind + TanStack Query + Zustand |
| QA | Playwright TypeScript + axe-playwright |
| Code output | `artifacts/code/api/` and `artifacts/code/ui/` |

---

## Shared State
All agents use SQLite via `tools/db.py`. Never write raw SQL.
Database: `state/scrum.db`

### PRD pipeline commands
```bash
python tools/db.py dashboard                        # all PRDs
python tools/db.py prd-status <prd_id>              # PRD detail
python tools/db.py list-gaps <prd_id>               # open gaps
python tools/db.py list-sections <prd_id>           # sections
```

### Sprint pipeline commands
```bash
python tools/db.py list-stories <prd_id>            # all stories
python tools/db.py stories-dashboard <prd_id>       # backlog summary
python tools/db.py story-detail <story_code>        # single story
python tools/db.py score-story <story_code>         # auto-score points
python tools/db.py update-story-status <code> <status> <agent>
```

---

## Skills Available

### Common (any agent)
- `/prd-status <prd_id>` — full PRD state
- `/log-event <agent> <action> <prd_id>` — audit trail
- `/transition-state <prd_id> <state> <agent>` — move pipeline

### SM-1 specific
- `/run-pipeline <prd_id>` — full PRD hardening pipeline
- `/generate-stories <prd_id>` — generate user story backlog from approved PRD

### PO-1 specific
- `/write-tech-prd <prd_id>` — write all 10 Tech PRD sections
- `/write-stories <prd_id>` — decompose FRs into user stories (called by SM-1)

---

## Pipeline States (PRD Hardening)
```
uploaded → extracting → writing → reviewing →
gap_resolution → re_reviewing → escalated →
pending_approval → approved | rejected
```

## Story Statuses (Sprint Pipeline)
```
backlog → sprint_planned → in_progress → in_review →
qa_testing → bug_raised → signed_off → done
```

---

## Linear Tag Structure

| Label | Color | Meaning |
|---|---|---|
| `story` | 🔵 blue | User story |
| `bug` | 🔴 red | QA-1 raised defect |
| `task` | ⚫ gray | Sub-task (UI or API) |
| `blocker` | ⬛ dark | Blocking issue |
| `epic` | 🟣 violet | Feature group |
| `frontend` | 🟡 amber | UI-1 work |
| `backend` | 🟢 emerald | BE-1 work |
| `fullstack` | 🔷 cyan | Both agents |
| `qa` | 🩷 pink | QA-1 work |
| `P0-blocker` | 🔴 red-700 | Critical — blocks release |
| `P1-critical` | 🟠 orange | Must fix before dev |
| `P2-normal` | 🟡 yellow | Should fix |
| `P3-nice-to-have` | 🟢 green | Low priority |

---

## PRD Structure (10 sections)
1. Executive Summary
2. Scope
3. Stakeholders & Personas
4. Functional Requirements (FR-001, FR-002…)
5. Non-Functional Requirements
6. Data Requirements
7. Integration Requirements
8. Constraints & Risks
9. Open Questions
10. Revision History

---

## Story Point Scoring (auto by SM-1)
| Signal | Points |
|---|---|
| Per acceptance criterion | +0.5 |
| External integration (Stripe, S3, email…) | +1.0 |
| Auth/security requirement | +1.0 |
| New page/route/dashboard | +1.0 |
| New DB entity/schema change | +1.0 |
| File operations (upload/download/PDF) | +0.5 |
| Complex algorithm (search, recommendations) | +0.5 |

Mapped to Fibonacci (1, 2, 3, 5, 8, 13). Score > 15 → 21pts → human splits.

---

## Gap Severities
- P0 — blocks entire PRD (security, compliance, PII)
- P1 — must fix before dev starts
- P2 — should fix, can parallelize
- P3 — nice to have

---

## Golden Rules (every agent must follow)
1. Run `python tools/db.py prd-status <prd_id>` before any action
2. Log start + end via `python tools/db.py log-event`
3. Never write raw SQL — use tools/db.py commands only
4. Update state after every major action
5. Never approve PRD with open P0 or P1 gaps
6. Never push to main — always use feature branches
