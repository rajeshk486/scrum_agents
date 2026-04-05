#!/usr/bin/env python3
"""
tools/db.py — Single database interface for all scrum agents.
No agent writes raw SQL. Everything goes through here.
Usage: python tools/db.py <command> [args]
"""

import sqlite3
import sys
import os
import json

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH  = os.path.join(BASE_DIR, "state", "scrum.db")

PIPELINE_STATES = [
    "uploaded", "extracting", "writing", "reviewing",
    "gap_resolution", "re_reviewing", "escalated",
    "pending_approval", "approved", "rejected"
]

# Valid state machine transitions: current_state → [allowed next states]
VALID_TRANSITIONS = {
    "uploaded":         ["extracting", "rejected"],
    "extracting":       ["writing", "rejected"],
    "writing":          ["reviewing", "rejected"],
    "reviewing":        ["gap_resolution", "pending_approval", "rejected"],
    "gap_resolution":   ["re_reviewing", "escalated", "rejected"],
    "re_reviewing":     ["gap_resolution", "pending_approval", "escalated", "rejected"],
    "escalated":        ["gap_resolution", "rejected"],
    "pending_approval": ["approved", "gap_resolution", "rejected"],
    "approved":         [],
    "rejected":         [],
}

SEVERITIES  = ["P0", "P1", "P2", "P3"]
CATEGORIES  = ["completeness", "functional", "nfr",
                "dev_readiness", "qa_readiness", "risk"]

# Fibonacci sequence for story point mapping
FIBONACCI = [1, 2, 3, 5, 8, 13, 21]

# Keywords that increase complexity score (used by score_story)
INTEGRATION_KEYWORDS = [
    'stripe', 's3', 'cloudfront', 'twilio', 'email', 'sendgrid',
    'paypal', 'redis', 'elasticsearch', 'clamav', 'aws', 'webhook',
    'sms', 'cdn', 'oauth', 'jwt'
]
AUTH_KEYWORDS = [
    'auth', 'login', 'jwt', 'token', 'permission', 'role',
    'mfa', 'encrypt', 'bcrypt', 'password', 'secure', 'pci', 'rbac'
]
PAGE_KEYWORDS = ['page', 'route', 'screen', 'view', 'dashboard', 'portal', 'panel']
DB_KEYWORDS   = ['table', 'schema', 'migration', 'database', 'entity', 'model', 'persist']
FILE_KEYWORDS = ['pdf', 'file', 'upload', 'download', 'export', 'import', 'image', 'scan']
ALGO_KEYWORDS = ['calculate', 'algorithm', 'recommend', 'filter', 'search', 'index', 'autocomplete']


# ── Connection ────────────────────────────

def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


# ── Bootstrap ─────────────────────────────

def init_db():
    schema_path = os.path.join(BASE_DIR, "db", "schema.sql")
    if not os.path.exists(schema_path):
        print(f"❌ Schema not found: {schema_path}")
        sys.exit(1)
    with open(schema_path) as f:
        schema = f.read()
    conn = get_conn()
    conn.executescript(schema)
    conn.commit()
    conn.close()
    print(f"✅ DB initialized: {DB_PATH}")


# ── Internal Helpers ──────────────────────

def _log(conn, agent, action, prd_id=None, payload=None, result="success"):
    conn.execute(
        """INSERT INTO agent_events
           (agent, action, prd_id, payload, result)
           VALUES (?, ?, ?, ?, ?)""",
        (agent, action, prd_id,
         json.dumps(payload) if payload else None,
         result)
    )


def _get_prd(conn, prd_id):
    row = conn.execute(
        "SELECT * FROM prd_documents WHERE id=?", (prd_id,)
    ).fetchone()
    if not row:
        print(f"❌ PRD {prd_id} not found")
        sys.exit(1)
    return row


def _get_pipeline(conn, prd_id):
    return conn.execute(
        "SELECT * FROM pipeline_state WHERE prd_id=?", (prd_id,)
    ).fetchone()


def _gap_code(conn, prd_id):
    count = conn.execute(
        "SELECT count(*) as c FROM prd_gaps WHERE prd_id=?",
        (prd_id,)
    ).fetchone()["c"]
    return f"GAP-{str(count + 1).zfill(3)}"


# ── PRD Registration ──────────────────────

