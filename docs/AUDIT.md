# KAIN_OS Repository Audit (`docs/AUDIT.md`)

**Audit Date:** 2026-11-30  
**Repository:** `D:\KAIN CORP\KAIN_OS`  
**Host Environment Audited:** Windows 11 (LENOVO 83KF, Intel Core Ultra 9 285H 16C/16T, Intel Arc 140T 3000×1876 @ 60Hz, 31.5 GB RAM, Python 3.11.9, Eclipse Temurin JDK 17.0.21, Android SDK 34 + Build-Tools 34.0.0, ADB).

---

## 1. Honest Classification: What KAIN_OS Is Today

KAIN_OS is currently a **Transitional Multi-Device OS Shell & Tooling Monorepo**, not yet a compiled bare-metal Linux distribution:

1. **Desktop / Host Shell (`tools/simulator/kain_live_desktop.py`)**: A Python 3.11 + Tkinter + Pillow interactive multi-device environment supporting **KAIN Horizon (Laptop)**, **KAIN Pulse (Mobile)**, and **KAIN Slate (Tablet)**, launchable fullscreen as a Windows takeover shell (`--fullscreen`) and paired with a Windows Boot Manager (`bcdedit`) dual-boot setup script (`tools/setup/kain_boot_setup.py`).
2. **Mobile & Tablet Native Launcher (`mobile/kain_launcher_android/`)**: A real compiled and signed Android `HOME` Launcher APK (`dist/KAIN_OS_Launcher.apk`) written in Java (`MainActivity.java`) + HTML5/JS (`assets/kain_launcher.html`) with `ConnectivityManager`, `BatteryManager`, `PackageManager`, `ACTION_DIAL`, and `ACTION_SENDTO` bridges.
3. **Standalone Linux OS Scaffolding (`kernel/`, `compositor/`, `services/init/`, `build/`)**: Contains Linux kernel configs, C/Rust daemon stubs (`compositor/src/main.c`, `services/init/src/main.rs`, `services/power/power_daemon.c`, `services/networking/network_daemon.c`), and Buildroot defconfigs. On this Windows host, no `bzImage` or `rootfs.ext4` has been built yet (requires Linux/WSL2 + QEMU).

---

## 2. Languages, Frameworks & Entry Points

| Layer | Language / Stack | Entry Point(s) |
|---|---|---|
| Desktop / Multi-Device Shell | Python 3.11, Tkinter, Pillow | `tools/simulator/kain_live_desktop.py`, `setup.bat`, `run_kain_os.bat` |
| Hardware Probe | Python 3.11, `ctypes`, PowerShell CIM, `/proc` | `services/hardware/kain_hardware_probe.py` |
| Boot & Device Setup | Python 3.11, PowerShell (`bcdedit`), ADB | `tools/setup/kain_boot_setup.py`, `tools/override/kain_override_protocol.py` |
| Android Phone/Tablet Launcher | Java 11, Android SDK 34, WebView | `mobile/kain_launcher_android/app/src/main/java/com/kaincorp/launcher/MainActivity.java`, `mobile/kain_launcher_android/build_apk.py` |
| System Daemons & WM | Python 3.11 (active), C / Rust (Linux stubs) | `services/settings/kain_settings_daemon.py`, `shell/wm/kain_window_manager.py`, `services/init/src/main.rs` |
| App SDK & Packaging | Python 3.11, Ed25519 / SHA-256 | `sdk/cli/kain_sdk.py`, `sdk/cli/kain_pkg.py` |

---

## 3. Real vs. Mocked / Incomplete Inventory

### Real & Working Today
- **Hardware Probe (`services/hardware/kain_hardware_probe.py`)**: Real CPU, GPU, RAM, Disks, Network NICs/MACs, Audio devices, Battery, and Touchpoints via Win32 API / CIM and Linux `/proc`/`sysfs`.
- **Desktop Core Apps**: Real disk `Explorer` (with directory paging & file preview), `KAIN Web` (live HTTPS fetch + Wikipedia Opensearch JSON API + Back/Forward/Reload), `Studio` (real `.wav` scanner & `winsound` playback), `Shell` (real `subprocess` + `kainfetch`), `Notes` (disk persistence), `Docs`/`Sheets` (formula evaluator + CSV export)/`Slides`, `Pulse` (live hardware telemetry).
- **Android APK (`dist/KAIN_OS_Launcher.apk`)**: Real `HOME` launcher, real installed app enumeration & launching, real `tel:` dialer, real `smsto:` SMS, real `ConnectivityManager` network type, real `BatteryManager`.

### Mocked, Shallow, or Broken Today
1. **Test Discovery Failure (`BUG-001`)**: `tests/personalization/test_personalization_suite.py` executes `sys.exit(0)` at module import time, causing `python -m unittest discover -s tests` to fail with `SystemExit: 0` (`ERROR`).
2. **Settings Persistence & Hardware Wiring (`BUG-002`)**: `services/settings/kain_settings_daemon.py` `DEFAULT_SETTINGS` contains hardcoded fake strings (`"KAIN_Ultra_5G"`, `"192.168.1.145"`, `"KAIN Buds Pro"`, `"battery_level": 84`), and `kain_live_desktop.py` Settings toggles (`wifi`, `bluetooth`, `cellular_5g`, `stealth_firewall`, `tor_vpn`) are in-memory only and do not persist to `system_settings.json` or reflect real NIC/firewall state.
3. **Placeholder Built-in Apps on Desktop (`BUG-003`)**: `camera`, `weather`, `clock`, `calendar`, `mail`, `messages`, `store`, `photos` currently render a static `"Ed25519 Signed Sandboxed App (.kaip)"` placeholder card in `kain_live_desktop.py` instead of real interactive functionality.
4. **Static Mobile/Tablet Widgets (`BUG-004`)**: Mobile home screen renders `"KAIN Sky · 22°"` and `"Shield · 0 Leaks"` as static labels rather than live weather and live firewall/network audit status.
5. **Hardcoded Pixel Offsets & Scaling (`BUG-005`)**: Some window/widget coordinates in `kain_live_desktop.py` still assume fixed heights/widths; automated screenshot/bounding-box overlap assertions are missing in CI.
6. **Standalone Boot Artifacts (`BUG-006`)**: No QEMU test runner or bootable Linux ISO/USB image builder script exists on Windows without WSL2/Linux; `create_kain_pendrive.py` creates a Windows/Linux autorun pendrive rather than a full UEFI/GRUB Linux live ISO.

---

## 4. Baseline Test Results (Pre-Fix)

- `python -m unittest discover -s tests -p "test_*.py"`: **FAILED** (`SystemExit: 0` in `test_personalization_suite.py`).
- Running each of the 10 test scripts individually:
  - `test_forge_suite.py`: 6/6 PASS
  - `test_hardware_probe.py`: 2/2 PASS
  - `test_notification_suite.py`: 7/7 PASS
  - `test_personalization_suite.py`: 64/64 PASS
  - `test_safety_accessibility.py`: 11/11 PASS
  - `test_sdk_suite.py`: 6/6 PASS
  - `test_security_suite.py`: 5/5 PASS
  - `test_services_suite.py`: 5/5 PASS
  - `test_ui_engine.py`: 5/5 PASS
  - `test_window_manager.py`: 12/12 PASS
