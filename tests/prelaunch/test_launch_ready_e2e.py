#!/usr/bin/env python3
"""
test_launch_ready_e2e.py — Complete Boot, UI Button, Search, and App E2E Verification.
"""

from __future__ import annotations

import sys
import tkinter as tk
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from services.store.kain_app_catalog import APP_CATALOG
from legacy.simulator.kain_live_desktop import KainMasterOSApp


class _Evt:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y


class TestLaunchReadyE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.app = KainMasterOSApp(cls.root, test_mode=False)

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def _win_body(self, app_id: str) -> tuple[int, int, int, int]:
        win = self.app.laptop_windows[app_id]
        return win["x"] + 14, win["y"] + 44, win["w"] - 28, win["h"] - 58

    def test_01_boot_preload_and_top_bar_pills(self):
        self.app.state = "BOOT"
        self.app.render_screen()
        self.root.update()
        self.app.show_lockscreen()
        self.root.update()
        self.assertGreaterEqual(self.app.boot_preload_info["total_preloaded"], len(APP_CATALOG))
        self.assertIn("edge", self.app.app_catalog.installed)
        self.assertIn("firefox", self.app.app_catalog.installed)

        self.app.device_mode = "LAPTOP"
        self.app.state = "DESKTOP"
        self.app.render_screen()
        self.root.update()

        # Click Shield pill in top bar to toggle Lockdown Mode
        shield_bounds = [b for b in self.app.top_pill_bounds if b[2] == "fusion_shield"]
        self.assertEqual(len(shield_bounds), 1)
        sx = (shield_bounds[0][0] + shield_bounds[0][1]) // 2
        self.app.on_canvas_click(_Evt(sx, 19))
        self.assertTrue(self.app.fusion.lockdown.is_locked_down)
        # Toggle back off
        shield_bounds = [b for b in self.app.top_pill_bounds if b[2] == "fusion_shield"]
        sx = (shield_bounds[0][0] + shield_bounds[0][1]) // 2
        self.app.on_canvas_click(_Evt(sx, 19))
        self.assertFalse(self.app.fusion.lockdown.is_locked_down)

    def test_02_google_files_explorer_categories_and_preview(self):
        self.app.device_mode = "LAPTOP"
        self.app.state = "DESKTOP"
        self.app.laptop_windows.clear()
        self.app.launch_app("explorer")
        self.root.update()
        cx, cy, cw, ch = self._win_body("explorer")

        for cat in ("Docs", "Code", "Clean", "All"):
            match = [b for b in self.app._exp_cat_bounds if b[2] == cat]
            self.assertEqual(len(match), 1, f"Missing Explorer category {cat}")
            self.app.on_canvas_click(_Evt((match[0][0] + match[0][1]) // 2, cy + 49))
            self.assertEqual(self.app.explorer_category, cat)

    def test_03_edge_browser_tabs_navigation_and_widgets(self):
        self.app.device_mode = "LAPTOP"
        self.app.state = "DESKTOP"
        self.app.laptop_windows.clear()
        self.app.launch_app("web")
        self.root.update()
        cx, cy, cw, ch = self._win_body("web")

        # Click '+' New Tab
        init_tabs = len(self.app.web_tabs)
        self.app.on_canvas_click(_Evt(self.app._web_new_tab_x + 12, cy + 12))
        self.assertEqual(len(self.app.web_tabs), init_tabs + 1)

        # Verify embedded Entry + Go + Edge buttons
        btns = [w for w in self.app._embedded_widgets if isinstance(w, tk.Button)]
        self.assertEqual([b.cget("text") for b in btns], ["Go", "Edge"])

        # Verify smart URL resolution + in-browser search (never jumps out to external browser)
        self.assertEqual(self.app._resolve_web_target("youtube"), "https://www.youtube.com")
        self.assertEqual(self.app._resolve_web_target("whatsapp"), "https://web.whatsapp.com")
        self.assertEqual(self.app._resolve_web_target("kain os"), "https://www.google.com/search?q=kain+os")
        self.app._fetch_web_url("youtube", launch_browser=False)
        self.assertIn("In-Browser", self.app.web_status)
        self.assertIn("https://www.youtube.com", self.app.web_body)
        self.assertFalse(self.app.web_url.startswith("search://"))

    def test_04_google_phone_keypad_call_and_tabs(self):
        self.app.device_mode = "LAPTOP"
        self.app.state = "DESKTOP"
        self.app.laptop_windows.clear()
        self.app.dial_number = ""
        self.app.phone_in_call = False
        self.app.phone_tab = "Keypad"
        self.app.launch_app("phone")
        self.root.update()
        cx, cy, cw, ch = self._win_body("phone")

        # Tap '1', '2', '3'
        for idx in (0, 1, 2):
            bx, by = cx + cw // 2 - 76 + (idx % 3) * 76, cy + 94 + (idx // 3) * 52
            self.app.on_canvas_click(_Evt(bx, by))
        self.assertEqual(self.app.dial_number, "123")

        # Tap Backspace
        self.app.on_canvas_click(_Evt(cx + cw - 26, cy + 50))
        self.assertEqual(self.app.dial_number, "12")

        # Start Call -> End Call
        self.app.on_canvas_click(_Evt(cx + cw // 2, cy + 314))
        self.assertTrue(self.app.phone_in_call)
        self.app.on_canvas_click(_Evt(cx + cw // 2, cy + 250))
        self.assertFalse(self.app.phone_in_call)

        # Switch to Recents & Contacts
        for tab in ("Recents", "Contacts", "Favorites", "Keypad"):
            tb = [b for b in self.app._phone_tab_bounds if b[2] == tab]
            self.assertEqual(len(tb), 1)
            self.app.on_canvas_click(_Evt((tb[0][0] + tb[0][1]) // 2, cy + 13))
            self.assertEqual(self.app.phone_tab, tab)

    def test_05_messenger_threads_and_send_button(self):
        self.app.device_mode = "LAPTOP"
        self.app.state = "DESKTOP"
        self.app.laptop_windows.clear()
        self.app.launch_app("messages")
        self.root.update()

        # Switch thread to Mom
        mom_b = [b for b in self.app._msg_thread_bounds if b[4] == "Mom"]
        self.assertEqual(len(mom_b), 1)
        self.app.on_canvas_click(_Evt((mom_b[0][0] + mom_b[0][2]) // 2, (mom_b[0][1] + mom_b[0][3]) // 2))
        self.assertEqual(self.app.msg_active_thread, "Mom")

        # Type and click Send
        entries = [w for w in self.app._embedded_widgets if isinstance(w, tk.Entry)]
        btns = [w for w in self.app._embedded_widgets if isinstance(w, tk.Button)]
        entries[0].insert(0, "Ready for launch!")
        btns[0].invoke()
        self.root.update()
        self.assertEqual(self.app.msg_threads["Mom"][-1], ("You", "Ready for launch!"))

    def test_06_wps_viewer_terminal_settings_store_and_snap(self):
        self.app.device_mode = "LAPTOP"
        self.app.state = "DESKTOP"
        self.app.laptop_windows.clear()

        # WPS Viewer tabs
        self.app.launch_app("viewer")
        self.root.update()
        cx, cy, cw, ch = self._win_body("viewer")
        sheets_b = [b for b in self.app._wps_tab_bounds if b[2] == "Sheets"]
        self.app.on_canvas_click(_Evt((sheets_b[0][0] + sheets_b[0][1]) // 2, cy + 65))
        self.assertEqual(self.app.active_window, "sheets")

        # Terminal Run button with fusion & kainctl
        self.app.launch_app("terminal")
        self.root.update()
        entries = [w for w in self.app._embedded_widgets if isinstance(w, tk.Entry)]
        btns = [w for w in self.app._embedded_widgets if isinstance(w, tk.Button)]
        entries[0].insert(0, "kainctl status")
        btns[0].invoke()
        self.root.update()
        self.assertTrue(any("kain-firewalld" in ln for ln in self.app.terminal_history))

        # Native Linux POSIX commands (bash, uname, ps)
        self.app._run_shell_command("bash temp")
        self.assertTrue(any("[bash]" in ln for ln in self.app.terminal_history))
        self.app._run_shell_command("uname -a")
        self.assertTrue(any("6.8.0-fusion" in ln for ln in self.app.terminal_history))

        # Snap Left & Snap Right titlebar buttons
        win = self.app.laptop_windows["terminal"]
        self.app.on_canvas_click(_Evt(win["x"] + win["w"] - 137, win["y"] + 18))
        self.assertEqual(self.app.laptop_windows["terminal"]["x"], 12)
        win = self.app.laptop_windows["terminal"]
        self.app.on_canvas_click(_Evt(win["x"] + win["w"] - 109, win["y"] + 18))
        self.assertGreater(self.app.laptop_windows["terminal"]["x"], 100)

        # Store search for Edge & Firefox
        self.app.launch_app("store")
        self.root.update()
        s_entries = [w for w in self.app._embedded_widgets if isinstance(w, tk.Entry)]
        s_btns = [w for w in self.app._embedded_widgets if isinstance(w, tk.Button)]
        s_entries[0].delete(0, "end")
        s_entries[0].insert(0, "edge")
        s_btns[0].invoke()
        self.root.update()
        self.assertTrue(any(a["id"] == "edge" for a in self.app._store_visible))

    def test_07_fullscreen_toggle_and_lenovo_tablet_zui_mode(self):
        self.app.device_mode = "LAPTOP"
        self.app.state = "DESKTOP"
        self.app.render_screen()
        self.root.update()
        fs_b = [b for b in self.app.top_pill_bounds if b[2] == "toggle_fs"]
        self.assertEqual(len(fs_b), 1)
        was_fs = self.app.fullscreen
        self.app.on_canvas_click(_Evt((fs_b[0][0] + fs_b[0][1]) // 2, 19))
        self.assertEqual(self.app.fullscreen, not was_fs)
        self.app.toggle_fullscreen()
        self.assertEqual(self.app.fullscreen, was_fs)

        # Switch to Lenovo Tablet (ZUI 16 PC Mode)
        self.app.device_mode = "TABLET"
        self.app.state = "HOME"
        self.app.tablet_split = True
        self.app.render_screen()
        self.root.update()
        px, py, pw, ph = self.app.pad_x, self.app.pad_y, self.app.pad_w, self.app.pad_h
        tb_x, tb_y = px + 10, py + ph - 58
        self.app.on_canvas_click(_Evt(tb_x + 96, tb_y + 25))
        self.assertFalse(self.app.tablet_split)


if __name__ == "__main__":
    unittest.main()
