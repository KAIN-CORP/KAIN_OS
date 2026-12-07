#!/usr/bin/env python3
"""
kain_boot_setup.py — KAIN_OS Real Boot & Device Setup Engine
Apache-2.0 | KAIN CORP

Provides real, safe, reversible OS setup across all 3 device classes:
  1. Laptop / PC (Windows Dual-Boot):
     - Generates UAC-elevated PowerShell scripts to register "KAIN_OS (Horizon Takeover)"
       in Windows Boot Manager (bcdedit) with boot menu enabled (10s timeout).
     - Installs a lightweight boot dispatcher so choosing "KAIN_OS (Horizon Takeover)"
       at PC restart launches KAIN_OS in fullscreen takeover mode, while choosing
       "Windows" boots normally.
     - Includes full Uninstall / Restore Windows Default support.
  2. Phone & Tablet (Android Launcher):
     - Detects connected Android devices via ADB.
     - Builds (if Gradle/Android SDK is present) and deploys the real KAIN_OS Android
       Launcher (mobile/kain_launcher_android/) with HOME intent filter.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
SETUP_GEN_DIR = ROOT_DIR / "build" / "boot_setup"
ANDROID_DIR = ROOT_DIR / "mobile" / "kain_launcher_android"


def _find_adb() -> str | None:
    adb = shutil.which("adb")
    if adb:
        return adb
    winget_adb = (
        Path.home()
        / "AppData"
        / "Local"
        / "Microsoft"
        / "WinGet"
        / "Packages"
        / "Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe"
        / "platform-tools"
        / "adb.exe"
    )
    if winget_adb.exists():
        return str(winget_adb)
    return None


def generate_windows_dualboot_scripts() -> dict[str, Path]:
    """Generates clean, auditable Windows Boot Manager dual-boot install/uninstall scripts."""
    SETUP_GEN_DIR.mkdir(parents=True, exist_ok=True)
    python_exe = sys.executable
    pythonw_exe = str(Path(python_exe).with_name("pythonw.exe"))
    if not Path(pythonw_exe).exists():
        pythonw_exe = python_exe
    desktop_script = str(ROOT_DIR / "tools" / "simulator" / "kain_live_desktop.py")

    dispatcher_bat = SETUP_GEN_DIR / "KAIN_Boot_Dispatcher.bat"
    dispatcher_bat.write_text(
        f"""@echo off
REM KAIN_OS Boot Dispatcher — Runs at user logon; checks SYSTEM-written boot marker
if exist "C:\\ProgramData\\KAIN_OS\\active_boot.txt" (
    findstr /I /X "KAIN_OS" "C:\\ProgramData\\KAIN_OS\\active_boot.txt" >nul 2>&1
    if not errorlevel 1 (
        start "" "{pythonw_exe}" "{desktop_script}" --fullscreen
        exit /b 0
    )
)
""",
        encoding="utf-8",
    )

    boot_marker_ps1 = SETUP_GEN_DIR / "Update_Boot_Marker.ps1"
    boot_marker_ps1.write_text(
        """New-Item -ItemType Directory -Path "C:\\ProgramData\\KAIN_OS" -Force | Out-Null
$cur = bcdedit /enum "{current}" 2>$null | Out-String
if ($cur -match "KAIN_OS") {
    Set-Content -Path "C:\\ProgramData\\KAIN_OS\\active_boot.txt" -Value "KAIN_OS" -NoNewline
} else {
    Set-Content -Path "C:\\ProgramData\\KAIN_OS\\active_boot.txt" -Value "WINDOWS" -NoNewline
}
""",
        encoding="utf-8",
    )

    install_ps1 = SETUP_GEN_DIR / "Install_KAIN_OS_DualBoot.ps1"
    install_ps1.write_text(
        f"""# KAIN_OS Real Windows Dual-Boot Installer (Requires Administrator)
$ErrorActionPreference = "Stop"
Write-Host "=====================================================" -ForegroundColor Cyan
Write-Host "  KAIN_OS Dual-Boot & Takeover Setup (Windows BCD)" -ForegroundColor Cyan
Write-Host "=====================================================" -ForegroundColor Cyan

# 1. Backup existing BCD store
$backupPath = "{SETUP_GEN_DIR}\\bcd_backup_$(Get-Date -Format 'yyyyMMdd_HHmmss').bak"
bcdedit /export "$backupPath" | Out-Null
Write-Host "[OK] BCD store backed up to $backupPath" -ForegroundColor Green

