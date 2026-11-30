# KAIN_OS Architecture (`docs/ARCHITECTURE.md`)

## 1. Architectural Strategy

KAIN_OS follows a **Unified Core + Per-Platform HAL** architecture so **Desktop (KAIN Horizon)**, **Tablet (KAIN Slate)**, and **Mobile (KAIN Pulse)** share one codebase for system services, design tokens, app SDK, security, and built-in apps:

1. **Transitional Host-OS Mode (Active on Windows 11 & Android)**:
   - **Windows Laptop/PC**: Runs the KAIN Shell (`tools/simulator/kain_live_desktop.py`) backed by the **KAIN HAL** (`services/hardware/kain_hardware_probe.py` + `hal/`), persistent SQLite/JSON settings (`services/settings/`), IPC message bus, and Windows Boot Manager (`bcdedit`) dual-boot integration (`tools/setup/kain_boot_setup.py`).
   - **Android Phone & Tablet**: Runs the native KAIN_OS `HOME` Launcher APK (`mobile/kain_launcher_android/`), auto-switching between Phone (`<600dp`) and Tablet (`>=600dp`) layouts and bridging to real Android telephony, SMS, network, battery, camera, and installed packages.
2. **Standalone Linux Target (Buildroot / Wayland)**:
   - Built on Linux kernel (`kernel/configs/`), `systemd` / `kain-init` (`services/init/`), Wayland compositor (`compositor/`), NetworkManager, BlueZ, PipeWire, UPower, udisks2, and ModemManager.
   - Packaging & VM boot scripts (`tools/qemu/`, `tools/override/create_kain_pendrive.py`) produce testable artifacts and documented flash flows (`docs/BUILD_AND_FLASH.md`).

---

## 2. Layered System Diagram

```text
+-----------------------------------------------------------------------+
|  Built-in Apps (Explorer, Web, Docs/Sheets/Slides, Dialer, Chat,      |
|  Mail, Calendar, Weather, Clock, Camera, Studio, Shell, Settings...)  |
+-----------------------------------------------------------------------+
|  KAIN App SDK (sdk/kain_app_sdk.py)                                   |
|  Windowing | Design Tokens | L10n (EN/TA/HI) | IPC | Permissions      |
+-----------------------------------------------------------------------+
|  Shell & Compositor (Horizon Desktop | Slate Tablet | Pulse Mobile)   |
|  Responsive Layout Engine | WM (Snap/Tile/Spaces) | Dynamic Capsule   |
+-----------------------------------------------------------------------+
|  System Services                                                      |
|  Settings DB | Service Supervisor | IPC Bus | Security/Firewall | OTA |
+-----------------------------------------------------------------------+
|  Hardware Abstraction Layer (HAL)                                     |
|  Windows Backend (Win32/CIM) | Linux Backend (/proc, sysfs) | Android |
+-----------------------------------------------------------------------+
```

---

## 3. Core Invariants

1. **Single Source of Truth for Hardware & Settings**: No app or widget hardcodes battery, CPU, RAM, Wi-Fi SSID, or security status. Everything queries the HAL and Settings DB.
2. **Zero Silent Faking**: Hardware capabilities unavailable on a given host (e.g., cellular modem on a Wi-Fi-only laptop) expose the real interface plus an explicitly labeled simulator/status and are recorded in `docs/KNOWN_LIMITS.md`.
3. **Deterministic Layout**: All shell surfaces compute geometry from viewport bounds, scaling factor, and safe-area insets, verified by automated overlap/clipping tests.
4. **Reversible Boot & Security**: Dual-boot and launcher setups always create backups and provide one-click uninstall/restore.
