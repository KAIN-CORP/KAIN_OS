# KAIN_OS Device Completeness Report

> **Ground-Truth Standard:** Statuses below are derived strictly from verified files, builds, logs, and screenshots on disk as of `2026-12-12`.  
> - **`VERIFIED-ON-VM`**: Compiled and booted in QEMU (`11.1.0`) with captured serial logs and PNG screendumps.  
> - **`VERIFIED-ON-HARDWARE`**: Executed and validated on target bare-metal hardware. **Zero devices hold this status today (`None (0%)`).**  
> - **`UNVERIFIED`**: Not yet built, not tested on QEMU/hardware, or running only as a Windows Python/Tk host simulation.

**Effort Scale:** `S` (<1 day) | `M` (1–4 days) | `L` (1–3 weeks) | `XL` (1+ month / multi-subsystem)

---

## 1. LAPTOP (`x86_64`)

### 1.1 Boot and Image
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Linux `6.12.121` `x86_64` kernel (`bzImage`, `13.6 MB`) | `VERIFIED-ON-VM` | [kain_live_uefi_serial.log](../evidence/phase1/kain_live_uefi_serial.log), [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log), [kain-kernel.config](../kernel/configs/kain-kernel.config) | Real hardware drivers (`i915`/`xe`, `iwlwifi`, `snd-sof-pci-intel-mtl`, `nvme`/`vmd`) staged, untested on bare metal (`hardware`) | `S` |
| Buildroot `2024.02.5` `rootfs.ext4` (`1600 MB`) & `rootfs.squashfs` (`197 MB`) | `VERIFIED-ON-VM` | [kain_desktop_defconfig](../build/configs/kain_desktop_defconfig), [build_baremetal_linux_usb.sh](../tools/release/build_baremetal_linux_usb.sh) | Built with Mesa `iris`+`swrast`+`virgl`, `libgtk3` Wayland, `WebKitGTK 2.44.2`, `shared-mime-info`, `xkeyboard-config`, `dbus`, `iwd`, `bluez`, `pipewire`, `wireplumber`, `upower`, `linux-firmware` (`hardware` untested) | `S` |
| PID 1 (`kain-init`, Rust musl static) | `VERIFIED-ON-VM` | [main.rs](../services/init/src/main.rs), [kain_live_uefi_serial.log](../evidence/phase1/kain_live_uefi_serial.log) | Hardware `udevd` coldplug & session D-Bus portal wiring (`code`, `hardware`) | `M` |
| UEFI Bootloader (`BOOTX64.EFI`, live `grub.cfg`) | `VERIFIED-ON-VM` | [desktop_grub2.py](../boot/bootloader/desktop_grub2.py), [kain_live_uefi_serial.log](../evidence/phase1/kain_live_uefi_serial.log) | OVMF `edk2-x86_64-code.fd` boots USB GPT ESP & ISO9660; real bare-metal Secure Boot off untested (`hardware`) | `S` |
| Bootable UEFI Live USB `.img` (`1325 MB`) & Hybrid `.iso` (`222 MB`) | `VERIFIED-ON-VM` | [live_init.c](../boot/initramfs/live_init.c), [kain_live_uefi_ovmf.png](../images/screenshots/kain_live_uefi_ovmf.png), [kain_live_uefi_iso_ovmf.png](../images/screenshots/kain_live_uefi_iso_ovmf.png), [SHA256SUMS](../images/kain-desktop/SHA256SUMS) | Boots read-only USB/CDROM into RAM `overlayfs` (`internal disks untouched`) in QEMU OVMF; bare-metal Lenovo `83KF` hardware test pending (`hardware`) | `S` |
| Graphical OS Installer (Partition/LUKS/ESP) | `MISSING` (`UNVERIFIED`) | Windows-only dual-boot scripts in [kain_boot_setup.py](../tools/setup/kain_boot_setup.py) | No Linux live installer (`parted`/`mkfs.vfat`/`cryptsetup` + A/B GPT layout) for bare-metal NVMe install (`code`, `hardware`) | `L` |
| A/B OTA Slot & Automatic Rollback (`kain-update`) | `PARTIAL` (`VERIFIED-ON-VM` status only) | [updates/src/main.rs](../services/updates/src/main.rs), [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log) | Uses QEMU `/var/kain-update/slot-metadata.toml` fallback; HTTP/TLS OTA, real NVMe block flashing, and `grubenv` switch unimplemented (`code`) | `L` |

### 1.2 Shell and UI
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Wayland Compositor (`kain-compositor`, `wlroots 0.16.2`) | `VERIFIED-ON-VM` | [main.c](../compositor/src/main.c), [kain_x86_64_qemu_boot.png](../images/screenshots/kain_x86_64_qemu_boot.png), [kain_wayland_shell_qemu.png](../images/screenshots/kain_wayland_shell_qemu.png) | Software `pixman` renderer in QEMU; lacks real multi-window WM focus polish, fractional scaling, multi-monitor hotplug on HW (`code`, `hardware`) | `L` |
| Native Wayland Shell (`kain-shell`, Slint `1.19`) | `VERIFIED-ON-VM` (`0` clips / `0` overlaps across all matrix sizes) | [shell.slint](../apps/slint/crates/kain-apps/ui/shell.slint), [shell_verify_1920x1080.png](../images/screenshots/shell_verify_1920x1080.png), [shell_verify_1366x768.png](../images/screenshots/shell_verify_1366x768.png) | Clickable Horizon/Pulse/Slate/TV mode pills + dock app launcher wired to `kain-apps`; lacks real window switcher / touchpad gestures (`code`) | `L` |
| Window Management / Trackpad Gestures | `MISSING` on Linux (`PLACEHOLDER` in Python) | Tk simulator modules in `shell/wm/` | Not wired to `libinput` multi-finger events in `kain-compositor` (`code`) | `M` |
| On-Screen Keyboard (IME) | `MISSING` on Linux | None in `rootfs.ext4` | Needed for 2-in-1 touch (`Squeekboard`/`fcitx5` + `text-input-v3`) (`code`) | `M` |
| Cinematic Obsidian Neon Boot Splash (`kain-splash`) | `VERIFIED-ON-VM` (`/dev/fb0` diamond draw, gradient bloom, wordmark reveal, fade, `--reduced-motion`) | [kain_splash.c](../boot/splash/kain_splash.c), [splash_1_diamond_draw.png](../images/screenshots/splash_1_diamond_draw.png), [splash_6_reduced_motion.png](../images/screenshots/splash_6_reduced_motion.png) | Tied to `/run/kain-boot-stage` + `kain-init` fade handoff; untested on Lenovo `83KF` `simpledrm` panel (`hardware`) | `S` |
| Laptop Screen Layouts (`1280x720`, `1366x768`, `1920x1080`) | `VERIFIED-ON-VM` (`0` clips / `0` overlaps) | [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log), [shell_verify_1366x768_serial.log](../evidence/phase1/shell_verify_1366x768_serial.log), [shell_verify_1920x1080_serial.log](../evidence/phase1/shell_verify_1920x1080_serial.log) | Tested dynamically in QEMU via `xdg_toplevel::configure` (`code`) | `S` |

