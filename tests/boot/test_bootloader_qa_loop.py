#!/usr/bin/env python3
"""
test_bootloader_qa_loop.py — Inch-by-Inch QA Loop for KAIN_OS Bootloaders (Desktop, Tablet, Mobile).
"""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from boot.bootloader import (
    OBSIDIAN_NEON_PALETTE,
    REFERENCE_HARDWARE,
    USER_INSTALL_FLOW,
    DualBootEntry,
    build_mobile_flash_images,
    build_tablet_bootloader_artifacts,
    check_fastboot_backend,
    check_vm_backends,
    detect_installed_kernels,
    regenerate_after_ota,
)


class TestBootloaderQALoop(unittest.TestCase):
    def test_01_shared_obsidian_neon_requirements(self):
        self.assertEqual(OBSIDIAN_NEON_PALETTE["background"], "#070810")
        self.assertEqual(OBSIDIAN_NEON_PALETTE["accent"], "#7C5CFF")
        self.assertEqual(OBSIDIAN_NEON_PALETTE["secondary"], "#00D2FF")

    def test_02_desktop_grub2_uefi_bios_ota_and_dualboot(self):
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            boot_dir = td_p / "boot"
            boot_dir.mkdir()
            (boot_dir / "vmlinuz-6.8.0-kain").write_bytes(b"k1")
            (boot_dir / "vmlinuz-6.11.2-kain").write_bytes(b"k2")

            kernels = detect_installed_kernels(boot_dir)
            self.assertEqual(kernels[0], "vmlinuz-6.11.2-kain")

            out_dir = td_p / "grub"
            res = regenerate_after_ota(
                boot_dir,
                out_dir,
                timeout_sec=5,
                dual_boot_entries=[
                    DualBootEntry("Windows Boot Manager", "WIN-EFI-UUID", "/EFI/Microsoft/Boot/bootmgfw.efi"),
                    DualBootEntry("KAIN_OS USB Installer", "KAIN-USB-UUID", "/EFI/BOOT/BOOTX64.EFI"),
                ],
            )
            cfg = res["grub_cfg"].read_text(encoding="utf-8")
            theme = res["theme"].read_text(encoding="utf-8")

            # 1a: UEFI + BIOS fallback
            self.assertIn("insmod efi_gop", cfg)
            self.assertIn("insmod biosdisk", cfg)
            # 1b: Default, Recovery, Dual-Boot
            self.assertIn('menuentry "KAIN_OS"', cfg)
            self.assertIn('menuentry "KAIN_OS (recovery mode)"', cfg)
            self.assertIn('menuentry "Windows Boot Manager"', cfg)
            self.assertIn('menuentry "KAIN_OS USB Installer"', cfg)
            # 1c: Newest OTA kernel picked up automatically
            self.assertIn("vmlinuz-6.11.2-kain", cfg)
            # 1d: 5-second countdown
            self.assertIn("set timeout=5", cfg)
            # Shared Obsidian Neon theme
            self.assertIn("#070810", theme)
            self.assertIn("#7C5CFF", theme)

    def test_03_tablet_x86_touch_and_arm_uboot_recovery(self):
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "tablet_boot"
            arts = build_tablet_bootloader_artifacts(out_dir, arch="both")

            touch_theme = arts["touch_theme"].read_text(encoding="utf-8")
            x86_cfg = arts["x86_grub_cfg"].read_text(encoding="utf-8")
            arm_cmd = arts["arm_uboot_cmd"].read_text(encoding="utf-8")

            # 2a: Large touch targets + auto-rotate
            self.assertIn("item_height = 64", touch_theme)
            self.assertIn("KAIN_TOUCH=1", x86_cfg)
            self.assertIn("KAIN_AUTOROTATE=1", x86_cfg)
            self.assertIn("KAIN_OS Tablet (recovery mode)", x86_cfg)

            # 2b & 2c: ARM U-Boot script + hardware button combo recovery
            self.assertIn("gpio input 42", arm_cmd)
            self.assertIn("booti ${kernel_addr_r}", arm_cmd)
            self.assertIn("Power + Volume-Up", arm_cmd)

    def test_04_mobile_aosp_fastboot_signed_images_and_flow(self):
        self.assertGreaterEqual(len(REFERENCE_HARDWARE), 3)
        self.assertTrue(any("fastboot flashing unlock" in step for step in USER_INSTALL_FLOW))
        self.assertTrue(any("Onboarding" in step for step in USER_INSTALL_FLOW))

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "mobile_imgs"
            arts = build_mobile_flash_images(out_dir, target_codename="panther")

            self.assertTrue(arts["boot_img"].read_bytes().startswith(b"ANDROID!"))
            self.assertIn(b"kain.first_boot.onboarding=1", arts["boot_img"].read_bytes())
            self.assertIn(b"KAIN_OS_Mobile_Recovery", arts["system_img"].read_bytes())

            # Verify SHA256SUMS + Ed25519 signature (custom-ROM signing)
            sha_text = arts["sha256sums"].read_text(encoding="utf-8")
            for line in sha_text.strip().splitlines():
                digest, fname = line.split()
                actual = hashlib.sha256((out_dir / fname).read_bytes()).hexdigest()
                self.assertEqual(digest, actual)

            pub = serialization.load_pem_public_key(arts["pub_key"].read_bytes())
            pub.verify(arts["sig"].read_bytes(), sha_text.encode("utf-8"))

            flash_sh = arts["flash_sh"].read_text(encoding="utf-8")
            self.assertIn("synthetic test payloads", flash_sh)
            self.assertIn("exit 2", flash_sh)
            self.assertNotIn("fastboot flash", flash_sh)

    def test_05_combined_cross_profile_regression_and_backend_probe(self):
        # Verify Desktop, Tablet, and Mobile artifacts share Obsidian Neon colors & recovery reachability
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bdir = root / "boot"
            bdir.mkdir()
            d_arts = regenerate_after_ota(bdir, root / "d_out")
            t_arts = build_tablet_bootloader_artifacts(root / "t_out")
            m_arts = build_mobile_flash_images(root / "m_out")

            for p in (d_arts["theme"], t_arts["touch_theme"]):
                txt = p.read_text(encoding="utf-8")
                self.assertIn("#070810", txt)
                self.assertIn("#7C5CFF", txt)
            self.assertIn("recovery", d_arts["grub_cfg"].read_text(encoding="utf-8").lower())
            self.assertIn("recovery", t_arts["x86_grub_cfg"].read_text(encoding="utf-8").lower())
            self.assertIn("recovery", t_arts["arm_uboot_cmd"].read_text(encoding="utf-8").lower())
            self.assertIn(b"recovery", m_arts["system_img"].read_bytes().lower())

            vms = check_vm_backends()
            fb = check_fastboot_backend()
            self.assertIsInstance(vms, dict)
            self.assertTrue(fb is None or fb.lower().endswith("fastboot.exe") or "fastboot" in fb.lower())

            # Verify bare-metal Linux/WSL2 USB builder script & Windows WSL2 helper exist and wire BR2_EXTERNAL + grub-mkstandalone
            sh_path = ROOT_DIR / "tools" / "release" / "build_baremetal_linux_usb.sh"
            ps_path = ROOT_DIR / "tools" / "setup" / "Install_WSL2_And_Build_KAIN_Linux.ps1"
            self.assertTrue(sh_path.is_file())
            self.assertTrue(ps_path.is_file())
            sh_txt = sh_path.read_text(encoding="utf-8")
            self.assertIn("BR2_EXTERNAL=", sh_txt)
            self.assertIn("grub-mkstandalone", sh_txt)
            self.assertIn("BOOTX64.EFI", sh_txt)


if __name__ == "__main__":
    unittest.main()
