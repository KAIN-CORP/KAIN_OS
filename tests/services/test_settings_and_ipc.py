#!/usr/bin/env python3
"""
test_settings_and_ipc.py — Phase 4 & 5 Tests for SQLite Settings DB, Search, Migrations & IPC Bus
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from services.settings.settings_store import SCHEMA_VERSION, SettingsStore
from services.ipc.kain_bus import KainBus, PermissionDeniedError


class TestSettingsAndIPC(unittest.TestCase):
    def test_settings_persistence_and_search(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "test_settings.db"
            s1 = SettingsStore(db)
            self.assertEqual(s1.schema_version(), SCHEMA_VERSION)
            self.assertEqual(s1.get("system.theme"), "Obsidian Neon")
            s1.set("system.theme", "Aether Glass")
            s1.set("system.language", "ta")
            s1.close()

            s2 = SettingsStore(db)
            self.assertEqual(s2.get("system.theme"), "Aether Glass")
            self.assertEqual(s2.get("system.language"), "ta")
            wifi_hits = s2.search("wi-fi")
            self.assertTrue(any(r["key"] == "network.wifi" for r in wifi_hits))
            s2.close()

    def test_ipc_bus_permissions_and_intents(self):
        bus = KainBus()
        received = []
        bus.subscribe("intent.share", lambda msg: received.append(msg))
        with self.assertRaises(PermissionDeniedError):
            bus.publish("com.kain.untrusted", "intent.share", {"text": "hi"}, required_permission="ipc.share")
        bus.grant("com.kain.docs", "ipc.share")
        bus.publish("com.kain.docs", "intent.share", {"text": "README.md"}, required_permission="ipc.share")
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["payload"]["text"], "README.md")


if __name__ == "__main__":
    unittest.main()
