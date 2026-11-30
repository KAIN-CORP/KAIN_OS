#!/usr/bin/env python3
"""
test_boot_stability.py — Phase 2 Deterministic Boot, Fallback & Recovery Tests
"""

import tempfile
import unittest
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from services.init.kain_boot_manager import KainBootManager
from tools.setup.kain_boot_setup import generate_windows_dualboot_scripts


class TestBootStability(unittest.TestCase):
    def test_deterministic_boot_and_healthy_ack(self):
        with tempfile.TemporaryDirectory() as td:
            bm = KainBootManager(Path(td) / "boot_state.json", Path(td) / "boot.log")
            st = bm.begin_boot()
            self.assertEqual(st["boot_mode"], "NORMAL")
            self.assertEqual(st["consecutive_failures"], 1)
            bm.mark_boot_healthy()
            self.assertEqual(bm.state["consecutive_failures"], 0)
            self.assertTrue(len(bm.read_boot_logs()) >= 3)

    def test_automatic_ab_slot_fallback_after_repeated_failures(self):
        with tempfile.TemporaryDirectory() as td:
            bm = KainBootManager(Path(td) / "boot_state.json", Path(td) / "boot.log")
            for _ in range(3):
                bm.begin_boot()
                bm.record_boot_failure("simulated_panic")
            st = bm.begin_boot()
            self.assertEqual(st["active_slot"], "B")
            self.assertEqual(st["boot_mode"], "SAFE_MODE")
            self.assertEqual(st["slot_a_health"], "unbootable_rolled_back")

    def test_recovery_mode_and_factory_reset_backup(self):
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            settings = td_p / "system_settings.json"
            settings.write_text('{"theme": "Obsidian Neon"}', encoding="utf-8")
            bm = KainBootManager(td_p / "boot_state.json", td_p / "boot.log")
            st = bm.begin_boot(recovery=True)
            self.assertEqual(st["boot_mode"], "RECOVERY")
            bak = bm.factory_reset(settings, td_p / "backups")
            self.assertIsNotNone(bak)
            self.assertTrue(bak.exists())

    def test_dualboot_script_generation(self):
        scripts = generate_windows_dualboot_scripts()
        self.assertTrue(scripts["dispatcher"].exists())
        self.assertTrue(scripts["install_ps1"].exists())
        self.assertTrue(scripts["uninstall_ps1"].exists())


if __name__ == "__main__":
    unittest.main()
