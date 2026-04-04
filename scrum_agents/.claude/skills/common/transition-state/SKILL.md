---
name: transition-state
version: 1.0.0
description: >
  Move a PRD to a new pipeline state with guardrail checks. All state changes must go through this skill — never update state directly.
tools: Bash
author: scrum-agent-ecosystem
tags: [common, SM-1, PO-1, pipeline]
---

# Skill: transition-state

## Purpose
Single choke point for all pipeline state changes.
Enforces guardrails (e.g. cannot approve with open P0/P1 gaps),
writes the transition to DB, and logs it to the audit trail.
No agent should ever call `db.py transition` directly — always via this skill.

## Activation
Invoked by: SM-1, PO-1
Command: /transition-state <prd_id> <new_state> <agent>

## Pre-conditions
- [ ] `state/scrum.db` exists and is initialized
- [ ] `<prd_id>` is a valid registered PRD
- [ ] `<new_state>` is one of the valid pipeline states (see below)
- [ ] `/prd-status` has been called this session — agent knows current state

## Valid States
```
uploaded → extracting → writing → reviewing →
gap_resolution → re_reviewing → escalated →
pending_approval → approved | rejected
```

## Steps
### Step 1 — Orient
```bash
python tools/db.py prd-status <prd_id>
```
Note current `pipeline_state` and open gap counts.

### Step 2 — Validate
Run guardrail checks before touching DB:

**Block transition to `approved` if:**
- P0 open gap count > 0
- P1 open gap count > 0

**Block transition to `pending_approval` if:**
- P0 open gap count > 0

**Block any transition if:**
- `new_state` is not in the valid states list
- Agent is not SM-1 or PO-1

If any check fails → print the block reason and exit without writing.

### Step 3 — Execute
```bash
python tools/db.py transition <prd_id> <new_state> <agent>
```

### Step 4 — Verify
Re-run `/prd-status <prd_id>` and confirm `pipeline_state` now equals `<new_state>`.
If state did not change → report failure, do not proceed.

### Step 5 — Log + Transition
```bash
python tools/db.py log-event <agent> transitioned-to-<new_state> <prd_id>
```

## Post-conditions
- [ ] `pipeline_state` in DB equals `<new_state>`
- [ ] A row in `agent_events` records this transition
- [ ] No P0/P1 gaps exist if state is `approved`

## Error Handling
| Error | Cause | Action |
|---|---|---|
| Open P0/P1 → approved | Guardrail violation | Block; list the open gaps |
| Invalid state name | Typo or unknown state | Block; print valid states list |
| DB write fails | DB locked or corrupt | Re-run once; halt if still failing |
| State unchanged after write | DB error | Report; do not continue |

## Output Format
```
[transition-state] ✓ PRD <prd_id>: <old_state> → <new_state>  (by <agent>)
```

On block:
```
[transition-state] ✗ BLOCKED: Cannot transition to <new_state>
  Reason: <guardrail description>
  Open gaps: P0=<n> P1=<n>
```

## Known Gaps
| Gap ID | Description | Severity | Status | First Seen |
|---|---|---|---|---|

## Iteration History
| Version | Change | Triggered By | Date |
|---|---|---|---|
| 1.0.0 | Initial | bootstrap | 2026-03-30 |
