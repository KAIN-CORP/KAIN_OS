#!/usr/bin/env python3
"""
build_device_pendrives.py — Build Separate Ready-to-Copy Pendrive Folders for Laptop & Phone.

Outputs:
  dist/pendrive/laptop_pendrive/  (Copy contents onto Laptop USB pendrive root)
  dist/pendrive/phone_pendrive/   (Copy contents onto Phone USB-OTG drive / flash folder)
"""

from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from boot.bootloader.desktop_grub2 import DualBootEntry, regenerate_after_ota
from boot.bootloader.mobile_aosp_fastboot import build_mobile_flash_images

PENDRIVE_ROOT = ROOT_DIR / "dist" / "pendrive"
LAPTOP_DIR = PENDRIVE_ROOT / "laptop_pendrive"
PHONE_DIR = PENDRIVE_ROOT / "phone_pendrive"


def _write_sha256_manifest(directory: Path) -> Path:
    lines: list[str] = []
    for f in sorted(directory.rglob("*")):
        if f.is_file() and f.name not in ("SHA256SUMS", "SHA256SUMS.sig"):
            h = hashlib.sha256()
            with open(f, "rb") as fp:
                while chunk := fp.read(65536):
                    h.update(chunk)
            rel = str(f.relative_to(directory)).replace("\\", "/")
            lines.append(f"{h.hexdigest()}  {rel}")
    out = directory / "SHA256SUMS"
    out.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return out


def _safe_rmtree(path: Path) -> None:
    if path.exists():
        import time
        for attempt in range(4):
            try:
                shutil.rmtree(path)
                return
            except PermissionError:
                if attempt == 3:
                    shutil.rmtree(path, ignore_errors=True)
                time.sleep(0.15)


def build_laptop_pendrive() -> Path:
    _safe_rmtree(LAPTOP_DIR)
    LAPTOP_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Root launchers
    for fname in (
        "boot_kain_fullscreen.bat",
        "run_kain_os.bat",
        "setup.bat",
        "setup.sh",
        "kain_usb_autorun.bat",
        "kain_usb_autorun.sh",
        "LICENSE",
        "CHANGELOG.md",
    ):
        src = ROOT_DIR / fname
        if src.exists():
            shutil.copy2(src, LAPTOP_DIR / fname)

    # 2. GRUB2 UEFI + BIOS Bootloader files (EFI/BOOT/)
    grub_out = LAPTOP_DIR / "EFI" / "BOOT"
    regenerate_after_ota(
        ROOT_DIR / "kernel",
        grub_out,
        timeout_sec=5,
        dual_boot_entries=[
            DualBootEntry("Windows Boot Manager", "WIN-EFI-UUID", "/EFI/Microsoft/Boot/bootmgfw.efi"),
        ],
    )

    # 3. Complete portable OS runtime directories
    for rel_dir in (
        "boot",
        "services",
        "security",
        "sdk",
        "shell",
        "tools/simulator",
        "tools/setup",
        "tools/override",
        "media/audio",
    ):
        src_d = ROOT_DIR / rel_dir
        if src_d.exists():
            dst_d = LAPTOP_DIR / rel_dir
            shutil.copytree(
                src_d,
                dst_d,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.db", "frames"),
            )
    (LAPTOP_DIR / "ui").mkdir(parents=True, exist_ok=True)
    if (ROOT_DIR / "ui" / "layout_engine.py").exists():
        shutil.copy2(ROOT_DIR / "ui" / "layout_engine.py", LAPTOP_DIR / "ui" / "layout_engine.py")

    (LAPTOP_DIR / "README_LAPTOP_PENDRIVE.txt").write_text(
        """KAIN_OS LAPTOP PENDRIVE (Horizon Edition)
=========================================
Location: Copy EVERYTHING inside this 'laptop_pendrive' folder to the root of your USB pendrive (FAT32/exFAT).

Option A — Run / Dual-Boot on Windows Laptop Today:
  1. Double-click 'boot_kain_fullscreen.bat' on the pendrive for instant fullscreen KAIN_OS.
  2. To register permanent Windows Dual-Boot: open Setup OS -> Install Dual-Boot (or run 'setup.bat').

Option B — Bare-Metal UEFI/GRUB2 Compilation (via WSL2 / Linux):
  - 'EFI/BOOT/grub.cfg', 'default_grub', and 'themes/obsidian_neon/theme.txt' are staged.
  - To compile real bzImage + rootfs.ext4 + BOOTX64.EFI onto this folder from Windows:
      powershell -ExecutionPolicy Bypass -File tools/setup/Install_WSL2_And_Build_KAIN_Linux.ps1
  - Or inside Ubuntu/WSL2 directly:
      bash tools/release/build_baremetal_linux_usb.sh
""",
        encoding="utf-8",
    )
    _write_sha256_manifest(LAPTOP_DIR)
    return LAPTOP_DIR


