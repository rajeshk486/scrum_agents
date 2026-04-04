---
name: run-pipeline
version: 1.0.0
description: >
  SM-1's master orchestration skill. Runs the full PRD Hardening Pipeline from
  inbox file to approved Tech PRD. Handles registration, extraction, PO-1 delegation,
  review, gap resolution loops (max 3), Linear tracking, and final approval gate.
tools: Bash, Read, Write
author: scrum-agent-ecosystem
tags: [specific, SM-1, orchestration]
---

# Skill: run-pipeline

## Purpose
Single entry point for SM-1 to drive a PRD from `prd/inbox/` all the way
to `approved`. Enforces all guardrails, manages the revision loop counter,
delegates to PO-1 at the right moments, and keeps Linear in sync.

## Activation
Invoked by: SM-1 only
Trigger: User says "process the PRD in inbox" or calls `/run-pipeline`
Command: /run-pipeline [prd_id]  (if prd_id omitted, pick the newest file in prd/inbox/)

## Pre-conditions
- [ ] `state/scrum.db` exists (run `python tools/db.py init` if not)
- [ ] At least one file exists in `prd/inbox/`
- [ ] `tools/db.py` is executable
- [ ] `.env` is present with `LINEAR_API_KEY` and `LINEAR_TEAM_ID`

## Pipeline Stages & Steps

---

### STAGE 1 — Intake & Registration

**Step 1.1 — Discover inbox file**
```bash
ls prd/inbox/
```
Pick the target file. If multiple files, process the newest. Report which file is being processed.

**Step 1.2 — Initialize DB if needed**
```bash
python tools/db.py dashboard
# If "No PRDs yet" — DB is empty but initialized. Proceed.
# If DB missing error → python tools/db.py init
```

**Step 1.3 — Register PRD**
```bash
python tools/db.py register-prd <file_name> prd/inbox/<file_name> SM-1
# Captures: prd_id, file format, checksum, word count
# Sets pipeline_state = uploaded
```
Note the returned `prd_id` — all subsequent commands use it.

**Step 1.4 — Log start**
```bash
python tools/db.py log-event SM-1 started-run-pipeline <prd_id>
```

**Step 1.5 — Linear setup** *(Non-blocking — warn and continue if API fails)*
```bash
python tools/linear.py setup <prd_id>
# Creates: 1 Linear project + 6 EPICs
# Stores all Linear IDs in DB
# EPIC 1 = Intake & Extraction → status: In Progress
```

---

### STAGE 2 — Extraction

**Step 2.1 — Log + transition**
```bash
python tools/db.py log-event SM-1 started-extraction <prd_id>
python tools/db.py transition <prd_id> extracting SM-1
```

**Step 2.2 — Extract raw text**
```bash
python tools/db.py store-extraction <prd_id> prd/inbox/<file_name>
python tools/linear.py ticket <prd_id> 1 "EXTRACT: raw text stored" "Source: prd/inbox/<file_name>"
```
This reads the inbox file, counts words, and writes to `prd_extractions` in one command.

**Step 2.3 — Validate extraction**
```bash
python tools/db.py prd-status <prd_id>
```
If word count is 0 or extraction empty → STOP. Log error. Do not proceed to writing.

**Step 2.4 — Transition + Linear**
```bash
python tools/db.py transition <prd_id> writing SM-1
python tools/db.py log-event SM-1 completed-extraction <prd_id>
python tools/linear.py update <prd_id> 1 Done
python tools/linear.py update <prd_id> 2 InProgress
```

---

### STAGE 3 — PRD Writing (delegate to PO-1)

**Step 3.1 — Signal PO-1**
Output: `[SM-1] → Delegating to PO-1: /write-tech-prd <prd_id>`

PO-1 must:
- Write all 10 sections via `upsert-section`
- Create `artifacts/tech-prd/<prd_id>/TechPRD.md`
- Transition state to `reviewing`

**Step 3.2 — Wait and verify**
After PO-1 signals completion:
```bash
python tools/db.py prd-status <prd_id>
python tools/db.py list-sections <prd_id>
```
- Confirm `pipeline_state = reviewing`
- Confirm `sections: 10/10`
- If not → signal PO-1 to complete missing sections before proceeding

**Step 3.3 — Linear update**
```bash
python tools/linear.py update <prd_id> 2 Done
python tools/linear.py update <prd_id> 3 InProgress
python tools/linear.py update <prd_id> 4 InProgress
```

---

### STAGE 4 — Review

**Step 4.1 — Log start**
```bash
python tools/db.py log-event SM-1 started-review <prd_id>
```

**Step 4.2 — Review each section**
For each of the 10 sections:
```bash
python tools/db.py render-section <prd_id> <n>
```

Apply review checklist:
- [ ] Section content is specific enough for a developer to act on
- [ ] Every FR has numbered ID and acceptance criteria
- [ ] NFRs have measurable targets (no vague terms)
- [ ] Data entities are named with schema-level detail
- [ ] Integration contracts specify protocol + payload shape
- [ ] Each risk has likelihood + impact + mitigation
- [ ] Open questions have owner + due date

For each deficiency found:
```bash
python tools/db.py raise-gap <prd_id> <section_num> "<title>" "<description>" <severity> <category>
python tools/db.py add-feedback <gap_code> <section_num> "<feedback_text>" "<expected_outcome>" <loop>
python tools/linear.py gap-ticket <prd_id> <gap_code>
```

**Step 4.3 — Triage gaps**
```bash
python tools/db.py list-gaps <prd_id> open
```

- Any P0 or P1 gaps → transition to `gap_resolution`
- P2/P3 only → still go to `gap_resolution` (address while possible)
- Zero gaps → skip to `pending_approval`