def register_prd(file_name, file_path, submitted_by):
    """Register a new PRD document and initialize pipeline state."""
    import hashlib
    with open(file_path, "rb") as f:
        checksum = hashlib.sha256(f.read()).hexdigest()
    file_size = os.path.getsize(file_path)
    ext = os.path.splitext(file_name)[1].lower().strip(".")

    conn = get_conn()

    # Duplicate check
    existing = conn.execute(
        "SELECT id FROM prd_uploads WHERE checksum=?", (checksum,)
    ).fetchone()
    if existing:
        print(f"⚠️  DUPLICATE: already uploaded as id={existing['id']}")
        conn.close()
        sys.exit(1)

    # Upload log
    cur = conn.execute(
        """INSERT INTO prd_uploads
           (original_name, stored_path, checksum,
            file_size_bytes, uploaded_by, status)
           VALUES (?, ?, ?, ?, ?, 'received')""",
        (file_name, file_path, checksum, file_size, submitted_by)
    )
    upload_id = cur.lastrowid

    # PRD document
    cur2 = conn.execute(
        """INSERT INTO prd_documents
           (upload_id, file_name, file_path, format,
            submitted_by, status, checksum)
           VALUES (?, ?, ?, ?, ?, 'draft', ?)""",
        (upload_id, file_name, file_path,
         ext, submitted_by, checksum)
    )
    prd_id = cur2.lastrowid

    # Pipeline state
    conn.execute(
        """INSERT INTO pipeline_state
           (prd_id, current_state, transitioned_by)
           VALUES (?, 'uploaded', 'system')""",
        (prd_id,)
    )

    _log(conn, "system", "prd_registered", prd_id,
         {"file": file_name, "by": submitted_by})

    conn.commit()
    conn.close()
    print(f"✅ PRD registered | prd_id={prd_id} | {file_name}")
    return prd_id


# ── Pipeline Transitions ──────────────────

def transition(prd_id, new_state, agent, reason=None):
    """Move PRD to a new pipeline state with guardrail checks."""
    prd_id = int(prd_id)
    if new_state not in PIPELINE_STATES:
        print(f"❌ Invalid state: {new_state}")
        print(f"   Valid: {PIPELINE_STATES}")
        sys.exit(1)

    conn = get_conn()
    pipeline = _get_pipeline(conn, prd_id)
    if not pipeline:
        print(f"❌ No pipeline state for PRD {prd_id}")
        sys.exit(1)

    current = pipeline["current_state"]

    # Guard: enforce state machine — only allow valid transitions
    allowed = VALID_TRANSITIONS.get(current, [])
    if new_state not in allowed:
        print(f"❌ BLOCKED: Cannot transition {current} → {new_state}")
        print(f"   Allowed from '{current}': {allowed or ['(terminal state)']}")
        conn.close()
        sys.exit(1)

    # Guard: cannot approve with open P0/P1
    if new_state == "approved":
        critical = conn.execute(
            """SELECT count(*) as c FROM prd_gaps
               WHERE prd_id=? AND status='open'
               AND severity IN ('P0','P1')""",
            (prd_id,)
        ).fetchone()["c"]
        if critical > 0:
            print(f"🚫 BLOCKED: {critical} open P0/P1 gaps must be resolved")
            sys.exit(1)

    conn.execute(
        """UPDATE pipeline_state
           SET previous_state=current_state,
               current_state=?,
               transitioned_by=?,
               blocking_reason=?,
               transitioned_at=datetime('now')
           WHERE prd_id=?""",
        (new_state, agent, reason, prd_id)
    )
    conn.execute(
        """UPDATE prd_documents
           SET status=?, updated_at=datetime('now')
           WHERE id=?""",
        (new_state, prd_id)
    )

    _log(conn, agent, f"transition:{current}→{new_state}", prd_id,
         {"reason": reason})

    conn.commit()
    conn.close()
    print(f"✅ PRD {prd_id}: {current} → {new_state}")


# ── Extractions ───────────────────────────

def store_extraction(prd_id, file_path):
    """Read a PRD file and store its raw text in prd_extractions."""
    prd_id = int(prd_id)
    conn   = get_conn()
    _get_prd(conn, prd_id)

    if not os.path.exists(file_path):
        print(f"❌ File not found: {file_path}")
        conn.close()
        sys.exit(1)

    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()

    word_count = len(text.split())
    if word_count < 10:
        print(f"❌ Extracted text too short: {word_count} words (min 10)")
        conn.close()
        sys.exit(1)

    existing = conn.execute(
        "SELECT id FROM prd_extractions WHERE prd_id=?", (prd_id,)
    ).fetchone()

    if existing:
        conn.execute(
            "UPDATE prd_extractions SET raw_text=?, word_count=? WHERE prd_id=?",
            (text, word_count, prd_id)
        )
        print(f"✅ Extraction updated | {word_count} words")
    else:
        conn.execute(
            """INSERT INTO prd_extractions
               (prd_id, raw_text, word_count, extraction_tool)
               VALUES (?, ?, ?, 'SM-1')""",
            (prd_id, text, word_count)
        )
        print(f"✅ Extraction stored | {word_count} words")

    conn.execute(
        "UPDATE prd_documents SET word_count=? WHERE id=?",
        (word_count, prd_id)
    )
    _log(conn, "SM-1", "extraction_stored", prd_id, {"words": word_count})
    conn.commit()
    conn.close()


def get_extraction(prd_id):
    """Print raw extracted PRD text for an agent to read."""
    prd_id = int(prd_id)
    conn   = get_conn()
    row    = conn.execute(
        "SELECT raw_text, word_count FROM prd_extractions WHERE prd_id=?",
        (prd_id,)
    ).fetchone()
    conn.close()

    if not row:
        print(f"❌ No extraction found for PRD {prd_id} — SM-1 must run store-extraction first")
        sys.exit(1)

    print(f"[{row['word_count']} words]")
    print(row["raw_text"])


