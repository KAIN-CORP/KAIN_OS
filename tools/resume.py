#!/usr/bin/env python3
"""
resume.py — KAIN_OS Session Resume Utility

Displays:
 1. The next 5 unblocked tasks from TASKS.jsonl
 2. Last test suite status
 3. Open known issues from KNOWN_ISSUES.md
 4. Last session hand-off note from PROGRESS.md
"""

import sys
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

def print_resume_status():
    print("=" * 65)
    print("  KAIN_OS SESSION RESUME  |  OBSIDIAN v3 ARCHITECTURE")
    print("=" * 65)

    # 1. Next 5 Unblocked Tasks
    tasks_file = ROOT_DIR / "TASKS.jsonl"
    print("\n▶ NEXT UNBLOCKED TASKS:")
    unblocked = []
    completed_ids = set()
    all_tasks = []

    if tasks_file.exists():
        with open(tasks_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    t = json.loads(line)
                    all_tasks.append(t)
                    if t["status"] == "DONE":
                        completed_ids.add(t["id"])

        for t in all_tasks:
            if t["status"] in ["PENDING", "IN_PROGRESS"]:
                # Check dependencies
                deps_met = all(dep in completed_ids for dep in t["dependencies"])
                if deps_met:
                    unblocked.append(t)
                    if len(unblocked) >= 5:
                        break

    if unblocked:
        for t in unblocked:
            status_badge = "[IN PROGRESS]" if t["status"] == "IN_PROGRESS" else "[READY]"
            print(f"  {status_badge:<14} {t['id']}: {t['title']} (Phase {t['phase']}, Size: {t['size']})")
    else:
        print("  All currently tracked tasks are complete or waiting on dependencies!")

    # 2. Known Issues Summary
    known_issues_file = ROOT_DIR / "KNOWN_ISSUES.md"
    print("\n▶ ACTIVE KNOWN ISSUES & LIMITATIONS:")
    if known_issues_file.exists():
        text = known_issues_file.read_text(encoding="utf-8")
        issues = [l.strip() for l in text.splitlines() if l.strip().startswith("- ") or l.strip().startswith("### ")]
        for iss in issues[:4]:
            print(f"  {iss}")
    else:
        print("  None logged.")

    # 3. Last Session Hand-Off Note
    progress_file = ROOT_DIR / "PROGRESS.md"
    print("\n▶ HAND-OFF NOTE:")
    if progress_file.exists():
        lines = progress_file.read_text(encoding="utf-8").splitlines()
        in_hand_off = False
        hand_off_lines = []
        for line in lines:
            if "## Hand-off Note" in line or "## Current Status" in line:
                in_hand_off = True
            elif in_hand_off and line.startswith("## "):
                break
            elif in_hand_off:
                hand_off_lines.append(line)
        print("\n".join(hand_off_lines[:8]).strip() if hand_off_lines else "  No explicit hand-off note found.")
    else:
        print("  PROGRESS.md not found.")

    print("\n" + "=" * 65)

if __name__ == "__main__":
    print_resume_status()
