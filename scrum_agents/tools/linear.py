#!/usr/bin/env python3
"""
tools/linear.py — CLI wrapper for Linear integration in the PRD pipeline.

All commands are non-blocking on Linear failure: they warn and exit 0
so the pipeline can continue even if Linear is unreachable.

Usage: python tools/linear.py <command> [args]

Commands:
  setup           <prd_id>                         Create project + 6 EPICs
  ticket          <prd_id> <epic_num> <title> [desc] Create child ticket under epic
  update          <prd_id> <epic_num> <status>     Update EPIC status
  gap-ticket      <prd_id> <gap_code>              Create FIX-XXX ticket for a gap
  close-gap-ticket <gap_code>                      Mark gap ticket Done
  close-project   <prd_id>                         Mark project completed + all EPICs Done
  status          <prd_id>                         Show all Linear IDs for a PRD
"""

import sys
import os
import sqlite3
import json

# Make sure we can import linear_client from the same directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from linear_client import LinearClient, LinearError

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH  = os.path.join(BASE_DIR, "state", "scrum.db")


# ── DB helpers ───────────────────────────────────────────────────────────────

def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _store(prd_id: int, resource_type: str, resource_key: str,
           linear_id: str, linear_url: str = ""):
    """Upsert a linear_tracking row."""
    conn = _conn()
    conn.execute(
        """INSERT INTO linear_tracking
               (prd_id, resource_type, resource_key, linear_id, linear_url)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(prd_id, resource_key)
           DO UPDATE SET linear_id=excluded.linear_id,
                         linear_url=excluded.linear_url""",
        (prd_id, resource_type, resource_key, linear_id, linear_url)
    )
    conn.commit()
    conn.close()