### 1.3 Hardware (Bare-Metal Laptop)
| Subsystem | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Display (`virtio-gpu` in VM / `i915`/`amdgpu` HW) | `VERIFIED-ON-VM` (`1280x720`, `1366x768`, `1920x1080`) / `UNVERIFIED-ON-HARDWARE` | [kain_x86_64_qemu_boot.png](../images/screenshots/kain_x86_64_qemu_boot.png) | Needs hardware DRM modeset + Mesa Intel/AMD Vulkan drivers + `linux-firmware` (`hardware`, `proprietary firmware`) | `L` |
| Input (Keyboard / Mouse) | `VERIFIED-ON-VM` (`qemu-xhci` USB kbd/tablet enumerated) / `UNVERIFIED-ON-HARDWARE` | [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log) | Laptop PS2/I2C touchpad + ACPI lid handler untested on hardware (`code`, `hardware`) | `M` |
| Touchpad & Lid Switch | `UNVERIFIED` / `MISSING` | [power_daemon.c](../services/power/power_daemon.c) | No `libinput` tap-to-click/palm config UI; no `/proc/acpi/button/lid` suspend hook (`code`, `hardware`) | `M` |
| Storage (virtio-blk VM / NVMe & SATA HW) | `VERIFIED-ON-VM` (`/dev/vda` ext4) / `UNVERIFIED-ON-HARDWARE` | [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log) | Real NVMe/VMD controller configs & LUKS2 root unlock on physical laptop untested (`hardware`) | `M` |
| Wired Ethernet (`virtio-net-pci` DHCP) | `VERIFIED-ON-VM` (`eth0` link up) | [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log) | Real Realtek/Intel NIC drivers untested (`hardware`) | `S` |
| Wi-Fi (`802.11` / BE200 / WPA3) | `PARTIAL` (`iwd 2.16` + BE200 firmware staged, `UNVERIFIED-ON-HARDWARE`) | [kain_live_uefi_serial.log](../evidence/phase1/kain_live_uefi_serial.log), [build_baremetal_linux_usb.sh](../tools/release/build_baremetal_linux_usb.sh) | Needs real Lenovo `83KF` (`8086:272B`) association test + interactive `kain-settings` Wi-Fi UI (`hardware`, `code`) | `M` |
| Bluetooth (`BlueZ 5.72`) | `PARTIAL` (`bluetoothd` active in VM, `UNVERIFIED-ON-HARDWARE`) | [kain_live_uefi_serial.log](../evidence/phase1/kain_live_uefi_serial.log) | Needs real Intel `ibt-0190-0291` pairing test on hardware + UI toggle (`hardware`, `code`) | `M` |
| Audio (`PipeWire` / `WirePlumber` / Intel SOF) | `PARTIAL` (`PipeWire` + `sof-bin` staged, `UNVERIFIED-ON-HARDWARE`) | [kain_live_uefi_serial.log](../evidence/phase1/kain_live_uefi_serial.log), [kain-kernel.config](../kernel/configs/kain-kernel.config) | Needs real Lenovo `83KF` SST/ALC287 playback + session D-Bus portal (`hardware`, `code`) | `M` |
| Camera (UVC Webcam) | `PARTIAL` (`kain-camera` V4L2 `VIDIOC_QUERYCAP` probe; no physical `/dev/video0` in VM) | [slint_kain-camera_1366x768.png](../images/screenshots/slint_kain-camera_1366x768.png) | Needs hardware webcam + `libcamera`/PipeWire live viewfinder (`code`, `hardware`) | `M` |
| Battery / Thermal / Backlight | `PARTIAL` (`kain-power v0.2.0` + `upowerd` active in VM) | [power_daemon.c](../services/power/power_daemon.c), [kain_live_uefi_serial.log](../evidence/phase1/kain_live_uefi_serial.log) | Scans `BAT*`, `/sys/class/backlight/*`, `thermal_zone0`; needs real Lenovo `83KF` ACPI verification (`hardware`) | `S` |
| Sensors (ALS / Accelerometer) | `MISSING` on Linux image | None in `rootfs.ext4` | No `iio-sensor-proxy` staged (`code`, `hardware`) | `S` |
| Fingerprint Reader | `NOT PRESENT` | Lenovo PSREF model `83KF003PKG` states "No fingerprint reader"; `kain-hwreport` now detects a reader and prints `NO FINGERPRINT READER FOUND` otherwise | If a USB ID appears, match it to libfprint (docs/FEATURE_RESEARCH.md §0) (`hardware`) | `M` |

### 1.4 Built-in Apps (Laptop Linux OS vs Windows Tk Simulator)
> **Critical Honesty Note (Full audit in [APP_REALITY.md](APP_REALITY.md)):** In the **real Linux Wayland OS**, all 10 core apps are compiled natively and **`VERIFIED-ON-VM`** with real or durable stored data: `kain-shell`, `Settings` (`REAL` sysfs + `STORED` prefs), `Files` (`REAL` `statvfs`/`read_dir`), `Terminal` (`REAL` `/dev/ptmx` -> `/dev/pts/N` PTY), `Phone` (`REAL` `mmcli`/WWAN probe + `STORED` `call_log.tsv` + optional labeled `[MODEM SIM]`), `Messages` (`STORED` `/var/lib/kain/messages/threads.tsv` + labeled `[MODEM SIM]`), `Notes` (`STORED` `/var/lib/kain/notes`), `Camera` (`REAL` V4L2 `VIDIOC_QUERYCAP`), `Clock` (`REAL` `CLOCK_REALTIME` + monotonic stopwatch + `STORED` countdown timer), `Calculator` (`REAL` parser + `STORED` tape), and **`KAIN Web`** ([kain_web.c](../apps/web/kain_web.c) `GTK3` Wayland + **`WebKitGTK 2.44.2`** rendering local HTML5/CSS3/SVG/JS in QEMU). Secondary productivity apps (`Mail`, `Calendar`, `Docs/Sheets/Slides`, `Maps`, `Store`, `Shield GUI`) remain Windows Python/Tk host-only ([kain_live_desktop.py](../tools/simulator/kain_live_desktop.py)).