# 2. Check if KAIN_OS entry already exists
$existing = bcdedit /enum | Select-String -Pattern "KAIN_OS"
if (-not $existing) {{
    $copyOut = bcdedit /copy "{{current}}" /d "KAIN_OS (Horizon Takeover)"
    Write-Host "[OK] Created Boot Manager entry: $copyOut" -ForegroundColor Green
}} else {{
    Write-Host "[INFO] KAIN_OS Boot Manager entry already exists." -ForegroundColor Yellow
}}

# 3. Enable Windows Boot Manager selection menu on restart (10s timeout)
bcdedit /set "{{bootmgr}}" displaybootmenu yes | Out-Null
bcdedit /timeout 10 | Out-Null
Write-Host "[OK] Enabled OS Boot Menu on restart (10s timeout: Windows vs KAIN_OS)." -ForegroundColor Green

# 4. Register SYSTEM startup task to record which BCD entry booted (bcdedit requires Admin)
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument '-NoProfile -ExecutionPolicy Bypass -File "{boot_marker_ps1}"'
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -RunLevel Highest
Register-ScheduledTask -TaskName "KAIN_OS_BootMarker" -Action $action -Trigger $trigger -Principal $principal -Force | Out-Null
Write-Host "[OK] Registered SYSTEM startup boot marker task." -ForegroundColor Green

# 5. Register KAIN_Boot_Dispatcher at user logon (launches fullscreen when KAIN_OS entry booted)
$regPath = "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run"
Set-ItemProperty -Path $regPath -Name "KAIN_OS_BootDispatcher" -Value '"{dispatcher_bat}"'
Write-Host "[OK] Registered KAIN_OS Boot Dispatcher." -ForegroundColor Green
Write-Host ""
Write-Host "Setup complete! Restart your PC to choose between Windows and KAIN_OS." -ForegroundColor Cyan
Read-Host "Press Enter to close"
""",
        encoding="utf-8",
    )

    uninstall_ps1 = SETUP_GEN_DIR / "Uninstall_KAIN_OS_DualBoot.ps1"
    uninstall_ps1.write_text(
        """# KAIN_OS Dual-Boot Uninstaller (Restores default Windows boot)
$ErrorActionPreference = "Continue"
Write-Host "Restoring default Windows Boot Manager..." -ForegroundColor Yellow

$raw = bcdedit /enum | Out-String
$blocks = $raw -split "(\\r?\\n){2,}"
foreach ($blk in $blocks) {
    if ($blk -match "KAIN_OS" -and $blk -match "identifier\\s+(\\{[^\\}]+\\})") {
        $guid = $matches[1]
        if ($guid -ne "{current}") {
            bcdedit /delete $guid | Out-Null
            Write-Host "[OK] Removed BCD entry $guid" -ForegroundColor Green
        }
    }
}

