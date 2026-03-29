# Scrum Agent Ecosystem

## What This Is
PRD Hardening Pipeline — two agents (PO-1 and SM-1) that take
a raw PRD file and harden it into a developer-ready Tech PRD.
Built for: AI agent learning + interview preparation.

---

## Agents
| Agent | File | Role |
|---|---|---|
| SM-1 | `.claude/agents/scrum-master.md` | Pipeline owner, orchestrates everything |
| PO-1 | `.claude/agents/prd-writer.md` | Reads raw PRD, writes structured Tech PRD |

---

## Entry Point
Drop PRD into `prd/inbox/` then:
```
claude "process the PRD in inbox"
```
SM-1 activates, runs the full pipeline.

---

## Shared State
All agents use SQLite via `tools/db.py`
Database: `state/scrum.db`

Key commands:
```bash
python tools/db.py dashboard              # see all PRDs
python tools/db.py prd-status <prd_id>   # one PRD detail
python tools/db.py list-gaps <prd_id>    # open gaps
python tools/db.py list-sections <prd_id># sections written
```

---

## Skills Available
### Common (any agent)
- `/prd-status <prd_id>` — full PRD state
- `/log-event <agent> <action> <prd_id>` — audit trail
- `/transition-state <prd_id> <state> <agent>` — move pipeline

### Specific
- `/write-tech-prd <prd_id>` — PO-1 only
- `/run-pipeline <prd_id>` — SM-1 only

---

## Pipeline States
```
uploaded → extracting → writing → reviewing →
gap_resolution → re_reviewing → escalated →
pending_approval → approved | rejected
```

---

## PRD Structure (10 sections PO-1 must write)
1. Executive Summary
2. Scope
3. Stakeholders & Personas
4. Functional Requirements (FR-001, FR-002...)
5. Non-Functional Requirements
6. Data Requirements
7. Integration Requirements
8. Constraints & Risks
9. Open Questions
10. Revision History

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
4. Update pipeline state after every major action
5. Never approve PRD with open P0 or P1 gaps