def _get(prd_id: int, resource_key: str) -> dict | None:
    conn = _conn()
    row = conn.execute(
        "SELECT * FROM linear_tracking WHERE prd_id=? AND resource_key=?",
        (prd_id, resource_key)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def _get_by_key(resource_key: str) -> dict | None:
    """Lookup by resource_key alone (for gap_code lookups across all PRDs)."""
    conn = _conn()
    row = conn.execute(
        "SELECT * FROM linear_tracking WHERE resource_key=?",
        (resource_key,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def _get_prd(prd_id: int) -> dict | None:
    conn = _conn()
    row = conn.execute(
        "SELECT * FROM prd_documents WHERE id=?", (prd_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def _get_gap(gap_code: str, prd_id: int | None = None) -> dict | None:
    conn = _conn()
    if prd_id is not None:
        row = conn.execute(
            "SELECT * FROM prd_gaps WHERE gap_code=? AND prd_id=?",
            (gap_code, prd_id)
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM prd_gaps WHERE gap_code=?", (gap_code,)
        ).fetchone()
    conn.close()
    return dict(row) if row else None


def _update_gap_linear(gap_code: str, linear_id: str):
    conn = _conn()
    conn.execute(
        "UPDATE prd_gaps SET linear_issue_id=? WHERE gap_code=?",
        (linear_id, gap_code)
    )
    conn.commit()
    conn.close()


def _soft_fail(msg: str):
    """Print warning and exit 0 — Linear failure never blocks pipeline."""
    print(f"[linear] ⚠  {msg} (non-blocking — pipeline continues)")
    sys.exit(0)


# ── Commands ─────────────────────────────────────────────────────────────────

def cmd_setup(prd_id: int):
    """
    Create 1 Linear project + 6 EPICs for a PRD.
    Fully idempotent: skips any resource that already exists in linear_tracking.
    Safe to re-run after partial failure.
    """
    prd = _get_prd(prd_id)
    if not prd:
        _soft_fail(f"PRD {prd_id} not found in DB")
        return

    try:
        client = LinearClient()

        # Create project (skip if already exists)
        project_rec = _get(prd_id, "project")
        if project_rec:
            print(f"[linear] ✓ Project already exists: {project_rec['linear_url']}")
            project_id = project_rec["linear_id"]
        else:
            project = client.create_project(prd_id, prd["file_name"])
            _store(prd_id, "project", "project", project["id"], project["url"])
            print(f"[linear] ✓ Project created: {project['name']}")
            print(f"[linear]   URL: {project['url']}")
            project_id = project["id"]

        # Create 6 EPICs (skip each if already exists)
        for epic_num in range(1, 7):
            epic_rec = _get(prd_id, f"epic-{epic_num}")
            if epic_rec:
                print(f"[linear] ✓ EPIC {epic_num}/6 already exists")
                continue
            epic = client.create_epic(project_id, epic_num)
            _store(prd_id, "epic", f"epic-{epic_num}", epic["id"], epic["url"])
            print(f"[linear] ✓ EPIC {epic_num}/6 created: {epic['title']}")

        print(f"[linear] ✓ Setup complete — project + 6 EPICs ready")

    except LinearError as e:
        _soft_fail(f"setup failed: {e}")


def cmd_ticket(prd_id: int, epic_num: int, title: str, description: str = ""):
    """Create a child ticket under an EPIC."""
    project_rec = _get(prd_id, "project")
    epic_rec    = _get(prd_id, f"epic-{epic_num}")

    if not project_rec or not epic_rec:
        _soft_fail(f"PRD {prd_id} project or EPIC {epic_num} not found — run setup first")
        return

    try:
        client  = LinearClient()
        ticket  = client.create_ticket(
            epic_rec["linear_id"], project_rec["linear_id"], title, description
        )
        # Store ticket keyed by title (truncated) for reference
        key = f"ticket-{epic_num}-{title[:30].replace(' ', '_').lower()}"
        _store(prd_id, "ticket", key, ticket["id"], ticket["url"])
        print(f"[linear] ✓ Ticket created: [{title}]  {ticket['url']}")

    except LinearError as e:
        _soft_fail(f"ticket creation failed: {e}")


def cmd_update(prd_id: int, epic_num: int, status: str):
    """Update an EPIC's status (e.g. Done, InProgress, Todo)."""
    epic_rec = _get(prd_id, f"epic-{epic_num}")
    if not epic_rec:
        _soft_fail(f"EPIC {epic_num} not found for PRD {prd_id} — run setup first")
        return

    try:
        client  = LinearClient()
        success = client.update_issue_status(epic_rec["linear_id"], status)
        if success:
            print(f"[linear] ✓ EPIC {epic_num} → {status}")
        else:
            _soft_fail(f"update returned success=false for EPIC {epic_num}")

    except LinearError as e:
        _soft_fail(f"update failed: {e}")


def cmd_gap_ticket(prd_id: int, gap_code: str):
    """Create a FIX-XXX resolution ticket under EPIC 5 for a gap."""
    project_rec = _get(prd_id, "project")
    epic5_rec   = _get(prd_id, "epic-5")

    if not project_rec or not epic5_rec:
        _soft_fail(f"PRD {prd_id} project or EPIC 5 not found — run setup first")
        return

    # Check if already created for this PRD (idempotent, PRD-scoped)
    existing = _get(prd_id, gap_code)
    if existing:
        print(f"[linear] ✓ Gap ticket already exists: {existing['linear_url']}")
        return

    gap = _get_gap(gap_code, prd_id)
    if not gap:
        _soft_fail(f"Gap {gap_code} not found in DB")
        return

    try:
        client = LinearClient()
        ticket = client.create_gap_ticket(
            epic5_rec["linear_id"],
            project_rec["linear_id"],
            gap_code,
            gap["title"],
            gap["description"],
            gap["severity"],
        )
        _store(prd_id, "gap_ticket", gap_code, ticket["id"], ticket["url"])
        _update_gap_linear(gap_code, ticket["id"])
        print(f"[linear] ✓ Gap ticket: [{gap_code}] {gap['title']}  {ticket['url']}")

    except LinearError as e:
        _soft_fail(f"gap-ticket creation failed: {e}")


def cmd_close_gap_ticket(gap_code: str):
    """Mark a gap ticket as Done in Linear."""
    rec = _get_by_key(gap_code)
    if not rec:
        _soft_fail(f"No Linear ticket found for {gap_code}")
        return

    try:
        client  = LinearClient()
        success = client.update_issue_status(rec["linear_id"], "Done")
        if success:
            # Mark closed in local tracking
            conn = _conn()
            conn.execute(
                "UPDATE linear_tracking SET status='closed' WHERE resource_key=?",
                (gap_code,)
            )
            conn.commit()
            conn.close()
            print(f"[linear] ✓ Gap ticket {gap_code} → Done")
        else:
            _soft_fail(f"close-gap-ticket returned success=false for {gap_code}")

    except LinearError as e:
        _soft_fail(f"close-gap-ticket failed: {e}")


def cmd_close_project(prd_id: int):
    """Mark all EPICs Done and close the Linear project."""
    project_rec = _get(prd_id, "project")
    if not project_rec:
        _soft_fail(f"No Linear project found for PRD {prd_id}")
        return

    try:
        client = LinearClient()

        # Mark all EPICs done
        for epic_num in range(1, 7):
            epic_rec = _get(prd_id, f"epic-{epic_num}")
            if epic_rec:
                client.update_issue_status(epic_rec["linear_id"], "Done")
                print(f"[linear] ✓ EPIC {epic_num} → Done")

        # Close project
        success = client.update_project_status(project_rec["linear_id"], "completed")
        if success:
            conn = _conn()
            conn.execute(
                "UPDATE linear_tracking SET status='closed' WHERE prd_id=? AND resource_key='project'",
                (prd_id,)
            )
            conn.commit()
            conn.close()
            print(f"[linear] ✓ Project closed: {project_rec['linear_url']}")
        else:
            _soft_fail("projectUpdate returned success=false")

    except LinearError as e:
        _soft_fail(f"close-project failed: {e}")


def cmd_status(prd_id: int):
    """Show all Linear IDs tracked for a PRD."""
    conn = _conn()
    rows = conn.execute(
        """SELECT resource_type, resource_key, linear_id, linear_url, status
           FROM linear_tracking WHERE prd_id=? ORDER BY id""",
        (prd_id,)
    ).fetchall()
    conn.close()

    if not rows:
        print(f"[linear] No Linear records for PRD {prd_id} — run setup first")
        return

    print(f"\n{'═'*60}")
    print(f"  Linear Tracking — PRD {prd_id}")
    print(f"{'═'*60}")
    for r in rows:
        status_icon = "✅" if r["status"] == "closed" else "🔵"
        print(f"  {status_icon} [{r['resource_type']:<10}] {r['resource_key']:<20} {r['linear_id'][:8]}...")
        if r["linear_url"]:
            print(f"      {r['linear_url']}")
    print(f"{'═'*60}\n")


def cmd_setup_labels(prd_id: int):
    """
    Create all standard sprint labels in Linear (idempotent).
    Stores label IDs in linear_labels table for reuse.
    """
    try:
        client = LinearClient()
        labels = client.setup_sprint_labels()

        conn = _conn()
        for name, linear_id in labels.items():
            conn.execute(
                """INSERT INTO linear_labels (name, color, linear_id)
                   VALUES (?, '', ?)
                   ON CONFLICT(name) DO UPDATE SET linear_id=excluded.linear_id""",
                (name, linear_id)
            )
        conn.commit()
        conn.close()
        print(f"[linear] ✓ {len(labels)} labels ready")

    except LinearError as e:
        _soft_fail(f"setup-labels failed: {e}")


def _get_label_ids(names: list[str]) -> list[str]:
    """
    Resolve label names to Linear IDs from the local cache.
    Returns list of IDs (skips any not found with a warning).
    """
    conn = _conn()
    ids = []
    for name in names:
        row = conn.execute(
            "SELECT linear_id FROM linear_labels WHERE name=?", (name,)
        ).fetchone()
        if row:
            ids.append(row["linear_id"])
        else:
            print(f"[linear] ⚠  Label '{name}' not in cache — run setup-labels first")
    conn.close()
    return ids


def cmd_create_story(prd_id: int, story_code: str):
    """
    Create a Linear issue for a user story.
    Reads story data from DB, tags with story + tech labels, parents under correct Epic.
    Idempotent: skips if Linear issue already exists.
    """
    # Check if already created
    existing = _get(prd_id, story_code)
    if existing:
        print(f"[linear] ✓ Story already exists: {existing['linear_url']}")
        return

    # Get project
    project_rec = _get(prd_id, "project")
    if not project_rec:
        _soft_fail(f"PRD {prd_id} project not found — run setup first")
        return

    # Get story from DB
    conn = _conn()
    story = conn.execute(
        "SELECT * FROM user_stories WHERE story_code=? AND prd_id=?",
        (story_code, prd_id)
    ).fetchone()
    conn.close()

    if not story:
        _soft_fail(f"Story {story_code} not found in DB")
        return

    # Get parent epic issue
    epic_rec = _get(prd_id, f"epic-{story['epic_num']}")
    if not epic_rec:
        _soft_fail(f"Epic {story['epic_num']} not found for PRD {prd_id}")
        return

    # Resolve label IDs
    # tech_label maps: frontend→frontend, backend→backend, fullstack→fullstack
    label_names = ["story", story["tech_label"]]
    label_ids = _get_label_ids(label_names)

    # Build Linear description
    description = (
        f"**Story:** {story_code}  |  **FR:** {story['fr_ref'] or 'N/A'}  |  "
        f"**Points:** {story['story_points']}\n\n"
        f"**As a** {story['as_a']},\n"
        f"**I want** {story['i_want']},\n"
        f"**So that** {story['so_that']}\n\n"
        f"---\n\n"
        f"**Acceptance Criteria:**\n"
    )

    # Add ACs
    conn = _conn()
    acs = conn.execute(
        "SELECT criterion FROM story_acceptance_criteria WHERE story_code=? ORDER BY order_num",
        (story_code,)
    ).fetchall()
    conn.close()
    for i, ac in enumerate(acs, 1):
        description += f"- [ ] AC-{i}: {ac['criterion']}\n"

    description += f"\n---\n_Generated by SM-1 + PO-1 from PRD {prd_id}_"

    try:
        client = LinearClient()
        issue = client.create_story_issue(
            project_id=project_rec["linear_id"],
            parent_epic_id=epic_rec["linear_id"],
            story_code=story_code,
            title=story["title"],
            description=description,
            label_ids=label_ids,
            story_points=story["story_points"],
        )
        _store(prd_id, "story", story_code, issue["id"], issue["url"])

        # Update user_stories with Linear IDs
        conn = _conn()
        conn.execute(
            "UPDATE user_stories SET linear_issue_id=?, linear_url=? WHERE story_code=?",
            (issue["id"], issue["url"], story_code)
        )
        conn.commit()
        conn.close()
        print(f"[linear] ✓ Story created: [{story_code}] {story['title']}  {issue['url']}")

    except LinearError as e:
        _soft_fail(f"create-story failed for {story_code}: {e}")


def cmd_update_story_status(story_code: str, status: str):
    """
    Move a story's Linear issue to a new workflow state.
    status values: Backlog | InProgress | InReview | Done
    """
    conn = _conn()
    story = conn.execute(
        "SELECT * FROM user_stories WHERE story_code=?", (story_code,)
    ).fetchone()
    conn.close()

    if not story or not story["linear_issue_id"]:
        _soft_fail(f"No Linear issue found for story {story_code}")
        return

    try:
        client = LinearClient()
        success = client.update_issue_status(story["linear_issue_id"], status)
        if success:
            print(f"[linear] ✓ Story {story_code} → {status}")
        else:
            _soft_fail(f"update-story-status returned success=false for {story_code}")

    except LinearError as e:
        _soft_fail(f"update-story-status failed: {e}")


# ── CLI Router ───────────────────────────────────────────────────────────────

COMMANDS = {
    "setup":                ("setup <prd_id>",                                  2),
    "ticket":               ("ticket <prd_id> <epic_num> <title> [desc]",       4),
    "update":               ("update <prd_id> <epic_num> <status>",             4),
    "gap-ticket":           ("gap-ticket <prd_id> <gap_code>",                  3),
    "close-gap-ticket":     ("close-gap-ticket <gap_code>",                     2),
    "close-project":        ("close-project <prd_id>",                          2),
    "status":               ("status <prd_id>",                                 2),
    "setup-labels":         ("setup-labels <prd_id>",                           2),
    "create-story":         ("create-story <prd_id> <story_code>",              3),
    "update-story-status":  ("update-story-status <story_code> <status>",       3),
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("Usage: python tools/linear.py <command> [args]\n")
        print("Commands:")
        for cmd, (usage, _) in COMMANDS.items():
            print(f"  {usage}")
        sys.exit(1)

    cmd  = sys.argv[1]
    args = sys.argv[2:]

    try:
        if cmd == "setup":
            cmd_setup(int(args[0]))

        elif cmd == "ticket":
            desc = args[3] if len(args) > 3 else ""
            cmd_ticket(int(args[0]), int(args[1]), args[2], desc)

        elif cmd == "update":
            cmd_update(int(args[0]), int(args[1]), args[2])

        elif cmd == "gap-ticket":
            cmd_gap_ticket(int(args[0]), args[1])

        elif cmd == "close-gap-ticket":
            cmd_close_gap_ticket(args[0])

        elif cmd == "close-project":
            cmd_close_project(int(args[0]))

        elif cmd == "status":
            cmd_status(int(args[0]))

        elif cmd == "setup-labels":
            cmd_setup_labels(int(args[0]))

        elif cmd == "create-story":
            cmd_create_story(int(args[0]), args[1])

        elif cmd == "update-story-status":
            cmd_update_story_status(args[0], args[1])

    except (IndexError, ValueError) as e:
        usage, min_args = COMMANDS[cmd]
        print(f"❌ Missing args. Usage: python tools/linear.py {usage}")
        sys.exit(1)
