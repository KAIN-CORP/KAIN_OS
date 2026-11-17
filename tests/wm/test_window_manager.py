"""
test_window_manager.py — KAIN_OS Window Manager & Desktop Parity Test Suite
Tests WindowManager, Snap Zones, Virtual Desktops, SnapLayoutOverlay, and TaskSwitcher.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from shell.wm import WindowManager, WindowState, VirtualDesktopManager, TaskSwitcher, SnapLayoutOverlay


class TestWindowManager(unittest.TestCase):
    def setUp(self):
        self.wm = WindowManager(canvas=None, screen_w=1200, screen_h=800)

    def test_open_window(self):
        wid = self.wm.open_window("browser", "Browser", w=800, h=600)
        self.assertIsNotNone(wid)
        win = self.wm.get_window(wid)
        self.assertEqual(win.title, "Browser")
        self.assertEqual(win.w, 800)
        self.assertEqual(win.h, 600)

    def test_snap_left_half(self):
        wid = self.wm.open_window("calc", "Calculator")
        self.wm.snap_window(wid, "LEFT_HALF")
        win = self.wm.get_window(wid)
        self.assertEqual(win.x, 0)
        self.assertEqual(win.w, 600)
        self.assertEqual(win.snap_zone, "LEFT_HALF")

    def test_snap_right_half(self):
        wid = self.wm.open_window("calc", "Calculator")
        self.wm.snap_window(wid, "RIGHT_HALF")
        win = self.wm.get_window(wid)
        self.assertEqual(win.x, 600)
        self.assertEqual(win.w, 600)

    def test_maximize_restore(self):
        wid = self.wm.open_window("calc", "Calculator", w=500, h=400)
        self.wm.maximize_window(wid)
        win = self.wm.get_window(wid)
        self.assertTrue(win.is_maximized)
        self.assertEqual(win.w, 1200)

        # Restore
        self.wm.restore_window(wid)
        self.assertFalse(win.is_maximized)
        self.assertEqual(win.w, 500)

    def test_minimize_restore(self):
        wid = self.wm.open_window("notes", "Notes")
        self.wm.minimize_window(wid)
        self.assertTrue(self.wm.get_window(wid).is_minimized)
        self.wm.restore_window(wid)
        self.assertFalse(self.wm.get_window(wid).is_minimized)

    def test_close_window(self):
        wid = self.wm.open_window("term", "Terminal")
        self.wm.close_window(wid)
        self.assertIsNone(self.wm.get_window(wid))

    def test_z_order_bring_to_front(self):
        w1 = self.wm.open_window("app1", "App 1")
        w2 = self.wm.open_window("app2", "App 2")
        self.wm.bring_to_front(w1)
        self.assertEqual(self.wm._z_stack[-1], w1)


class TestVirtualDesktops(unittest.TestCase):
    def setUp(self):
        self.vdm = VirtualDesktopManager()

    def test_init_desktops(self):
        desktops = self.vdm.list_desktops()
        self.assertGreaterEqual(len(desktops), 2)

    def test_create_and_switch(self):
        d3 = self.vdm.create_desktop("Workspace 3")
        self.assertEqual(d3.name, "Workspace 3")
        self.vdm.set_active_desktop(d3.id)
        self.assertEqual(self.vdm.get_active_desktop().id, d3.id)

    def test_assign_window(self):
        d1 = self.vdm.list_desktops()[0]
        self.vdm.assign_window("win-123", d1.id)
        self.vdm.set_active_desktop(d1.id)
        self.assertTrue(self.vdm.is_window_visible("win-123"))

        # Switch away
        self.vdm.next_desktop()
        self.assertFalse(self.vdm.is_window_visible("win-123"))


class TestTaskSwitcher(unittest.TestCase):
    def test_cycle_windows(self):
        selected = []
        ts = TaskSwitcher(on_select=lambda wid: selected.append(wid))
        windows = [
            {"id": "w1", "title": "Browser"},
            {"id": "w2", "title": "Editor"},
            {"id": "w3", "title": "Terminal"},
        ]
        ts.start_switch(windows)
        self.assertTrue(ts.is_active)
        cur = ts.get_selected()
        self.assertEqual(cur["id"], "w2")

        cur2 = ts.next()
        self.assertEqual(cur2["id"], "w3")

        chosen = ts.confirm()
        self.assertEqual(chosen, "w3")
        self.assertEqual(selected, ["w3"])
        self.assertFalse(ts.is_active)


class TestSnapLayoutOverlay(unittest.TestCase):
    def test_overlay_creation(self):
        overlay = SnapLayoutOverlay(canvas=None)
        overlay.show(100, 100)
        self.assertTrue(overlay.is_visible)
        overlay.hide()
        self.assertFalse(overlay.is_visible)


if __name__ == "__main__":
    unittest.main()