| App | App ID | Linux Native OS Status | Host Simulator Status | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Settings | `settings` | `VERIFIED-ON-VM` (`REAL` sysfs + `STORED` `prefs.conf`: [kain_app_settings_qemu.png](../images/screenshots/kain_app_settings_qemu.png)) | `PARTIAL` | Live `/sys/class/net`, LSM, `nftables`, `/run/kain-power.status`, EN/தமிழ்/हिन्दी, Reduced Motion; Wi-Fi/BT interactive `iwd`/`bluetoothctl` pairing toggles pending (`code`) | `S` |
| Files / Explorer | `explorer` | `VERIFIED-ON-VM` (`Slint /usr/bin/kain-files`: [kain_app_files_qemu.png](../images/screenshots/kain_app_files_qemu.png)) | `PARTIAL` | Live `read_dir` + `statvfs` + two-pane inspector; copy/delete/rename & thumbnailer pending (`code`) | `S` |
| Terminal | `terminal` | `VERIFIED-ON-VM` (`REAL` `/dev/pts/0` POSIX PTY: [slint_kain-terminal_pty_qemu.png](../images/screenshots/slint_kain-terminal_pty_qemu.png)) | `PARTIAL` | Persistent interactive `/bin/sh -i` PTY + live `/proc/<pid>/cwd` + `SIGINT`; full VT100 2D TUI cursor grid pending (`code`) | `S` |
| KAIN Web | `web` | `VERIFIED-ON-VM` (`REAL` `WebKitGTK 2.44.2` Wayland: [kain_web_webkitgtk_qemu.png](../images/screenshots/kain_web_webkitgtk_qemu.png)) | `PARTIAL` (Edge WebView2 on Windows) | Local HTML5/CSS Grid/SVG/JS + `about:kain` + multi-tab verified in QEMU; Lenovo `83KF` `iris` HW compositing + `WEBKITGTK_SANDBOX` pending (`hardware`, `code`) | `S` |
| Phone / Dialer | `phone` | `VERIFIED-ON-VM` (`REAL` `mmcli` probe + `STORED` `call_log.tsv` + labeled `[MODEM SIM]`: [slint_kain-phone_log_qemu.png](../images/screenshots/slint_kain-phone_log_qemu.png)) | `PLACEHOLDER` | Native Slint dialer + `112` SOS + call log; requires `ModemManager`/`oFono` + VoLTE + real USB/phone modem (`hardware`, `carrier`) | `L` |
| Messages | `messages` | `VERIFIED-ON-VM` (`STORED` `/var/lib/kain/messages/threads.tsv` + `[MODEM SIM]`: [slint_kain-messages_db_qemu.png](../images/screenshots/slint_kain-messages_db_qemu.png)) | `PLACEHOLDER` | Persistent UTF-8 DB verified; requires real SMS PDU/MMS over `ModemManager`/`mmsd` (`code`, `hardware`) | `M` |
| Notes | `notes` | `VERIFIED-ON-VM` (`STORED` `/var/lib/kain/notes`: [slint_kain-notes_stored_qemu.png](../images/screenshots/slint_kain-notes_stored_qemu.png)) | `PARTIAL` | Durable synced text files (`NEW`/`SAVE`/`DEL`); needs `LUKS2` encrypted `/data` once installer exists (`code`) | `S` |
| Camera | `camera` | `PARTIAL` (`VERIFIED-ON-VM` V4L2 `/dev/video*` `VIDIOC_QUERYCAP`: [slint_kain-camera_1366x768.png](../images/screenshots/slint_kain-camera_1366x768.png)) | `PARTIAL` | No hardware `/dev/video0` in default QEMU; needs live `libcamera`/PipeWire viewfinder (`hardware`, `code`) | `M` |
| Clock / Timer | `clock` | `VERIFIED-ON-VM` (`REAL` `CLOCK_REALTIME` + stopwatch + `STORED` countdown timer: [slint_kain-clock_timer_qemu.png](../images/screenshots/slint_kain-clock_timer_qemu.png)) | `PARTIAL` | Live UTC/IST/EST/JST clocks + monotonic timer; background suspend alarm wakeup pending (`code`) | `S` |
| Calculator | `calculator` | `VERIFIED-ON-VM` (`REAL` expression parser + `STORED` tape: [slint_kain-calculator_1366x768.png](../images/screenshots/slint_kain-calculator_1366x768.png)) | `PARTIAL` | Scientific functions (`sin`/`cos`/`sqrt`) beyond `+ - * / ( )` pending (`code`) | `S` |
| KAIN Shield / Task Mgr | `security` | `PARTIAL` (CLI `kain-firewall`/`kain-bootcheck`) | `PARTIAL` | Native Slint Shield UI pending (`code`) | `M` |
| KAIN Mail / Calendar / Docs / Music / Video / Store | `mail`, `docs`, `store`, ... | `MISSING` | `PARTIAL` | Need native Wayland clients + `Flatpak`/signed `.kaip` store (`code`) | `XL` |

### 1.5 Security
| Control | Status | Implementation Type | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- | :--- |
| App Sandbox (`kain-sandbox`) | `VERIFIED-ON-VM` | **Kernel-enforced** (Landlock ABI v3 + `libseccomp` + CLONE_NEWNS/PID/UTS/NET + CapDrop + `NoNewPrivs`) | [kain-sandbox.c](../security/sandbox/kain-sandbox.c), [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log) | Compositor doesn't yet wrap launched apps via `kain-sandbox` automatically (`code`) | `M` |
| Network Firewall (`kain-firewall`) | `VERIFIED-ON-VM` | **Kernel-enforced** (`nftables` `inet kain_shield` policy drop + port-53 DNS lock + `block-uid`) | [firewall.nft](../security/firewall/firewall.nft), [kain_firewall.c](../security/firewall/kain_firewall.c), [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log) | Per-app UI toggles + Tor/DoH leak features in `kain_firewall_audit.py` are still **Python simulation** (`code`) | `M` |
| Verified Boot (`dm-verity` + Secure Boot) | `UNVERIFIED` (`PARTIAL` verifier) | **Python simulation** (`verified_boot.py`) + **Runtime probe** (`kain-bootcheck`) | [kain-bootcheck.c](../security/boot/kain-bootcheck.c), [verified_boot.py](../security/boot/verified_boot.py) | Rootfs mounts `rw` ext4 in QEMU without `dm-verity` hash tree or UEFI Secure Boot signing (`code`, `hardware`) | `L` |
| Full-Disk Encryption (`LUKS2`) | `UNVERIFIED` (tools staged only) | **Python simulation** (`storage_crypto.py`) | `cryptsetup` installed in `rootfs.ext4`; no encrypted `/data` partition yet (`code`) | Needs initramfs passphrase/TPM2 unlock hook (`code`, `hardware`) | `L` |
| Permission Broker (Camera/Mic/Location/Files) | `UNVERIFIED` | **Python simulation** (`permission_broker.py`) | [permission_broker.py](../security/permissions/permission_broker.py) | Needs real Linux D-Bus `xdg-desktop-portal` + PipeWire/Landlock runtime wiring (`code`) | `L` |
| KAIN Authentication Service (`kain-authd`) | `VERIFIED-ON-VM` x86_64 (26 host tests + 10/10 in-VM); aarch64 `UNVERIFIED` | Merged Python core + guided virtual enrollment + hash-chained audit + PAM bridge | [kain_authd.py](../services/auth/kain_authd.py), [test_kain_authd.py](../tests/security/test_kain_authd.py) | Needs Buildroot Python (or a C/Rust port), a `kain-init` unit, PAM/polkit/D-Bus wiring, and QEMU boot evidence (`code`) | `L` |
| Fingerprint unlock (hardware) | `NOT PRESENT` | Virtual fixture only | [virtual_fprint.py](../services/auth/virtual_fprint.py) | Target 83KF has no reader per PSREF; any other device is `UNVERIFIED` (`hardware`) | `M` |

