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

## Added this session (honest; nothing silently dropped)
5. **No image input on this model**: screenshots are produced as artifacts and
   verified programmatically (non-blank, exact size 390x844 / 820x1180 /
   1920x1080, canvas item counts, unit tests). I could **not visually inspect**
   pixels. Re-run visual review with a vision-capable agent.
6. **Cinematic boot on Tk canvas**: 60 fps target + original motion; **not
   GPU-shader-verified** on this host. Standalone WebGL/CSS candidates in
   `/boot/themes/<name>/index.html` + `/boot/preview.html`. Startup chime uses
   existing `media/audio/boot/boot_chime.wav`. `frames` are non-blank-verified,
   not frame-rate-measured. **CodePen**: no code reused; techniques studied and
   reimplemented originally (see THIRD_PARTY_NOTICES.md); no unclear-license
   code copied.
7. **Boot Settings wiring**: `personalization.boot_animation` +
   `accessibility.reduced_motion` persisted; `set_boot_theme()` /
   `set_reduced_motion()`. Standalone picker in `/boot/preview.html`; embedded
   Settings→Personalization widget **not fully re-verified** visually.
8. **Device detection**: real probing works on this Windows host but first
   detection can exceed 1 s because hardware probing shells out (WMI). Scoring
   itself is sub-ms; results cached. Tablet+keyboard-dock→Laptop live switch
   and foldable/2-in-1 are modeled in the simulator; not verified on physical
   2-in-1/foldable hardware.
9. **Shutdown/restart animation**: `shutdown_animation()` + render path
   implemented; not wired to a real OS shutdown event on this host.
10. **App SDK**: component library is framework-ready; not every built-in app
    has been migrated to `kain_ui.*` yet (**PARTIAL**).
11. **KAIN Web real engine**: on Windows, currently real HTTP(S) fetch +
    rendering; a Chromium/WebView2/CEF embed is not bundled on this host.
12. **No pytest installed**: tests run as standalone scripts
    (`python -m tests.unit.test_*`) / `unittest`; `bash` test runner needs
    WSL2/Linux. `pytest`-compatible functions provided.
13. **Part 3 OS-level pieces**: many require Linux kernel + HAL
    (NetworkManager/BlueZ/PipeWire/UPower/ModemManager) or host-OS APIs;
    on Windows "transitional mode" they are labeled simulated. See
    `docs/OS_REQUIREMENTS_MATRIX.md`.

## KAIN Web inbuilt Chromium/Chrome browser (user-requested)
- Real rendering engine embed via `kain_chrome_browser.py`: installed
  Chrome/Chromium executable, else WebView2 Chromium, else honest real-HTTP
  fallback. **No Chrome/Google logo or trademarked name.** App = KAIN Web.
- **On this host standalone Chrome is NOT installed;** WebView2 Chromium
  (`msedge.exe`) is present and `--test` passes. Real rendering inside the
  embedded engine is **not visually verified** (no image input). The KAIN Web
  app shell renders content + launches the real engine; not every Chrome
  feature (tabs/groups/extensions/DevTools/sync/passwords/etc. from Part 1 #3)
  is implemented. See `docs/KAIN_WEB.md`.
- **Default quick links**: Example, Wikipedia, Python, Search KAIN.

