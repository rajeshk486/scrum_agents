---
name: log-event
version: 1.0.0
description: >
  Write an audit event to the DB for any agent action. Call at task start AND end — every time, no exceptions.
tools: Bash
author: scrum-agent-ecosystem
tags: [common, all-agents, audit]
---

# Skill: log-event

## Purpose
Creates an immutable audit trail of every agent action.
Without this, there is no way to replay what happened, debug failures,
or satisfy the revision history in the final Tech PRD.

## Activation
Invoked by: SM-1, PO-1 (all agents — mandatory at task start and end)
Command: /log-event <agent> <action> <prd_id>

## Pre-conditions
- [ ] `state/scrum.db` exists and is initialized
- [ ] `<agent>` is one of: `SM-1`, `PO-1`
- [ ] `<action>` is a descriptive past-tense string (e.g. `started-write-tech-prd`)
- [ ] `<prd_id>` is a valid registered PRD

## Steps
### Step 1 — Orient
Confirm you have all three arguments: agent name, action string, prd_id.
If any argument is missing, stop and report which arg is absent.

### Step 2 — Validate
- Agent must be a known agent identifier — do not invent new names.
- Action string must be descriptive and kebab-case (e.g. `started-run-pipeline`, `completed-write-tech-prd`).
- prd_id must match a PRD registered in the DB.

### Step 3 — Execute
```bash
python tools/db.py log-event <agent> <action> <prd_id>
```

### Step 4 — Verify
Check command exits 0.
If exit code is non-zero, re-run once.
If it fails again, report and halt — do not continue without a working audit trail.

### Step 5 — Log + Transition
This skill IS the log — no secondary logging needed.
No state transition.

## Post-conditions
- [ ] A new row exists in `agent_events` table for this action
- [ ] Row contains: agent, action, prd_id, timestamp

## Error Handling
| Error | Cause | Action |
|---|---|---|
| Exit non-zero | DB locked or missing | Re-run once; halt if still failing |
| "PRD not found" | Invalid prd_id | Stop; verify prd_id with /prd-status |
| Missing argument | Caller error | Stop; report which arg is missing |

## Output Format
```
[log-event] ✓ Logged: <agent> | <action> | prd=<prd_id> | <timestamp>
```

## Known Gaps
| Gap ID | Description | Severity | Status | First Seen |
|---|---|---|---|---|

## Iteration History
| Version | Change | Triggered By | Date |
|---|---|---|---|
| 1.0.0 | Initial | bootstrap | 2026-03-30 |
