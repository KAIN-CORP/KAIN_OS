#!/usr/bin/env python3
"""
test_app_sdk_l10n.py — Phase 6 & 9 Tests for Shared App SDK, Tamil/Hindi/English L10n, and Shield Scan
"""

import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from sdk.kain_app_sdk import AppContext, run_shield_scan, tr


class TestAppSDKAndL10n(unittest.TestCase):
    def test_first_class_localization_en_ta_hi(self):
        self.assertEqual(tr("en", "settings"), "Settings")
        self.assertEqual(tr("ta", "settings"), "அமைப்புகள்")
        self.assertEqual(tr("hi", "settings"), "सेटिंग्स")

    def test_app_context_storage_and_shield_scan(self):
        ctx = AppContext("test_app", locale="ta")
        self.assertTrue(ctx.storage_dir.exists())
        self.assertEqual(ctx.t("home"), "முகப்பு")
        res = run_shield_scan(True, {"network": [{"enabled": True, "name": "Wi-Fi"}]})
        self.assertEqual(res["status"], "SECURE")
        self.assertGreaterEqual(res["active_nics"], 1)


if __name__ == "__main__":
    unittest.main()