# ── Sections ──────────────────────────────

def upsert_section(prd_id, section_number,
                   section_name, content, agent):
    """Create or update a PRD section."""
    prd_id         = int(prd_id)
    section_number = int(section_number)
    conn           = get_conn()
    _get_prd(conn, prd_id)

    word_count = len(content.split())
    existing   = conn.execute(
        """SELECT id, revision FROM prd_sections
           WHERE prd_id=? AND section_number=?""",
        (prd_id, section_number)
    ).fetchone()

    if existing:
        new_rev = existing["revision"] + 1
        conn.execute(
            """UPDATE prd_sections
               SET section_name=?, content=?, word_count=?,
                   status='draft', revision=?,
                   updated_at=datetime('now')
               WHERE id=?""",
            (section_name, content, word_count,
             new_rev, existing["id"])
        )
        print(f"✅ Section {section_number} updated "
              f"(rev {new_rev}) | {word_count} words")
    else:
        conn.execute(
            """INSERT INTO prd_sections
               (prd_id, section_number, section_name,
                content, word_count, status, revision)
               VALUES (?, ?, ?, ?, ?, 'draft', 1)""",
            (prd_id, section_number,
             section_name, content, word_count)
        )
        print(f"✅ Section {section_number} created | {word_count} words")

    _log(conn, agent, f"section_upsert:s{section_number}", prd_id)
    conn.commit()
    conn.close()


def list_sections(prd_id):
    prd_id = int(prd_id)
    conn   = get_conn()
    rows   = conn.execute(
        """SELECT section_number, section_name,
                  word_count, status, revision
           FROM prd_sections WHERE prd_id=?
           ORDER BY section_number""",
        (prd_id,)
    ).fetchall()
    conn.close()
    if not rows:
        print(f"No sections for PRD {prd_id}")
        return
    print(f"\n  Sections — PRD {prd_id}")
    print(f"  {'─'*50}")
    for r in rows:
        icon = "✅" if r["status"] == "complete" else \
               "🚨" if r["status"] == "gap_open" else "📝"
        print(f"  {icon} S{r['section_number']:02d} "
              f"{r['section_name']:<30} "
              f"{r['word_count']:>4}w rev{r['revision']}")


# ── Gaps ──────────────────────────────────

def raise_gap(prd_id, section_number,
              title, description, severity, category):
    """PR-1 raises a gap against a PRD section."""
    prd_id         = int(prd_id)
    section_number = int(section_number)

    if severity not in SEVERITIES:
        print(f"❌ Invalid severity: {severity}. Use: {SEVERITIES}")
        sys.exit(1)
    if category not in CATEGORIES:
        print(f"❌ Invalid category: {category}. Use: {CATEGORIES}")
        sys.exit(1)

    conn    = get_conn()
    section = conn.execute(
        """SELECT id FROM prd_sections
           WHERE prd_id=? AND section_number=?""",
        (prd_id, section_number)
    ).fetchone()
    section_id = section["id"] if section else None
    gap_code   = _gap_code(conn, prd_id)

    conn.execute(
        """INSERT INTO prd_gaps
           (prd_id, section_id, gap_code, title,
            description, severity, category,
            raised_by, status)
           VALUES (?, ?, ?, ?, ?, ?, ?,
                   'prd-reviewer', 'open')""",
        (prd_id, section_id, gap_code,
         title, description, severity, category)
    )

    # Update pipeline gap counts
    col = f"p{severity[1]}_count"
    conn.execute(
        f"UPDATE pipeline_state SET {col}={col}+1 WHERE prd_id=?",
        (prd_id,)
    )

    # P0 = immediate escalation
    if severity == "P0":
        conn.execute(
            """UPDATE pipeline_state
               SET current_state='escalated',
                   blocking_reason=?,
                   transitioned_by='prd-reviewer',
                   transitioned_at=datetime('now')
               WHERE prd_id=?""",
            (f"P0: {gap_code} — {title}", prd_id)
        )
        print(f"🚨 P0 GAP — PRD {prd_id} ESCALATED")

    _log(conn, "prd-reviewer", f"gap_raised:{gap_code}",
         prd_id, {"severity": severity, "title": title})
    conn.commit()
    conn.close()

    icons = {"P0": "🔴", "P1": "🟠", "P2": "🟡", "P3": "🟢"}
    print(f"{icons[severity]} {gap_code} [{severity}] {title}")


