#!/usr/bin/env python3
"""Windows Heartbeat Boot Preview Launcher using Microsoft Edge / WebView2 app mode."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
THEMES_DIR = ROOT / "boot" / "themes"

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
]


def find_edge() -> Path:
    for candidate in EDGE_CANDIDATES:
        if str(candidate) and candidate.is_file():
            return candidate
    raise FileNotFoundError("Microsoft Edge (msedge.exe) not found on Windows host")


def build_launch_command(
    theme: str = "heartbeat",
    width: int = 1366,
    height: int = 768,
    t: float | None = None,
    reduced_motion: bool = False,
) -> tuple[list[str], str]:
    html_path = THEMES_DIR / theme / "index.html"
    if not html_path.is_file():
        raise FileNotFoundError(f"Theme entry not found: {html_path}")

    edge_exe = find_edge()
    url = html_path.as_uri()
    params: dict[str, str] = {}
    if t is not None:
        params["t"] = str(t)
    if reduced_motion:
        params["reduced"] = "1"
    if params:
        url = f"{url}?{urlencode(params)}"

    cmd = [
        str(edge_exe),
        f"--app={url}",
        f"--window-size={width},{height}",
        "--disable-features=TranslateUI",
        "--no-first-run",
    ]
    return cmd, url


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KAIN_OS Windows Heartbeat Boot Preview (Edge WebView/App)")
    parser.add_argument("--theme", default="heartbeat", help="Boot theme directory under boot/themes/")
    parser.add_argument("--width", type=int, default=1366, help="Window width in pixels")
    parser.add_argument("--height", type=int, default=768, help="Window height in pixels")
    parser.add_argument("--t", type=float, default=None, help="Freeze animation at deterministic timestamp (seconds)")
    parser.add_argument("--reduced-motion", action="store_true", help="Preview reduced-motion state")
    parser.add_argument("--check", action="store_true", help="Validate Edge + theme HTML and print command without launching GUI")
    parser.add_argument("--wait", action="store_true", help="Wait for Edge window to close before exiting")
    args = parser.parse_args(argv)

    cmd, url = build_launch_command(
        theme=args.theme,
        width=args.width,
        height=args.height,
        t=args.t,
        reduced_motion=args.reduced_motion,
    )
    if args.check:
        print(f"PREVIEW_OK edge={cmd[0]} url={url}")
        return 0

    proc = subprocess.Popen(cmd)
    if args.wait:
        return proc.wait()
    print(f"Launched KAIN_OS preview (PID {proc.pid}): {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
