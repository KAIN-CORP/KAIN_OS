# KAIN_OS Honest Remaining Gaps Report

> **Last Verified Sprint Run:** `2026-12-13T17:34:20+05:30`  
> **Pytest Gate (`make test`):** `2 failed, 1212 passed in 25.87s`  
> **Physical Hardware Status (`VERIFIED-ON-HARDWARE`):** **None (0%) across Laptop, Tablet, Phone, and TV.**

---

## 1. Current Verified Baseline (`VERIFIED-ON-VM` vs `UNVERIFIED-ON-HARDWARE`)

| Target Profile | Arch | VM Status | Hardware Status | Layout & Resolution | Evidence on Disk |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **kain-desktop** | `x86_64` | `VERIFIED-ON-VM` | `UNVERIFIED` | `KAIN_SHELL_LAYOUT profile=LAPTOP_HORIZON size=1280x720 rects=5 clips=0 overlaps=0` | `evidence/phase1/kain_x86_64_serial.log` + `images/screenshots/kain_x86_64_qemu_boot.png` |
| **kain-live-uefi** | `x86_64` | `VERIFIED-ON-VM` | `UNVERIFIED` | `KAIN_SHELL_LAYOUT profile=LAPTOP_HORIZON size=1366x768 rects=5 clips=0 overlaps=0` | `evidence/phase1/kain_live_uefi_serial.log` + `images/screenshots/kain_live_uefi_ovmf.png` |
| **kain-tablet-aarch64** | `aarch64` | `VERIFIED-ON-VM` | `UNVERIFIED` | `KAIN_SHELL_LAYOUT profile=TABLET_SLATE size=820x1180 rects=4 clips=0 overlaps=0` | `evidence/phase1/kain_tablet_aarch64_serial.log` + `images/screenshots/kain_tablet_aarch64_820x1180_qemu.png` |
| **kain-tablet-x86_64** | `x86_64` | `VERIFIED-ON-VM` | `UNVERIFIED` | `KAIN_SHELL_LAYOUT profile=TABLET_SLATE size=1180x820 rects=4 clips=0 overlaps=0` | `evidence/phase1/kain_tablet_x86_64_serial.log` + `images/screenshots/kain_tablet_x86_64_1180x820_qemu.png` |
| **kain-phone** | `aarch64` | `VERIFIED-ON-VM` | `UNVERIFIED` | `KAIN_SHELL_LAYOUT profile=PHONE_PULSE size=768x1280 rects=4 clips=0 overlaps=0` | `evidence/phase1/kain_aarch64_serial.log` + `images/screenshots/kain_aarch64_phone_qemu.png` |
| **kain-tv** | `x86_64` | `VERIFIED-ON-VM` | `UNVERIFIED` | `KAIN_SHELL_LAYOUT profile=TV_10FT size=1920x1080 rects=5 clips=0 overlaps=0` | `evidence/phase1/kain_tv_x86_64_serial.log` + `images/screenshots/kain_tv_x86_64_1920x1080_qemu.png` |

- **Android Launcher APK (`dist/KAIN_OS_Launcher.apk`):** `PRESENT` (21033 bytes, user-space skin on stock Android).
- **Pendrive Artifacts (`dist/pendrive/`):** `READY` (Laptop `SHA256SUMS`: `True`, Phone `SHA256SUMS`: `True`, Ed25519 `.sig`: `True`).
- **Staged OS Images (`images/`):** `desktop`=OK (1600.0 MB), `phone`=OK (512.0 MB), `tablet_aarch64`=OK (512.0 MB), `tablet_x86_64`=OK (1600.0 MB), `tv_x86_64`=OK (1600.0 MB)

---

## 2. Incomplete OS Subsystems (Code / Buildroot / Integration Gaps)

1. **Cellular Telephony & Emergency Calling (`ModemManager` / `oFono` / VoLTE / 112/911):** No `ModemManager`, `oFono`, `libqmi`, `mmsd`, carrier IMS/VoLTE profile, or certified `112`/`911` emergency calling exists in `rootfs.ext4`. `kain-phone` and `kain-messages` honestly expose `[MODEM SIM]` fallback when no hardware WWAN exists.
2. **Android App Runtime (`Waydroid` / Binder IPC):** `CONFIG_ANDROID_BINDER_IPC`, LXC container plumbing, and Waydroid/ART images are not built into `kain_phone_defconfig` or `kain_desktop_defconfig`.
3. **Verified Boot (`dm-verity`) & Full-Disk Encryption (`LUKS2` TPM2 Unlock):** QEMU rootfs mounts read-write ext4 (`live_init` uses OverlayFS for live USB), without a `dm-verity` root hash tree, UEFI Secure Boot `MOK`/`sbctl` enrollment, or initramfs `LUKS2` TPM2 auto-unlock.
4. **Runtime Sandboxing & Portal Wiring (`xdg-desktop-portal` + `kain-sandbox`):** `kain-sandbox` (`Landlock ABI v3` + `libseccomp` + namespaces) is verified via CLI, but `kain-shell` / `kain-compositor` do not yet automatically wrap every launched app through `kain-sandbox`, and `xdg-desktop-portal` D-Bus permission prompts are not wired.
5. **Touch Input, Stylus, On-Screen Keyboard & Auto-Rotation:** Missing `wlr_touch` multi-touch gestures, `wlr_tablet_tool` stylus pressure/tilt routing, `SW_TABLET_MODE` keyboard-dock switching in `compositor/src/main.c`, `squeekboard`/`maliit` (`text-input-v3`) touch IME, and `iio-sensor-proxy` accelerometer rotation.
6. **Bare-Metal NVMe Installer & Production A/B OTA:** No Linux graphical NVMe partitioner (`parted`/`mkfs.vfat`/`cryptsetup` A/B layout); `kain-update` currently uses QEMU `/var/kain-update/slot-metadata.toml` fallback without HTTP/TLS delta download or real `grubenv`/NVMe block flashing.
7. **System Services & Accessibility (`AT-SPI2` / `whisper.cpp` / `PipeWire` Mixer / `KAIN Continuum`):** `AT-SPI2` Orca/Piper TTS screen reader and local `whisper.cpp` captions are not staged in Buildroot; `kain-power` deep-sleep S3/S0ix suspend, `org.freedesktop.Notifications` IPC, UnifiedPush, interactive `iwd`/`bluetoothctl` pairing UI in `kain-settings`, `libcamera` viewfinder, and native Linux `KAIN Continuum` mDNS/QUIC daemon remain incomplete.
8. **Secondary Productivity Suite (Host Python/Tk Only):** Apps such as `Mail`, `Calendar`, `Docs`, `Sheets`, `Slides`, `Music`, `Maps`, `Store`, `Health`, `Reader`, `Weather`, and `Shield GUI` exist only in the Windows host simulator (`tools/simulator/kain_live_desktop.py`) and are not native Linux Wayland apps.