### 1.6 System Services
| Service | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Power & Suspend (`kain-power`) | `PARTIAL` (`VERIFIED-ON-VM` start, suspend `UNVERIFIED`) | [power_daemon.c](../services/power/power_daemon.c) | Reads sysfs `BAT0`/`thermal_zone0`; lacks real `mem` deep sleep, wake-lock D-Bus API, and cgroup battery accounting (`code`, `hardware`) | `M` |
| Notifications (`kain-notifications`) | `PARTIAL` (`VERIFIED-ON-VM` start, IPC `UNVERIFIED`) | [notification_daemon.c](../services/notifications/notification_daemon.c) | Prints startup banners and sleeps; needs Wayland overlay + D-Bus `org.freedesktop.Notifications` (`code`) | `M` |
| Push Service (`UnifiedPush`) | `MISSING` | Architecture spec only | No persistent multiplexed push daemon (`code`) | `L` |
| Updates (`kain-update`) | `PARTIAL` (`VERIFIED-ON-VM` daemon) | [updates/src/main.rs](../services/updates/src/main.rs) | No HTTP download client or real block-device slot writer (`code`) | `L` |
| Accessibility (Screen Reader / Captions) | `UNVERIFIED` (Python host only) | [kain_accessibility_manager.py](../services/accessibility/kain_accessibility_manager.py) | No `AT-SPI2`/`Orca`/Piper TTS/`whisper.cpp` on Linux OS (`code`) | `XL` |
| Continuity (`KAIN Continuum`) | `UNVERIFIED` (Python simulation only) | [kain_continuum.py](../tools/continuum/kain_continuum.py) | Mock mDNS bus; no QUIC/BLE/KDE Connect Linux daemon (`code`) | `XL` |

### 1.7 Testing (Laptop)
- **`VERIFIED-ON-VM`**:
  - Alpine `x86_64` UEFI boot ([qemu_x86_64_boot.png](../images/screenshots/qemu_x86_64_boot.png), [qemu_x86_64_serial.log](../evidence/phase0/qemu_x86_64_serial.log)).
  - KAIN_OS `x86_64` disk boot (`1280x720`, `LAPTOP_HORIZON`, `clips=0 overlaps=0`, `LANDLOCK_DENY_RC=1`, `SECCOMP_CHROOT_RC=1`): [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log), [kain_x86_64_qemu_boot.png](../images/screenshots/kain_x86_64_qemu_boot.png).
  - KAIN_OS `x86_64` OVMF UEFI Live USB `.img` & Hybrid `.iso` boots (`Linux kain-os 6.12.121`, `live_init` OverlayFS, `kain-compositor`, `kain-shell` `1366x768` `clips=0 overlaps=0`): [kain_live_uefi_serial.log](../evidence/phase1/kain_live_uefi_serial.log), [kain_live_uefi_ovmf.png](../images/screenshots/kain_live_uefi_ovmf.png), [kain_live_uefi_iso_ovmf.png](../images/screenshots/kain_live_uefi_iso_ovmf.png).
  - Native Wayland apps (`kain-settings`, `kain-files` `920x550`, `clips=0 overlaps=0`): [kain_wayland_apps_serial.log](../evidence/phase1/kain_wayland_apps_serial.log), [kain_app_settings_qemu.png](../images/screenshots/kain_app_settings_qemu.png), [kain_app_files_qemu.png](../images/screenshots/kain_app_files_qemu.png).
  - Laptop pendrive artifact bundle with `SHA256SUMS`: `dist/pendrive/laptop_pendrive/`.
- **`VERIFIED-ON-HARDWARE`**: **None (`0%`).**
- **`UNVERIFIED`**: Real Lenovo `83KF` bare-metal USB boot, Wi-Fi (`BE200`), BT, Intel `Arc 140T` (`i915`/`xe`), SOF ALC287 audio, touchpad/suspend/battery drain, 24h soak & 100-boot stability loop.

### 1.8 Laptop Summary
- **VM inventory:** 22 of 40 tracked items are marked `VERIFIED-ON-VM` (including OVMF live `.img`/`.iso`, kernel/services, shell/apps, and boot splash). This is an inventory count, not a percent complete. **Physical hardware verified: 0 devices.**
- **Top 10 Blockers:**
  1. Unexecuted bare-metal USB boot verification on Lenovo `83KF` (`Arc 140T`, `BE200`, Intel `SST`/`ALC287`, I2C touchpad, battery) — ready for user USB flash via [FIRST_HARDWARE_BOOT.md](FIRST_HARDWARE_BOOT.md) (with automatic `kain-hwreport` export to USB `/kain-hwreport.txt`).
  2. Hardware `iris` WebGL/accelerated compositing check for `kain-web` on bare metal + `WEBKITGTK_SANDBOX` (`bubblewrap`).
  3. Touchpad multi-finger gestures & on-screen keyboard (`Squeekboard` / `text-input-v3`).
  4. `xdg-desktop-portal` runtime permission/screencast broker + `kain-sandbox` automatic app wrapping from `kain-shell`.
  5. `dm-verity` read-only rootfs hash tree + `LUKS2` TPM2 unlock in `initramfs`.
  6. Bare-metal NVMe installer (`parted`/`mkfs` + A/B partition provisioning + real `grubenv` OTA switching).
  7. Hardware UEFI Secure Boot key enrollment/signing (`MOK`/`sbctl`).
  8. Interactive `iwd` / `bluetoothctl` pairing & PipeWire mixer controls inside `kain-settings`.
  9. `AT-SPI2` screen reader (`Orca` + `Piper`/`eSpeak NG`) + local `whisper.cpp` live captions.
  10. `Waydroid` Android app runtime + `KAIN Continuum` mDNS/QUIC device continuity daemon.
11. `kain-authd` packaging and PAM/polkit/D-Bus wiring (software flow is host-tested; it is not in the QEMU image yet).

---

## 2. TABLET (`x86_64` 2-in-1 / `ARM64` Slate)

> **Honest Headline:** **Dedicated Tablet OS profiles (`aarch64` `820x1180` & `x86_64` `1180x820`) compile and boot cleanly in QEMU (`VERIFIED-ON-VM`)** via [build_tablet_qemu.sh](../tools/release/build_tablet_qemu.sh), rendering two-pane + Slate launcher layouts with zero clipping or overlap. Physical bare-metal tablet hardware remains **`UNVERIFIED` (`0%`)**.

