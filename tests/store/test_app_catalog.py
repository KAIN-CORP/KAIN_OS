#!/usr/bin/env python3
"""
test_app_catalog.py — Verify all 105+ installable KAIN_OS apps (WhatsApp, YouTube, etc.)
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from services.store.kain_app_catalog import APP_CATALOG, KainAppCatalog
from legacy.simulator.kain_chrome_browser import normalize_url


class TestAppCatalog(unittest.TestCase):
    def test_catalog_has_over_100_unique_valid_apps(self):
        self.assertGreaterEqual(len(APP_CATALOG), 102)
        ids = [a["id"] for a in APP_CATALOG]
        self.assertEqual(len(ids), len(set(ids)), "Duplicate app IDs in APP_CATALOG")
        for app in APP_CATALOG:
            self.assertTrue(app["url"].startswith("https://"), f"Invalid URL for {app['id']}")
            self.assertEqual(normalize_url(app["url"]), app["url"])

    def test_install_all_search_and_persistence(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "installed.json"
            cat = KainAppCatalog(db)
            self.assertIn("whatsapp", cat.installed)
            self.assertIn("youtube", cat.installed)
            count = cat.install_all()
            self.assertEqual(count, len(APP_CATALOG))

            cat2 = KainAppCatalog(db)
            self.assertEqual(len(cat2.installed), len(APP_CATALOG))
            self.assertTrue(any(a["id"] == "whatsapp" for a in cat2.search("whats")))
            self.assertTrue(any(a["id"] == "youtube" for a in cat2.search("tube")))
            self.assertTrue(any(a["id"] == "firefox" for a in cat2.search("firefox")))
            self.assertTrue(cat2.uninstall("chess"))
            self.assertNotIn("chess", cat2.installed)


if __name__ == "__main__":
    unittest.main()