**Step 4.4 — Transition**
```bash
# If gaps found:
python tools/db.py transition <prd_id> gap_resolution SM-1
python tools/db.py log-event SM-1 completed-review-with-gaps <prd_id>

# If no gaps:
python tools/db.py transition <prd_id> pending_approval SM-1
python tools/db.py log-event SM-1 completed-review-clean <prd_id>
```

---

### STAGE 5 — Gap Resolution Loop (max 3)

**Step 5.1 — Start revision loop**
```bash
python tools/db.py start-revision <prd_id> SM-1
# If this returns ESCALATION error → pipeline_state = escalated → STOP
```

**Step 5.2 — Signal PO-1 to address gaps**
Output all open gaps:
```bash
python tools/db.py list-gaps <prd_id> open
```
Signal PO-1: "Address all OPEN gaps listed above. Loop <n>/3."

PO-1 must:
- Render each affected section
- Revise content
- Call `address-feedback` for each gap
- Transition to `re_reviewing`

**Step 5.3 — Re-review**
```bash
python tools/db.py transition <prd_id> re_reviewing SM-1
python tools/db.py log-event SM-1 started-re-review <prd_id>
```

Re-run checklist on affected sections only. For each resolved gap:
```bash
python tools/db.py verify-feedback <gap_code> SM-1
python tools/db.py resolve-gap <gap_code> "<resolution_notes>" SM-1
```

**Step 5.4 — Check remaining gaps**
```bash
python tools/db.py list-gaps <prd_id> open P0
python tools/db.py list-gaps <prd_id> open P1
```

- Zero P0/P1 open → transition to `pending_approval`
- Open gaps remain → return to Step 5.1 (next loop)
- Loop > 3 → already escalated by `start-revision`

**Step 5.5 — Linear sync**
```bash
python tools/linear.py update <prd_id> 5 InProgress
# Per resolved gap:
python tools/linear.py close-gap-ticket <gap_code>
```

---

### STAGE 6 — Final Approval

**Step 6.1 — Pre-approval guard**
```bash
python tools/db.py list-gaps <prd_id> open P0
python tools/db.py list-gaps <prd_id> open P1
```
If ANY P0 or P1 open → BLOCK. Print:
```
[SM-1] ✗ BLOCKED: Cannot approve. Open P0/P1 gaps must be resolved first.
```
Do not proceed until clear.

**Step 6.2 — Approve**
```bash
python tools/db.py transition <prd_id> approved SM-1
python tools/db.py log-event SM-1 prd-approved <prd_id>
```

**Step 6.3 — Linear close**
```bash
python tools/linear.py update <prd_id> 4 Done
python tools/linear.py update <prd_id> 5 Done
python tools/linear.py update <prd_id> 6 Done
python tools/linear.py close-project <prd_id>
```

**Step 6.4 — Final output**
```bash
python tools/db.py prd-status <prd_id>
python tools/db.py list-sections <prd_id>
```
Confirm artifact exists: `artifacts/tech-prd/<prd_id>/TechPRD.md`

---

## Escalation Handling

| Trigger | Action |
|---|---|
| `start-revision` exits with ESCALATION | State = `escalated`. Stop. Notify user with full gap list. |
| PO-1 unable to resolve a gap | Raise gap severity to P0, flag for human review, escalate |
| DB command fails twice | Stop entire pipeline. Report error. Wait for user intervention. |
| Linear API fails | Log `[SM-1] ⚠ Linear sync failed — continuing pipeline` and proceed |
| Inbox is empty | Stop. Output: `[SM-1] ✗ No files found in prd/inbox/` |

## Output Format (full pipeline)
```
[SM-1] Starting pipeline: prd/inbox/<file_name>
[SM-1] ✓ Stage 1: Registered PRD <prd_id>
[SM-1] ✓ Linear: Project + 6 EPICs created
[SM-1] ✓ Stage 2: Extracted <n> words
[SM-1] → Stage 3: Delegating to PO-1 (/write-tech-prd <prd_id>)
[PO-1] ✓ Section 1/10: Executive Summary
...
[PO-1] ✓ Section 10/10: Revision History
[PO-1] ✓ Artifact written. State: reviewing.
[SM-1] ✓ Stage 3: 10/10 sections received
[SM-1] ✓ Stage 4: Review complete — <n> gaps raised (P0:<n> P1:<n> P2:<n> P3:<n>)
[SM-1] ✓ Stage 5: Loop 1/3 — PO-1 addressing gaps
[PO-1] ✓ <n> gaps addressed. State: re_reviewing.
[SM-1] ✓ Stage 5: Re-review — all gaps resolved
[SM-1] ✓ Stage 6: PRD <prd_id> APPROVED
[SM-1] ✓ Linear project closed
[SM-1] Pipeline complete. Artifact: artifacts/tech-prd/<prd_id>/TechPRD.md
```

## Post-conditions
- [ ] `pipeline_state = approved`
- [ ] `prd_sections` has exactly 10 rows
- [ ] Zero open P0 or P1 gaps
- [ ] `artifacts/tech-prd/<prd_id>/TechPRD.md` exists and is non-empty
- [ ] Linear project is closed with all 6 EPICs Done
- [ ] `agent_events` has full audit trail from start to approval

## Known Gaps
| Gap ID | Description | Severity | Status | First Seen |
|---|---|---|---|---|
| GAP-SK-001 | `tools/linear.py` not yet built — linear-* steps will fail | P1 | Resolved | 2026-04-04 |

## Iteration History
| Version | Change | Triggered By | Date |
|---|---|---|---|
| 1.0.0 | Initial | bootstrap | 2026-04-04 |
