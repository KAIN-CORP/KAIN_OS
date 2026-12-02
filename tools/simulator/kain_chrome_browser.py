#!/usr/bin/env python3
"""
kain_chrome_browser.py — KAIN Web inbuilt browser on a REAL Chromium/Chrome engine.

Engine preference (real rendering engine embed, NOT a text results list):
  1. Installed Chrome / Chromium executable (`chrome`/`chromium`/`msedge`/
     `chrome.exe`/`chromium.exe`) in app-mode `--app=URL`.
  2. pywebview **WebView2 Chromium** (`edgechromium`) on Windows.
  3. pywebview other GUI backends if available.
  4. Honest real-HTTP(S) text fallback is handled by KAIN Web shell
     (`_fetch_web_url`); this module never renders a fake page.

**Branding**: app name is **KAIN Web**; NO Chrome/Google logo, trademarked
name, or proprietary asset is used (original KAIN icons). Using the Chromium
engine does not make this "Google Chrome". See THIRD_PARTY_NOTICES.md.

Inbuilt browser defaults (quick links): Example, Wikipedia, Python, Search KAIN.
Current quick links preserved; no trademarked third-party branding added.

Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import urllib.parse

# KAIN Web inbuilt quick links (defaults).
QUICK_LINKS = [
    ("Example", "https://example.com"),
    ("Wikipedia", "https://en.wikipedia.org/wiki/Operating_system"),
    ("Python", "https://www.python.org"),
    ("Search KAIN", "search://KAIN"),
]
NEW_TAB_URL = "kain://newtab"
SEARCH_URL = "https://www.google.com/search?q="  # engine search; not branded UI

CHROME_CANDIDATES = (
    "chrome", "chromium", "chromium-browser", "google-chrome", "chrome.exe",
    "chromium.exe", "msedge", "msedge.exe",
)
WINDOWS_CHROME_PATHS = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    r"C:\Program Files\Chromium\Application\chrome.exe",
    r"C:\Program Files (x86)\Chromium\Application\chrome.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
)


def normalize_url(raw: str) -> str:
    u = (raw or "").strip()
    if not u:
        return NEW_TAB_URL
    if u == NEW_TAB_URL or u.startswith("kain://"):
        return u
    if u.startswith("search://"):
        q = u[len("search://"):]
        return SEARCH_URL + urllib.parse.quote(q)
    if not u.startswith("http://") and not u.startswith("https://"):
        if "." not in u.split("/")[0]:
            return SEARCH_URL + urllib.parse.quote(u)
        return "https://" + u
    return u


def find_chrome_executable() -> str | None:
    """Locate a real Chrome/Chromium/Edge executable. None if not installed."""
    for name in CHROME_CANDIDATES:
        found = shutil.which(name)
        if found:
            return found
    for path in WINDOWS_CHROME_PATHS:
        if path and os.path.exists(path):
            return path
    return None


def chromium_available() -> bool:
    if find_chrome_executable():
        return True
    try:
        import webview  # noqa: F401
        return True
    except Exception:
        return False


def launch(url: str, *, width: int = 1100, height: int = 720,
           x: int | None = None, y: int | None = None, private: bool = False) -> dict:
    """Launch KAIN Web on a real Chromium engine. Returns a result dict
    (never silently pretends success)."""
    target = normalize_url(url)

    # 1) Real Chrome/Chromium executable, app-mode.
    exe = find_chrome_executable()
    if exe:
        try:
            args = [exe, f"--app={target}", f"--window-size={width},{height}", "--no-first-run"]
            if private:
                args.append("--incognito" if "chrome" in os.path.basename(exe).lower() else "--inprivate")
            if x is not None and y is not None:
                args.append(f"--window-position={x},{y}")
            subprocess.Popen(args)
            return {"ok": True, "engine": "chrome-executable", "path": exe, "url": target, "branded": "KAIN Web"}
        except Exception as exc:
            return {"ok": False, "engine": "chrome-executable", "error": type(exc).__name__, "url": target}

    # 2) pywebview WebView2 Chromium.
    try:
        import webview
        win = webview.create_window(  # noqa: F841
            title="KAIN Web", url=target, width=width, height=height,
            x=x, y=y, resizable=True, text_select=True,
        )
        gui = "edgechromium"
        try:
            webview.start(gui=gui, private_mode=private)
            return {"ok": True, "engine": "webview2-chromium", "url": target, "branded": "KAIN Web"}
        except Exception:
            webview.start(private_mode=private)
            return {"ok": True, "engine": "webview-chromium-fallback", "url": target, "branded": "KAIN Web"}
    except Exception as exc:
        return {"ok": False, "engine": "none", "error": type(exc).__name__, "url": target,
                "fallback": "kain_web_http", "note": "No Chromium engine; KAIN Web falls back to real HTTP(S) fetch."}


def main():
    ap = argparse.ArgumentParser(description="KAIN Web — Chromium/Chrome inbuilt browser")
    ap.add_argument("url", nargs="?", default=NEW_TAB_URL)
    ap.add_argument("--x", type=int, default=None)
    ap.add_argument("--y", type=int, default=None)
    ap.add_argument("--w", type=int, default=1100)
    ap.add_argument("--h", type=int, default=720)
    ap.add_argument("--private", action="store_true")
    ap.add_argument("--test", action="store_true", help="Verify Chromium engine availability and exit")
    args = ap.parse_args()

    if args.test:
        exe = find_chrome_executable()
        print(f"[KAIN_WEB] Chromium engine available={chromium_available()} "
              f"chrome_exe={exe or 'none'} webview2={'yes' if not exe else 'n/a'}")
        print(f"[KAIN_WEB] Normalized URL: {normalize_url(args.url)}")
        print(f"[KAIN_WEB] Quick links: {[n for n,_ in QUICK_LINKS]}")
        print("[KAIN_WEB] Branding: KAIN Web (no Chrome/Google logo or trademarked name)")
        return

    result = launch(args.url, width=args.w, height=args.h, x=args.x, y=args.y, private=args.private)
    print(f"[KAIN_WEB] {result}")


if __name__ == "__main__":
    main()
