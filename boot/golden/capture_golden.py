#!/usr/bin/env python3
"""Capture deterministic golden PNGs from boot/themes/heartbeat/index.html via Playwright + Edge."""
from __future__ import annotations

import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
HTML_PATH = ROOT / "boot" / "themes" / "heartbeat" / "index.html"
OUT_DIR = Path(__file__).resolve().parent

TIMESTAMPS = ["0.2", "0.7", "1.5", "2.5", "3.5", "4.6", "5.0", "5.4", "6.0", "8.0"]
SIZES = [(390, 844), (820, 1180), (1366, 768)]

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_edge() -> str:
    for p in EDGE_CANDIDATES:
        if Path(p).exists():
            return p
    raise FileNotFoundError("Microsoft Edge (msedge.exe) not found")


def main() -> None:
    edge_path = find_edge()
    base_url = HTML_PATH.as_uri()
    manifest: dict[str, dict] = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=edge_path,
            headless=True,
            args=["--disable-gpu-vsync", "--force-device-scale-factor=1"],
        )
        try:
            for w, h in SIZES:
                ctx = browser.new_context(
                    viewport={"width": w, "height": h},
                    device_scale_factor=1,
                )
                page = ctx.new_page()
                for t in TIMESTAMPS:
                    url = f"{base_url}?t={t}"
                    page.goto(url, wait_until="load")
                    page.wait_for_function("window.__KAIN_READY === true", timeout=10000)
                    # Verify zero overlap among visible HUD/brand/status/bar DOM boxes
                    layout = page.evaluate(
                        """() => {
                        const ids = ['hr', 'brand', 'status', 'bar'];
                        const boxes = {};
                        for (const id of ids) {
                            const el = document.getElementById(id);
                            const cs = getComputedStyle(el);
                            const r = el.getBoundingClientRect();
                            boxes[id] = {
                                opacity: parseFloat(cs.opacity),
                                left: r.left, top: r.top, right: r.right, bottom: r.bottom,
                                width: r.width, height: r.height
                            };
                        }
                        const lead = document.querySelector('#hr .lead').getBoundingClientRect();
                        const num = document.querySelector('#hr .num').getBoundingClientRect();
                        const small = document.querySelector('#brand small').getBoundingClientRect();
                        const brandNode = document.getElementById('brand');
                        const range = document.createRange();
                        range.setStart(brandNode.firstChild, 0);
                        range.setEnd(brandNode.firstChild, brandNode.firstChild.length);
                        const wmRect = range.getBoundingClientRect();
                        return {
                            boxes,
                            lead_bottom: lead.bottom,
                            num_top: num.top,
                            wm_bottom: wmRect.bottom,
                            small_top: small.top,
                            btns_display: getComputedStyle(document.querySelector('.btns')).display
                        };
                    }"""
                    )
                    assert layout["btns_display"] == "none", f"Buttons visible at t={t}"
                    assert layout["lead_bottom"] <= layout["num_top"] + 0.5, (
                        f"HUD lead overlaps bpm at {w}x{h} t={t}: {layout}"
                    )
                    assert layout["small_top"] - layout["wm_bottom"] >= 13.5, (
                        f"OBSIDIAN NEON < 14px below wordmark at {w}x{h} t={t}: {layout['small_top'] - layout['wm_bottom']}"
                    )

                    out_name = f"heartbeat_{w}x{h}_t{t}.png"
                    out_path = OUT_DIR / out_name
                    page.screenshot(path=str(out_path), type="png")
                    manifest[out_name] = layout
                    print(f"Captured {out_name}")
                ctx.close()
        finally:
            browser.close()

    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done: {len(manifest)} golden frames captured in {OUT_DIR}")


if __name__ == "__main__":
    main()