---

## 3. TV / HDMI-CEC / 4K@120Hz Gaming Gaps

1. **Physical HDMI-CEC (`/dev/cec0`):** QEMU `virtio-gpu-pci` exposes no CEC adapter; `kain-shell` TV mode honestly reports `HDMI-CEC: N/A (QEMU virtio)`. Real `libcec` / `cec-ctl` remote pass-through requires physical HDMI hardware.
2. **4K@120Hz, VRR (FreeSync/G-Sync) & HDR10/Dolby Vision:** QEMU renders via software `pixman` (`1920x1080`). Real 4K@120Hz DRM atomic modeset, VRR, and HDR10 metadata require bare-metal AMD/Intel/NVIDIA GPU drivers and HDMI 2.1 display sink validation.
3. **KAIN Cast Receiver & Gaming Store:** Chromecast/AirPlay 2 receiver (`KAIN Cast`), Steam Flatpak + Proton + Vulkan gaming mode, and Wi-Fi Direct phone-to-TV screen mirroring are documented in `docs/KAIN_TV.md` as `PLANNED` / unimplemented.
4. **Hardware Gamepad & IR Remote Testing:** Only `usb-kbd` D-pad arrow/Enter navigation is verified in QEMU; `libinput` gamepads (Xbox/DualSense) and IR/BLE TV remotes are untested on physical hardware.

---

## 4. Pending `VERIFIED-ON-HARDWARE` Checks (Require Physical Devices)

1. **Laptop Bare-Metal Live USB (`kain-os-x86_64-live.img`):** Boot on physical target (e.g., Lenovo `83KF`) to validate Intel `Arc 140T` (`i915`/`xe`), `BE200` Wi-Fi (`8086:272B`), Bluetooth (`ibt-0190-0291`), SOF ALC287 audio, I2C touchpad, ACPI lid/battery/thermal, and `kain-hwreport` export.
2. **Physical Tablet (`x86_64` 2-in-1 or `ARM64` Slate):** Board `.dtb` / UEFI USB boot, capacitive touchscreen, active stylus, and accelerometer verification.
3. **Physical Unlockable Reference Phone (e.g., Pixel 3a/7/8, OnePlus 6, Fairphone 5, PinePhone):** Run `pmbootstrap` / official unlocked fastboot with owner backup + explicit confirmation, test DSI panel, modem/SIM/VoLTE, audio UCM2, camera ISP, and battery PMIC.
4. **Physical TV / HTPC (`x86_64` Mini-PC or SBC):** Boot TV profile over HDMI on a living-room 1080p/4K television to validate audio over HDMI, CEC remote keys, and GPU modesetting.

---

## 5. Vendor / Carrier / Platform Bootloader Lock Limitations (R3 Policy)

KAIN_OS uses **sanctioned mechanisms only** (`mobile/sanctioned_deploy.py`, `docs/PHONE_MULTI_OS_GUIDE.md`) and **never** attempts bootloader exploits, EDL/BROM bypasses, or DRM circumvention:

- **Samsung Galaxy (US/Canada Snapdragon & Knox):** OEM Unlock is omitted on US/Canada Snapdragon units; unlocking international Exynos models permanently trips the hardware **Knox e-fuse (`0x0 -> 0x1`)**, disabling Samsung Pay/Pass/Secure Folder. Locked units must use `KAIN_OS_Launcher.apk` (`apk_launcher_container`).
- **Huawei / Honor (Post-2018):** Official bootloader unlock code program is discontinued; bare-metal alternate OS replacement is blocked.
- **Apple iPhone / iPad (`iOS` / `iPadOS`):** Hardware Secure Enclave + iBoot verified boot chain does not allow third-party bare-metal bootloaders; use KAIN Web / PWA.
- **Carrier-Locked Pixel / Motorola (Verizon, AT&T, etc.):** Carrier policy disables `OEM unlocking` in Developer Options.
- **Xiaomi / HyperOS:** Requires official Mi Unlock account approval and mandatory wait periods; unapproved units stay on `KAIN_OS_Launcher.apk`.
- **Widevine L1 & Play Integrity:** Even on factory-unlocked phones, unlocking the bootloader typically downgrades DRM to Widevine **L3** and fails `MEETS_STRONG_INTEGRITY`.
- **Synthetic Fastboot Staging Stubs:** `dist/pendrive/phone_pendrive/fastboot_images/` holds signed staging stubs for packaging/Ed25519 verification only (guarded by `--allow-stub-flash`), not a bootable device ROM.