def resolve_gap(gap_code, resolution_notes, resolved_by):
    conn = get_conn()
    gap  = conn.execute(
        "SELECT * FROM prd_gaps WHERE gap_code=?", (gap_code,)
    ).fetchone()
    if not gap:
        print(f"❌ Gap not found: {gap_code}")
        sys.exit(1)

    conn.execute(
        """UPDATE prd_gaps
           SET status='resolved', resolution_notes=?,
               resolved_by=?, resolved_at=datetime('now')
           WHERE gap_code=?""",
        (resolution_notes, resolved_by, gap_code)
    )
    col = f"p{gap['severity'][1]}_count"
    conn.execute(
        f"UPDATE pipeline_state SET {col}=MAX(0,{col}-1) WHERE prd_id=?",
        (gap["prd_id"],)
    )
    _log(conn, resolved_by, f"gap_resolved:{gap_code}", gap["prd_id"])
    conn.commit()
    conn.close()
    print(f"✅ Gap resolved: {gap_code}")


def list_gaps(prd_id, status=None, severity=None):
    prd_id  = int(prd_id)
    conn    = get_conn()
    query   = "SELECT * FROM prd_gaps WHERE prd_id=?"
    params  = [prd_id]
    if status:
        query += " AND status=?"
        params.append(status)
    if severity:
        query += " AND severity=?"
        params.append(severity)
    query += " ORDER BY severity, id"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    if not rows:
        print(f"✅ No gaps for PRD {prd_id}")
        return

    icons  = {"P0": "🔴", "P1": "🟠", "P2": "🟡", "P3": "🟢"}
    sicons = {"open": "🔓", "resolved": "✅"}
    print(f"\n  Gaps — PRD {prd_id}")
    print(f"  {'─'*54}")
    for r in rows:
        print(f"  {icons[r['severity']]} {r['gap_code']} "
              f"[{r['severity']}] {sicons.get(r['status'],'•')} "
              f"{r['title']}")
        print(f"     {r['description'][:70]}")


# ── Feedback ──────────────────────────────

def add_feedback(gap_code, section_number,
                 feedback_text, expected, revision_loop=1):
    conn    = get_conn()
    gap     = conn.execute(
        "SELECT * FROM prd_gaps WHERE gap_code=?", (gap_code,)
    ).fetchone()
    if not gap:
        print(f"❌ Gap not found: {gap_code}")
        sys.exit(1)

    section = conn.execute(
        """SELECT id FROM prd_sections
           WHERE prd_id=? AND section_number=?""",
        (gap["prd_id"], int(section_number))
    ).fetchone()
    if not section:
        print(f"❌ Section {section_number} not found")
        sys.exit(1)

    conn.execute(
        """INSERT INTO prd_feedback
           (prd_id, section_id, gap_id, gap_code,
            feedback_text, expected, status, revision_loop)
           VALUES (?, ?, ?, ?, ?, ?, 'open', ?)""",
        (gap["prd_id"], section["id"], gap["id"],
         gap_code, feedback_text, expected, int(revision_loop))
    )
    conn.execute(
        """UPDATE prd_sections
           SET has_open_feedback=1, status='gap_open',
               updated_at=datetime('now')
           WHERE id=?""",
        (section["id"],)
    )
    conn.commit()
    conn.close()
    print(f"📝 Feedback added: {gap_code} → section {section_number}")


def address_feedback(gap_code, notes, addressed_by):
    conn = get_conn()
    conn.execute(
        """UPDATE prd_feedback
           SET status='addressed', addressed_by=?,
               addressed_notes=?, addressed_at=datetime('now')
           WHERE gap_code=?""",
        (notes, addressed_by, gap_code)
    )
    conn.commit()
    conn.close()
    print(f"🔧 Feedback addressed: {gap_code}")


def verify_feedback(gap_code, verified_by):
    conn     = get_conn()
    feedback = conn.execute(
        "SELECT * FROM prd_feedback WHERE gap_code=?", (gap_code,)
    ).fetchone()
    if not feedback:
        print(f"❌ Feedback not found: {gap_code}")
        sys.exit(1)
    if feedback["status"] == "open":
        print(f"❌ Not yet addressed by PO-1")
        sys.exit(1)

    conn.execute(
        """UPDATE prd_feedback
           SET status='verified', verified_by=?,
               verified_at=datetime('now')
           WHERE gap_code=?""",
        (verified_by, gap_code)
    )

    remaining = conn.execute(
        """SELECT count(*) as c FROM prd_feedback
           WHERE section_id=? AND status='open'""",
        (feedback["section_id"],)
    ).fetchone()["c"]

    if remaining == 0:
        conn.execute(
            """UPDATE prd_sections
               SET has_open_feedback=0, status='complete',
                   updated_at=datetime('now')
               WHERE id=?""",
            (feedback["section_id"],)
        )

    conn.commit()
    conn.close()
    print(f"✅ Feedback verified: {gap_code}")


