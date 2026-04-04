---
name: prd-status
version: 1.0.0
description: >
  Show full PRD state: pipeline stage, gap counts (P0–P3), section count, revision loop. Always first step before any agent action.
tools: Bash, Read
author: scrum-agent-ecosystem
tags: [common, all-agents, observability]
---

# Skill: prd-status

## Purpose
Gives any agent a complete snapshot of a PRD before touching it.
Prevents acting on stale assumptions about pipeline state, gap counts,
or how many sections have been written.

## Activation
Invoked by: SM-1, PO-1 (all agents — mandatory first step)
Command: /prd-status <prd_id>

## Pre-conditions
- [ ] `state/scrum.db` exists and is initialized
- [ ] `<prd_id>` is a valid integer or string registered in the DB
- [ ] `tools/db.py` is executable

## Steps
### Step 1 — Orient
```bash
python tools/db.py prd-status <prd_id>
```
Read the full output before doing anything else.

### Step 2 — Validate
- If the command returns "PRD not found" → stop, report unknown prd_id.
- If DB file is missing → stop, instruct user to run `python tools/db.py init`.

### Step 3 — Execute
Run the command and capture:
- `pipeline_state` — current stage
- Gap counts: P0, P1, P2, P3 open
- `section_count` — sections written so far (0–10)
- `revision_loop` — how many review cycles have occurred

### Step 4 — Verify
Confirm output contains all four data points.
If any field is missing, re-run once; if still missing, report DB corruption.

### Step 5 — Log + Transition
This skill is read-only — no state transition.
No log-event needed for a status check.

## Post-conditions
- [ ] Agent has current `pipeline_state` in working memory
- [ ] Agent has gap counts P0/P1/P2/P3 in working memory
- [ ] Agent has `section_count` and `revision_loop` in working memory

## Error Handling
| Error | Cause | Action |
|---|---|---|
| "PRD not found" | Invalid prd_id | Stop; ask user to verify prd_id |
| DB not found | state/scrum.db missing | Stop; run `python tools/db.py init` |
| Command exits non-zero | DB corruption | Report; do not proceed |

## Output Format
```
═══════════════════════════════════════
PRD STATUS: <prd_id>
═══════════════════════════════════════
Pipeline State : <state>
Revision Loop  : <n> / 3
Sections Done  : <n> / 10
───────────────────────────────────────
Gaps Open      : P0=<n>  P1=<n>  P2=<n>  P3=<n>
═══════════════════════════════════════
```

## Known Gaps
| Gap ID | Description | Severity | Status | First Seen |
|---|---|---|---|---|

## Iteration History
| Version | Change | Triggered By | Date |
|---|---|---|---|
| 1.0.0 | Initial | bootstrap | 2026-03-30 |
