#!/usr/bin/env python3
"""
test_release_readiness.py — KAIN_OS 1.0.0 Release Packaging, Diagnostics, Checksums & Signatures.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives import serialization

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from security.crypto.kaip_signer import KaipPackageSigner
from services.fusion import KAIN_OS_VERSION, RELEASE_CHANNELS, generate_bug_report_bundle
from services.settings.settings_store import SettingsStore


class TestReleaseReadiness(unittest.TestCase):
    def test_01_version_channels_and_settings_defaults(self):
        self.assertEqual(KAIN_OS_VERSION, "1.0.0")
        self.assertEqual(RELEASE_CHANNELS, ("Stable", "Beta", "Dev"))
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "s.db"
            st = SettingsStore(db)
            self.assertEqual(st.get("system.version"), "1.0.0")
            self.assertEqual(st.get("system.release_channel"), "Stable")
            st._conn.close()

    def test_02_diagnostics_bugreport_bundle(self):
        with tempfile.TemporaryDirectory() as td:
            bp = generate_bug_report_bundle(Path(td), extra_state={"firewall_mode": "strict_ios"})
            self.assertTrue(bp.exists())
            with zipfile.ZipFile(bp, "r") as zf:
                self.assertIn("diagnostics.json", zf.namelist())
                data = json.loads(zf.read("diagnostics.json").decode("utf-8"))
                self.assertEqual(data["kain_os_version"], "1.0.0")
                self.assertIn("hardware", data)
                self.assertIn("boot_state", data)

    def test_03_dist_zip_checksum_and_contents(self):
        dist_zip = ROOT_DIR / "dist" / "kainos-universal-setup-v1.0.zip"
        dist_sha = ROOT_DIR / "dist" / "kainos-universal-setup-v1.0.zip.sha256"
        self.assertTrue(dist_zip.exists(), "Run build_zip_distributable.py first")
        self.assertTrue(dist_sha.exists())

        recorded = dist_sha.read_text(encoding="utf-8").split()[0]
        h = hashlib.sha256()
        with open(dist_zip, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        self.assertEqual(h.hexdigest(), recorded)

        with zipfile.ZipFile(dist_zip, "r") as zf:
            names = set(zf.namelist())
            for required in (
                "setup.bat",
                "setup.sh",
                "boot_kain_fullscreen.bat",
                "LICENSE",
                "CHANGELOG.md",
                "tools/simulator/kain_live_desktop.py",
                "boot/bootloader/desktop_grub2.py",
                "services/fusion/kain_fusion_engine.py",
                "docs/BOOT_GUIDE_LAPTOP.md",
                "docs/BOOT_GUIDE_PHONE.md",
                "docs/BOOT_GUIDE_TABLET.md",
                "docs/PHONE_MULTI_OS_GUIDE.md",
                "docs/UNIVERSAL_OS_OVERRIDE_MATRIX.md",
            ):
                self.assertIn(required, names, f"Missing {required} in release zip")
            phone_guide = zf.read("docs/BOOT_GUIDE_PHONE.md").decode("utf-8")
            self.assertIn("no phone-specific kernel/DTB/vendor image", phone_guide)
            self.assertIn("refuse to flash", phone_guide)

    def test_04_release_images_sha256_and_ed25519_sig(self):
        rel_dir = ROOT_DIR / "images" / "release"
        sha_f = rel_dir / "SHA256SUMS"
        sig_f = rel_dir / "SHA256SUMS.sig"
        self.assertTrue(sha_f.exists(), "Run build_release_images.py first")
        self.assertTrue(sig_f.exists())

        signer = KaipPackageSigner()
        pub = serialization.load_pem_public_key((signer.key_dir / "developer_ed25519_pub.pem").read_bytes())
        sha_bytes = sha_f.read_bytes()
        pub.verify(sig_f.read_bytes(), sha_bytes)

        filenames = set()
        for line in sha_bytes.decode("utf-8").strip().splitlines():
            digest, fname = line.split()
            filenames.add(fname)
            actual = hashlib.sha256((rel_dir / fname).read_bytes()).hexdigest()
            self.assertEqual(digest, actual)

        # Release artifacts must be actual boot media, not checksum-valid text
        # placeholders. Both entries are copies of images exercised in QEMU.
        self.assertEqual(filenames, {
            "kain_os_v0.1.0_x86_64_live.iso",
            "kain_os_v0.1.0_x86_64_live.img",
        })
        iso = rel_dir / "kain_os_v0.1.0_x86_64_live.iso"
        self.assertGreater(iso.stat().st_size, 50_000_000)
        with iso.open("rb") as fp:
            fp.seek(32_768)
            self.assertEqual(fp.read(5), b"\x01CD00")
        disk = rel_dir / "kain_os_v0.1.0_x86_64_live.img"
        self.assertGreater(disk.stat().st_size, 500_000_000)
        self.assertEqual(disk.stat().st_size, (ROOT_DIR / "images" / "kain-desktop" / "kain-os-x86_64-live.img").stat().st_size)


if __name__ == "__main__":
    unittest.main()