def build_phone_pendrive() -> Path:
    _safe_rmtree(PHONE_DIR)
    PHONE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Signed Android Home Launcher APK (works over USB-OTG file tap OR ADB install)
    apk_src = ROOT_DIR / "dist" / "KAIN_OS_Launcher.apk"
    if not apk_src.exists():
        apk_src = ROOT_DIR / "mobile" / "kain_launcher_android" / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"
    if apk_src.exists():
        shutil.copy2(apk_src, PHONE_DIR / "KAIN_OS_Launcher.apk")

    # 2. Signed AOSP Fastboot mobile images (Pixel 7 / Pixel 8 / Fairphone 5)
    fb_dir = PHONE_DIR / "fastboot_images"
    build_mobile_flash_images(fb_dir, target_codename="panther")
    (fb_dir / "flash_kain_mobile.bat").write_text(
        """@echo off
echo ============================================================
echo  KAIN_OS Mobile Fastboot Installer (Unlocked Bootloader)
echo  Prerequisite: Enable OEM Unlocking + run 'fastboot flashing unlock'
echo ============================================================
fastboot flash boot "%~dp0boot.img"
fastboot flash system "%~dp0system.img"
fastboot reboot
pause
""",
        encoding="utf-8",
    )

    # 3. 1-Click ADB Installer for Android Phone over USB
    (PHONE_DIR / "install_phone_adb.bat").write_text(
        """@echo off
echo Installing KAIN_OS_Launcher.apk to USB-connected Android Phone...
adb devices
adb install -r "%~dp0KAIN_OS_Launcher.apk"
adb shell am start -a android.intent.action.MAIN -c android.intent.category.HOME
pause
""",
        encoding="utf-8",
    )
    (PHONE_DIR / "install_phone_adb.sh").write_text(
        """#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
adb devices
adb install -r "$SCRIPT_DIR/KAIN_OS_Launcher.apk"
adb shell am start -a android.intent.action.MAIN -c android.intent.category.HOME
""",
        encoding="utf-8",
    )

    if (ROOT_DIR / "docs" / "MOBILE_FASTBOOT_INSTALL.md").exists():
        shutil.copy2(ROOT_DIR / "docs" / "MOBILE_FASTBOOT_INSTALL.md", PHONE_DIR / "MOBILE_FASTBOOT_INSTALL.md")

    (PHONE_DIR / "README_PHONE_PENDRIVE.txt").write_text(
        """KAIN_OS PHONE PENDRIVE (Pulse Mobile Edition)
=============================================
Location: Copy EVERYTHING inside this 'phone_pendrive' folder to your USB-OTG pendrive or phone deployment folder.

Option A — Install on Any Android Phone Today (Via USB-OTG Pendrive or ADB):
  1. Plug pendrive via USB-OTG adapter into your phone, open Files, and tap 'KAIN_OS_Launcher.apk' -> Install -> Set as Home Launcher.
  2. OR plug your phone into your PC (with USB Debugging ON) and run 'install_phone_adb.bat' (Windows) or './install_phone_adb.sh' (Linux/Mac).

Option B — Bootloader Unlock + Fastboot Custom ROM Flash (Unlocked Pixel/Fairphone Only):
  - 'fastboot_images/' contains 'boot.img', 'system.img', 'SHA256SUMS', 'SHA256SUMS.sig', and 'flash_kain_mobile.bat' / '.sh'.
  - Note: Fastboot packaging headers are signed & verified, whereas full bare-metal ARM64 kernel/AOSP compilation requires Linux Buildroot/AOSP setup.
""",
        encoding="utf-8",
    )
    _write_sha256_manifest(PHONE_DIR)
    return PHONE_DIR


def build_all() -> dict[str, Path]:
    return {
        "laptop_pendrive": build_laptop_pendrive(),
        "phone_pendrive": build_phone_pendrive(),
    }


if __name__ == "__main__":
    res = build_all()
    for k, p in res.items():
        print(f"[PENDRIVE READY] {k}: {p}")
