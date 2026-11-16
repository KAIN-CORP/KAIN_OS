#!/usr/bin/env python3
"""
build_zip_distributable.py — KAIN_OS Universal Setup Zip Builder
Apache-2.0 | KAIN_OS Project

Packages KAIN_OS into the 1-click downloadable zip archive:
  dist/kainos-universal-setup-v1.0.zip

Contents:
  - setup.bat (Windows 1-click auto-override)
  - setup.sh (Linux/macOS 1-click auto-override)
  - README_SETUP.txt (Plain English installation instructions)
  - tools/ (Override Protocol & Setup Wizard)
  - packages/ (All 33 first-party .kaip packages, including Chrome)
  - checksums.sha256 (Cryptographic verification)
"""

import os
import sys
import zipfile
import hashlib
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DIST_DIR = ROOT_DIR / "dist"
DIST_DIR.mkdir(parents=True, exist_ok=True)

ZIP_OUTPUT = DIST_DIR / "kainos-universal-setup-v1.0.zip"
SHA_OUTPUT = DIST_DIR / "kainos-universal-setup-v1.0.zip.sha256"


def create_readme(dest_dir: Path):
    readme_content = """======================================================================
               KAIN_OS UNIVERSAL OS SETUP PACKAGE (v1.0)
       Free, Open-Source, Cross-Device Operating System Family
======================================================================

WELCOME TO KAIN_OS!
This folder contains the complete 1-click setup engine to run or install
KAIN_OS on your Laptop, Desktop, Tablet, or Phone.

----------------------------------------------------------------------
HOW TO RUN / INSTALL (3 SIMPLE STEPS):
----------------------------------------------------------------------

1. EXTRACT THIS ZIP:
   Extract all contents of this zip file into a folder on your computer.

2. RUN THE SETUP:
   * On Windows: Double-click 'setup.bat'
   * On Linux or Mac: Open a terminal and run './setup.sh'
   * On Tablet/Phone: Connect via USB cable to your PC with USB Debugging enabled,
     and run 'setup.bat' (it will auto-detect and deploy to your tablet!).

3. SELECT YOUR MODE:
   [1] TRY KAIN_OS (Recommended first):
       Starts KAIN_OS on next reboot without touching any of your personal files.
   [2] INSTALL ALONGSIDE:
       Safely shrinks your existing drive and adds KAIN_OS as a dual-boot option.
   [3] FULL OS OVERRIDE:
       Replaces the old system entirely with KAIN_OS.

----------------------------------------------------------------------
IN-BUILT APPS INCLUDED (33 FIRST-PARTY APPS):
----------------------------------------------------------------------
* Chrome Browser (Chromium Web Platform with hardware acceleration)
* Kain Files & Encrypted Vault
* Kain Store (app marketplace)
* Kain Terminal & Code Editor
* Kain Music, Video Player, Camera & Gallery
* Kain Chat (Matrix E2EE private messaging)
* Kain Office Suite & PDF Viewer
* Kain Privacy Cockpit & Security Suite
* Full cross-device continuity (Continuum P2P & Local Private AI Assistant)

Open Source (Apache-2.0). Zero Telemetry. No Vendor Lock-in.
Documentation: https://kainos.dev / docs/
======================================================================
"""
    dest = dest_dir / "README_SETUP.txt"
    dest.write_text(readme_content, encoding="utf-8")
    return dest


def build_zip():
    print(f"[ZIP_BUILDER] Assembling KAIN_OS Universal Setup Archive...")
    temp_dir = ROOT_DIR / "build" / "temp_zip"
    if temp_dir.exists():
        import shutil
        shutil.rmtree(temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)

    readme_file = create_readme(temp_dir)

    # Copy files into zip
    with zipfile.ZipFile(ZIP_OUTPUT, "w", compression=zipfile.ZIP_DEFLATED) as z:
        # 1. Root launchers
        z.write(ROOT_DIR / "setup.bat", arcname="setup.bat")
        z.write(ROOT_DIR / "setup.sh", arcname="setup.sh")
        z.write(readme_file, arcname="README_SETUP.txt")

        # 2. Tools
        tools_to_pack = [
            ("tools/override/kain_override_protocol.py", "tools/override/kain_override_protocol.py"),
            ("tools/setup_wizard/kain_setup_wizard.py", "tools/setup_wizard/kain_setup_wizard.py"),
            ("tools/setup/kain_setup.py", "tools/setup/kain_setup.py"),
        ]
        for src, arc in tools_to_pack:
            p = ROOT_DIR / src
            if p.exists():
                z.write(p, arcname=arc)

        # 3. Documentation
        docs_to_pack = [
            "docs/OS_OVERRIDE_PROTOCOL.md",
            "docs/KAIN_SETUP.md",
            "docs/APPS.md",
            "docs/SCORECARD.md",
            "docs/COMPARISON.md"
        ]
        for d in docs_to_pack:
            p = ROOT_DIR / d
            if p.exists():
                z.write(p, arcname=d)

        # 4. First-party .kaip packages (all 33 apps including Chrome)
        pkg_dir = ROOT_DIR / "images" / "packages"
        kaip_files = list(pkg_dir.glob("*.kaip"))
        print(f"  Adding {len(kaip_files)} signed app packages...")
        for k in kaip_files:
            z.write(k, arcname=f"packages/{k.name}")

    # Compute SHA-256
    hasher = hashlib.sha256()
    with open(ZIP_OUTPUT, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    chk = hasher.hexdigest()
    SHA_OUTPUT.write_text(f"{chk}  {ZIP_OUTPUT.name}\n", encoding="utf-8")

    size_mb = ZIP_OUTPUT.stat().st_size / (1024 * 1024)
    print(f"✓ Archive created: {ZIP_OUTPUT} ({size_mb:.2f} MB)")
    print(f"✓ SHA-256 Checksum: {chk}")
    return ZIP_OUTPUT, chk


if __name__ == "__main__":
    build_zip()
