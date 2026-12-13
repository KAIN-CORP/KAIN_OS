#!/usr/bin/env python3
"""
build_device_pendrives.py — Build Separate Ready-to-Copy Pendrive Folders for Laptop & Phone.

Outputs:
  dist/pendrive/laptop_pendrive/  (Copy contents onto Laptop USB pendrive root)
  dist/pendrive/phone_pendrive/   (Copy contents onto Phone USB-OTG drive / flash folder)
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from boot.bootloader.desktop_grub2 import DualBootEntry, regenerate_after_ota
from boot.bootloader.mobile_aosp_fastboot import build_mobile_flash_images

PENDRIVE_ROOT = ROOT_DIR / "dist" / "pendrive"
LAPTOP_DIR = PENDRIVE_ROOT / "laptop_pendrive"
PHONE_DIR = PENDRIVE_ROOT / "phone_pendrive"
LOCK_FILE = ROOT_DIR / "build" / "pendrive.lock"

_THREAD_LOCK = threading.RLock()
_LOCK_DEPTH = 0


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        ERROR_ACCESS_DENIED = 5
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            err = ctypes.get_last_error()
            return err == ERROR_ACCESS_DENIED
        try:
            exit_code = wintypes.DWORD()
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return exit_code.value == STILL_ACTIVE
            return True
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _read_lock_pid(lock_path: Path) -> int | None:
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
        pid = data.get("pid")
        return int(pid) if isinstance(pid, int) else None
    except Exception:
        return None


@contextlib.contextmanager
def _pendrive_lock(timeout_sec: float = 45.0):
    """Reentrant cross-process exclusive lock around dist/pendrive builds."""
    global _LOCK_DEPTH
    with _THREAD_LOCK:
        if _LOCK_DEPTH > 0:
            _LOCK_DEPTH += 1
            try:
                yield
            finally:
                _LOCK_DEPTH -= 1
            return

        LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + timeout_sec
        acquired = False
        while True:
            try:
                fd = os.open(str(LOCK_FILE), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                try:
                    payload = json.dumps(
                        {"pid": os.getpid(), "started_at": datetime.now(timezone.utc).isoformat()}
                    ).encode("utf-8")
                    os.write(fd, payload)
                finally:
                    os.close(fd)
                acquired = True
                break
            except FileExistsError:
                holder_pid = _read_lock_pid(LOCK_FILE)
                # Reclaim stale lock if holder PID is dead or unreadable after a brief grace window
                if holder_pid is not None and not _is_pid_alive(holder_pid):
                    try:
                        LOCK_FILE.unlink()
                        continue
                    except OSError:
                        pass
                if holder_pid is None:
                    try:
                        age = time.time() - LOCK_FILE.stat().st_mtime
                        if age > 2.0:
                            LOCK_FILE.unlink()
                            continue
                    except OSError:
                        pass
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        f"Timed out waiting {timeout_sec:.1f}s for pendrive lock {LOCK_FILE} (held by pid={holder_pid})"
                    )
                time.sleep(0.2)

        _LOCK_DEPTH = 1
        try:
            yield
        finally:
            _LOCK_DEPTH = 0
            if acquired:
                try:
                    if _read_lock_pid(LOCK_FILE) in (None, os.getpid()):
                        LOCK_FILE.unlink(missing_ok=True)
                except OSError:
                    pass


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
    with _pendrive_lock():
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
            "media/audio",
        ):
            src_d = ROOT_DIR / rel_dir
            if src_d.exists():
                dst_d = LAPTOP_DIR / rel_dir
                shutil.copytree(
                    src_d,
                    dst_d,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.db", "frames", "target", ".git"),
                )
        (LAPTOP_DIR / "ui").mkdir(parents=True, exist_ok=True)
        if (ROOT_DIR / "ui" / "layout_engine.py").exists():
            shutil.copy2(ROOT_DIR / "ui" / "layout_engine.py", LAPTOP_DIR / "ui" / "layout_engine.py")

        (LAPTOP_DIR / "README_LAPTOP_PENDRIVE.txt").write_text(
            """KAIN_OS LAPTOP TOOLS FOLDER — NOT A BOOTABLE USB IMAGE
