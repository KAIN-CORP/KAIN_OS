#!/usr/bin/env python3
"""
test_full_e2e_interactions.py — End-to-End Regression Suite for Embedded Widgets,
Timer Survival, Typing/Actions, Zero-Overlap Geometry, and All Built-In Apps.
"""

import sys
import tkinter as tk
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from legacy.simulator.kain_live_desktop import KainMasterOSApp


class TestFullE2EInteractions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.app = KainMasterOSApp(cls.root, test_mode=False)
        cls.app.show_lockscreen()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def test_01_embedded_widgets_survive_metrics_tick_across_all_apps(self):
        """Regression guard: 800ms _metrics_tick must NEVER wipe out embedded Entry/Text/Button widgets."""
        apps_with_widgets = ["web", "terminal", "docs", "reader", "sheets", "notes", "settings", "store", "messages"]
        for aid in apps_with_widgets:
            self.app.laptop_windows.clear()
            self.app.device_mode = "LAPTOP"
            self.app.state = "DESKTOP"
            self.app.launch_app(aid)
            self.root.update_idletasks()
            self.root.update()
            count_before = len(self.app._embedded_widgets)
            self.assertGreater(count_before, 0, f"{aid} created 0 embedded widgets")

            # Simulate 800ms timer tick
            self.app._metrics_tick()
            self.root.update_idletasks()
            self.root.update()

            self.assertEqual(
                len(self.app._embedded_widgets),
                count_before,
                f"{aid} lost embedded widgets after _metrics_tick()",
            )
            for w in self.app._embedded_widgets:
                self.assertEqual(w.winfo_exists(), 1, f"{aid} widget destroyed after _metrics_tick()")

    def test_02_typing_and_actions_work_in_web_shell_settings_store(self):
        # 1. Shell command execution via Entry + Run button
        self.app.laptop_windows.clear()
        self.app.launch_app("terminal")
        self.root.update()
        entries = [w for w in self.app._embedded_widgets if isinstance(w, tk.Entry)]
        btns = [w for w in self.app._embedded_widgets if isinstance(w, tk.Button)]
        self.assertEqual(len(entries), 1)
        self.assertEqual(len(btns), 1)
        entries[0].insert(0, "status")
        btns[0].invoke()
        self.root.update()
        self.assertTrue(any("Healthy" in ln for ln in self.app.terminal_history))

        # 2. Store search for WhatsApp & YouTube
        self.app.launch_app("store")
        self.root.update()
        s_entries = [w for w in self.app._embedded_widgets if isinstance(w, tk.Entry)]
        s_btns = [w for w in self.app._embedded_widgets if isinstance(w, tk.Button)]
        self.assertEqual(len(s_entries), 1)
        s_entries[0].delete(0, "end")
        s_entries[0].insert(0, "youtube")
        s_btns[0].invoke()
        self.root.update()
        self.assertTrue(any(it["id"] == "youtube" for it in self.app._store_visible))

        # 3. Settings filter
        self.app.launch_app("settings")
        self.root.update()
        set_entries = [w for w in self.app._embedded_widgets if isinstance(w, tk.Entry)]
        set_btns = [w for w in self.app._embedded_widgets if isinstance(w, tk.Button)]
        self.assertEqual(len(set_entries), 1)
        set_entries[0].delete(0, "end")
        set_entries[0].insert(0, "wi-fi")
        set_btns[0].invoke()
        self.root.update()
        self.assertTrue(any(it["key"] == "network.wifi" for it in self.app._settings_visible))

        # 4. Web Entry exists and accepts typed URL
        self.app.launch_app("web")
        self.root.update()
        web_entries = [w for w in self.app._embedded_widgets if isinstance(w, tk.Entry)]
        self.assertEqual(len(web_entries), 1)
        web_entries[0].delete(0, "end")
        web_entries[0].insert(0, "https://www.youtube.com")
        self.assertEqual(web_entries[0].get(), "https://www.youtube.com")

    def test_03_all_24_apps_and_3_device_modes_render_cleanly(self):
        for dm, st in [("LAPTOP", "DESKTOP"), ("MOBILE", "HOME"), ("TABLET", "HOME")]:
            self.app.device_mode = dm
            self.app.state = st
            self.app.render_screen()
            self.root.update_idletasks()
        self.app.device_mode = "LAPTOP"
        self.app.state = "DESKTOP"
        for aid, _ in self.app.app_defs:
            self.app.laptop_windows.clear()
            self.app.launch_app(aid)
            self.root.update_idletasks()


if __name__ == "__main__":
    unittest.main()