### 2.1 Boot and Image
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Tablet Kernels & Defconfigs (`aarch64` `6.6.37` & `x86_64` `6.12.121`) | `VERIFIED-ON-VM` (QEMU `virt` / `q35`) | [kain_tablet_arm64_defconfig](../build/configs/kain_tablet_arm64_defconfig), [kain_tablet_x86_64_defconfig](../build/configs/kain_tablet_x86_64_defconfig), [build_tablet_qemu.sh](../tools/release/build_tablet_qemu.sh) | Physical SoC board DTBs (`qcom`/`rockchip`/Surface) & `linux-firmware` untested (`hardware`) | `XL` |
| Tablet Bootloader (`grub_tablet.cfg` / `boot.cmd`) | `PLACEHOLDER` (`UNVERIFIED`) | [tablet_bootloader.py](../boot/bootloader/tablet_bootloader.py) | QEMU boots `-kernel` directly; `grub_tablet.cfg`/`boot.cmd` never compiled with `mkimage -T script` or USB-tested (`code`) | `M` |
| Flashable Image / Live USB / Recovery Entry | `MISSING` (`UNVERIFIED`) | Staged QEMU images in `images/kain-tablet/{aarch64,x86_64}/` only | Physical tablet `.dtb` + initramfs + live ISO/SD packager pending (`code`, `hardware`) | `L` |
| A/B OTA & Rollback | `PARTIAL` (`VERIFIED-ON-VM` binary staged) | [updates/src/main.rs](../services/updates/src/main.rs) | QEMU file fallback only (`code`) | `M` |

### 2.2 Shell and UI
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Wayland Touch Compositor (`kain-compositor --profile=tablet`) | `VERIFIED-ON-VM` | [kain_tablet_aarch64_serial.log](../evidence/phase1/kain_tablet_aarch64_serial.log), [kain_tablet_x86_64_serial.log](../evidence/phase1/kain_tablet_x86_64_serial.log) | No `wlr_touch` swipe/pinch gesture recognizer or `wlr_tablet_tool` stylus routing yet (`code`) | `L` |
| Adaptive Tablet Shell (`820x1180` & `1180x820`, Slint `1.19`) | `VERIFIED-ON-VM` (`0` clips / `0` overlaps + app launcher) | [shell.slint](../apps/slint/crates/kain-apps/ui/shell.slint), [kain_tablet_aarch64_820x1180_qemu.png](../images/screenshots/kain_tablet_aarch64_820x1180_qemu.png), [kain_tablet_x86_64_1180x820_qemu.png](../images/screenshots/kain_tablet_x86_64_1180x820_qemu.png) | Launches native Slint apps (`Terminal`, `Messages`, `Files`, `Settings`, etc.); lacks split-screen gesture snapping (`code`) | `M` |
| Keyboard-Dock -> Laptop Mode Auto-Switch | `PLACEHOLDER` (Host simulator) | [KNOWN_LIMITS.md](KNOWN_LIMITS.md) #8 | Needs kernel `SW_TABLET_MODE` input switch event handling in `kain-compositor` (`code`, `hardware`) | `M` |
| Touch On-Screen Keyboard (IME) | `MISSING` | None in `rootfs.ext4` | Needs `squeekboard`/`maliit`/`fcitx5` + Wayland `text-input-v3` protocol (`code`) | `L` |
| 4-Stage Boot Animation (`kain-splash`) | `VERIFIED-ON-VM` (`/dev/fb0` static daemon) | [kain_splash.c](../boot/splash/kain_splash.c), [boot_stage_1.png](../images/screenshots/boot_stage_1.png) | Integrated into `kain-init` `/dev/fb0`; untested on physical tablet panel (`hardware`) | `S` |

### 2.3 Hardware (Tablet-Specific & Shared)
| Subsystem | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Touch Screen (Multi-touch digitizer) | `MISSING` / `UNVERIFIED` | None in QEMU/HW | Need I2C-HID / Goodix / Wacom kernel drivers + compositor `libinput` touch protocol (`code`, `hardware`) | `L` |
| Active Stylus (`wacom` / `MPP` / `USI`) | `MISSING` / `UNVERIFIED` | Tk canvas Stylus Pad only | Need `libinput` tablet-tool pressure/tilt + kernel pen digitizer support (`code`, `hardware`) | `L` |
| Accelerometer Auto-Rotation (`iio-sensor-proxy`) | `MISSING` | None in `rootfs.ext4` | Need `iio-sensor-proxy` + compositor `wl_output` transform rotation (`code`, `hardware`) | `M` |
| Wi-Fi / Bluetooth / Audio / Camera / Battery | `MISSING` / `UNVERIFIED` | None verified on physical tablet | Same missing stacks/HW tests as Laptop + tablet ACPI/PMIC/camera ISP blobs (`code`, `proprietary firmware`, `hardware`) | `XL` |

### 2.4 Built-in Apps (Tablet)
- **Linux Wayland OS (`kain-apps` Slint `1.19` multicall binary staged in `aarch64` & `x86_64`):** **`kain-shell`, `Settings`, `Files`, `Terminal`, `Messages`, `Notes`, `Phone`, `Camera`, `Clock`, `Calculator`** compiled and `VERIFIED-ON-VM` (`Terminal` + `Messages` verified at `820x1180` in [slint_kain-terminal_tablet_820x1180.png](../images/screenshots/slint_kain-terminal_tablet_820x1180.png) and [slint_kain-messages_tablet_820x1180.png](../images/screenshots/slint_kain-messages_tablet_820x1180.png)); `KAIN Web` (`WebKitGTK`) & secondary productivity suite remain `MISSING` on `aarch64`.
- **Windows Host Simulator / Android APK:** `PARTIAL` UI previews exist and `dist/KAIN_OS_Launcher.apk` runs in user-space on Android tablets.

### 2.5 Security, System Services & Testing (Tablet)
- **Security:** `kain-sandbox` (`ARM64_LANDLOCK_RC=1` on `aarch64`; `LANDLOCK_DENY_RC=1` & `SECCOMP_CHROOT_RC=1` on `x86_64`) and `kain-firewall` (`inet kain_shield` active) are **`VERIFIED-ON-VM`** in [kain_tablet_aarch64_serial.log](../evidence/phase1/kain_tablet_aarch64_serial.log) and [kain_tablet_x86_64_serial.log](../evidence/phase1/kain_tablet_x86_64_serial.log). `dm-verity`, `LUKS2` TPM2, and `xdg-desktop-portal` remain `UNVERIFIED`.
- **Testing:** `VERIFIED-ON-VM` for `aarch64` (`820x1180`) and `x86_64` (`1180x820`) (`clips=0 overlaps=0`); `VERIFIED-ON-HARDWARE`: **None (`0%`).**