=========================================================

Copying this folder to a USB drive does not boot KAIN_OS. The batch files run
the Windows simulator, and the EFI/BOOT files are configuration templates.

For a real x86_64 UEFI live USB, use the separately built image:
  images/release/kain_os_v0.1.0_x86_64_live.iso
  images/release/kain_os_v0.1.0_x86_64_live.img

Verify it against images/release/SHA256SUMS, write it with a raw image writer,
then select the USB from the PC firmware one-time boot menu. Writing erases the
selected USB. QEMU/OVMF UEFI boot is verified; bare-metal hardware is not.

Android phones, most tablets, and TVs cannot boot this generic PC image. See
docs/KAIN_KEY.md and docs/REMAINING_GAPS.md for current device status.
""",
            encoding="utf-8",
        )
        _write_sha256_manifest(LAPTOP_DIR)
        return LAPTOP_DIR


def build_phone_pendrive() -> Path:
    with _pendrive_lock():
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
echo KAIN_OS does not provide a bootable ROM for this phone.
echo boot.img and system.img here are synthetic test payloads. Flashing is disabled.
echo Use the launcher, Android DSU where supported, or a device-specific upstream port.
exit /b 2
""",
            encoding="utf-8",
        )

        # 3. 1-Click ADB Installer for Android Phone over USB
        (PHONE_DIR / "install_phone_adb.bat").write_text(
            """@echo off
echo This installs the KAIN launcher app on stock Android; it does not replace Android.
echo Confirm the connected device is yours and USB debugging is authorized.
set /p INSTALL_OK="Type INSTALL to run adb install: "
if /I not "%INSTALL_OK%"=="INSTALL" exit /b 0
adb install -r "%~dp0KAIN_OS_Launcher.apk"
echo Set the KAIN launcher as Home in Android Settings if desired.
pause
""",
            encoding="utf-8",
        )
        (PHONE_DIR / "install_phone_adb.sh").write_text(
            """#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "This installs the KAIN launcher app on stock Android; it does not replace Android."
echo "Confirm the connected device is yours and USB debugging is authorized."
read -r -p 'Type INSTALL to run adb install: ' confirm
[[ "$confirm" == "INSTALL" ]] || exit 0
adb install -r "$SCRIPT_DIR/KAIN_OS_Launcher.apk"
echo "Set the KAIN launcher as Home in Android Settings if desired."
""",
            encoding="utf-8",
        )

        if (ROOT_DIR / "docs" / "MOBILE_FASTBOOT_INSTALL.md").exists():
            shutil.copy2(ROOT_DIR / "docs" / "MOBILE_FASTBOOT_INSTALL.md", PHONE_DIR / "MOBILE_FASTBOOT_INSTALL.md")

        (PHONE_DIR / "README_PHONE_PENDRIVE.txt").write_text(
            """KAIN_OS ANDROID LAUNCHER AND PHONE TEST FIXTURES
================================================

The APK is a launcher app for stock Android. It is not a phone OS and does not
boot from a USB-OTG drive. Installing it leaves Android in place. If desired,
choose it as Home in Android Settings.

The ADB scripts require the device owner's USB debugging authorization and ask
for an explicit INSTALL confirmation. Locked bootloaders are not bypassed.

`fastboot_images/boot.img` and `system.img` are synthetic signed test payloads,
not a bootable ROM. The supplied fastboot scripts always refuse to flash them.
No Raspberry Pi, PinePhone, or generic Android phone release image is available.
Use an officially supported device-specific port or Android DSU where supported.
""",
            encoding="utf-8",
        )
        _write_sha256_manifest(PHONE_DIR)
        return PHONE_DIR


def build_all() -> dict[str, Path]:
    with _pendrive_lock():
        return {
            "laptop_pendrive": build_laptop_pendrive(),
            "phone_pendrive": build_phone_pendrive(),
        }


if __name__ == "__main__":
    res = build_all()
    for k, p in res.items():
        print(f"[PENDRIVE READY] {k}: {p}")
