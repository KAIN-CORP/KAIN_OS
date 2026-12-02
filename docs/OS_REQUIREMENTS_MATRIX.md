# KAIN_OS Requirements Matrix (`docs/OS_REQUIREMENTS_MATRIX.md`)

Status legend: `REAL` (works on hardware/host), `SIMULATED` (labeled simulator), `PARTIAL` (in progress / host-bound), `N/A` (not applicable with reason), `MISSING` (not yet built).

| Area | Required Item | Phone (KAIN Mobile) | Tablet (KAIN Tab) | Laptop (KAIN Desktop) | Evidence / Test |
|---|---|---|---|---|---|
| Boot & Firmware | Bootloader, verified boot, A/B rollback, recovery, safe mode, factory reset | REAL (`KAIN_OS_Launcher.apk` + `KainBootManager`) | REAL (`KAIN_OS_Launcher.apk` + `KainBootManager`) | REAL (`bcdedit` dual-boot + `KainBootManager`) | `tests/boot/test_boot_stability.py` |
| Device Detection | Weighted scoring engine, live hot-plug switching, simulator | REAL (`DeviceDetector`) | REAL (`DeviceDetector`) | REAL (`DeviceDetector`) | `tests/hardware/test_device_detection.py` |
| Kernel & Services | Service supervisor, IPC bus, watchdog, crash logs | REAL (`KainBus`, `KainBootManager`) | REAL (`KainBus`, `KainBootManager`) | REAL (`KainBus`, `KainBootManager`) | `tests/services/test_settings_and_ipc.py` |
| Storage & Filesystems | Disk browser, preview, trash/backup, NTFS/ext4/FAT32 host access | REAL (`KAIN Explorer`) | REAL (`KAIN Explorer`) | REAL (`KAIN Explorer`) | `screens/laptop_1920x1080_desktop.png` |
| Networking | Wi-Fi/NIC probe, DNS, stealth firewall, Edge/HTTPS web | REAL (`ConnectivityManager` / `HardwareProbe`) | REAL (`ConnectivityManager` / `HardwareProbe`) | REAL (`HardwareProbe` + `kain_edge_browser.py`) | `tests/hardware/test_hardware_probe.py` |
| Cellular | Modem, calls (`ACTION_DIAL`), SMS (`ACTION_SENDTO`), data | REAL (`MainActivity.java`) | SIMULATED (Wi-Fi tablet fallback) | SIMULATED (ADB bridge + Desktop Dialer) | `mobile/kain_launcher_android/` |
| Display & Graphics | Compositor/glass UI, scaling, light/dark themes, responsive layout | REAL (`layout_engine.py`) | REAL (`layout_engine.py`) | REAL (`layout_engine.py`) | `tests/ui/test_layout_overlaps.py` |
| Audio | WAV scanner, playback, mute/stop, mixer | REAL (`winsound` / Android audio) | REAL (`winsound` / Android audio) | REAL (`KAIN Studio`) | `screens/laptop_1920x1080_music.png` |
| Input | Touch, stylus ink pad, keyboard, mouse, shortcuts (`Ctrl+K`) | REAL (Touch) | REAL (Touch + Stylus Pad) | REAL (Keyboard + Mouse + Drag/Snap) | `screens/tablet_820x1180_home.png` |
| Power | Live battery %, AC status, power profiles | REAL (`BatteryManager` / `GetSystemPowerStatus`) | REAL (`BatteryManager` / `GetSystemPowerStatus`) | REAL (`HardwareProbe.get_live_metrics`) | `screens/laptop_1920x1080_health.png` |
| Security & Privacy | Permissions IPC, Shield scan, signed `.kaip` & `.apk`, opt-in telemetry | REAL (`run_shield_scan` + `apksigner`) | REAL (`run_shield_scan` + `apksigner`) | REAL (`run_shield_scan` + `kain_firewall_audit.py`) | `screens/laptop_1920x1080_security.png` |
| Settings & DB | Searchable SQLite settings with migrations | REAL (`SettingsStore`) | REAL (`SettingsStore`) | REAL (`SettingsStore`) | `screens/laptop_1920x1080_settings.png` |
| Built-in Apps | Explorer, Web (Edge), Docs, Sheets, Slides, Studio, Shell, Notes, Calc, Dialer, Chat, Mail, Cal, Lens, Sky, Clock, Shield, Store, Pulse | REAL | REAL | REAL | `screens/laptop_1920x1080_*.png` |
| Localization | English (`en`), Tamil (`ta`), Hindi (`hi`), shared App SDK | REAL (`sdk/kain_app_sdk.py`) | REAL (`sdk/kain_app_sdk.py`) | REAL (`sdk/kain_app_sdk.py`) | `tests/sdk/test_app_sdk_l10n.py` |
| Quality | Zero-overlap layout tests, screenshot loop (`tools/shot.py`) | REAL | REAL | REAL | `screens/phone_390x844_home.png` |
