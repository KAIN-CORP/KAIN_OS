#!/usr/bin/env python3
"""
test_daily_sprint_automation.py — Verify daily 09:00-21:00 automation runner,
time-window guards, PID lockfile reclamation, dry-run non-mutation, honest
remaining-gaps generation, and PowerShell 5.1 Task Scheduler contracts.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tools.automation import kain_daily_sprint as kds


def test_time_window_boundaries():
    assert kds.is_within_window(datetime(2026, 12, 12, 8, 59, 59)) is False
    assert kds.is_within_window(datetime(2026, 12, 12, 9, 0, 0)) is True
    assert kds.is_within_window(datetime(2026, 12, 12, 14, 30, 0)) is True
    assert kds.is_within_window(datetime(2026, 12, 12, 20, 59, 59)) is True
    assert kds.is_within_window(datetime(2026, 12, 12, 21, 0, 0)) is False


def test_outside_window_without_force_skips_cleanly(tmp_path: Path):
    lock_p = tmp_path / "sprint.lock"
    state_p = tmp_path / "sprint_state.json"
    hist_p = tmp_path / "sprint_history.jsonl"
    gaps_p = tmp_path / "REMAINING_GAPS.md"

    rc, outcome = kds.run_sprint(
        force=False,
        verify_vm=False,
        dry_run=False,
        root_dir=ROOT_DIR,
        lock_path=lock_p,
        state_path=state_p,
        history_path=hist_p,
        gaps_path=gaps_p,
        now=datetime(2026, 12, 12, 22, 15, 0),
    )
    assert rc == 0
    assert outcome["status"] == "SKIPPED_OUTSIDE_WINDOW"
    assert not state_p.exists()
    assert not gaps_p.exists()
    assert hist_p.is_file()
    entries = [json.loads(line) for line in hist_p.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(entries) == 1
    assert entries[0]["status"] == "SKIPPED_OUTSIDE_WINDOW"


def test_dry_run_does_not_mutate_outputs_or_docs(tmp_path: Path):
    lock_p = tmp_path / "sprint.lock"
    state_p = tmp_path / "sprint_state.json"
    hist_p = tmp_path / "sprint_history.jsonl"
    gaps_p = tmp_path / "REMAINING_GAPS.md"

    rc, outcome = kds.run_sprint(
        force=True,
        verify_vm=True,
        dry_run=True,
        root_dir=ROOT_DIR,
        lock_path=lock_p,
        state_path=state_p,
        history_path=hist_p,
        gaps_path=gaps_p,
        now=datetime(2026, 12, 12, 10, 0, 0),
    )
    assert rc == 0
    assert outcome["dry_run"] is True
    assert not lock_p.exists()
    assert not state_p.exists()
    assert not hist_p.exists()
    assert not gaps_p.exists()

    # CLI --dry-run preserves repo docs/REMAINING_GAPS.md mtime
    repo_gaps = ROOT_DIR / "docs" / "REMAINING_GAPS.md"
    before_mtime = repo_gaps.stat().st_mtime if repo_gaps.is_file() else None
    proc = subprocess.run(
        [sys.executable, str(ROOT_DIR / "tools" / "automation" / "kain_daily_sprint.py"), "--force", "--dry-run"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "DRY-RUN complete" in proc.stdout
    if before_mtime is not None:
        assert repo_gaps.stat().st_mtime == before_mtime


def test_lockfile_acquire_release_stale_and_live_pid(tmp_path: Path):
    lock_p = tmp_path / "sprint.lock"

    # 1. Stale lock (dead PID) is reclaimed safely
    lock_p.write_text(json.dumps({"pid": 99999999, "started_at": "2026-12-12T00:00:00Z"}), encoding="utf-8")
    acquired, holder = kds.acquire_lock(lock_p)
    assert acquired is True
    assert holder["pid"] == os.getpid()

    # 2. release_lock ignores lock owned by another PID
    lock_p.write_text(json.dumps({"pid": os.getpid() + 12345}), encoding="utf-8")
    kds.release_lock(lock_p)
    assert lock_p.exists()

    # Reset to our own PID and release cleanly
    lock_p.write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
    kds.release_lock(lock_p)
    assert not lock_p.exists()

    # 3. Live foreign PID causes SKIPPED_ALREADY_RUNNING
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(10)"])
    try:
        lock_p.write_text(json.dumps({"pid": sleeper.pid, "started_at": "2026-12-12T10:00:00Z"}), encoding="utf-8")
        acquired2, holder2 = kds.acquire_lock(lock_p)
        assert acquired2 is False
        assert holder2["pid"] == sleeper.pid

        state_p = tmp_path / "sprint_state.json"
        hist_p = tmp_path / "sprint_history.jsonl"
        gaps_p = tmp_path / "REMAINING_GAPS.md"
        rc, outcome = kds.run_sprint(
            force=True,
            verify_vm=False,
            dry_run=False,
            root_dir=ROOT_DIR,
            lock_path=lock_p,
            state_path=state_p,
            history_path=hist_p,
            gaps_path=gaps_p,
        )
        assert rc == 0
        assert outcome["status"] == "SKIPPED_ALREADY_RUNNING"
        assert not state_p.exists()
    finally:
        sleeper.terminate()
        sleeper.wait(timeout=5)
        lock_p.unlink(missing_ok=True)


def test_generate_remaining_gaps_markdown_honesty():
    vm_profiles = kds.scan_vm_evidence(ROOT_DIR)
    sample_state = {
        "last_run_at": "2026-12-12T10:00:00+05:30",
        "pytest": {"summary": "20 passed in 17.8s"},
        "vm_profiles": vm_profiles,
        "artifacts": {
            "apk": kds.check_apk_freshness(ROOT_DIR),
            "pendrive": kds.check_pendrive_freshness(ROOT_DIR),
            "images": kds.check_image_freshness(ROOT_DIR),
        },
    }
    md = kds.generate_remaining_gaps_markdown(sample_state)
    assert "VERIFIED-ON-VM" in md
    assert "None (0%)" in md
    assert "HDMI-CEC" in md
    assert "4K@120Hz" in md
    assert "Samsung Galaxy" in md
    assert "Apple iPhone" in md
    assert "Widevine L1" in md


def test_sprint_test_gate_runs_the_complete_repository_suite():
    source = (ROOT_DIR / "tools" / "automation" / "kain_daily_sprint.py").read_text(encoding="utf-8")
    assert '"pytest tests -q"' in source
    assert '"tests", "-q"' in source
    assert '"tests/unit", "tests/boot/test_osdev_and_pendrives.py"' not in source


def test_powershell_automation_scripts_syntax_and_contracts():
    reg_ps1 = ROOT_DIR / "tools" / "automation" / "register_schedule.ps1"
    run_ps1 = ROOT_DIR / "tools" / "automation" / "run_sprint_cycle.ps1"
    assert reg_ps1.is_file() and run_ps1.is_file()

    reg_txt = reg_ps1.read_text(encoding="utf-8")
    run_txt = run_ps1.read_text(encoding="utf-8")

    # Verify PowerShell 5.1 Task Scheduler pattern & safe non-elevated settings
    assert "KAIN_OS_Daily_Sprint" in reg_txt
    assert 'New-ScheduledTaskTrigger -Daily -At "09:00"' in reg_txt
    assert "$Trigger.Repetition = $RepTrigger.Repetition" in reg_txt
    assert "-RepetitionDuration (New-TimeSpan -Hours 12)" in reg_txt
    assert "-RunLevel Limited" in reg_txt
    assert "-WakeToRun:$false" in reg_txt
    assert "-AllowStartIfOnBatteries" in reg_txt
    assert "-DontStopIfGoingOnBatteries" in reg_txt

    assert "ValueFromRemainingArguments" in run_txt
    assert "kain_daily_sprint.py" in run_txt
    assert "latest_sprint.log" in run_txt
    assert "Copy-Item" in run_txt

    # Validate zero PowerShell parse errors when powershell.exe is present
    if sys.platform == "win32":
        check_cmd = (
            "$errs = $null; "
            f"[void][System.Management.Automation.Language.Parser]::ParseFile('{reg_ps1}', [ref]$null, [ref]$errs); "
            "if ($errs.Count -gt 0) { $errs | ForEach-Object { Write-Error $_ }; exit 1 }; "
            f"[void][System.Management.Automation.Language.Parser]::ParseFile('{run_ps1}', [ref]$null, [ref]$errs); "
            "if ($errs.Count -gt 0) { $errs | ForEach-Object { Write-Error $_ }; exit 1 }; "
            "Write-Output 'PS_PARSE_OK'"
        )
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", check_cmd],
            capture_output=True,
            text=True,
            check=True,
        )
        assert "PS_PARSE_OK" in res.stdout
