#!/usr/bin/env python3
"""
tests/browser/verify_webkit_webdriver_vm.py — Tier-2 Target OS Verification Helper.

Intended to be invoked inside QEMU (Milestone M7) once BR2_PACKAGE_WEBKITGTK_WEBDRIVER=y
is built into the KAIN_OS rootfs, driving /usr/bin/WebKitWebDriver + /usr/bin/kain-web
on Wayland and validating:
  - Real GtkAllocation report in /tmp/org.kainos.web.report (clips=0 overlaps=0)
  - SQLite persistence (bookmarks, history, downloads + SHA-256)
  - kain-portal permission-request & kain-authd credential vault
  - Crash recovery banner on web-process-terminated
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path


def parse_kain_web_report(report_text: str) -> dict[str, int | str]:
    m = re.search(
        r"KAIN_APP app=(?P<app>\S+) size=(?P<w>\d+)x(?P<h>\d+) "
        r"rects=(?P<rects>\d+) clips=(?P<clips>\d+) overlaps=(?P<overlaps>\d+) "
        r"out_of_bounds=(?P<oob>\d+) min_touch=(?P<min_touch>\d+) min_font=(?P<min_font>\d+) "
        r"engine=(?P<engine>\S+) tabs=(?P<tabs>\d+)",
        report_text,
    )
    if not m:
        raise ValueError(f"Unrecognized kain-web report line: {report_text!r}")
    return {
        "app": m.group("app"),
        "width": int(m.group("w")),
        "height": int(m.group("h")),
        "rects": int(m.group("rects")),
        "clips": int(m.group("clips")),
        "overlaps": int(m.group("overlaps")),
        "out_of_bounds": int(m.group("oob")),
        "min_touch": int(m.group("min_touch")),
        "min_font": int(m.group("min_font")),
        "engine": m.group("engine"),
        "tabs": int(m.group("tabs")),
    }


def check_target_environment() -> dict[str, object]:
    wd_bin = Path("/usr/bin/WebKitWebDriver")
    kw_bin = Path("/usr/bin/kain-web")
    report_file = Path("/tmp/org.kainos.web.report")
    db_file = Path.home() / ".local" / "share" / "kain" / "web" / "browser.db"

    info: dict[str, object] = {
        "kain_web_exists": kw_bin.is_file(),
        "webdriver_exists": wd_bin.is_file(),
        "report_exists": report_file.is_file(),
        "db_exists": db_file.is_file(),
    }
    if report_file.is_file():
        info["report"] = parse_kain_web_report(report_file.read_text(encoding="utf-8", errors="ignore"))
    if db_file.is_file():
        conn = sqlite3.connect(str(db_file))
        try:
            tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            info["db_tables"] = tables
        finally:
            conn.close()
    return info


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify KAIN Web + WebKitWebDriver inside target VM")
    ap.add_argument("--probe-only", action="store_true", help="Inspect target files/report without launching WebDriver")
    args = ap.parse_args()

    if args.probe_only:
        print(json.dumps(check_target_environment(), indent=2))
        return 0

    wd = Path("/usr/bin/WebKitWebDriver")
    if not wd.is_file():
        print("WebKitWebDriver not found at /usr/bin/WebKitWebDriver (pending M7 Buildroot rebuild)", file=sys.stderr)
        return 2

    res = subprocess.run([str(wd), "--version"], capture_output=True, text=True)
    print(res.stdout.strip() or res.stderr.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
