# KAIN_OS Known Hardware & Platform Limits (`docs/KNOWN_LIMITS.md`)

KAIN_OS never fakes hardware silently. Where a host platform lacks physical hardware or kernel-level drivers, the real OS interface is provided alongside a clearly labeled simulator/fallback:

1. **Standalone Linux Kernel / Wayland ISO on Windows Host**:
   - Building the Buildroot Linux kernel (`bzImage`) and `rootfs.ext4` requires a Linux/WSL2 host with `gcc`, `make`, and `qemu-system-x86_64`. On Windows without WSL2/QEMU, KAIN_OS runs in **Transitional Host-OS Mode** (fullscreen Windows takeover shell + Windows Boot Manager dual-boot) and **Native Android Mode** (`KAIN_OS_Launcher.apk`).
2. **Cellular Modem (4G/5G / eSIM)**:
   - On Android (`KAIN_OS_Launcher.apk`), real cellular/Wi-Fi transport is detected via `ConnectivityManager` and real calls/SMS launch via `ACTION_DIAL` / `ACTION_SENDTO`.
   - On Windows laptops without a cellular WWAN modem, KAIN_OS reports `No WWAN Modem Detected` in real hardware telemetry and labels VoIP/ADB phone-bridge features clearly.
3. **Biometric Sensors (Fingerprint / Face Unlock)**:
   - On hosts without Windows Hello / libfprint bindings exposed to user-space Python, biometric enrollment uses a clearly labeled PIN + local cryptographic key fallback.
4. **MIUI / Android USB Silent Install**:
   - Xiaomi/Redmi MIUI blocks `adb install` with `INSTALL_FAILED_USER_RESTRICTED` unless **Developer Options → Install via USB** is enabled; KAIN_OS automatically pushes `KAIN_OS_Launcher.apk` to `/sdcard/Download/` as a one-tap fallback.
