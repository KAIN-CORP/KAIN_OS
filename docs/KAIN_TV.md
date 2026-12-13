# KAIN TV — 10-Foot UI & Gaming Profile
**Version:** 1.0-aurora | **Status:** `VERIFIED-ON-VM` (10-Foot UI Shell & Core Apps) | **Hardware / CEC / 4K@120Hz:** `UNVERIFIED` / `PLANNED`
**Section:** 26 (v4 Addendum)

## Overview

KAIN_OS TV profile is the same Linux Wayland OS (`Linux 6.12.121` `x86_64` and `Linux 6.6.37` `aarch64`, `wlroots 0.16.2`, Slint `1.19`) with a dedicated 10-foot UI shell (`KAIN_PROFILE=tv` / `--profile=tv` -> `TV_10FT`) optimised for large screens viewed from 2–4 metres.

## Verified VM Implementation (`VERIFIED-ON-VM`)

- **Profile Routing:** `compositor/src/main.c` resolves `KAIN_PROFILE=tv` (env var takes precedence over `--profile=<name>` CLI) and exports `KAIN_PROFILE=tv` to `kain-shell`.
- **10-Foot Layout (`apps/slint/crates/kain-apps/ui/shell.slint`, `shell.rs`):**
  - `mode_override = 4` activates `TV_10FT` (`is-tv`) and disables the desktop/tablet top status bar and bottom icon dock so there are no duplicate bars.
  - **2x4 Full-Screen Card Grid (`TvAppCard`):** `Files`, `Terminal`, `KAIN Web`, `Settings`, `Notes`, `Clock`, `Calculator`, `Camera` with `28px` card titles, `4px` cyan focus ring, and `ENTER / A: LAUNCH` cue.
  - **D-Pad / Keyboard Navigation:** Root `FocusScope` (`forward-focus: root-focus`) handles `LeftArrow`, `RightArrow`, `UpArrow`, `DownArrow`, `Tab`, `Return`, `Space`, and `Escape` immediately on boot without requiring pointer focus first.
  - **TV Hardware & Media Status Cards:** Displays `TV DISPLAY & INPUT`, `SYSTEM DAEMONS (LIVE)`, and `SECURITY & MEDIA CAPS`.
  - **Bottom Overlay Status Bar:** Replaces the top Pulse Pill with `KAIN TV 10-FOOT`, kernel/arch/memory/network telemetry, and honest capability badges:
    - `HDMI-CEC: N/A (QEMU virtio)`
    - `4K@120Hz/VRR: Software Pixman (VM)`
- **Build & Staging (`build/board/post-build.sh`, `tools/release/build_tv_qemu.sh`):**
  - `KAIN_PROFILE_VARIANT=tv` sets hostname `kain-tv` and configures `/etc/kain/services/kain-compositor.toml` (`--profile=tv`, `KAIN_PROFILE = "tv"`).
  - Staged artifacts: `images/kain-tv/x86_64/{bzImage,rootfs.ext4}` and `images/kain-tv/aarch64/{Image,rootfs.ext4}`.
- **QEMU Evidence on Disk:**
  - `evidence/phase1/kain_tv_x86_64_serial.log` + `images/screenshots/kain_tv_x86_64_1920x1080_qemu.png`: `Linux kain-tv 6.12.121`, `KAIN_SHELL_LAYOUT profile=TV_10FT size=1920x1080 rects=5 clips=0 overlaps=0`, `kain-firewall` `inet kain_shield` active, `LANDLOCK_DENY_RC=1`, `SECCOMP_CHROOT_RC=1`.
  - `evidence/phase1/shell_verify_tv_1920x1080_serial.log` + `images/screenshots/shell_verify_tv_1920x1080.png`: Matrix check (`TV_10FT`, `1920x1080`, `clips=0 overlaps=0`).

## UI Differences from Desktop

| Element | Desktop (`LAPTOP_HORIZON`) | TV (`TV_10FT`) | Status |
|---|---|---|---|
| Navigation | Mouse + keyboard | D-pad / arrow keys + gamepad | `VERIFIED-ON-VM` (`usb-kbd` D-pad); physical gamepad `UNVERIFIED` |
| Font size | 11–14px base | 24–28px card & bar titles | `VERIFIED-ON-VM` |
| Focus ring | Subtle card border / hover | `4px` `#22D3EE` focus border + `ENTER / A: LAUNCH` | `VERIFIED-ON-VM` |
| App grid | 3-column dashboard + bottom dock | Full-screen 2x4 launcher card grid | `VERIFIED-ON-VM` |
| Status bar | Top bar + bottom dock | Bottom overlay bar (`KAIN TV 10-FOOT`) | `VERIFIED-ON-VM` |
| Settings | Layered panels | `kain-settings` launched from card | `VERIFIED-ON-VM` (horizontal TV card stack `PLANNED`) |

## Features Still Planned / Unimplemented (Honest Gaps)

- **HDMI-CEC control (`/dev/cec0`):** `PLANNED` / `UNVERIFIED` — QEMU `virtio-gpu-pci` provides no CEC device (`HDMI-CEC: N/A (QEMU virtio)`). Needs `libcec`/`cec-ctl` + physical HDMI hardware.
- **4K@120Hz, VRR (FreeSync / G-Sync), HDR10 / Dolby Vision:** `PLANNED` / `UNVERIFIED` — QEMU runs software `pixman` at `1920x1080`. Requires bare-metal DRM atomic modesetting on AMD/Intel/NVIDIA GPU hardware.
- **KAIN Cast receiver (Chromecast / AirPlay 2):** `PLANNED` — not yet implemented.
- **Gaming mode & KAIN Store (Steam Flatpak, Proton, Vulkan):** `PLANNED` — not yet packaged in Buildroot `rootfs.ext4`.
- **Wi-Fi Direct Screen Mirroring (`KAIN Connect`):** `PLANNED` — `KAIN Continuum` currently exists only as host Python simulation.
- **Hardware Gamepad & IR/BLE Remote Testing:** `UNVERIFIED` — physical controller/remote input untested (`VERIFIED-ON-HARDWARE: None (0%)`).

## Supported Platforms (Planned for Hardware)

| Platform | Method | Current Status |
|---|---|---|
| Generic `x86_64` mini-PC / HTPC | KAIN Key USB (`images/kain-desktop/kain-os-x86_64-live.img`) or `images/kain-tv/x86_64/` | `VERIFIED-ON-VM` (`0%` on hardware) |
| Raspberry Pi 4/5 (via HDMI) | SD-card image + board DTB | `PLANNED` (`UNVERIFIED`) |
| Any Linux-compatible TV stick | KAIN Key USB boot | `UNVERIFIED` |
| Android TV (user-space) | `KAIN_OS_Launcher.apk` / container | `PARTIAL` (APK built; Android TV hardware untested) |