def render_section(prd_id, section_number):
    """Show section content + all feedback inline. PO-1 reads this before revising."""
    prd_id         = int(prd_id)
    section_number = int(section_number)
    conn           = get_conn()

    section = conn.execute(
        """SELECT * FROM prd_sections
           WHERE prd_id=? AND section_number=?""",
        (prd_id, section_number)
    ).fetchone()
    if not section:
        print(f"❌ Section {section_number} not found")
        sys.exit(1)

    feedbacks = conn.execute(
        "SELECT * FROM prd_feedback WHERE section_id=? ORDER BY id",
        (section["id"],)
    ).fetchall()
    conn.close()

    sicons = {"open": "⚠️  OPEN", "addressed": "🔧 ADDRESSED",
              "verified": "✅ VERIFIED"}

    print(f"\n{'═'*60}")
    print(f"  S{section_number:02d} — {section['section_name']}")
    print(f"  rev:{section['revision']} | {section['word_count']}w")
    print(f"{'═'*60}")
    print(f"\n{section['content'] or '(empty)'}\n")

    if feedbacks:
        print(f"{'─'*60}")
        print(f"  FEEDBACK ({len(feedbacks)} items)")
        print(f"{'─'*60}")
        for fb in feedbacks:
            print(f"\n  [{sicons.get(fb['status'],'?')}] {fb['gap_code']}")
            print(f"  Issue   : {fb['feedback_text']}")
            if fb["expected"]:
                print(f"  Expected: {fb['expected']}")
            if fb["addressed_notes"]:
                print(f"  Fix     : {fb['addressed_notes']}")
    print(f"\n{'═'*60}\n")


# ── Revision Loops ────────────────────────

def start_revision(prd_id, agent):
    prd_id   = int(prd_id)
    conn     = get_conn()
    pipeline = _get_pipeline(conn, prd_id)

    # Guard: start-revision only valid in gap_resolution state
    current = pipeline["current_state"] if pipeline else None
    if current != "gap_resolution":
        print(f"❌ BLOCKED: start-revision requires state=gap_resolution, got '{current}'")
        conn.close()
        sys.exit(1)

    cur_loop = pipeline["revision_loop"] if pipeline else 0
    new_loop = cur_loop + 1

    if new_loop > 3:
        print(f"🚨 ESCALATION: PRD {prd_id} exceeded 3 revision loops")
        conn.execute(
            """UPDATE pipeline_state
               SET current_state='escalated',
                   blocking_reason='Exceeded 3 revision loops',
                   transitioned_by=?
               WHERE prd_id=?""",
            (agent, prd_id)
        )
        conn.commit()
        conn.close()
        sys.exit(1)

    open_gaps = conn.execute(
        "SELECT count(*) as c FROM prd_gaps WHERE prd_id=? AND status='open'",
        (prd_id,)
    ).fetchone()["c"]

    conn.execute(
        """INSERT INTO prd_revisions
           (prd_id, loop_number, triggered_by, gaps_open_at_start)
           VALUES (?, ?, ?, ?)""",
        (prd_id, new_loop, agent, open_gaps)
    )
    conn.execute(
        """UPDATE pipeline_state
           SET revision_loop=?, transitioned_by=?
           WHERE prd_id=?""",
        (new_loop, agent, prd_id)
    )
    conn.commit()
    conn.close()
    print(f"🔄 Revision loop {new_loop}/3 | {open_gaps} open gaps")


# ── Log Event ─────────────────────────────

def log_event(agent, action, prd_id=None, payload=None):
    conn = get_conn()
    _log(conn, agent, action,
         int(prd_id) if prd_id else None,
         {"msg": payload} if payload else None)
    conn.commit()
    conn.close()
    print(f"📝 [{agent}] {action}")


# ── Dashboard ─────────────────────────────

def dashboard():
    conn = get_conn()
    rows = conn.execute(
        """SELECT d.id, d.file_name, d.format,
                  p.current_state, p.revision_loop,
                  p.p0_count, p.p1_count
           FROM prd_documents d
           LEFT JOIN pipeline_state p ON d.id=p.prd_id
           ORDER BY d.id DESC"""
    ).fetchall()
    conn.close()

    if not rows:
        print("\n  No PRDs yet. Drop a file in prd/inbox/\n")
        return

    icons = {"uploaded": "📥", "writing": "✍️", "reviewing": "🔍",
             "gap_resolution": "🔧", "escalated": "🚨",
             "approved": "✅", "rejected": "❌"}

    print(f"\n{'═'*60}")
    print(f"  PRD Dashboard")
    print(f"{'═'*60}")
    for r in rows:
        state = r["current_state"] or "unknown"
        icon  = icons.get(state, "❓")
        p0    = f" 🔴{r['p0_count']}" if r["p0_count"] else ""
        p1    = f" 🟠{r['p1_count']}" if r["p1_count"] else ""
        print(f"  [{r['id']:>3}] {icon} {r['file_name'][:35]:<35}"
              f" loop:{r['revision_loop']}/3{p0}{p1}")
    print(f"{'═'*60}\n")


