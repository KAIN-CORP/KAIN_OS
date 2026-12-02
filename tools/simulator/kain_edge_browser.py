#!/usr/bin/env python3
"""
kain_edge_browser.py — KAIN Web on a real Chromium (WebView2) engine (pywebview). No trademarked branding.
Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import argparse
import sys
import urllib.parse


def normalize_url(raw: str) -> str:
    u = raw.strip()
    if not u:
        return "kain://newtab"
    if u == "kain://newtab" or u.startswith("kain://"):
        return u
    if u.startswith("search://"):
        q = u[len("search://"):]
        return "https://www.google.com/search?q=" + urllib.parse.quote(q)
    if not u.startswith("http://") and not u.startswith("https://"):
        if "." not in u.split("/")[0]:
            return "https://www.google.com/search?q=" + urllib.parse.quote(u)
        return "https://" + u
    return u


def main():
    parser = argparse.ArgumentParser(description="KAIN Web")
    parser.add_argument("url", nargs="?", default="kain://newtab")
    parser.add_argument("--x", type=int, default=None)
    parser.add_argument("--y", type=int, default=None)
    parser.add_argument("--w", type=int, default=1100)
    parser.add_argument("--h", type=int, default=720)
    parser.add_argument("--test", action="store_true", help="Verify Chromium WebView2 API and exit")
    args = parser.parse_args()

    import webview

    target = normalize_url(args.url)
    if args.test:
        print(f"[KAIN_WEB] Chromium (WebView2) API ready. Normalized URL: {target}")
        return

    win = webview.create_window(
        title="KAIN Web",
        url=target,
        width=args.w,
        height=args.h,
        x=args.x,
        y=args.y,
        resizable=True,
        text_select=True,
    )
    webview.start(gui="edgechromium", private_mode=False)


if __name__ == "__main__":
    main()