Unregister-ScheduledTask -TaskName "KAIN_OS_BootMarker" -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item -Path "C:\\ProgramData\\KAIN_OS" -Recurse -Force -ErrorAction SilentlyContinue
Remove-ItemProperty -Path "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" -Name "KAIN_OS_BootDispatcher" -ErrorAction SilentlyContinue
Write-Host "[OK] Removed KAIN_OS Boot Dispatcher & Marker. Windows default restored." -ForegroundColor Green
Read-Host "Press Enter to close"
""",
        encoding="utf-8",
    )

    return {
        "dispatcher": dispatcher_bat,
        "boot_marker": boot_marker_ps1,
        "install_ps1": install_ps1,
        "uninstall_ps1": uninstall_ps1,
    }


def launch_windows_dualboot_install() -> tuple[bool, str]:
    """Generates scripts and requests UAC elevation to install the real Windows Boot Manager entry."""
    scripts = generate_windows_dualboot_scripts()
    if sys.platform != "win32":
        return False, f"Generated scripts in {SETUP_GEN_DIR}; Windows host required for bcdedit."
    try:
        subprocess.Popen(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                f"Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \"{scripts['install_ps1']}\"'"
            ]
        )
        return True, "UAC elevation requested. Approve the Windows prompt to install the KAIN_OS Boot Menu."
    except Exception as exc:
        return False, f"Failed to launch UAC installer: {exc}"


def launch_windows_dualboot_uninstall() -> tuple[bool, str]:
    """Requests UAC elevation to remove the KAIN_OS Boot Manager entry."""
    scripts = generate_windows_dualboot_scripts()
    if sys.platform != "win32":
        return False, "Windows host required."
    try:
        subprocess.Popen(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                f"Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \"{scripts['uninstall_ps1']}\"'"
            ]
        )
        return True, "UAC elevation requested to remove KAIN_OS Boot Menu entry."
    except Exception as exc:
        return False, f"Failed to launch UAC uninstaller: {exc}"


def detect_adb_devices() -> list[dict]:
    adb = _find_adb()
    if not adb:
        return []
    try:
        res = subprocess.run([adb, "devices", "-l"], capture_output=True, text=True, timeout=4)
        devices = []
        for ln in res.stdout.strip().splitlines()[1:]:
            if not ln.strip() or "offline" in ln:
                continue
            parts = ln.split()
            serial = parts[0]
            state = parts[1] if len(parts) > 1 else "device"
            model = "Android Device"
            for p in parts:
                if p.startswith("model:"):
                    model = p.split(":", 1)[1].replace("_", " ")
            devices.append({"serial": serial, "state": state, "model": model})
        return devices
    except Exception:
        return []


def deploy_android_launcher(form_factor: str = "MOBILE") -> tuple[bool, str]:
    """Deploys KAIN_OS Android Launcher (Phone or Tablet) to a connected ADB device."""
    adb = _find_adb()
    if not adb:
        return False, "ADB not found. Install Android Platform Tools to deploy to Phone/Tablet."

    devices = detect_adb_devices()
    if not devices:
        return (
            False,
            f"No USB-connected Android {form_factor.title()} found via ADB.\n"
            f"Enable USB Debugging on your device and connect via USB, or build the launcher project at:\n"
            f"{ANDROID_DIR}",
        )

    apk_candidates = [
        ANDROID_DIR / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk",
        ANDROID_DIR / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk",
    ]
    apk_path = next((p for p in apk_candidates if p.exists()), None)

    if not apk_path:
        gradle = shutil.which("gradle") or (str(ANDROID_DIR / "gradlew.bat") if (ANDROID_DIR / "gradlew.bat").exists() else None)
        if gradle:
            try:
                subprocess.run([gradle, "assembleDebug"], cwd=str(ANDROID_DIR), check=True, timeout=180)
                apk_path = next((p for p in apk_candidates if p.exists()), None)
            except Exception as exc:
                return False, f"Gradle build failed: {exc}"

    if not apk_path:
        return (
            False,
            f"Device detected ({devices[0]['model']}), but APK is not compiled yet.\n"
            f"Open {ANDROID_DIR} in Android Studio (or run 'gradle assembleDebug' with Android SDK) to build the APK, then click Deploy again.",
        )

    serial = devices[0]["serial"]
    try:
        subprocess.run([adb, "-s", serial, "install", "-r", str(apk_path)], check=True, timeout=60)
        subprocess.run(
            [adb, "-s", serial, "shell", "am", "start", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.HOME"],
            timeout=10,
        )
        return True, f"Installed KAIN_OS Launcher on {devices[0]['model']} ({serial})! Select KAIN_OS as your Home Launcher."
    except Exception as exc:
        return False, f"ADB install error: {exc}"


def main():
    parser = argparse.ArgumentParser(description="KAIN_OS Real Boot & Device Setup")
    parser.add_argument("--generate-dualboot", action="store_true", help="Generate Windows dual-boot scripts")
    parser.add_argument("--install-dualboot", action="store_true", help="Run UAC dual-boot installer")
    parser.add_argument("--uninstall-dualboot", action="store_true", help="Run UAC dual-boot uninstaller")
    parser.add_argument("--adb-status", action="store_true", help="List connected ADB phones/tablets")
    args = parser.parse_args()

    if args.generate_dualboot:
        s = generate_windows_dualboot_scripts()
        for k, v in s.items():
            print(f"[GENERATED] {k}: {v}")
    elif args.install_dualboot:
        ok, msg = launch_windows_dualboot_install()
        print(msg)
        sys.exit(0 if ok else 1)
    elif args.uninstall_dualboot:
        ok, msg = launch_windows_dualboot_uninstall()
        print(msg)
        sys.exit(0 if ok else 1)
    elif args.adb_status:
        devs = detect_adb_devices()
        print(f"ADB devices: {devs}")
    else:
        s = generate_windows_dualboot_scripts()
        print("KAIN_OS Boot Setup Ready. Generated scripts:", list(s.keys()))


if __name__ == "__main__":
    main()