def prd_status(prd_id):
    prd_id   = int(prd_id)
    conn     = get_conn()
    prd      = _get_prd(conn, prd_id)
    pipeline = _get_pipeline(conn, prd_id)

    sections = conn.execute(
        "SELECT count(*) as c FROM prd_sections WHERE prd_id=?",
        (prd_id,)
    ).fetchone()["c"]

    open_gaps = conn.execute(
        """SELECT severity, count(*) as c FROM prd_gaps
           WHERE prd_id=? AND status='open'
           GROUP BY severity""",
        (prd_id,)
    ).fetchall()

    state = pipeline["current_state"] if pipeline else "unknown"
    loop  = pipeline["revision_loop"] if pipeline else 0
    icons = {"uploaded": "📥", "writing": "✍️", "reviewing": "🔍",
             "gap_resolution": "🔧", "escalated": "🚨",
             "approved": "✅", "rejected": "❌"}

    print(f"\n{'═'*60}")
    print(f"  PRD {prd_id}: {prd['file_name']}")
    print(f"  {icons.get(state,'❓')} {state.upper()}"
          f"  loop:{loop}/3  sections:{sections}/10")
    print(f"{'═'*60}")

    gicons = {"P0": "🔴", "P1": "🟠", "P2": "🟡", "P3": "🟢"}
    if open_gaps:
        for g in open_gaps:
            print(f"  {gicons.get(g['severity'],'•')} "
                  f"{g['severity']}: {g['c']} open")
    else:
        print(f"  ✅ No open gaps")

    if pipeline and pipeline["blocking_reason"]:
        print(f"  🚨 Blocked: {pipeline['blocking_reason']}")
    print(f"{'═'*60}\n")
    conn.close()


# ── Story Management ──────────────────────────────────────────────────────────

def _story_code(conn, prd_id: int) -> str:
    """Generate next sequential story code for a PRD: US-{prd_id}-{seq:03d}"""
    count = conn.execute(
        "SELECT count(*) as c FROM user_stories WHERE prd_id=?", (prd_id,)
    ).fetchone()["c"]
    return f"US-{prd_id}-{str(count + 1).zfill(3)}"


def _map_to_fibonacci(raw: float) -> int:
    """Map a raw complexity float to the nearest Fibonacci story point value."""
    thresholds = [(1.5, 1), (2.5, 2), (3.5, 3), (5.5, 5), (9.5, 8), (15.0, 13)]
    for threshold, points in thresholds:
        if raw <= threshold:
            return points
    return 21  # over 15 raw points → flag for splitting


def create_story(prd_id, fr_ref, title, as_a, i_want, so_that,
                 epic_num, tech_label, created_by):
    """
    Create a user story record.
    Story code is auto-generated as US-{prd_id}-{seq:03d}.
    Story points start at 0 — run score-story to compute them.
    """
    prd_id   = int(prd_id)
    epic_num = int(epic_num)

    valid_labels = ('frontend', 'backend', 'fullstack')
    if tech_label not in valid_labels:
        print(f"❌ Invalid tech_label: {tech_label}. Use: {valid_labels}")
        sys.exit(1)

    conn = get_conn()
    _get_prd(conn, prd_id)

    # Idempotency: skip if a story with same title + prd_id already exists
    existing = conn.execute(
        "SELECT story_code FROM user_stories WHERE prd_id=? AND title=?",
        (prd_id, title)
    ).fetchone()
    if existing:
        print(f"⚠️  Story already exists: {existing['story_code']} — skipping")
        conn.close()
        return existing['story_code']

    story_code = _story_code(conn, prd_id)

    conn.execute(
        """INSERT INTO user_stories
           (prd_id, story_code, fr_ref, title, as_a, i_want, so_that,
            tech_label, epic_num, created_by, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'backlog')""",
        (prd_id, story_code, fr_ref, title, as_a,
         i_want, so_that, tech_label, epic_num, created_by)
    )
    _log(conn, created_by, f"story_created:{story_code}", prd_id)
    conn.commit()
    conn.close()
    print(f"✅ Story created: {story_code} | {title[:50]}")
    return story_code


def add_ac(story_code, criterion, order_num=None):
    """Add an acceptance criterion to a user story."""
    conn = get_conn()
    story = conn.execute(
        "SELECT id, prd_id FROM user_stories WHERE story_code=?", (story_code,)
    ).fetchone()
    if not story:
        print(f"❌ Story not found: {story_code}")
        sys.exit(1)

    # Auto-increment order_num if not provided
    if order_num is None:
        max_order = conn.execute(
            "SELECT COALESCE(MAX(order_num), 0) as m FROM story_acceptance_criteria WHERE story_code=?",
            (story_code,)
        ).fetchone()["m"]
        order_num = max_order + 1

    conn.execute(
        """INSERT INTO story_acceptance_criteria
           (story_id, story_code, criterion, order_num)
           VALUES (?, ?, ?, ?)""",
        (story["id"], story_code, criterion, int(order_num))
    )
    conn.commit()
    conn.close()
    print(f"✅ AC added to {story_code}: {criterion[:60]}")