### 2.6 Tablet Summary
- **VM inventory:** 15 of 38 tracked items are marked `VERIFIED-ON-VM` across QEMU `aarch64`/`x86_64`. This is an inventory count, not a percent complete. **Physical tablet hardware verified: 0 devices.**
- **Top Blockers:** Physical x86/ARM tablet BSP/DTB & flashable image, `wlr_touch`/`wlr_tablet_tool` in `compositor`, `squeekboard` touch IME, `iio-sensor-proxy` + `SW_TABLET_MODE`, `iwd`/`bluez`/`pipewire` on ARM64, `dm-verity`/`LUKS2`, and zero physical tablet hardware testing.

---

## 3. PHONE (`ARM64` / `aarch64`)

### 3.1 Boot, Image & Sanctioned Multi-OS Deployment (R3 Policy)
> **R3 Security Policy:** KAIN_OS uses **documented, sanctioned mechanisms only** (`mobile/sanctioned_deploy.py`, [PHONE_MULTI_OS_GUIDE.md](PHONE_MULTI_OS_GUIDE.md)) — zero exploits, zero bootloader/DRM/carrier bypasses.

| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Linux `6.6.37` `aarch64` kernel (`Image`, `41.1 MB`) | `VERIFIED-ON-VM` (QEMU `virt` only) | [kain_aarch64_serial.log](../evidence/phase1/kain_aarch64_serial.log), [kain-kernel-arm64.config](../kernel/configs/kain-kernel-arm64.config) | QEMU `CONFIG_ARCH_VIRT` kernel only; real phones require board DTS + `postmarketOS`/Halium kernel (`hardware`, `proprietary firmware`) | `XL` |
| Buildroot `2024.02.5` `aarch64` `rootfs.ext4` (`512 MB`) | `VERIFIED-ON-VM` | [kain_phone_defconfig](../build/configs/kain_phone_defconfig), [build_arm64_phone_qemu.sh](../tools/release/build_arm64_phone_qemu.sh) | Missing `ModemManager`, `PipeWire`, `BlueZ`, `iwd`, `Waydroid`, `libcamera` (`code`, `time`) | `XL` |
| Sanctioned Multi-OS Deployment Tool (`oem_unlock_fastboot`, `android_dsu_loader`, `pmos_halium`, `apk_launcher_container`) | `VERIFIED-ON-HOST` (`0` bypasses) | [sanctioned_deploy.py](../mobile/sanctioned_deploy.py), [PHONE_MULTI_OS_GUIDE.md](PHONE_MULTI_OS_GUIDE.md) | `pmbootstrap` image build & physical `fastboot`/`dsu` flashing require an unlockable physical test phone + explicit owner confirmation (`hardware`) | `L` |
| Fastboot Staging Bundle (`dist/pendrive/phone_pendrive/fastboot_images/`) | `SYNTHETIC TEST DATA` (not flashable) | [mobile_aosp_fastboot.py](../boot/bootloader/mobile_aosp_fastboot.py), [build_device_pendrives.py](../tools/release/build_device_pendrives.py) | `boot.img` & `system.img` are synthetic packaging/Ed25519 test payloads; generated scripts refuse to flash them. No phone ROM exists (`code`, `hardware`) | `XL` |
| Signed Android Launcher (`dist/KAIN_OS_Launcher.apk`, `21 KB`) | `PARTIAL` (Built & signed; HW install pending) | [build_apk.py](../mobile/kain_launcher_android/build_apk.py), `dist/KAIN_OS_Launcher.apk` | Runs in user-space **on top of stock Android** (safe for Knox/locked phones), not a standalone OS (`hardware`) | `S` |
| A/B Slot OTA (`kain-update` `aarch64`) | `PARTIAL` (`VERIFIED-ON-VM` binary staged) | [build_arm64_phone_qemu.sh](../tools/release/build_arm64_phone_qemu.sh) | QEMU slot metadata only; no Android `bootctl`/fastboot slot switching (`code`) | `L` |

### 3.2 Shell and UI
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Wayland Compositor (`kain-compositor`, `aarch64`) | `VERIFIED-ON-VM` | [kain_aarch64_serial.log](../evidence/phase1/kain_aarch64_serial.log), [kain_aarch64_phone_qemu.png](../images/screenshots/kain_aarch64_phone_qemu.png) | No multi-touch gesture daemon (`home`/`back`/`recents` swipe) yet (`code`) | `L` |
| Mobile Shell (`kain-shell` `aarch64`, Slint `1.19`) | `VERIFIED-ON-VM` (`390x844` & `768x1280`, `0` clips / `0` overlaps) | [shell_verify_390x844.png](../images/screenshots/shell_verify_390x844.png), [shell_verify_768x1280.png](../images/screenshots/shell_verify_768x1280.png), [kain_aarch64_phone_qemu.png](../images/screenshots/kain_aarch64_phone_qemu.png) | Single pane + Quick Apps grid launches native Slint apps (`Phone`, `Notes`, `Calc`, `Settings`, etc.); lacks mobile lockscreen & swipe gestures (`code`) | `L` |
| Touch Keyboard (IME) | `MISSING` on Linux OS | None in `rootfs.ext4` | Needs `squeekboard` / `maliit` / `fcitx5` + swipe/Tamil/Hindi/English layouts (`code`) | `L` |
| 4-Stage Boot Animation (`kain-splash`) | `VERIFIED-ON-VM` (`aarch64` `/dev/fb0` daemon staged) | [kain_splash.c](../boot/splash/kain_splash.c) | Runs on `kain-init` stage updates; untested on physical DSI phone panel (`hardware`) | `S` |

### 3.3 Hardware (Phone)
| Subsystem | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Display (`virtio-gpu-pci 768x1280` VM / DSI panel HW) | `VERIFIED-ON-VM` / `UNVERIFIED-ON-HARDWARE` | [kain_aarch64_phone_qemu.png](../images/screenshots/kain_aarch64_phone_qemu.png) | Requires panel driver + Mesa Freedreno/Panfrost/Lima GPU (`hardware`, `proprietary firmware`) | `L` |
| Touch Input / Power+Vol Buttons | `UNVERIFIED` on HW (`qemu-xhci` in VM) | [kain_aarch64_serial.log](../evidence/phase1/kain_aarch64_serial.log) | Capacitive touchscreen & `gpio-keys` untested on phone (`code`, `hardware`) | `M` |
| Cellular Modem (4G/5G, Calls, SMS, VoLTE, eSIM, 112/911) | `PLACEHOLDER` (Host Python sim + `[MODEM SIM]` UI fallback) | [kain_modem_daemon.py](../services/telephony/kain_modem_daemon.py) | No `ModemManager`/`oFono`/`libqmi`/`mmsd`, no modem firmware, no carrier IMS profile or regulatory **112/911 certification** (`code`, `proprietary firmware`, `carrier`, `hardware`) | `XL` |
| Wi-Fi / Bluetooth / NFC / GNSS | `MISSING` on Linux OS (`eth0` wired only in VM) | [kain_aarch64_serial.log](../evidence/phase1/kain_aarch64_serial.log) | Need `iwd`, `bluez`, `neard`, `gpsd`/`geoclue`, and SoC firmware blobs (`code`, `proprietary firmware`, `hardware`) | `XL` |
| Audio (Earpiece/Speaker/Mic/BT HFP) | `MISSING` on Linux OS | None in `rootfs.ext4` | Need `PipeWire` + ALSA `UCM2` call audio routing + echo cancellation (`code`, `proprietary firmware`, `hardware`) | `L` |
| Camera / Battery / Fast-Charge / Sensors / Haptics / Fingerprint | `MISSING` on HW (`kain-power` binary only) | [power_daemon.c](../services/power/power_daemon.c) | Need `libcamera` ISP, PMIC charger driver, `iio-sensor-proxy`, `feedbackd`, `fprintd` (`code`, `proprietary firmware`, `hardware`) | `XL` |

