"""test_hardware_probe.py — Verify real hardware recognition in KAIN_OS."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from services.hardware.kain_hardware_probe import HardwareProbe


class TestHardwareProbe(unittest.TestCase):
    def test_live_metrics(self):
        live = HardwareProbe.get_live_metrics()
        self.assertGreater(live["ram_total_gb"], 0)
        self.assertGreater(live["disk_total_gb"], 0)
        self.assertGreaterEqual(live["battery_pct"], 0)
        self.assertLessEqual(live["battery_pct"], 100)

    def test_full_inventory(self):
        inv = HardwareProbe.probe_all_hardware(force_refresh=True)
        self.assertIn("cpu", inv)
        self.assertGreater(inv["cpu"]["threads"], 0)
        self.assertIn("gpus", inv)
        self.assertIn("disks", inv)
        self.assertIn("network", inv)
        self.assertIn("audio", inv)
        self.assertIn(inv["detected_form_factor"], ("LAPTOP", "TABLET", "MOBILE", "DESKTOP"))


if __name__ == "__main__":
    unittest.main()
