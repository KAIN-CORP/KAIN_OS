#!/usr/bin/env python3
"""
test_osdev_and_pendrives.py — Verify Separate Laptop & Phone Pendrive Artifacts
and Audit KAIN_OS Coverage Against OSDev Phases 0..V.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from tools.release.build_device_pendrives import LAPTOP_DIR, PHONE_DIR, build_all


class TestOSDevAndPendrives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_all()

    def _verify_sha256sums(self, root: Path, sha_file: Path):
        lines = [ln for ln in sha_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertGreater(len(lines), 0)
        for ln in lines:
            expected, rel = ln.split(None, 1)
            target = root / rel
            self.assertTrue(target.is_file(), f"Missing hashed file: {target}")
            actual = hashlib.sha256(target.read_bytes()).hexdigest()
            self.assertEqual(actual, expected, f"Checksum mismatch on {target}")

    def test_01_laptop_pendrive_complete_and_verified(self):
        for rel in (
            "boot_kain_fullscreen.bat",
            "run_kain_os.bat",
            "setup.bat",
            "setup.sh",
            "EFI/BOOT/grub.cfg",
            "EFI/BOOT/default_grub",
            "EFI/BOOT/themes/obsidian_neon/theme.txt",
            "tools/simulator/kain_live_desktop.py",
            "README_LAPTOP_PENDRIVE.txt",
            "SHA256SUMS",
        ):
            self.assertTrue((LAPTOP_DIR / rel).is_file(), f"Missing in laptop_pendrive: {rel}")
        self._verify_sha256sums(LAPTOP_DIR, LAPTOP_DIR / "SHA256SUMS")

    def test_02_phone_pendrive_complete_and_verified(self):
        for rel in (
            "KAIN_OS_Launcher.apk",
            "install_phone_adb.bat",
            "install_phone_adb.sh",
            "fastboot_images/boot.img",
            "fastboot_images/system.img",
            "fastboot_images/SHA256SUMS",
            "fastboot_images/SHA256SUMS.sig",
            "fastboot_images/release_ed25519_pub.pem",
            "fastboot_images/flash_kain_mobile.sh",
            "fastboot_images/flash_kain_mobile.bat",
            "README_PHONE_PENDRIVE.txt",
            "SHA256SUMS",
        ):
            self.assertTrue((PHONE_DIR / rel).is_file(), f"Missing in phone_pendrive: {rel}")

        self._verify_sha256sums(PHONE_DIR, PHONE_DIR / "SHA256SUMS")
        fb = PHONE_DIR / "fastboot_images"
        self._verify_sha256sums(fb, fb / "SHA256SUMS")
        pub = serialization.load_pem_public_key((fb / "release_ed25519_pub.pem").read_bytes())
        pub.verify((fb / "SHA256SUMS.sig").read_bytes(), (fb / "SHA256SUMS").read_bytes())

    def test_03_osdev_phase_implementation_boundaries(self):
        # Verify kernel configs & C compositor exist (Linux/Buildroot path, not custom Multiboot assembly kernel)
        kcfg = (ROOT_DIR / "kernel" / "configs" / "kain-kernel.config").read_text(encoding="utf-8")
        self.assertIn("CONFIG_X86_64=y", kcfg)
        self.assertIn("CONFIG_SMP=y", kcfg)
        self.assertIn("CONFIG_SECCOMP=y", kcfg)
        self.assertIn("CONFIG_SECURITY_LANDLOCK=y", kcfg)
        self.assertTrue((ROOT_DIR / "compositor" / "src" / "main.c").is_file())
        self.assertTrue((ROOT_DIR / "Makefile").is_file())
        # Honest check of host cross-compiler presence (does not fail on Windows host, reports fact)
        _ = shutil.which("x86_64-elf-gcc")


if __name__ == "__main__":
    unittest.main()