### 3.4 Built-in Apps, Android Compatibility, Security & Testing (Phone)
- **Native Wayland Phone Apps (`kain-apps` Slint `1.19` `aarch64`):** **`kain-shell`, `Phone`, `Notes`, `Calculator`, `Messages`, `Files`, `Settings`, `Terminal`, `Camera`, `Clock`** compiled natively for `aarch64` and `VERIFIED-ON-VM` ([slint_kain-phone_phone_390x844.png](../images/screenshots/slint_kain-phone_phone_390x844.png), [slint_kain-notes_phone_390x844.png](../images/screenshots/slint_kain-notes_phone_390x844.png), [slint_kain-calculator_phone_390x844.png](../images/screenshots/slint_kain-calculator_phone_390x844.png)); `KAIN Web` (`WebKitGTK`) & `Waydroid` (`CONFIG_ANDROID_BINDER_IPC`/LXC/ART) remain `MISSING` on `aarch64`.
- **Security:** `kain-sandbox` (`Landlock` + `libseccomp`) and `kain-firewall` (`nftables`) verified in VM (`kain_aarch64_serial.log`); `dm-verity`/AVB2/TEE/`LUKS2`/portal remain `UNVERIFIED`.
- **Testing:** `VERIFIED-ON-VM`: [kain_aarch64_serial.log](../evidence/phase1/kain_aarch64_serial.log), [kain_aarch64_phone_qemu.png](../images/screenshots/kain_aarch64_phone_qemu.png), [shell_verify_390x844.png](../images/screenshots/shell_verify_390x844.png). `VERIFIED-ON-HARDWARE`: **None (`0%`).**
- **Vendor/Carrier Bootloader Lock Note:** Locked/Knox/Huawei/iOS/carrier-restricted devices cannot flash an alternate bare-metal OS and must use `KAIN_OS_Launcher.apk` or KAIN Web/Container mode (see [PHONE_MULTI_OS_GUIDE.md](PHONE_MULTI_OS_GUIDE.md) and [REMAINING_GAPS.md](REMAINING_GAPS.md)).

### 3.5 Phone Summary
- **VM inventory:** 15 of 39 tracked items are marked `VERIFIED-ON-VM`; they describe the generic ARM64 QEMU profile, not a phone image. This is an inventory count, not a percent complete. **Physical phone hardware verified: 0 devices.**

---

## 4. TV (`10-Foot UI Profile` — `x86_64` & Optional `aarch64`)

> **Honest Headline:** **Dedicated KAIN TV 10-foot UI (`KAIN_PROFILE=tv` -> `TV_10FT`, `1920x1080`) compiles and boots cleanly in QEMU (`VERIFIED-ON-VM`)** via [build_tv_qemu.sh](../tools/release/build_tv_qemu.sh) with D-pad/keyboard focus navigation and zero clipping/overlap (`clips=0 overlaps=0`). Physical HDMI-CEC, 4K@120Hz/VRR/HDR10 DRM atomic modeset, KAIN Cast, and Steam Flatpak/Proton remain **`UNVERIFIED` / `PLANNED` (`0% VERIFIED-ON-HARDWARE`)**.

### 4.1 Boot and Image
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| TV Kernel & Rootfs (`images/kain-tv/x86_64/{bzImage,rootfs.ext4}` & `images/kain-tv/aarch64/{Image,rootfs.ext4}`) | `VERIFIED-ON-VM` (`x86_64` QEMU booted; `aarch64` staged) | [kain_tv_x86_64_serial.log](../evidence/phase1/kain_tv_x86_64_serial.log), [build_tv_qemu.sh](../tools/release/build_tv_qemu.sh), [post-build.sh](../build/board/post-build.sh) | Built with `KAIN_PROFILE_VARIANT=tv` (`hostname=kain-tv`, `kain-compositor.toml --profile=tv`); physical HTPC/SBC HDMI boot untested (`hardware`) | `S` |
| Hybrid HTPC Live USB / Raspberry Pi SD Image | `PARTIAL` (Desktop Live `.img` works for generic x86_64 PC; no dedicated RPi TV SD image) | `images/kain-desktop/kain-os-x86_64-live.img` | Needs physical HTPC HDMI boot test & Raspberry Pi 4/5 board DTB image (`hardware`, `code`) | `M` |

### 4.2 Shell and UI
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| TV 10-Foot Shell (`TV_10FT`, Slint `1.19` at `1920x1080`) | `VERIFIED-ON-VM` (`0` clips / `0` overlaps) | [shell.slint](../apps/slint/crates/kain-apps/ui/shell.slint), [shell.rs](../apps/slint/crates/kain-apps/src/shell.rs), [kain_tv_x86_64_1920x1080_qemu.png](../images/screenshots/kain_tv_x86_64_1920x1080_qemu.png), [shell_verify_tv_1920x1080.png](../images/screenshots/shell_verify_tv_1920x1080.png) | 2x4 large launcher cards, `28px` titles, `4px` cyan focus ring, bottom `KAIN TV 10-FOOT` overlay bar (replaces top bar & dock); horizontal TV Settings card stack `PLANNED` (`code`) | `S` |
| D-Pad / Keyboard Navigation (`FocusScope` routing) | `VERIFIED-ON-VM` (`usb-kbd` routed via `kain-compositor`) | [shell.slint](../apps/slint/crates/kain-apps/ui/shell.slint), [compositor/src/main.c](../compositor/src/main.c) | Physical IR/BLE TV remotes & `libinput` gamepad mapping (`Xbox`/`DualSense`) untested (`hardware`, `code`) | `M` |

