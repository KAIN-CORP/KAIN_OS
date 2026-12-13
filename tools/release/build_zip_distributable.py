#!/usr/bin/env python3
"""Build the KAIN_OS simulator/source tools bundle with honest scope notes."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DIST_DIR = ROOT_DIR / "dist"
DIST_DIR.mkdir(parents=True, exist_ok=True)
ZIP_OUTPUT = DIST_DIR / "kainos-universal-setup-v1.0.zip"
SHA_OUTPUT = DIST_DIR / "kainos-universal-setup-v1.0.zip.sha256"

README = """KAIN_OS DESKTOP TOOLS BUNDLE
===========================

This archive contains the Windows simulator, selected source tools, and an
optional Android launcher. It is not a universal installer and is not itself a
bootable USB image.

RUN THE INCLUDED EXPERIENCE
---------------------------
1. Extract the entire archive.
2. Run setup.bat on Windows or ./setup.sh on Linux/macOS.
3. Choose the simulator, read the x86_64 live USB instructions, or explicitly
   install the launcher app on an Android device you own and have authorized
   for USB debugging.

The simulator runs as an app inside its host OS. The Android launcher is an app
on stock Android; it does not replace Android or boot from a USB drive.

REAL PC LIVE USB IMAGE
----------------------
The x86_64 live image is distributed separately as
`kain_os_v0.1.0_x86_64_live.iso` and `kain_os_v0.1.0_x86_64_live.img`. Verify
the release SHA256SUMS, write the image to a USB drive with a raw image writer,
then select that USB in a compatible PC's firmware boot menu. Writing erases
the selected USB. QEMU/OVMF UEFI evidence exists; physical computers remain
untested.

DEVICE LIMITS
-------------
There is no generic USB boot path for Android phones, most tablets, or TVs.
Native phone OS ports require supported hardware and documented owner-authorized
OEM unlocking. Locked bootloaders and firmware restrictions are not bypassed.
Raspberry Pi and PinePhone release images are not available yet.

See docs/KAIN_KEY.md, docs/DEVICE_COMPLETENESS.md, and
docs/QA_AUDIT_2026-12-12.md for tested paths and remaining work.
"""


def build_zip() -> tuple[Path, str]:
    print("[ZIP_BUILDER] Building simulator/source tools bundle.")
    root_files = (
        "setup.bat", "setup.sh", "boot_kain_fullscreen.bat", "run_kain_os.bat",
        "LICENSE", "CHANGELOG.md", "THIRD_PARTY_NOTICES.md",
    )
    pack_dirs = (
        "boot/bootloader", "services", "security", "sdk", "tools/simulator",
    )
    docs = (
        "docs/OS_OVERRIDE_PROTOCOL.md", "docs/KAIN_SETUP.md", "docs/BUILD_AND_FLASH.md",
        "docs/MOBILE_FASTBOOT_INSTALL.md", "docs/APPS.md", "docs/SCORECARD.md",
        "docs/APP_REALITY.md", "docs/BOOT_GUIDE_LAPTOP.md", "docs/BOOT_GUIDE_PHONE.md",
        "docs/BOOT_GUIDE_TABLET.md", "docs/PHONE_MULTI_OS_GUIDE.md",
        "docs/UNIVERSAL_OS_OVERRIDE_MATRIX.md", "docs/REAL_OS_STATUS.md",
        "docs/COMPARISON.md", "docs/KAIN_KEY.md", "docs/DEVICE_COMPLETENESS.md",
        "docs/REMAINING_GAPS.md", "docs/QA_AUDIT_2026-12-12.md",
    )

    with zipfile.ZipFile(ZIP_OUTPUT, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for rel in root_files:
            path = ROOT_DIR / rel
            if path.is_file():
                archive.write(path, arcname=rel)
        archive.writestr("README_SETUP.txt", README)
        for rel_dir in pack_dirs:
            directory = ROOT_DIR / rel_dir
            if not directory.is_dir():
                continue
            for path in directory.rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts and path.suffix not in (".db", ".pyc"):
                    archive.write(path, arcname=path.relative_to(ROOT_DIR).as_posix())

        deploy = ROOT_DIR / "mobile" / "sanctioned_deploy.py"
        if deploy.is_file():
            archive.write(deploy, arcname="mobile/sanctioned_deploy.py")
        for rel in ("boot/kain_boot.py", "ui/layout_engine.py"):
            path = ROOT_DIR / rel
            if path.is_file():
                archive.write(path, arcname=rel)
        for rel in docs:
            path = ROOT_DIR / rel
            if path.is_file():
                archive.write(path, arcname=rel)

        apk = DIST_DIR / "KAIN_OS_Launcher.apk"
        if apk.is_file():
            archive.write(apk, arcname="KAIN_OS_Launcher.apk")
    hasher = hashlib.sha256()
    with ZIP_OUTPUT.open("rb") as fp:
        while chunk := fp.read(65536):
            hasher.update(chunk)
    digest = hasher.hexdigest()
    SHA_OUTPUT.write_text(f"{digest}  {ZIP_OUTPUT.name}\n", encoding="utf-8")
    print(f"[ZIP_BUILDER] Created {ZIP_OUTPUT} ({ZIP_OUTPUT.stat().st_size:,} bytes)")
    print(f"[ZIP_BUILDER] SHA-256 {digest}")
    return ZIP_OUTPUT, digest


if __name__ == "__main__":
    build_zip()
