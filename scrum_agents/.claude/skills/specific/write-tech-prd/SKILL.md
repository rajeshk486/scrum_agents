---
name: write-tech-prd
version: 1.0.0
description: >
  PO-1 reads extracted PRD text and writes all 10 structured Tech PRD sections to DB and disk. Primary skill for PO-1.
tools: Bash, Read, Write
author: scrum-agent-ecosystem
tags: [specific, PO-1, prd-writing]
---

# Skill: write-tech-prd

## Purpose
Transforms raw extracted PRD text (from `prd_extractions`) into a
structured 10-section Tech PRD. Writes each section to DB, produces
`artifacts/tech-prd/<prd_id>/TechPRD.md`, and hands off to review.
This is PO-1's primary deliverable.

## Activation
Invoked by: PO-1 only
Command: /write-tech-prd <prd_id>

## Pre-conditions
- [ ] `state/scrum.db` exists and is initialized
- [ ] `<prd_id>` is registered and `pipeline_state` is `writing`
- [ ] `prd_extractions` table has raw text for this prd_id
- [ ] `artifacts/tech-prd/<prd_id>/` directory exists or can be created

## Required Sections (must all be written)
| # | Section Name | Notes |
|---|---|---|
| 1 | Executive Summary | Problem, solution, success metrics |
| 2 | Scope | In-scope / out-of-scope boundaries |
| 3 | Stakeholders & Personas | Named roles, goals, pain points |
| 4 | Functional Requirements | FR-001, FR-002… numbered, each with acceptance criteria |
| 5 | Non-Functional Requirements | Performance, availability, security, scalability |
| 6 | Data Requirements | Entities, schemas, retention, PII flags |
| 7 | Integration Requirements | External systems, APIs, contracts |
| 8 | Constraints & Risks | Tech constraints, business risks, mitigations |
| 9 | Open Questions | Unanswered items, owner, due date |
| 10 | Revision History | Date, version, author, summary of change |

## Steps
### Step 1 — Orient
```bash
python tools/db.py prd-status <prd_id>
```
Confirm `pipeline_state` is `writing`. If not → stop and report.

### Step 2 — Validate
```bash
python tools/db.py log-event PO-1 started-write-tech-prd <prd_id>
python tools/db.py get-extraction <prd_id>
```
Read the full raw text output — this is your source material for all 10 sections.
If command exits non-zero (no extraction) → stop; SM-1 must run `store-extraction` first.

### Step 3 — Execute
For each of the 10 sections:
```bash
python tools/db.py write-section <prd_id> <section_number> "<section_content>"
```
- Section 4 (Functional Requirements): number each item FR-001, FR-002, etc.
- Each FR must include: description + acceptance criteria.
- Do not skip sections — all 10 must be written even if source is sparse
  (flag gaps in Section 9 Open Questions).

Then create the artifact:
```bash
mkdir -p artifacts/tech-prd/<prd_id>
```
Write `artifacts/tech-prd/<prd_id>/TechPRD.md` containing all 10 sections
in order, with proper Markdown headings.

### Step 4 — Verify
```bash
python tools/db.py list-sections <prd_id>
```
Confirm exactly 10 sections are present.
Confirm `artifacts/tech-prd/<prd_id>/TechPRD.md` exists and is non-empty.

### Step 5 — Log + Transition
```bash
python tools/db.py log-event PO-1 completed-write-tech-prd <prd_id>
```
Then call `/transition-state <prd_id> reviewing PO-1`.

Update Linear EPIC 2 ticket status to Done via:
```bash
python tools/db.py linear-update <prd_id> EPIC-2 Done
```

## Post-conditions
- [ ] `prd_sections` table has exactly 10 rows for this prd_id
- [ ] `artifacts/tech-prd/<prd_id>/TechPRD.md` exists and contains all 10 sections
- [ ] `pipeline_state` is `reviewing`
- [ ] Linear EPIC 2 ticket is marked Done
- [ ] Two `agent_events` rows exist: `started-write-tech-prd` and `completed-write-tech-prd`

## Error Handling
| Error | Cause | Action |
|---|---|---|
| Wrong pipeline state | Not in `writing` | Stop; report current state |
| Empty prd_extractions | Extraction not run | Stop; notify SM-1 |
| write-section fails | DB error | Re-run that section once; halt if persists |
| Fewer than 10 sections | Missed a section | Identify missing; write it; re-verify |
| Artifact write fails | Permissions or missing dir | Create dir; retry |

## Output Format
```
[write-tech-prd] Starting: PRD <prd_id>
[write-tech-prd] ✓ Section 1/10: Executive Summary
[write-tech-prd] ✓ Section 2/10: Scope
[write-tech-prd] ✓ Section 3/10: Stakeholders & Personas
[write-tech-prd] ✓ Section 4/10: Functional Requirements (FR-001…FR-<n>)
[write-tech-prd] ✓ Section 5/10: Non-Functional Requirements
[write-tech-prd] ✓ Section 6/10: Data Requirements
[write-tech-prd] ✓ Section 7/10: Integration Requirements
[write-tech-prd] ✓ Section 8/10: Constraints & Risks
[write-tech-prd] ✓ Section 9/10: Open Questions
[write-tech-prd] ✓ Section 10/10: Revision History
[write-tech-prd] ✓ Artifact: artifacts/tech-prd/<prd_id>/TechPRD.md
[write-tech-prd] ✓ State: writing → reviewing
[write-tech-prd] ✓ Linear EPIC 2 → Done
[write-tech-prd] Complete.
```

## Known Gaps
| Gap ID | Description | Severity | Status | First Seen |
|---|---|---|---|---|

## Iteration History
| Version | Change | Triggered By | Date |
|---|---|---|---|
| 1.0.0 | Initial | bootstrap | 2026-03-30 |
