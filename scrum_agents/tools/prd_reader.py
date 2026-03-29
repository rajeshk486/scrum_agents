#!/usr/bin/env python3
"""
tools/prd_reader.py — Reads any PRD format, outputs clean text.

Supported: PDF, DOCX, TXT, MD
Usage: python tools/prd_reader.py <file_path>

Output to stdout:
  CHECKSUM:<sha256>
  FILESIZE:<bytes>
  WORDCOUNT:<n>
  FORMAT:<ext>
  ---BEGIN_PRD---
  <clean text>
  ---END_PRD---

Stats printed to stderr (agents ignore this).
Exit 0 on success, 1 on failure.
"""

import sys
import os
import hashlib


# ── Extractors ────────────────────────────

def extract_pdf(file_path):
    try:
        import pdfplumber
    except ImportError:
        print("❌ Run: pip3 install pdfplumber", file=sys.stderr)
        sys.exit(1)

    parts = []
    with pdfplumber.open(file_path) as pdf:
        total = len(pdf.pages)
        for i, page in enumerate(pdf.pages, 1):
            text = page.extract_text()
            if text:
                parts.append(text)
            print(f"  Page {i}/{total}", file=sys.stderr)

    if not parts:
        print("❌ No text extracted — may be scanned image PDF",
              file=sys.stderr)
        sys.exit(1)

    return "\n\n".join(parts)


def extract_docx(file_path):
    try:
        from docx import Document
    except ImportError:
        print("❌ Run: pip3 install python-docx", file=sys.stderr)
        sys.exit(1)

    doc   = Document(file_path)
    parts = []

    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text.strip())

    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(
                c.text.strip() for c in row.cells if c.text.strip()
            )
            if row_text:
                parts.append(row_text)

    if not parts:
        print("❌ No text extracted from DOCX", file=sys.stderr)
        sys.exit(1)

    return "\n\n".join(parts)


def extract_txt(file_path):
    for enc in ["utf-8", "utf-8-sig", "latin-1", "cp1252"]:
        try:
            with open(file_path, "r", encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    print("❌ Could not decode file", file=sys.stderr)
    sys.exit(1)


# ── Validators ────────────────────────────

def validate_file(file_path):
    if not os.path.exists(file_path):
        print(f"❌ File not found: {file_path}", file=sys.stderr)
        sys.exit(1)

    if not os.access(file_path, os.R_OK):
        print(f"❌ File not readable: {file_path}", file=sys.stderr)
        sys.exit(1)

    size_mb = os.path.getsize(file_path) / (1024 * 1024)
    if size_mb > 20:
        print(f"❌ Too large: {size_mb:.1f}MB (max 20MB)",
              file=sys.stderr)
        sys.exit(1)

    ext = os.path.splitext(file_path)[1].lower()
    if ext not in [".pdf", ".docx", ".doc", ".txt", ".md"]:
        print(f"❌ Unsupported format: {ext}", file=sys.stderr)
        sys.exit(1)

    return ext


def validate_content(text):
    word_count = len(text.split())
    if word_count < 100:
        print(f"❌ Too short: {word_count} words (min 100)",
              file=sys.stderr)
        sys.exit(1)
    return word_count


# ── Checksum ──────────────────────────────

def checksum(file_path):
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


# ── Main ──────────────────────────────────

def read_prd(file_path):
    print(f"\n📖 Reading: {os.path.basename(file_path)}",
          file=sys.stderr)

    ext       = validate_file(file_path)
    file_size = os.path.getsize(file_path)
    sha256    = checksum(file_path)

    print(f"  Format  : {ext}", file=sys.stderr)
    print(f"  Size    : {file_size/1024:.1f}KB", file=sys.stderr)
    print(f"  Checksum: {sha256[:16]}...", file=sys.stderr)

    if ext == ".pdf":
        text = extract_pdf(file_path)
    elif ext in [".docx", ".doc"]:
        text = extract_docx(file_path)
    else:
        text = extract_txt(file_path)

    word_count = validate_content(text)

    print(f"  Words   : {word_count:,}", file=sys.stderr)
    print(f"✅ Done\n", file=sys.stderr)

    # Output for agents to parse
    print(f"CHECKSUM:{sha256}")
    print(f"FILESIZE:{file_size}")
    print(f"WORDCOUNT:{word_count}")
    print(f"FORMAT:{ext.strip('.')}")
    print(f"---BEGIN_PRD---")
    print(text)
    print(f"---END_PRD---")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python tools/prd_reader.py <file_path>")
        sys.exit(1)
    read_prd(sys.argv[1])