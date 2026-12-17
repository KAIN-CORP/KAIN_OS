#!/usr/bin/env python3
"""
test_layout_overlaps.py — Phase 3 Automated Layout, Truncation & Overlap Regression Tests
"""

import sys
import tkinter as tk
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from ui.layout_engine import Rect, clamp_laptop_window, compute_mobile_grid, truncate_ellipsis
from legacy.simulator.kain_live_desktop import KainMasterOSApp


class TestLayoutAndOverlaps(unittest.TestCase):
    def test_mobile_grid_has_zero_overlaps_across_sizes(self):
        for pw, ph in [(320, 580), (360, 680), (412, 820)]:
            lay = compute_mobile_grid(100, 50, pw, ph, cols=4, rows=4)
            w0, w1 = lay["widgets"]
            self.assertFalse(w0.intersects(w1), f"Widgets overlap at {pw}x{ph}")
            dock = lay["dock"]
            for i, ir in enumerate(lay["icons"]):
                self.assertFalse(ir.intersects(w0), f"Icon {i} overlaps widget 0 at {pw}x{ph}")
                self.assertFalse(ir.intersects(w1), f"Icon {i} overlaps widget 1 at {pw}x{ph}")
                self.assertFalse(ir.intersects(dock), f"Icon {i} overlaps dock at {pw}x{ph}")
                for j, jr in enumerate(lay["icons"]):
                    if i < j:
                        self.assertFalse(ir.intersects(jr), f"Icon {i} overlaps icon {j} at {pw}x{ph}")

    def test_ellipsis_truncation_respects_max_px(self):
        measure = lambda s: len(s) * 8
        out = truncate_ellipsis("KAIN Sheets Ultra Long Title", 80, measure)
        self.assertLessEqual(measure(out), 80)
        self.assertTrue(out.endswith("…"))

    def test_laptop_window_never_overlaps_top_bar_or_dock(self):
        for sw, sh in [(980, 660), (1280, 840), (1920, 1080)]:
            r = clamp_laptop_window(10, 10, 900, 700, sw, sh)
            self.assertGreaterEqual(r.x, 104)
            self.assertGreaterEqual(r.y, 74)
            self.assertLessEqual(r.y2, sh - 86)

    def test_simulator_top_bar_pills_have_zero_overlap(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk runtime/display unavailable: {exc}")
        try:
            app = KainMasterOSApp(root, test_mode=True)
            for w, h in [(980, 660), (1280, 840), (1920, 1080)]:
                app.w, app.h = w, h
                app.recompute_layout()
                app.render_screen()
                bounds = sorted(app.top_pill_bounds, key=lambda b: b[0])
                for i in range(len(bounds) - 1):
                    self.assertLess(bounds[i][1], bounds[i + 1][0], f"Top bar pills overlap at {w}x{h}: {bounds}")
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