def score_story(story_code):
    """
    Auto-score a story's complexity and assign Fibonacci story points.

    Scoring heuristic (additive):
      +0.5 per acceptance criterion
      +1.0 if external integrations referenced (Stripe, S3, email, etc.)
      +1.0 if auth/security keywords present
      +1.0 if new page/route/dashboard
      +1.0 if new DB entity/schema change
      +0.5 if file operations (upload/download/PDF)
      +0.5 if complex algorithms (search, recommendations, calculations)

    If raw score > 15 (maps to 21 pts), story is flagged for human splitting.
    """
    conn = get_conn()
    story = conn.execute(
        "SELECT * FROM user_stories WHERE story_code=?", (story_code,)
    ).fetchone()
    if not story:
        print(f"❌ Story not found: {story_code}")
        sys.exit(1)

    acs = conn.execute(
        "SELECT criterion FROM story_acceptance_criteria WHERE story_code=? ORDER BY order_num",
        (story_code,)
    ).fetchall()

    # Build full text corpus for keyword scanning
    text = " ".join([
        story["title"] or "",
        story["as_a"] or "",
        story["i_want"] or "",
        story["so_that"] or "",
        " ".join(ac["criterion"] for ac in acs),
    ]).lower()

    raw = 0.0

    # AC count: each AC adds 0.5
    raw += len(acs) * 0.5

    # Integration complexity
    if any(kw in text for kw in INTEGRATION_KEYWORDS):
        raw += 1.0

    # Auth/security complexity
    if any(kw in text for kw in AUTH_KEYWORDS):
        raw += 1.0

    # New page/screen
    if any(kw in text for kw in PAGE_KEYWORDS):
        raw += 1.0

    # DB schema work
    if any(kw in text for kw in DB_KEYWORDS):
        raw += 1.0

    # File operations
    if any(kw in text for kw in FILE_KEYWORDS):
        raw += 0.5

    # Complex algorithms
    if any(kw in text for kw in ALGO_KEYWORDS):
        raw += 0.5

    points = _map_to_fibonacci(raw)
    needs_split = points == 21

    conn.execute(
        """UPDATE user_stories
           SET raw_complexity=?, story_points=?, updated_at=datetime('now')
           WHERE story_code=?""",
        (raw, points, story_code)
    )
    _log(conn, "SM-1", f"story_scored:{story_code}",
         story["prd_id"], {"raw": raw, "points": points})
    conn.commit()
    conn.close()

    flag = " ⚠️  NEEDS SPLITTING — assign to human" if needs_split else ""
    print(f"✅ {story_code} | raw={raw:.1f} → {points}pts{flag}")
    return points


def update_story_status(story_code, status, agent):
    """Update a user story's status."""
    valid = ('backlog', 'sprint_planned', 'in_progress', 'in_review',
             'qa_testing', 'bug_raised', 'signed_off', 'done')
    if status not in valid:
        print(f"❌ Invalid status: {status}. Valid: {valid}")
        sys.exit(1)

    conn = get_conn()
    story = conn.execute(
        "SELECT id, prd_id FROM user_stories WHERE story_code=?", (story_code,)
    ).fetchone()
    if not story:
        print(f"❌ Story not found: {story_code}")
        sys.exit(1)

    conn.execute(
        """UPDATE user_stories
           SET status=?, updated_at=datetime('now')
           WHERE story_code=?""",
        (status, story_code)
    )
    _log(conn, agent, f"story_status:{story_code}→{status}", story["prd_id"])
    conn.commit()
    conn.close()
    print(f"✅ {story_code} → {status}")


def list_stories(prd_id, status=None):
    """List user stories for a PRD, optionally filtered by status."""
    prd_id = int(prd_id)
    conn   = get_conn()
    query  = "SELECT * FROM user_stories WHERE prd_id=?"
    params = [prd_id]
    if status:
        query += " AND status=?"
        params.append(status)
    query += " ORDER BY story_code"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    if not rows:
        print(f"No stories for PRD {prd_id}" + (f" [{status}]" if status else ""))
        return

    icons = {
        "backlog": "📋", "sprint_planned": "📅", "in_progress": "🔨",
        "in_review": "👀", "qa_testing": "🧪", "bug_raised": "🐛",
        "signed_off": "✅", "done": "✔️"
    }
    tech_icons = {"frontend": "🎨", "backend": "⚙️", "fullstack": "🔷"}

    print(f"\n{'═'*70}")
    print(f"  Stories — PRD {prd_id}" + (f" [{status}]" if status else ""))
    print(f"{'═'*70}")
    for r in rows:
        icon = icons.get(r["status"], "•")
        tech = tech_icons.get(r["tech_label"], "•")
        pts  = f"{r['story_points']}pt" if r["story_points"] else " 0pt"
        print(f"  {icon} {r['story_code']} {tech} [{pts:>4}] "
              f"[EPIC-{r['epic_num']}] {r['fr_ref'] or '     '} "
              f"{r['title'][:40]}")
    print(f"{'═'*70}\n")


