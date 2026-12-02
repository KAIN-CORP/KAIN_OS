#!/usr/bin/env python3
"""
screenshot_matrix.py — capture every built-in app at phone/tablet/laptop sizes,
verify non-blank + correct size, emit a contact sheet + report.

Usage: python tools/screenshot_matrix.py [--apps a,b,c] [--out DIR]
Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "tools" / "simulator" / "kain_live_desktop.py"

PROFILES = {
    "phone": "phone_390x844",
    "tablet": "tablet_820x1180",
    "laptop": "laptop_1920x1080",
}
EXPECTED = {"phone": (390, 844), "tablet": (820, 1180), "laptop": (1920, 1080)}

# Built-in apps (app_id) from KAIN_OS shell.
APPS = [
    "settings", "explorer", "web", "docs", "sheets", "slides", "reader", "music",
    "terminal", "notes", "calculator", "phone", "messages", "mail", "calendar",
    "camera", "weather", "clock", "security", "store", "health", "photos",
]


def _nonblank(path: Path) -> bool:
    try:
        from PIL import Image
        img = Image.open(path).convert("RGB")
        colors = img.getcolors(maxcolors=1 << 24) or []
        return len(colors) > 1
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", default=None)
    ap.add_argument("--out", default=str(ROOT / "screens" / "matrix"))
    args = ap.parse_args()
    out_dir = Path(args.out); out_dir.mkdir(parents=True, exist_ok=True)
    apps = args.apps.split(",") if args.apps else APPS

    from PIL import Image, ImageDraw

    report = {"apps": apps, "profiles": PROFILES, "expected": EXPECTED, "results": []}
    thumbs = []
    for app in apps:
        for dev, profile in PROFILES.items():
            fname = f"{app}_{dev}.png"
            out = out_dir / fname
            cmd = [sys.executable, str(DESKTOP), "--profile", profile, "--screenshot", str(out), "--open-app", app]
            ok = True; note = ""
            try:
                subprocess.run(cmd, check=True, capture_output=True, timeout=120)
            except Exception as exc:  # noqa
                ok = False; note = type(exc).__name__
            exists = out.exists()
            size_ok = False
            if exists:
                try:
                    from PIL import Image
                    with Image.open(out) as im:
                        size_ok = (im.width, im.height) == EXPECTED[dev]
                except Exception:
                    size_ok = False
            nonblank = _nonblank(out) if exists else False
            report["results"].append({
                "app": app, "device": dev, "file": fname, "exists": exists,
                "size_ok": size_ok, "nonblank": nonblank, "ok": ok and exists and nonblank,
                "note": note,
            })
            if exists:
                thumbs.append((app, dev, out))

    # contact sheet
    if thumbs:
        cols = len(PROFILES); rows = len(apps)
        cell = 240; pad = 8
        sheet = Image.new("RGB", (cols * cell + pad * (cols + 1), rows * cell + pad * (rows + 1)), (11, 10, 18))
        draw = ImageDraw.Draw(sheet)
        app_index = {a: i for i, a in enumerate(apps)}
        dev_index = {d: i for i, d in enumerate(PROFILES)}
        for app, dev, path in thumbs:
            try:
                im = Image.open(path).convert("RGB")
                im.thumbnail((cell - pad, cell - pad - 14))
                r = app_index[app]; cidx = dev_index[dev]
                x = pad + cidx * (cell + pad); y = pad + r * (cell + pad)
                sheet.paste(im, (x + (cell - im.width) // 2, y + 14 + (cell - 14 - im.height) // 2))
                draw.text((x + 4, y + 2), f"{app} · {dev}", fill=(242, 240, 255))
            except Exception:
                pass
        sheet_path = out_dir / "CONTACT_SHEET.png"
        sheet.save(sheet_path)
        report["contact_sheet"] = str(sheet_path)

    report_path = out_dir / "MATRIX_REPORT.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    total = len(report["results"]); ok = sum(1 for r in report["results"] if r["ok"])
    print(f"[MATRIX] {ok}/{total} app-screens ok; report={report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
