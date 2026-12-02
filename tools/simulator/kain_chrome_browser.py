#!/usr/bin/env python3
"""
kain_chrome_browser.py — KAIN_OS Inbuilt Chrome / Chromium Browser Launcher
Apache-2.0 | KAIN CORP

Uses Google Chrome (--app mode) if chrome.exe is installed on the host;
otherwise runs the built-in Chromium WebView2 engine (pywebview edgechromium)
with Google as the default homepage and search engine.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path


def find_chrome_exe() -> str | None:
    candidates = [
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return str(c)
    return None


def normalize_url(raw: str) -> str:
    u = raw.strip()
    if not u:
        return "https://www.google.com"
    if u.startswith("search://"):
        q = u[len("search://"):]
        return "https://www.google.com/search?q=" + urllib.parse.quote(q)
    if not u.startswith("http://") and not u.startswith("https://") and not u.startswith("file://"):
        if "." not in u.split("/")[0]:
            return "https://www.google.com/search?q=" + urllib.parse.quote(u)
        return "https://" + u
    return u


def main():
    parser = argparse.ArgumentParser(description="KAIN Chrome — Inbuilt Chromium Browser")
    parser.add_argument("url", nargs="?", default="https://www.google.com")
    parser.add_argument("--w", type=int, default=1140)
    parser.add_argument("--h", type=int, default=740)
    parser.add_argument("--test", action="store_true", help="Verify Chrome/Chromium engine and exit")
    args = parser.parse_args()

    target = normalize_url(args.url)
    chrome_exe = find_chrome_exe()
    if args.test:
        engine = f"Google Chrome ({chrome_exe})" if chrome_exe else "Chromium WebView2 (edgechromium)"
        print(f"[KAIN_CHROME] Engine={engine} | URL={target}")
        return

    if chrome_exe:
        subprocess.Popen([chrome_exe, f"--app={target}", f"--window-size={args.w},{args.h}"])
        return

    import webview
    webview.create_window(
        title="KAIN Chrome — Chromium Engine",
        url=target,
        width=args.w,
        height=args.h,
        resizable=True,
        text_select=True,
    )
    webview.start(gui="edgechromium", private_mode=False)


if __name__ == "__main__":
    main()