### 4.3 Hardware & Media Capabilities (TV)
| Subsystem | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Display (`virtio-gpu-pci 1920x1080` software `pixman` in VM) | `VERIFIED-ON-VM` / `UNVERIFIED-ON-HARDWARE` | [kain_tv_x86_64_1920x1080_qemu.png](../images/screenshots/kain_tv_x86_64_1920x1080_qemu.png) | Bottom badge honestly reports `4K@120Hz/VRR: Software Pixman (VM)`; real 4K@120Hz, VRR, and HDR10 require physical GPU + HDMI 2.1 sink (`hardware`, `code`) | `L` |
| HDMI-CEC (`/dev/cec0`) | `MISSING` / `UNVERIFIED` | Bottom badge reports `HDMI-CEC: N/A (QEMU virtio)` | QEMU has no CEC adapter; needs `libcec`/`cec-ctl` daemon + physical CEC-capable HDMI port (`code`, `hardware`) | `M` |
| KAIN Cast (Chromecast / AirPlay 2) & Wi-Fi Direct Mirroring | `PLANNED` (`MISSING`) | [KAIN_TV.md](KAIN_TV.md) | Not yet implemented in Linux image (`code`) | `XL` |
| Gaming Mode (Steam Flatpak, Proton, Vulkan) | `PLANNED` (`MISSING`) | [KAIN_TV.md](KAIN_TV.md) | Not yet packaged in Buildroot `rootfs.ext4` (`code`) | `XL` |
| HDMI Audio (`PipeWire` / `ALSA`) | `PARTIAL` (Staged in `x86_64` rootfs; `UNVERIFIED-ON-HARDWARE`) | [kain_tv_x86_64_serial.log](../evidence/phase1/kain_tv_x86_64_serial.log) | Physical HDMI PCM/bitstream output untested (`hardware`) | `M` |

### 4.4 Security, System Services & Testing (TV)
- **Security:** `kain-sandbox` (`LANDLOCK_DENY_RC=1`, `SECCOMP_CHROOT_RC=1`) and `kain-firewall` (`inet kain_shield` active + `lock-dns`) verified in [kain_tv_x86_64_serial.log](../evidence/phase1/kain_tv_x86_64_serial.log).
- **Daemons:** `kain-init`, `kain-compositor`, `kain-power`, `kain-network`, `kain-notifications`, `kain-update` all verified running in `kain_tv_x86_64_serial.log`.
- **Testing:** `VERIFIED-ON-VM`: [kain_tv_x86_64_serial.log](../evidence/phase1/kain_tv_x86_64_serial.log), [kain_tv_x86_64_1920x1080_qemu.png](../images/screenshots/kain_tv_x86_64_1920x1080_qemu.png), [shell_verify_tv_1920x1080_serial.log](../evidence/phase1/shell_verify_tv_1920x1080_serial.log), [shell_verify_tv_1920x1080.png](../images/screenshots/shell_verify_tv_1920x1080.png). `VERIFIED-ON-HARDWARE`: **None (`0%`).**

### 4.5 TV Summary
- **VM evidence:** Core Linux TV profile, `TV_10FT` shell, app launchers, sandbox, and firewall have QEMU evidence at 1920×1080. This is not an overall completion percentage. **Physical TV/HTPC hardware verified: 0 devices.**

---

## 5. What I Need From the User (Hardware Validation & Remaining Gaps)

Full itemized gaps are tracked automatically in [REMAINING_GAPS.md](REMAINING_GAPS.md) by `tools/automation/kain_daily_sprint.py`.

1. **Target Physical Hardware Selection & Ownership:**
   - **Laptop:** Confirm the exact Lenovo laptop model/CPU/Wi-Fi card (e.g., Lenovo `83KF` / `Arc 140T` / `BE200`) and provide an empty **>= 8 GB USB pendrive** you agree to erase to write `images/kain-desktop/kain-os-x86_64-live.img`.
   - **Tablet:** Confirm whether you own an x86 UEFI tablet or an ARM tablet (exact model) — otherwise tablet remains QEMU/simulator-only.
   - **Phone:** Decide on an unlockable test phone (e.g., Pixel 3a/7/8, OnePlus 6/6T, Fairphone 5, PinePhone) — **do not use your primary daily phone** — or use `dist/KAIN_OS_Launcher.apk` on locked/Knox/carrier Android devices.
   - **TV:** Provide a generic `x86_64` mini-PC / HTPC or Raspberry Pi 4/5 connected to an HDMI TV for physical 10-foot & HDMI-CEC testing.
2. **Explicit Unlock / Flash Approval & Data Backup:**
   - Written confirmation before running any disk partition/USB flash (`dd`/`Rufus`) or official `fastboot flashing unlock` (bootloader unlock erases 100% of phone data).
3. **Physical Testing Actions (Cannot Be Automated Remotely):**
   - Rebooting the laptop into `F12` Boot Menu / `F2` UEFI settings, plugging in the phone over USB data cable in fastboot/ADB mode, and inserting a **test SIM card** for real carrier cellular/SMS/data verification.

## Addendum 2026-12-13: fingerprint / auth / privacy features
- Host probe (Windows, this machine): **no fingerprint reader** USB/SPI ID. Windows exposes only a "Facial Recognition (Windows Hello) Software Device"; that is **not** proof of an IR camera. Lenovo PSREF model `83KF003PKG` also lists **"No fingerprint reader"**. Detector: `services/hardware/kain_fingerprint_report.py`; `kain-hwreport` prints the verdict on KAIN boot.
- **Built and host-tested only (33 tests)**: merged `kain-authd` core + guided virtual reader (`tests/security/test_kain_authd.py`, 26), permission broker/timeline/receipts, Pulse logic, Black Box, Settings Time Machine and Safe Install (`tests/security/test_feature_modules.py`, 7). **Not QEMU/VM-tested and not hardware-tested.** No UI is wired to these modules yet. See `docs/FEATURES.md` and `docs/SECURITY_VERIFICATION.md`.
- Still `UNVERIFIED`: real fprintd enrolment on hardware, PAM/polkit/D-Bus wiring, LUKS2+TPM2, per-app network/VPN/tracker enforcement, clipboard guard, passkeys, Find My, Continuum transport. Tracked in `docs/INCOMPLETE.md`.

## Addendum 2026-12-13 (auth in VM)
- **VERIFIED-ON-VM:** KAIN Linux image boots in QEMU on the Windows host; a Rust subset auth proof runs inside it as root and reports **14/14 PASS** (PIN policy/auth, throttling, biometric reboot gating, audit tamper detection, sandbox vault denial). Evidence: evidence/auth_vm/.
- **VERIFIED-ON-VM:** merged auth core at services/auth/ (33 host tests); PAM bridge against the daemon socket.
- **UNVERIFIED:** hardware fingerprint (no reader enumerated on this 83KF unit), PAM login in the image, polkit, D-Bus service, TPM2/LUKS2, Slint lock screen/Settings screens, xdg-desktop-portal indicators.
- Language decision with measurements: docs/ARCHITECTURE_DECISIONS.md.
