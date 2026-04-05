---
name: write-stories
version: 1.0.0
description: >
  PO-1 reads Functional Requirements from Section 4 of the Tech PRD and
  generates user stories in standard format. Called by SM-1 during the
  generate-stories pipeline. PO-1 determines story count per FR by complexity.
tools: Bash, Read, Write
author: scrum-agent-ecosystem
tags: [specific, PO-1, sprint-pipeline]
---

# Skill: write-stories

## Purpose
Parse every FR in Section 4 and decompose into developer-ready user stories.
Each story follows the standard format: As a [persona], I want [action],
so that [benefit]. All acceptance criteria are stored individually.

## Activation
Invoked by: SM-1 only (during generate-stories)
Command: /write-stories <prd_id>

## Story Decomposition Rules

### How many stories per FR?
- Simple FR (1–3 acceptance criteria, single user action): 1 story
- Medium FR (4–6 ACs, multiple user types or flows): 2 stories
- Complex FR (7+ ACs, multi-step flow, multiple personas): 2–3 stories
- Never create a story larger than what a developer can ship in 1 week

### Story format rules
- `as_a`: Use exact persona names from Section 3 (Customer, Staff, Admin)
  not generic "user"
- `i_want`: Specific action, not abstract feature (e.g. "browse pets by
  category using filters" not "use the catalog")
- `so_that`: Concrete business value (e.g. "I can find a pet that matches my
  lifestyle without scrolling through irrelevant results")
- Each AC must be testable by a QA engineer without asking the author

### tech_label assignment
- `frontend` — FR produces only UI output; no new API or DB needed
  (e.g. display-only pages, client-side filtering of existing data)
- `backend` — FR produces only API/DB work; no new UI needed
  (e.g. background jobs, data migrations, webhook handlers)
- `fullstack` — FR requires both new UI AND new API/DB work (most features)

### Epic mapping (use the PRD's epic structure)
- EPIC 1: Intake/infrastructure stories
- EPIC 2: Core catalog and browsing
- EPIC 3: User accounts and auth
- EPIC 4: Cart, checkout, orders
- EPIC 5: Staff and admin portals
- EPIC 6: Notifications, search, reviews, recommendations

## Steps

### Step 1 — Orient
```bash
python tools/db.py prd-status <prd_id>
python tools/db.py log-event PO-1 started-write-stories <prd_id>
```

### Step 2 — Read Section 4
```bash
python tools/db.py render-section <prd_id> 4
```
Read all FRs. Also read Section 3 for persona names.
```bash
python tools/db.py render-section <prd_id> 3
```

### Step 3 — Write stories for each FR
For each FR, for each story derived from that FR:

```bash
python tools/db.py create-story <prd_id> <fr_ref> "<title>" "<as_a>" \
  "<i_want>" "<so_that>" <epic_num> <tech_label> PO-1
```

Then for each acceptance criterion of that story:
```bash
python tools/db.py add-ac <story_code> "<criterion>"
```

Output after each FR:
`[PO-1] ✓ FR-XXX → <story_code>, <story_code>`

### Step 4 — Verify
```bash
python tools/db.py list-stories <prd_id>
```
Ensure every FR from Section 4 has at least one story.
Every story must have at least 2 acceptance criteria.

### Step 5 — Log completion
```bash
python tools/db.py log-event PO-1 completed-write-stories <prd_id>
```
Notify SM-1: "All FRs processed. N stories created. Ready for scoring."

## Quality Checklist (self-review before signaling SM-1)
- [ ] Every FR has at least 1 story
- [ ] No story is "do everything in FR-XXX" — each story is one deliverable
- [ ] All personas match Section 3 names exactly
- [ ] Each story has ≥2 acceptance criteria
- [ ] tech_label correctly reflects what work is needed
- [ ] epic_num correctly maps the story to the right feature group

## Error Handling
| Error | Action |
|---|---|
| create-story fails | Re-run once; if fails again report to SM-1 |
| FR has no clear user action | Write best-effort story, flag in AC: "NEEDS CLARIFICATION" |
| Persona not in Section 3 | Use "Customer" as default, add note to story AC |
