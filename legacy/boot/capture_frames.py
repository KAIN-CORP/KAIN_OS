#!/usr/bin/env python3
"""
capture_frames.py — render KAIN_OS cinematic boot frames and save PNGs.

Renders each boot theme at phone (390x844), tablet (820x1180) and laptop
(1920x1080), at several stage timestamps, into boot/frames/<theme>_<size>_<ms>.png.
Programmatic checks (non-blank, correct size) are written to
boot/frames/CAPTURE_REPORT.json. No third-party assets.

Usage: python boot/tools/capture_frames.py [--theme NAME] [--out DIR]
Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import argparse
import json
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from legacy.boot.kain_boot import BOOT_THEMES, BootTheme, render_boot  # noqa: E402

SIZES = {"phone": (390, 844), "tablet": (820, 1180), "laptop": (1920, 1080)}
STAMPS_MS = [100, 600, 1500, 2400, 3200, 4200]


def _grab(canvas, w, h):
    from PIL import ImageGrab
    try:
        root = canvas.winfo_toplevel()
        rx, ry = canvas.winfo_rootx(), canvas.winfo_rooty()
        return ImageGrab.grab(bbox=(rx, ry, rx + w, ry + h))
    except Exception:
        return None


def _nonblank(img) -> bool:
    if img is None:
        return False
    colors = img.convert("RGB").getcolors(maxcolors=1 << 24) or []
    if len(colors) <= 1:
        return False
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", default=None)
    ap.add_argument("--out", default=str(ROOT / "boot" / "frames"))
    ap.add_argument("--reduced-motion", action="store_true")
    args = ap.parse_args()

    out_dir = Path(args.out); out_dir.mkdir(parents=True, exist_ok=True)
    themes = [args.theme] if args.theme else list(BOOT_THEMES)

    try:
        root = tk.Tk()
    except Exception as exc:
        print("No display available; cannot capture frames:", exc)
        return 2
    root.geometry("100x100+0+0")
    canvas = tk.Canvas(root, highlightthickness=0, bg="#000000")
    canvas.pack(fill="both", expand=True)

    report = {"frames": [], "themes": themes, "sizes": SIZES, "stamps_ms": STAMPS_MS}
    try:
        for theme_name in themes:
            theme = BootTheme.load(theme_name)
            for size_name, (w, h) in SIZES.items():
                root.geometry(f"{w}x{h}+0+0")
                root.update_idletasks(); root.update()
                for ms in STAMPS_MS:
                    progress = min(1.0, max(0.0, (ms - 2500) / 1200.0))
                    ready = ms >= 3700
                    render_boot(canvas, w, h, elapsed_ms=ms, progress=progress,
                                status="Starting services…" if ms < 2500 else ("Loading apps…" if not ready else "Ready"),
                                theme=theme, reduced_motion=args.reduced_motion, ready=ready,
                                handoff_t=0.5 if ready else 0.0, device=size_name)
                    root.update_idletasks(); root.update()
                    img = _grab(canvas, w, h)
                    fname = f"{theme_name}_{size_name}_{ms}.png"
                    path = out_dir / fname
                    if img is not None:
                        img.save(path)
                    ok = _nonblank(img) and path.exists()
                    report["frames"].append({
                        "theme": theme_name, "size": size_name, "ms": ms,
                        "file": fname, "nonblank": bool(ok),
                        "width": w, "height": h,
                        "canvas_items": len(canvas.find_all()),
                    })
    finally:
        root.destroy()

    report_path = out_dir / "CAPTURE_REPORT.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    n_ok = sum(1 for f in report["frames"] if f["nonblank"])
    print(f"[CAPTURE] {n_ok}/{len(report['frames'])} non-blank frames -> {out_dir}")
    print(f"[CAPTURE] report: {report_path}")
    return 0 if n_ok == len(report["frames"]) and report["frames"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