def story_detail(story_code):
    """Show full detail of a single user story including all ACs."""
    conn  = get_conn()
    story = conn.execute(
        "SELECT * FROM user_stories WHERE story_code=?", (story_code,)
    ).fetchone()
    if not story:
        print(f"❌ Story not found: {story_code}")
        sys.exit(1)

    acs = conn.execute(
        "SELECT criterion, order_num FROM story_acceptance_criteria "
        "WHERE story_code=? ORDER BY order_num",
        (story_code,)
    ).fetchall()
    conn.close()

    print(f"\n{'═'*60}")
    print(f"  {story_code} — {story['title']}")
    print(f"  {story['story_points']}pts | {story['tech_label']} | "
          f"EPIC-{story['epic_num']} | {story['fr_ref'] or 'N/A'} | {story['status']}")
    print(f"{'═'*60}")
    print(f"\n  As a     : {story['as_a']}")
    print(f"  I want   : {story['i_want']}")
    print(f"  So that  : {story['so_that']}")
    if acs:
        print(f"\n  Acceptance Criteria:")
        for ac in acs:
            print(f"    AC-{ac['order_num']}: {ac['criterion']}")
    if story["linear_url"]:
        print(f"\n  Linear: {story['linear_url']}")
    print(f"{'═'*60}\n")


def stories_dashboard(prd_id):
    """Show backlog summary: total stories, points, breakdown by status and tech."""
    prd_id = int(prd_id)
    conn   = get_conn()

    total = conn.execute(
        "SELECT count(*) as c, COALESCE(SUM(story_points),0) as pts "
        "FROM user_stories WHERE prd_id=?", (prd_id,)
    ).fetchone()

    by_status = conn.execute(
        """SELECT status, count(*) as c, COALESCE(SUM(story_points),0) as pts
           FROM user_stories WHERE prd_id=?
           GROUP BY status ORDER BY status""", (prd_id,)
    ).fetchall()

    by_tech = conn.execute(
        """SELECT tech_label, count(*) as c, COALESCE(SUM(story_points),0) as pts
           FROM user_stories WHERE prd_id=?
           GROUP BY tech_label""", (prd_id,)
    ).fetchall()

    conn.close()

    print(f"\n{'═'*50}")
    print(f"  Backlog Dashboard — PRD {prd_id}")
    print(f"  Total: {total['c']} stories | {total['pts']} points")
    print(f"{'═'*50}")
    print(f"  By Status:")
    for r in by_status:
        print(f"    {r['status']:<16} {r['c']:>3} stories  {r['pts']:>4} pts")
    print(f"  By Tech:")
    for r in by_tech:
        print(f"    {r['tech_label']:<12} {r['c']:>3} stories  {r['pts']:>4} pts")
    print(f"{'═'*50}\n")


# ── CLI Router ────────────────────────────

COMMANDS = {
    "init":               (init_db,           ""),
    "register-prd":       (register_prd,      "<file_name> <file_path> <submitted_by>"),
    "store-extraction":   (store_extraction,  "<prd_id> <file_path>"),
    "get-extraction":     (get_extraction,    "<prd_id>"),
    "transition":         (transition,        "<prd_id> <state> <agent> [reason]"),
    "upsert-section":     (upsert_section,    "<prd_id> <num> <name> <content> <agent>"),
    "list-sections":    (list_sections,    "<prd_id>"),
    "raise-gap":        (raise_gap,        "<prd_id> <section_num> <title> <desc> <P0-P3> <category>"),
    "resolve-gap":      (resolve_gap,      "<gap_code> <notes> <resolved_by>"),
    "list-gaps":        (list_gaps,        "<prd_id> [status] [severity]"),
    "add-feedback":     (add_feedback,     "<gap_code> <section_num> <feedback> <expected> [loop]"),
    "address-feedback": (address_feedback, "<gap_code> <notes> <addressed_by>"),
    "verify-feedback":  (verify_feedback,  "<gap_code> <verified_by>"),
    "render-section":   (render_section,   "<prd_id> <section_number>"),
    "start-revision":   (start_revision,   "<prd_id> <agent>"),
    "log-event":          (log_event,           "<agent> <action> [prd_id] [payload]"),
    "dashboard":          (dashboard,           ""),
    "prd-status":         (prd_status,          "<prd_id>"),
    "create-story":       (create_story,        "<prd_id> <fr_ref> <title> <as_a> <i_want> <so_that> <epic_num> <tech_label> <agent>"),
    "add-ac":             (add_ac,              "<story_code> <criterion> [order_num]"),
    "score-story":        (score_story,         "<story_code>"),
    "update-story-status":(update_story_status, "<story_code> <status> <agent>"),
    "list-stories":       (list_stories,        "<prd_id> [status]"),
    "story-detail":       (story_detail,        "<story_code>"),
    "stories-dashboard":  (stories_dashboard,   "<prd_id>"),
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("Usage: python tools/db.py <command> [args]\n")
        print("Commands:")
        for cmd, (_, usage) in COMMANDS.items():
            print(f"  {cmd:<20} {usage}")
        sys.exit(1)

    cmd  = sys.argv[1]
    args = sys.argv[2:]
    fn, _ = COMMANDS[cmd]
    fn(*args)