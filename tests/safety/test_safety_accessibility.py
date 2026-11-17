"""
test_safety_accessibility.py — KAIN_OS Safety, Accessibility & Screen Time Test Suite
Tests Emergency SOS, Medical ID, Crash/Fall Detection, Accessibility Suite, Screen Time & Wellbeing.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from services.safety.kain_emergency_sos import (
    EmergencySOS, MedicalID, EmergencyContact, CrashDetector, FallDetector
)
from services.accessibility.kain_accessibility_manager import AccessibilityManager
from services.health.kain_screen_time import ScreenTimeManager


class TestEmergencySOS(unittest.TestCase):
    def setUp(self):
        self.sos = EmergencySOS()
        self.sos.COUNTDOWN_SECONDS = 0  # Instant dispatch for tests

    def test_medical_id(self):
        med = {
            "name": "Test User",
            "blood_type": "O+",
            "allergies": ["Penicillin"],
            "emergency_contacts": [{"name": "Doctor", "phone": "911", "is_primary": True}]
        }
        self.sos.set_medical_id(med)
        view = self.sos.get_medical_id_lockscreen_view()
        self.assertEqual(view["name"], "Test User")
        self.assertEqual(view["blood_type"], "O+")
        self.assertIn("Penicillin", view["allergies"])

    def test_crash_detector(self):
        self.assertTrue(CrashDetector.check_impact(3.2))
        self.assertFalse(CrashDetector.check_impact(1.1))

    def test_fall_detector(self):
        accel_series = [1.0, 0.9, 0.3, 0.2, 1.8, 1.0]  # Normal -> Freefall (<0.5) -> Impact (>1.5)
        self.assertTrue(FallDetector.check_fall(accel_series))
        normal_series = [1.0, 1.1, 0.9, 1.0]
        self.assertFalse(FallDetector.check_fall(normal_series))

    def test_trigger_sos(self):
        alert = self.sos.trigger_sos(method="BUTTON_PRESS_5X", silent=True)
        self.assertEqual(alert.get("outcome"), "DISPATCHED")
        self.assertEqual(alert.get("called"), "911")
        self.assertEqual(alert.get("method"), "BUTTON_PRESS_5X")


class TestAccessibilityManager(unittest.TestCase):
    def setUp(self):
        self.mgr = AccessibilityManager()

    def test_screen_reader_toggle(self):
        self.mgr.enable("screen_reader")
        self.assertTrue(self.mgr.is_enabled("screen_reader"))
        self.mgr.disable("screen_reader")
        self.assertFalse(self.mgr.is_enabled("screen_reader"))

    def test_magnifier(self):
        self.mgr.enable("magnifier")
        self.mgr.init_magnifier(zoom_factor=2.5)
        self.assertTrue(self.mgr.is_enabled("magnifier"))
        status = self.mgr.get_status()
        self.assertEqual(status.get("magnifier_zoom_factor"), 2.5)

    def test_color_filters(self):
        self.mgr.color_filter("PROTANOPIA")
        self.assertEqual(self.mgr.get_status().get("color_filter"), "PROTANOPIA")

    def test_reduce_motion(self):
        self.mgr.reduce_motion(True)
        self.assertTrue(self.mgr.is_enabled("reduce_motion"))


class TestScreenTimeManager(unittest.TestCase):
    def setUp(self):
        self.stm = ScreenTimeManager()
        self.test_app = f"test_game_{id(self)}"
        self.stm._usage_today[self.test_app] = 0

    def test_record_usage(self):
        initial = self.stm._usage_today.get(self.test_app, 0)
        self.stm.record_usage(self.test_app, 5)
        self.assertEqual(self.stm._usage_today[self.test_app], initial + 5)

    def test_app_limit_enforcement(self):
        self.stm.set_app_limit(self.test_app, 10)
        self.assertTrue(self.stm.is_app_allowed(self.test_app))
        self.stm.record_usage(self.test_app, 12)
        self.assertFalse(self.stm.is_app_allowed(self.test_app))

    def test_category_breakdown(self):
        breakdown = self.stm.get_category_breakdown()
        self.assertIn("Productivity", breakdown)
        self.assertIn("Social", breakdown)
        self.assertIn("Entertainment", breakdown)
        self.assertIn("System", breakdown)


if __name__ == "__main__":
    unittest.main()
