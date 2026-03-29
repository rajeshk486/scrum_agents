#!/usr/bin/env python3
"""
scripts/init_db.py — Bootstrap script.
Run once to initialize DB and folder structure.
Safe to run multiple times.
"""

import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def ensure_folders():
    folders = [
        "state",
        "prd/inbox",
        "prd/extracted",
        "prd/tech-prd",
        "prd/approved/clean",
        "prd/approved/audit",
        "artifacts/api",
        "artifacts/ui",
        "artifacts/qa",
    ]
    for folder in folders:
        path = os.path.join(BASE_DIR, folder)
        os.makedirs(path, exist_ok=True)
    print("✅ Folders verified")


def init_db():
    from tools.db import init_db as _init
    _init()


if __name__ == "__main__":
    print("\n🚀 Initializing Scrum Agent Ecosystem...\n")
    ensure_folders()
    init_db()
    print("\n✅ Ready.")
    print("   Next: open Claude Code and run agents\n")