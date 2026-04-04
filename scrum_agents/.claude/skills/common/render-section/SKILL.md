---
name: render-section
version: 1.0.0
description: >
  Show a PRD section with all feedback annotations and status. PO-1 MUST call this before revising any section — no blind edits.
tools: Bash, Read
author: scrum-agent-ecosystem
tags: [common, PO-1, review]
---

# Skill: render-section

## Purpose
Prevents PO-1 from revising a section without seeing what feedback
exists against it. Shows current section content side-by-side with
all annotations and their OPEN/ADDRESSED/VERIFIED status.
Blind edits without this context cause revision loop churn.

## Activation
Invoked by: PO-1 (mandatory before any section revision)
Command: /render-section <prd_id> <section_number>

## Pre-conditions
- [ ] `state/scrum.db` exists and is initialized
- [ ] `<prd_id>` is a valid registered PRD
- [ ] `<section_number>` is 1–10
- [ ] Section exists in `prd_sections` table (i.e. was written at least once)

## Steps
### Step 1 — Orient
Confirm section_number is in range 1–10.
If out of range → stop and report valid range.

### Step 2 — Validate
- Confirm the PRD exists via `/prd-status <prd_id>`.
- Confirm section has been written (section_count > 0 for first-pass check).
- If section doesn't exist yet → stop; PO-1 should call `/write-tech-prd` first.

### Step 3 — Execute
```bash
python tools/db.py render-section <prd_id> <section_number>
```

### Step 4 — Verify
Output must contain:
- Section heading and full content
- Feedback block (even if empty — "No feedback yet" is valid)
- Status per feedback item: OPEN / ADDRESSED / VERIFIED

If output is malformed or missing any block → re-run once; report if still broken.

### Step 5 — Log + Transition
Read-only skill — no state transition.
No log-event needed unless section rendering is part of a revision workflow
(in which case the parent skill handles logging).

## Post-conditions
- [ ] PO-1 has read section content before editing
- [ ] PO-1 has read all feedback items and their statuses
- [ ] PO-1 knows which feedback is OPEN and requires action

## Error Handling
| Error | Cause | Action |
|---|---|---|
| Section not found | Not yet written | Stop; run `/write-tech-prd` first |
| prd_id not found | Invalid ID | Stop; verify with `/prd-status` |
| Section number out of range | Caller error | Stop; valid range is 1–10 |
| Malformed output | DB schema mismatch | Re-run once; report if persists |

## Output Format
```
═══════════════════════════════════════
SECTION <n>: <section_name>  (PRD: <prd_id>)
═══════════════════════════════════════
<full section content>

───────────────────────────────────────
FEEDBACK ANNOTATIONS
───────────────────────────────────────
[FB-001] [OPEN]       <feedback text>
[FB-002] [ADDRESSED]  <feedback text>
[FB-003] [VERIFIED]   <feedback text>
───────────────────────────────────────
Open items requiring action: <n>
═══════════════════════════════════════
```

## Known Gaps
| Gap ID | Description | Severity | Status | First Seen |
|---|---|---|---|---|

## Iteration History
| Version | Change | Triggered By | Date |
|---|---|---|---|
| 1.0.0 | Initial | bootstrap | 2026-03-30 |
