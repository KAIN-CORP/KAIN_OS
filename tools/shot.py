#!/usr/bin/env python3
"""
tools/shot.py — Launch KAIN_OS at a device profile, boot, and save screenshot to screens/<profile>_<screen>.png
Apache-2.0 | KAIN CORP
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DESKTOP = ROOT_DIR / "tools" / "simulator" / "kain_live_desktop.py"


def main():
    parser = argparse.ArgumentParser(description="Capture KAIN_OS live UI screenshot")
    parser.add_argument("--profile", default="laptop_1920x1080",
                        choices=["phone_390x844", "tablet_820x1180", "laptop_1920x1080", "small_laptop_1366x768"])
    parser.add_argument("--screen", default="home")
    parser.add_argument("--theme", default=None)
    parser.add_argument("--app", default=None)
    args = parser.parse_args()

    out = ROOT_DIR / "screens" / f"{args.profile}_{args.screen}.png"
    cmd = [sys.executable, str(DESKTOP), "--profile", args.profile, "--screenshot", str(out)]
    if args.theme:
        cmd.extend(["--theme", args.theme])
    if args.app:
        cmd.extend(["--open-app", args.app])

    subprocess.run(cmd, check=True)
    if not out.exists():
        raise SystemExit(f"Screenshot was not created: {out}")


if __name__ == "__main__":
    main()
