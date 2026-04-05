---
name: generate-stories
version: 1.0.0
description: >
  SM-1 orchestrates user story generation from an approved Tech PRD.
  Delegates story writing to PO-1, auto-scores complexity, sets up Linear
  labels, and creates Linear issues for all stories. Entry point for the
  sprint pipeline.
tools: Bash, Read, Write
author: scrum-agent-ecosystem
tags: [specific, SM-1, sprint-pipeline]
---

# Skill: generate-stories

## Purpose
Transforms an approved Tech PRD's Functional Requirements (Section 4)
into a fully-formed, pointed, and Linear-tracked user story backlog.
This is SM-1's entry point for the sprint pipeline after PRD approval.

## Activation
Invoked by: SM-1 only
Command: /generate-stories <prd_id>
Pre-condition: PRD must be in `approved` state

## Steps

### Step 1 — Verify PRD is approved
```bash
python tools/db.py prd-status <prd_id>
python tools/db.py log-event SM-1 started-generate-stories <prd_id>
```
Confirm pipeline_state = approved. If not → stop and report.
Read Section 4 to understand all FRs:
```bash
python tools/db.py render-section <prd_id> 4
```

### Step 2 — Setup Linear labels (idempotent)
```bash
python tools/linear.py setup-labels <prd_id>
```
Creates all standard labels: story, bug, task, blocker, epic,
frontend, backend, fullstack, qa, P0-blocker through P3-nice-to-have.
Non-blocking on failure.

### Step 3 — Delegate to PO-1
Output: `[SM-1] → Delegating to PO-1: /write-stories <prd_id>`

PO-1 must:
- Parse each FR from Section 4
- Generate 1–3 user stories per FR using format: As a... I want... So that...
- Store each story via `python tools/db.py create-story ...`
- Store all acceptance criteria via `python tools/db.py add-ac ...`
- Signal SM-1 when all FRs are processed

### Step 4 — Score all stories
After PO-1 signals done, score every story:
```bash
python tools/db.py list-stories <prd_id>
# For each story_code:
python tools/db.py score-story <story_code>
```
If any story scores 21 pts (needs splitting):
- Flag it in output: `[SM-1] ⚠  {story_code} needs splitting — 21pts`
- Ask user to review before proceeding (human-in-loop gate)

### Step 5 — Create Linear issues
For each story (after scoring):
```bash
python tools/linear.py create-story <prd_id> <story_code>
```
Each story gets:
- Parent: the correct Epic in Linear
- Labels: story + tech_label (frontend/backend/fullstack)
- Status: Backlog
- Story points: auto-scored value

### Step 6 — Log completion + dashboard
```bash
python tools/db.py log-event SM-1 completed-generate-stories <prd_id>
python tools/db.py stories-dashboard <prd_id>
```

## Output Format
```
[SM-1] Starting story generation: PRD <prd_id>
[SM-1] ✓ Linear labels ready (13 labels)
[SM-1] → Delegating to PO-1: /write-stories <prd_id>
[PO-1] ✓ FR-001 → US-X-001, US-X-002
[PO-1] ✓ FR-002 → US-X-003
...
[PO-1] ✓ All FRs processed. N stories created.
[SM-1] ✓ Scoring stories...
[SM-1] ✓ US-X-001 → 5pts (frontend)
[SM-1] ✓ US-X-002 → 3pts (backend)
...
[SM-1] ✓ Linear issues created for N stories
[SM-1] ✓ Story generation complete.
  Total: N stories | M points
  Frontend: X | Backend: Y | Fullstack: Z
```

## Post-conditions
- [ ] user_stories table has 1+ rows for this prd_id
- [ ] Every story has ≥1 acceptance criterion
- [ ] Every story has story_points > 0
- [ ] All stories have Linear issues created
- [ ] Linear labels setup complete
- [ ] agent_events: started + completed logged
