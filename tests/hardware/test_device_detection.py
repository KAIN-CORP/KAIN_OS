#!/usr/bin/env python3
"""
test_device_detection.py — Weighted Device Detection, Live Hot-Plug Switching & Simulator Tests
"""

import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from services.hardware.device_detector import DeviceDetector, DeviceSignals


class TestDeviceDetection(unittest.TestCase):
    def test_simulated_profiles_detect_accurately(self):
        self.assertEqual(DeviceDetector.simulate("phone")["profile"], "MOBILE")
        self.assertEqual(DeviceDetector.simulate("tablet")["profile"], "TABLET")
        self.assertEqual(DeviceDetector.simulate("laptop")["profile"], "LAPTOP")
        self.assertEqual(DeviceDetector.simulate("watch")["profile"], "WATCH")
        self.assertEqual(DeviceDetector.simulate("tv")["profile"], "TV")
        self.assertEqual(DeviceDetector.simulate("auto")["profile"], "AUTO")
        self.assertEqual(DeviceDetector.simulate("vm")["profile"], "LAPTOP")

    def test_live_hotplug_switching_convertible_and_dex(self):
        undocked = DeviceDetector.simulate("convertible_undocked")
        docked = DeviceDetector.simulate("convertible_docked")
        self.assertEqual(undocked["profile"], "TABLET")
        self.assertEqual(docked["profile"], "LAPTOP")
        dex = DeviceDetector.simulate("phone_dex")
        self.assertEqual(dex["profile"], "LAPTOP")

    def test_low_ram_and_fast_detection(self):
        res = DeviceDetector.simulate("watch")
        self.assertTrue(res["low_ram_mode"])
        self.assertLess(res["elapsed_ms"], 100.0)

    def test_tie_triggers_user_choice(self):
        ambiguous = DeviceSignals(diagonal_in=15.0, has_touch=False, has_keyboard=False, has_pointer=False)
        res = DeviceDetector.detect_and_score(ambiguous)
        self.assertTrue(res["needs_user_choice"])


if __name__ == "__main__":
    unittest.main()
