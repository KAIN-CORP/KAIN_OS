# KAIN_OS Device Completeness Report

> **Ground-Truth Standard:** Statuses below are derived strictly from verified files, builds, logs, and screenshots on disk as of `2026-12-10`.  
> - **`VERIFIED-ON-VM`**: Compiled and booted in QEMU (`11.1.0`) with captured serial logs and PNG screendumps.  
> - **`VERIFIED-ON-HARDWARE`**: Executed and validated on target bare-metal hardware. **Zero devices hold this status today.**  
> - **`UNVERIFIED`**: Not yet built, not tested on QEMU/hardware, or running only as a Windows Python/Tk host simulation.

**Effort Scale:** `S` (<1 day) | `M` (1–4 days) | `L` (1–3 weeks) | `XL` (1+ month / multi-subsystem)

---

## 1. LAPTOP (`x86_64`)

### 1.1 Boot and Image
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Linux `6.12.121` `x86_64` kernel (`bzImage`, `14 MB`) | `VERIFIED-ON-VM` | [kain_live_uefi_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_live_uefi_serial.log), [kain-kernel.config](file:///d:/KAIN%20CORP/KAIN_OS/kernel/configs/kain-kernel.config) | Real hardware drivers (`i915`/`xe`, `iwlwifi`, `snd-sof-pci-intel-mtl`, `nvme`/`vmd`) staged, untested on bare metal (`hardware`) | `S` |
| Buildroot `2024.02.5` `rootfs.ext4` (`1162 MB`) & `rootfs.squashfs` (`197 MB`) | `VERIFIED-ON-VM` | [kain_desktop_defconfig](file:///d:/KAIN%20CORP/KAIN_OS/build/configs/kain_desktop_defconfig), [build_baremetal_linux_usb.sh](file:///d:/KAIN%20CORP/KAIN_OS/tools/release/build_baremetal_linux_usb.sh) | Built with Mesa `iris`+`swrast`+`virgl`, `libgtk3` Wayland, `WebKitGTK 2.44.2`, `shared-mime-info`, `xkeyboard-config`, `dbus`, `iwd`, `bluez`, `pipewire`, `wireplumber`, `upower`, `linux-firmware` (`hardware` untested) | `S` |
| PID 1 (`kain-init`, Rust musl static) | `VERIFIED-ON-VM` | [main.rs](file:///d:/KAIN%20CORP/KAIN_OS/services/init/src/main.rs), [kain_live_uefi_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_live_uefi_serial.log) | Hardware `udevd` coldplug & session D-Bus portal wiring (`code`, `hardware`) | `M` |
| UEFI Bootloader (`BOOTX64.EFI`, live `grub.cfg`) | `VERIFIED-ON-VM` | [desktop_grub2.py](file:///d:/KAIN%20CORP/KAIN_OS/boot/bootloader/desktop_grub2.py), [kain_live_uefi_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_live_uefi_serial.log) | OVMF `edk2-x86_64-code.fd` boots USB GPT ESP & ISO9660; real Lenovo `F12`/`F2` Secure Boot off untested (`hardware`) | `S` |
| Bootable UEFI Live USB `.img` (`1325 MB`) & Hybrid `.iso` (`222 MB`) | `VERIFIED-ON-VM` | [live_init.c](file:///d:/KAIN%20CORP/KAIN_OS/boot/initramfs/live_init.c), [kain_live_uefi_ovmf.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/kain_live_uefi_ovmf.png) | Boots read-only USB/CDROM into RAM `overlayfs` (`internal disks untouched`) in QEMU OVMF; Lenovo 83KF hardware test pending (`hardware`) | `S` |
| Graphical OS Installer (Partition/LUKS/ESP) | `MISSING` (`UNVERIFIED`) | Windows-only dual-boot scripts in [kain_boot_setup.py](file:///d:/KAIN%20CORP/KAIN_OS/tools/setup/kain_boot_setup.py) | No Linux live installer (`parted`/`mkfs.vfat`/`cryptsetup` + A/B GPT layout) for bare-metal NVMe install (`code`, `hardware`) | `L` |
| A/B OTA Slot & Automatic Rollback (`kain-update`) | `PARTIAL` (`VERIFIED-ON-VM` status only) | [updates/src/main.rs](file:///d:/KAIN%20CORP/KAIN_OS/services/updates/src/main.rs), [kain_x86_64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_x86_64_serial.log) | Uses QEMU `/var/kain-update/slot-metadata.toml` fallback; HTTP/TLS OTA, real NVMe block flashing, and `grubenv` switch unimplemented (`code`) | `L` |

### 1.2 Shell and UI
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Wayland Compositor (`kain-compositor`, `wlroots 0.16.2`) | `VERIFIED-ON-VM` | [main.c](file:///d:/KAIN%20CORP/KAIN_OS/compositor/src/main.c), [kain_wayland_shell_qemu.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/kain_wayland_shell_qemu.png) | Software `pixman` renderer in QEMU; lacks real multi-window WM focus polish, fractional scaling, multi-monitor hotplug on HW (`code`, `hardware`) | `L` |
| Native Wayland Shell (`kain-shell`, Slint `1.19`) | `VERIFIED-ON-VM` (`0` clips / `0` overlaps across 6 sizes) | [shell.slint](file:///d:/KAIN%20CORP/KAIN_OS/apps/slint/crates/kain-apps/ui/shell.slint), [shell_verify_1920x1080.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/shell_verify_1920x1080.png) | Clickable Horizon/Pulse/Slate mode pills + dock app launcher wired to `kain-apps`; lacks real window switcher / touchpad gestures (`code`) | `L` |
| Window Management / Trackpad Gestures | `MISSING` on Linux (`PLACEHOLDER` in Python) | Tk simulator modules in `shell/wm/` | Not wired to `libinput` multi-finger events in `kain-compositor` (`code`) | `M` |
| On-Screen Keyboard (IME) | `MISSING` on Linux | None in `rootfs.ext4` | Not critical for laptop with physical keyboard, needed for 2-in-1 (`Squeekboard`/`fcitx5`) (`code`) | `M` |
| Cinematic Obsidian Neon Boot Splash (`kain-splash`) | `VERIFIED-ON-VM` (`/dev/fb0` diamond draw, gradient bloom, wordmark reveal, fade, `--reduced-motion`) | [kain_splash.c](file:///d:/KAIN%20CORP/KAIN_OS/boot/splash/kain_splash.c), [splash_1_diamond_draw.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/splash_1_diamond_draw.png), [splash_6_reduced_motion.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/splash_6_reduced_motion.png) | Tied to `/run/kain-boot-stage` + `kain-init` fade handoff; untested on Lenovo 83KF `simpledrm` panel (`hardware`) | `S` |
| Laptop Screen Layouts (`1920x1080`, `1366x768`) | `VERIFIED-ON-VM` (`0` clips / `0` overlaps) | [shell_verify_1366x768.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/shell_verify_1366x768.png), [shell_verify_1920x1080.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/shell_verify_1920x1080.png) | Tested dynamically in QEMU via `xdg_toplevel::configure` (`code`) | `S` |

### 1.3 Hardware (Bare-Metal Laptop)
| Subsystem | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Display (`virtio-gpu` in VM / `i915`/`amdgpu` HW) | `VERIFIED-ON-VM` (QEMU `1280x720`) / `UNVERIFIED-ON-HARDWARE` | [kain_x86_64_qemu_boot.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/kain_x86_64_qemu_boot.png) | Needs hardware DRM modeset + Mesa Intel/AMD Vulkan drivers + `linux-firmware` (`hardware`, `proprietary firmware`) | `L` |
| Input (Keyboard / Mouse) | `VERIFIED-ON-VM` (`qemu-xhci` USB kbd/tablet enumerated) / `UNVERIFIED-ON-HARDWARE` | [kain_x86_64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_x86_64_serial.log) | Interactive click/key routing in `kain-shell` & laptop PS2/I2C `touchpad + lid` ACPI handler untested (`code`, `hardware`) | `M` |
| Touchpad & Lid Switch | `UNVERIFIED` / `MISSING` | [power_daemon.c](file:///d:/KAIN%20CORP/KAIN_OS/services/power/power_daemon.c) | No `libinput` tap-to-click/palm config UI; no `/proc/acpi/button/lid` suspend hook (`code`, `hardware`) | `M` |
| Storage (virtio-blk VM / NVMe & SATA HW) | `VERIFIED-ON-VM` (`/dev/vda` ext4) / `UNVERIFIED-ON-HARDWARE` | [kain_x86_64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_x86_64_serial.log) | Real NVMe/VMD controller configs & LUKS2 root unlock on physical laptop untested (`hardware`) | `M` |
| Wired Ethernet (`virtio-net-pci` DHCP) | `VERIFIED-ON-VM` (`eth0 10.0.2.15`) | [kain_x86_64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_x86_64_serial.log) | Real Realtek/Intel NIC drivers untested (`hardware`) | `S` |
| Wi-Fi (`802.11` / BE200 / WPA3) | `PARTIAL` (`iwd 2.16` + BE200 firmware staged, `UNVERIFIED-ON-HARDWARE`) | [kain_live_uefi_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_live_uefi_serial.log), [build_baremetal_linux_usb.sh](file:///d:/KAIN%20CORP/KAIN_OS/tools/release/build_baremetal_linux_usb.sh) | Needs real Lenovo 83KF (`8086:272B`) association test + interactive `kain-settings` Wi-Fi UI (`hardware`, `code`) | `M` |
| Bluetooth (`BlueZ 5.72`) | `PARTIAL` (`bluetoothd` active in VM, `UNVERIFIED-ON-HARDWARE`) | [kain_live_uefi_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_live_uefi_serial.log) | Needs real Intel `ibt-0190-0291` pairing test on hardware + UI toggle (`hardware`, `code`) | `M` |
| Audio (`PipeWire` / `WirePlumber` / Intel SOF) | `PARTIAL` (`PipeWire` + `sof-bin` staged, `UNVERIFIED-ON-HARDWARE`) | [kain_live_uefi_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_live_uefi_serial.log), [kain-kernel.config](file:///d:/KAIN%20CORP/KAIN_OS/kernel/configs/kain-kernel.config) | Needs real Lenovo 83KF SST/ALC287 playback + session D-Bus portal (`hardware`, `code`) | `M` |
| Camera (UVC Webcam) | `MISSING` on Linux image | Host Tk only | No `libcamera`/`v4l-utils` or permissions portal (`code`, `hardware`) | `M` |
| Battery / Thermal / Backlight | `PARTIAL` (`kain-power v0.2.0` + `upowerd` active in VM) | [power_daemon.c](file:///d:/KAIN%20CORP/KAIN_OS/services/power/power_daemon.c), [kain_live_uefi_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_live_uefi_serial.log) | Scans `BAT*`, `/sys/class/backlight/*`, `thermal_zone0`; needs real Lenovo 83KF ACPI verification (`hardware`) | `S` |
| Sensors (ALS / Accelerometer) | `MISSING` on Linux image | None in `rootfs.ext4` | No `iio-sensor-proxy` staged (`code`, `hardware`) | `S` |

### 1.4 Built-in Apps (Laptop Linux OS vs Windows Tk Simulator)
> **Critical Honesty Note (Full audit in [APP_REALITY.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/APP_REALITY.md)):** In the **real Linux Wayland OS**, all 10 core apps are now compiled natively and **`VERIFIED-ON-VM`** with real or durable stored data: `kain-shell`, `Settings` (`REAL` sysfs + `STORED` prefs), `Files` (`REAL` `statvfs`/`read_dir`), `Terminal` (`REAL` `/dev/ptmx` -> `/dev/pts/N` PTY), `Phone` (`REAL` `mmcli`/WWAN probe + `STORED` `call_log.tsv` + optional labeled `[MODEM SIM]`), `Messages` (`STORED` `/var/lib/kain/messages/threads.tsv` + labeled `[MODEM SIM]`), `Notes` (`STORED` `/var/lib/kain/notes`), `Camera` (`REAL` V4L2 `VIDIOC_QUERYCAP`), `Clock` (`REAL` `CLOCK_REALTIME` + monotonic stopwatch + `STORED` countdown timer), `Calculator` (`REAL` parser + `STORED` tape), and **`KAIN Web`** ([kain_web.c](file:///d:/KAIN%20CORP/KAIN_OS/apps/web/kain_web.c) `GTK3` Wayland + **`WebKitGTK 2.44.2`** rendering local HTML5/CSS3/SVG/JS in QEMU). Secondary productivity apps (`Mail`, `Calendar`, `Docs/Sheets/Slides`, `Maps`, `Store`, `Shield GUI`) remain Windows Python/Tk host-only ([kain_live_desktop.py](file:///d:/KAIN%20CORP/KAIN_OS/tools/simulator/kain_live_desktop.py)).

| App | App ID | Linux Native OS Status | Host Simulator Status | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Settings | `settings` | `VERIFIED-ON-VM` (`REAL` sysfs + `STORED` `prefs.conf`) | `PARTIAL` | Live `/sys/class/net`, LSM, `nftables`, `/run/kain-power.status`, EN/தமிழ்/हिन्दी, Reduced Motion; Wi-Fi/BT interactive `iwd`/`bluetoothctl` pairing toggles pending (`code`) | `S` |
| Files / Explorer | `explorer` | `VERIFIED-ON-VM` (`Slint /usr/bin/kain-files`) | `PARTIAL` | Live `read_dir` + `statvfs` + two-pane inspector; copy/delete/rename & thumbnailer pending (`code`) | `S` |
| Terminal | `terminal` | `VERIFIED-ON-VM` (`REAL` `/dev/pts/0` POSIX PTY) | `PARTIAL` | Persistent interactive `/bin/sh -i` PTY + live `/proc/<pid>/cwd` + `SIGINT`; full VT100 2D TUI cursor grid pending (`code`) | `S` |
| KAIN Web | `web` | `VERIFIED-ON-VM` (`REAL` `WebKitGTK 2.44.2` Wayland) | `PARTIAL` (Edge WebView2 on Windows) | Local HTML5/CSS Grid/SVG/JS + `about:kain` + multi-tab verified in QEMU; Lenovo `83KF` `iris` HW compositing + `WEBKITGTK_SANDBOX` pending (`hardware`, `code`) | `S` |
| Phone / Dialer | `phone` | `VERIFIED-ON-VM` (`REAL` `mmcli` probe + `STORED` `call_log.tsv` + labeled `[MODEM SIM]`) | `PLACEHOLDER` | Native Slint dialer + `112` SOS + call log; requires `ModemManager`/`oFono` + VoLTE + real USB/phone modem (`hardware`, `carrier`) | `L` |
| Messages | `messages` | `VERIFIED-ON-VM` (`STORED` `/var/lib/kain/messages/threads.tsv` + `[MODEM SIM]`) | `PLACEHOLDER` | Persistent UTF-8 DB verified; requires real SMS PDU/MMS over `ModemManager`/`mmsd` (`code`, `hardware`) | `M` |
| Notes | `notes` | `VERIFIED-ON-VM` (`STORED` `/var/lib/kain/notes`) | `PARTIAL` | Durable synced text files (`NEW`/`SAVE`/`DEL`); needs `LUKS2` encrypted `/data` once installer exists (`code`) | `S` |
| Camera | `camera` | `PARTIAL` (`VERIFIED-ON-VM` V4L2 `/dev/video*` `VIDIOC_QUERYCAP`) | `PARTIAL` | No hardware `/dev/video0` in default QEMU; needs live `libcamera`/PipeWire viewfinder (`hardware`, `code`) | `M` |
| Clock / Timer | `clock` | `VERIFIED-ON-VM` (`REAL` `CLOCK_REALTIME` + stopwatch + `STORED` countdown timer) | `PARTIAL` | Live UTC/IST/EST/JST clocks + monotonic timer; background suspend alarm wakeup pending (`code`) | `S` |
| Calculator | `calculator` | `VERIFIED-ON-VM` (`REAL` expression parser + `STORED` tape) | `PARTIAL` | Scientific functions (`sin`/`cos`/`sqrt`) beyond `+ - * / ( )` pending (`code`) | `S` |
| KAIN Shield / Task Mgr | `security` | `PARTIAL` (CLI `kain-firewall`/`kain-bootcheck`) | `PARTIAL` | Native Slint Shield UI pending (`code`) | `M` |
| KAIN Mail / Calendar / Docs / Music / Video / Store | `mail`, `docs`, `store`, ... | `MISSING` | `PARTIAL` | Need native Wayland clients + `Flatpak`/signed `.kaip` store (`code`) | `XL` |

### 1.5 Security
| Control | Status | Implementation Type | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- | :--- |
| App Sandbox (`kain-sandbox`) | `VERIFIED-ON-VM` | **Kernel-enforced** (Landlock ABI v3 + `libseccomp` + CLONE_NEWNS/PID/UTS/NET + CapDrop + `NoNewPrivs`) | [kain-sandbox.c](file:///d:/KAIN%20CORP/KAIN_OS/security/sandbox/kain-sandbox.c), [kain_x86_64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_x86_64_serial.log) | Compositor doesn't yet wrap launched apps via `kain-sandbox` automatically (`code`) | `M` |
| Network Firewall (`kain-firewall`) | `VERIFIED-ON-VM` | **Kernel-enforced** (`nftables` `inet kain_shield` policy drop + port-53 DNS lock + `block-uid`) | [firewall.nft](file:///d:/KAIN%20CORP/KAIN_OS/security/firewall/firewall.nft), [kain_firewall.c](file:///d:/KAIN%20CORP/KAIN_OS/security/firewall/kain_firewall.c), [kain_x86_64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_x86_64_serial.log) | Per-app UI toggles + Tor/DoH leak features in `kain_firewall_audit.py` are still **Python simulation** (`code`) | `M` |
| Verified Boot (`dm-verity` + Secure Boot) | `UNVERIFIED` (`PARTIAL` verifier) | **Python simulation** (`verified_boot.py`) + **Runtime probe** (`kain-bootcheck`) | [kain-bootcheck.c](file:///d:/KAIN%20CORP/KAIN_OS/security/boot/kain-bootcheck.c), [verified_boot.py](file:///d:/KAIN%20CORP/KAIN_OS/security/boot/verified_boot.py) | Rootfs mounts `rw` ext4 in QEMU without `dm-verity` hash tree or UEFI Secure Boot signing (`code`, `hardware`) | `L` |
| Full-Disk Encryption (`LUKS2`) | `UNVERIFIED` (tools staged only) | **Python simulation** (`storage_crypto.py`) | `cryptsetup` installed in `rootfs.ext4`; no encrypted `/data` partition yet (`code`) | Needs initramfs passphrase/TPM2 unlock hook (`code`, `hardware`) | `L` |
| Permission Broker (Camera/Mic/Location/Files) | `UNVERIFIED` | **Python simulation** (`permission_broker.py`) | [permission_broker.py](file:///d:/KAIN%20CORP/KAIN_OS/security/permissions/permission_broker.py) | Needs real Linux D-Bus `xdg-desktop-portal` + PipeWire/Landlock runtime wiring (`code`) | `L` |

### 1.6 System Services
| Service | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Power & Suspend (`kain-power`) | `PARTIAL` (`VERIFIED-ON-VM` start, suspend `UNVERIFIED`) | [power_daemon.c](file:///d:/KAIN%20CORP/KAIN_OS/services/power/power_daemon.c) | Reads sysfs `BAT0`/`thermal_zone0`; lacks real `mem` deep sleep, wake-lock D-Bus API, and cgroup battery accounting (`code`, `hardware`) | `M` |
| Notifications (`kain-notifications`) | `PARTIAL` (`VERIFIED-ON-VM` start, IPC `UNVERIFIED`) | [notification_daemon.c](file:///d:/KAIN%20CORP/KAIN_OS/services/notifications/notification_daemon.c) | Prints startup banners and sleeps; needs Wayland overlay + D-Bus `org.freedesktop.Notifications` (`code`) | `M` |
| Push Service (`UnifiedPush`) | `MISSING` | Architecture spec only | No persistent multiplexed push daemon (`code`) | `L` |
| Updates (`kain-update`) | `PARTIAL` (`VERIFIED-ON-VM` daemon) | [updates/src/main.rs](file:///d:/KAIN%20CORP/KAIN_OS/services/updates/src/main.rs) | No HTTP download client or real block-device slot writer (`code`) | `L` |
| Accessibility (Screen Reader / Captions) | `UNVERIFIED` (Python host only) | [kain_accessibility_manager.py](file:///d:/KAIN%20CORP/KAIN_OS/services/accessibility/kain_accessibility_manager.py) | No `AT-SPI2`/`Orca`/Piper TTS/`whisper.cpp` on Linux OS (`code`) | `XL` |
| Continuity (`KAIN Continuum`) | `UNVERIFIED` (Python simulation only) | [kain_continuum.py](file:///d:/KAIN%20CORP/KAIN_OS/tools/continuum/kain_continuum.py) | Mock mDNS bus; no QUIC/BLE/KDE Connect Linux daemon (`code`) | `XL` |

### 1.7 Testing (Laptop)
- **`VERIFIED-ON-VM`**:
  - Alpine `x86_64` UEFI boot ([qemu_x86_64_boot.png](file:///d:/KAIN%20CORP/KAIN_OS/images/screenshots/qemu_x86_64_boot.png), [qemu_x86_64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase0/qemu_x86_64_serial.log)).
  - KAIN_OS `x86_64` OVMF UEFI Live USB `.img` & Hybrid `.iso` boots (`Linux 6.12.121`, `live_init` OverlayFS, `dbus`/`iwd`/`bluetoothd`/`upowerd`/`pipewire`/`wireplumber`/`kain-compositor`/`kain-shell` `1366x768` `clips=0 overlaps=0`): [kain_live_uefi_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_live_uefi_serial.log), [kain_live_uefi_ovmf.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/kain_live_uefi_ovmf.png), [kain_live_uefi_iso_ovmf.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/kain_live_uefi_iso_ovmf.png).
  - Unit & pendrive metadata suite: `make test` (`20 passed`).
- **`VERIFIED-ON-HARDWARE`**: **None.**
- **`UNVERIFIED`**: Real Lenovo `83KF` bare-metal USB boot, Wi-Fi (`BE200`), BT, Intel `Arc 140T` (`i915`/`xe`), SOF ALC287 audio, touchpad/suspend/battery drain, 24h soak & 100-boot stability loop.

### 1.8 Laptop Summary Metrics
- **Verified Real-OS Completion:** **~58%** (22 of 38 tracked OS components `VERIFIED-ON-VM` including OVMF UEFI live `.img`/`.iso`, Linux `6.12.121` hardware daemon stack, `kain-hwreport` USB FAT32 diagnostic export, Slint `kain-shell` + 9 native `REAL`/`STORED` Slint apps + **`WebKitGTK 2.44.2` `kain-web`** + cinematic Obsidian Neon `kain-splash` + `--reduced-motion` + Tamil/Hindi OpenType shaping; **0% `VERIFIED-ON-HARDWARE`**).
- **Top 10 Blockers:**
  1. Unexecuted bare-metal USB boot verification on Lenovo `83KF` (`Arc 140T`, `BE200`, Intel `SST`/`ALC287`, I2C touchpad, battery) — ready for user USB flash via [FIRST_HARDWARE_BOOT.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/FIRST_HARDWARE_BOOT.md) (with automatic `kain-hwreport` export to USB `/kain-hwreport.txt`).
  2. Hardware `iris` WebGL/accelerated compositing check for `kain-web` on bare metal + `WEBKITGTK_SANDBOX` (`bubblewrap`).
  3. Touchpad multi-finger gestures & on-screen keyboard (`Squeekboard` / `text-input-v3`).
  4. `xdg-desktop-portal` runtime permission/screencast broker + `kain-sandbox` automatic app wrapping from `kain-shell`.
  5. `dm-verity` read-only rootfs hash tree + `LUKS2` TPM2 unlock in `initramfs`.
  6. Bare-metal NVMe installer (`parted`/`mkfs` + A/B partition provisioning + real `grubenv` OTA switching).
  7. Hardware UEFI Secure Boot key enrollment/signing (`MOK`/`sbctl`).
  8. Interactive `iwd` / `bluetoothctl` pairing & PipeWire mixer controls inside `kain-settings`.
  9. `AT-SPI2` screen reader (`Orca` + `Piper`/`eSpeak NG`) + local `whisper.cpp` live captions.
  10. `Waydroid` Android app runtime + `KAIN Continuum` mDNS/QUIC device continuity daemon.
- **Next 5 Actions (in order):**
  1. User writes `kain-os-x86_64-live.img` cleanly via [FIRST_HARDWARE_BOOT.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/FIRST_HARDWARE_BOOT.md) and boots Lenovo `83KF` from USB (`VERIFIED-ON-HARDWARE` milestone).
  2. Enable `BR2_PACKAGE_WEBKITGTK=y` + `BR2_PACKAGE_LIBGTK3_WAYLAND=y` and compile `apps/web/kain_web.c` (`kain-web`) into the image.
  3. Wire `kain-sandbox` automatic app launch from `kain-shell` + session D-Bus `xdg-desktop-portal`.
  4. Add `dm-verity` + `LUKS2` TPM2 unlock to `live_init.c` + NVMe installer script.
  5. Add `AT-SPI2` Orca screen reader, `whisper.cpp` captions, and `Waydroid`.

---

## 2. TABLET (`x86_64` 2-in-1 / `ARM64` Slate)

> **Honest Headline:** **Dedicated Tablet OS profiles (`aarch64` `820x1180` & `x86_64` `1180x820`) now compile and boot cleanly in QEMU (`VERIFIED-ON-VM`)** via [build_tablet_qemu.sh](file:///d:/KAIN%20CORP/KAIN_OS/tools/release/build_tablet_qemu.sh), rendering two-pane + 4-column Slate layouts with zero clipping or overlap. Physical bare-metal tablet hardware remains **`UNVERIFIED`**.

### 2.1 Boot and Image
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Tablet Kernels & Defconfigs (`aarch64` & `x86_64`) | `VERIFIED-ON-VM` (QEMU `virt` / `q35`) | [kain_tablet_arm64_defconfig](file:///d:/KAIN%20CORP/KAIN_OS/build/configs/kain_tablet_arm64_defconfig), [kain_tablet_x86_64_defconfig](file:///d:/KAIN%20CORP/KAIN_OS/build/configs/kain_tablet_x86_64_defconfig), [build_tablet_qemu.sh](file:///d:/KAIN%20CORP/KAIN_OS/tools/release/build_tablet_qemu.sh) | Physical SoC board DTBs (`qcom`/`rockchip`/Surface) & `linux-firmware` untested (`hardware`) | `XL` |
| Tablet Bootloader (`grub_tablet.cfg` / `boot.cmd`) | `PLACEHOLDER` (`UNVERIFIED`) | [tablet_bootloader.py](file:///d:/KAIN%20CORP/KAIN_OS/boot/bootloader/tablet_bootloader.py) | QEMU boots `-kernel` directly; `grub_tablet.cfg`/`boot.cmd` never compiled with `mkimage -T script` or USB-tested (`code`) | `M` |
| Flashable Image / Live USB / Recovery Entry | `MISSING` (`UNVERIFIED`) | None for physical tablet | Depends on board `.dtb` + initramfs + live ISO/SD packager (`code`, `hardware`) | `L` |
| A/B OTA & Rollback | `PARTIAL` (`VERIFIED-ON-VM` binary staged) | [updates/src/main.rs](file:///d:/KAIN%20CORP/KAIN_OS/services/updates/src/main.rs) | QEMU file fallback only (`code`) | `M` |

### 2.2 Shell and UI
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Wayland Touch Compositor (`kain-compositor --profile=tablet`) | `VERIFIED-ON-VM` | [kain_tablet_aarch64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_tablet_aarch64_serial.log), [kain_tablet_x86_64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_tablet_x86_64_serial.log) | No `wlr_touch` swipe/pinch gesture recognizer or `wlr_tablet_tool` stylus routing yet (`code`) | `L` |
| Adaptive Tablet Shell (`820x1180` & `1180x820`, Slint `1.19`) | `VERIFIED-ON-VM` (`0` clips / `0` overlaps + app launcher) | [shell.slint](file:///d:/KAIN%20CORP/KAIN_OS/apps/slint/crates/kain-apps/ui/shell.slint), [shell_verify_820x1180.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/shell_verify_820x1180.png) | Launches native Slint apps (`Terminal`, `Messages`, `Files`, `Settings`, etc.); lacks split-screen gesture snapping (`code`) | `M` |
| Keyboard-Dock -> Laptop Mode Auto-Switch | `PLACEHOLDER` (Host simulator) | [KNOWN_LIMITS.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/KNOWN_LIMITS.md) #8 | Needs kernel `SW_TABLET_MODE` input switch event handling in `kain-compositor` (`code`, `hardware`) | `M` |
| Touch On-Screen Keyboard (IME) | `MISSING` | None in `rootfs.ext4` | Needs `squeekboard`/`maliit`/`fcitx5` + Wayland `text-input-v3` protocol (`code`) | `L` |
| 4-Stage Boot Animation (`kain-splash`) | `VERIFIED-ON-VM` (`/dev/fb0` static daemon) | [kain_splash.c](file:///d:/KAIN%20CORP/KAIN_OS/boot/splash/kain_splash.c), [boot_stage_1.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/boot_stage_1.png) | Integrated into `kain-init` `/dev/fb0`; untested on physical tablet panel (`hardware`) | `S` |

### 2.3 Hardware (Tablet-Specific & Shared)
| Subsystem | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Touch Screen (Multi-touch digitizer) | `MISSING` / `UNVERIFIED` | None in QEMU/HW | Need I2C-HID / Goodix / Wacom kernel drivers + compositor `libinput` touch protocol (`code`, `hardware`) | `L` |
| Active Stylus (`wacom` / `MPP` / `USI`) | `MISSING` / `UNVERIFIED` | Tk canvas Stylus Pad only | Need `libinput` tablet-tool pressure/tilt + kernel pen digitizer support (`code`, `hardware`) | `L` |
| Accelerometer Auto-Rotation (`iio-sensor-proxy`) | `MISSING` | None in `rootfs.ext4` | Need `iio-sensor-proxy` + compositor `wl_output` transform rotation (`code`, `hardware`) | `M` |
| Wi-Fi / Bluetooth / Audio / Camera / Battery | `MISSING` / `UNVERIFIED` | None built for tablet | Same missing stacks as Laptop + tablet ACPI/PMIC/camera ISP blobs (`code`, `proprietary firmware`, `hardware`) | `XL` |

### 2.4 Built-in Apps (Tablet)
- **Linux Wayland OS (`kain-apps` Slint `1.19` multicall binary staged in `aarch64` & `x86_64`):** **`kain-shell`, `Settings`, `Files`, `Terminal`, `Messages`, `Notes`, `Phone`, `Camera`, `Clock`, `Calculator`** all built and `VERIFIED-ON-VM` (`Terminal` + `Messages` verified cleanly at `820x1180` in [slint_kain-terminal_tablet_820x1180.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/slint_kain-terminal_tablet_820x1180.png)); `KAIN Web` (`WebKitGTK`) & productivity suite remain `UNCOMPILED` / `MISSING` on Linux.
- **Windows Host Simulator / Android APK:** `PARTIAL` UI previews exist in `screens/matrix/*_tablet.png` (`820x1180`) and `KAIN_OS_Launcher.apk` `>=600dp` mode ([DEVICE_STATUS.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/DEVICE_STATUS.md)).

### 2.5 Security & 2.6 System Services & 2.7 Testing (Tablet)
- **Security (`dm-verity`, `LUKS2`, `kain-sandbox`, `kain-firewall`, `PermissionBroker`):** Same code as Laptop/Phone, **`UNVERIFIED` on any tablet image** (`S` to verify once tablet VM exists; `L` for `dm-verity`/TPM2/portal).
- **Services (`power`, `push`, `notifications`, `updates`, `accessibility`, `continuity`):** **`UNVERIFIED`** on tablet (`L`/`XL`).
- **Testing:** `VERIFIED-ON-VM`: Tablet `aarch64` (`820x1180`) & `x86_64` (`1180x820`) QEMU boots with `kain-shell` layout reports (`clips=0 overlaps=0`), `kain-bootcheck`, `kain-network`, and `kain-sandbox` ([kain_tablet_aarch64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_tablet_aarch64_serial.log), [kain_tablet_x86_64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_tablet_x86_64_serial.log)). `VERIFIED-ON-HARDWARE`: **None.**

### 2.8 Tablet Summary Metrics
- **Verified Real-OS Completion:** **~39%** (15 of 38 tracked components `VERIFIED-ON-VM` across `aarch64`/`x86_64` QEMU with Slint `kain-shell` + 9 native Slint apps + 4-stage `kain-splash`, **0% `VERIFIED-ON-HARDWARE`**).
- **Top 10 Blockers:**
  1. No physical x86/ARM tablet hardware BSP, `.dtb`, or live USB `.iso`/flash image built yet.
  2. No Wayland `touch` (`wlr_touch`) and `stylus` (`wlr_tablet_tool`) event pipeline in `compositor/src/main.c`.
  3. No on-screen keyboard / `text-input-v3` IME (`Squeekboard`/`Maliit`).
  4. No `iio-sensor-proxy` auto-rotation or `SW_TABLET_MODE` keyboard-dock auto-switching.
  5. Tile icons do not yet launch native Wayland split-pane apps.
  6. Missing Wi-Fi (`iwd`), Bluetooth (`bluez`), and `linux-firmware` in Buildroot.
  7. Missing PipeWire audio & `libcamera` camera stack.
  8. Missing `dm-verity` / `LUKS2` / Secure Boot integration.
  9. Missing compiled `boot.scr` / real `grub_tablet.cfg` USB boot verification.
  10. Zero physical tablet hardware testing.
- **Next 5 Actions (in order):**
  1. Port Settings & Files natively to Wayland (`xdg_toplevel`) and open them cleanly inside tablet two-pane bounds.
  2. Wire `wlr_touch` and `wlr_tablet_tool` listeners in `compositor/src/main.c` and bundle `squeekboard`/`fcitx5`.
  3. Add `iio-sensor-proxy` and `SW_TABLET_MODE` listeners for auto-rotation and dock switching.
  4. Add `iwd`, `bluez`, `pipewire`, and `linux-firmware` to tablet Buildroot configs.
  5. Package physical USB `.iso` (x86) or board `.dtb` image (ARM) and test on a real tablet.

---

## 3. PHONE (`ARM64` / `aarch64`)

### 3.1 Boot and Image
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Linux `6.6.37` `aarch64` kernel (`Image`, `42 MB`) | `VERIFIED-ON-VM` (QEMU `virt` only) | [kain_aarch64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_aarch64_serial.log), [kain-kernel-arm64.config](file:///d:/KAIN%20CORP/KAIN_OS/kernel/configs/kain-kernel-arm64.config) | QEMU `CONFIG_ARCH_VIRT` kernel only; cannot boot real Qualcomm/Tensor/Rockchip phones without board DTS + `postmarketOS`/Halium kernel (`hardware`, `proprietary firmware`) | `XL` |
| Buildroot `2024.02.5` `aarch64` `rootfs.ext4` (`512 MB`) | `VERIFIED-ON-VM` | [kain_phone_defconfig](file:///d:/KAIN%20CORP/KAIN_OS/build/configs/kain_phone_defconfig), [build_arm64_phone_qemu.sh](file:///d:/KAIN%20CORP/KAIN_OS/tools/release/build_arm64_phone_qemu.sh) | Missing `ModemManager`, `PipeWire`, `BlueZ`, `iwd`, `Waydroid`, `libcamera` (`code`, `time`) | `XL` |
| Real Hardware Phone Image (`boot.img`/`vendor_boot`/`dtbo`/`rootfs`) | `PLACEHOLDER` (`UNVERIFIED` on HW) | [mobile_aosp_fastboot.py](file:///d:/KAIN%20CORP/KAIN_OS/boot/bootloader/mobile_aosp_fastboot.py) | `mobile_aosp_fastboot.py` writes `66 KB` fake zero-padded `boot.img` & `135 KB` stub `system.img`; `pmbootstrap` not yet run for a real device (`code`, `hardware`) | `XL` |
| Optional Android Skin (`KAIN_OS_Launcher.apk`) | `PARTIAL` (Launcher app only, `21 KB`) | `dist/KAIN_OS_Launcher.apk` | Runs as a home launcher **on top of Android**, not a standalone OS; MIUI blocks `adb install` without USB-Install toggle (`hardware`) | `S` |
| A/B Slot OTA (`kain-update` `aarch64`) | `PARTIAL` (`VERIFIED-ON-VM` binary staged) | [build_arm64_phone_qemu.sh](file:///d:/KAIN%20CORP/KAIN_OS/tools/release/build_arm64_phone_qemu.sh) | QEMU slot metadata only; no Android `bootctl`/fastboot slot switching (`code`) | `L` |

### 3.2 Shell and UI
| Component | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Wayland Compositor (`kain-compositor`, `aarch64`) | `VERIFIED-ON-VM` | [kain_aarch64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_aarch64_serial.log), [kain_aarch64_phone_qemu.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/kain_aarch64_phone_qemu.png) | No multi-touch gesture daemon (`home`/`back`/`recents`/app drawer swipe) or adaptive portrait layer-shell yet (`code`) | `L` |
| Mobile Shell (`kain-shell` `aarch64`, Slint `1.19`) | `VERIFIED-ON-VM` (`390x844` & `768x1280`, `0` clips) | [shell_verify_390x844.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/shell_verify_390x844.png), [shell_verify_768x1280.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/shell_verify_768x1280.png) | Single pane + 4-col Quick Apps grid launches native Slint apps (`Phone`, `Notes`, `Calc`, `Settings`, etc.); lacks mobile lockscreen & swipe gestures (`code`) | `L` |
| Touch Keyboard (IME) | `MISSING` on Linux OS | None in `rootfs.ext4` | Needs `squeekboard` / `maliit` / `fcitx5` + swipe/Tamil/Hindi/English layouts (`code`) | `L` |
| 4-Stage Boot Animation (`kain-splash`) | `VERIFIED-ON-VM` (`aarch64` `/dev/fb0` daemon staged) | [kain_splash.c](file:///d:/KAIN%20CORP/KAIN_OS/boot/splash/kain_splash.c) | Runs on `kain-init` stage updates; untested on physical DSI phone panel (`hardware`) | `S` |

### 3.3 Hardware (Phone)
| Subsystem | Status | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- |
| Display (`virtio-gpu-pci 768x1280` VM / DSI panel HW) | `VERIFIED-ON-VM` / `UNVERIFIED-ON-HARDWARE` | [kain_aarch64_phone_qemu.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/kain_aarch64_phone_qemu.png) | Requires panel driver + Mesa Freedreno/Panfrost/Lima GPU (`hardware`, `proprietary firmware`) | `L` |
| Touch Input / Power+Vol Buttons | `UNVERIFIED` on HW (`qemu-xhci` in VM) | [kain_aarch64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_aarch64_serial.log) | Capacitive touchscreen & `gpio-keys` untested on phone (`code`, `hardware`) | `M` |
| Cellular Modem (4G/5G, Calls, SMS, VoLTE, eSIM, 112/911) | `PLACEHOLDER` (Host Python sim only) | [kain_modem_daemon.py](file:///d:/KAIN%20CORP/KAIN_OS/services/telephony/kain_modem_daemon.py) | No `ModemManager`/`oFono`/`libqmi`/`mmsd`, no Qualcomm/MediaTek modem firmware, no carrier IMS profile or regulatory **112/911 certification** (`code`, `proprietary firmware`, `carrier`, `hardware`) | `XL` |
| Wi-Fi / Bluetooth / NFC / GNSS | `MISSING` on Linux OS (`eth0` wired only in VM) | [kain_aarch64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_aarch64_serial.log) | Need `iwd`, `bluez`, `neard`, `gpsd`/`geoclue`, and SoC firmware blobs (`code`, `proprietary firmware`, `hardware`) | `XL` |
| Audio (Earpiece/Speaker/Mic/BT HFP) | `MISSING` on Linux OS | None in `rootfs.ext4` | Need `PipeWire` + Qualcomm/device ALSA `UCM2` + call audio routing + echo cancellation (`code`, `proprietary firmware`, `hardware`) | `L` |
| Camera (ISP / Autofocus) | `MISSING` on Linux OS | None in `rootfs.ext4` | Need `libcamera` + SoC ISP pipeline (`proprietary firmware`, `hardware`) | `XL` |
| Battery / Fast-Charge / Sensors / Haptics / Fingerprint | `MISSING` on HW (`kain-power` binary only) | [power_daemon.c](file:///d:/KAIN%20CORP/KAIN_OS/services/power/power_daemon.c) | Need PMIC charger driver, `iio-sensor-proxy`, `feedbackd`, `fprintd` (`code`, `proprietary firmware`, `hardware`) | `L` |

### 3.4 Built-in Apps & Android App Compatibility (Phone)
- **Native Wayland Phone Apps (`kain-apps` Slint `1.19` `aarch64`):** **`kain-shell`, `Phone` (dialer + ModemManager/WWAN probe), `Notes`, `Calculator`, `Messages`, `Files`, `Settings`, `Terminal`, `Camera`, `Clock`** all compiled natively for `aarch64` and `VERIFIED-ON-VM` (`Phone`/`Notes`/`Calculator` verified cleanly at `390x844` in [slint_kain-phone_phone_390x844.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/slint_kain-phone_phone_390x844.png) & [slint_kain-notes_phone_390x844.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/slint_kain-notes_phone_390x844.png)); `KAIN Web` (`WebKitGTK`) & productivity suite remain `UNCOMPILED`/`MISSING`.
- **Android APK Runtime (`Waydroid`):** **`MISSING`** (`CONFIG_ANDROID_BINDER_IPC` / LXC container / ART not yet built into `kain_phone_defconfig` or `kain_desktop_defconfig`).

### 3.5 Security (Phone)
| Control | Status | Implementation Type | Evidence | Blocker | Size |
| :--- | :--- | :--- | :--- | :--- | :--- |
| App Sandbox (`kain-sandbox` `aarch64`) | `VERIFIED-ON-VM` | **Kernel-enforced** (Landlock ABI v3 blocking `/etc/shadow` + `libseccomp` + namespaces) | [kain_aarch64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_aarch64_serial.log) | Not wired to mobile app launcher or Waydroid (`code`) | `M` |
| Firewall (`kain-firewall` `aarch64`) | `VERIFIED-ON-VM` | **Kernel-enforced** (`nftables` `inet kain_shield` active in `kain-bootcheck`) | [kain_aarch64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_aarch64_serial.log) | Needs per-UID mobile data/Wi-Fi UI (`code`) | `M` |
| AVB2 / `dm-verity` / TEE Keystore / `LUKS2` | `UNVERIFIED` / **Python sim** | [verified_boot.py](file:///d:/KAIN%20CORP/KAIN_OS/security/boot/verified_boot.py) | `kain-bootcheck` flags missing hardware TEE/TPM2 | Needs real hardware TrustZone/TEE or `avbtool` signing on unlocked device (`code`, `hardware`, `proprietary firmware`) | `XL` |
| Permission Broker | `UNVERIFIED` / **Python sim** | [permission_broker.py](file:///d:/KAIN%20CORP/KAIN_OS/security/permissions/permission_broker.py) | No Linux D-Bus/portal enforcement yet (`code`) | `L` |

### 3.6 System Services & 3.7 Testing (Phone)
- **Services (`power`, `push`, `notifications`, `updates`, `accessibility`, `continuity`):** Only minimal `kain-power`, `kain-notifications`, `kain-update` binaries boot cleanly; **deep sleep/suspend, UnifiedPush woken from doze, scoped media indexer, screen reader/live captions, and Continuum sync are `MISSING`/`UNVERIFIED`** (`L`/`XL`).
- **Testing:**
  - `VERIFIED-ON-VM`: Stock Alpine `aarch64` ([qemu_aarch64_boot.png](file:///d:/KAIN%20CORP/KAIN_OS/images/screenshots/qemu_aarch64_boot.png)); KAIN_OS `aarch64` kernel `6.6.37` + `kain-init` + `kain-compositor` + `kain-shell` + `kain-bootcheck` + `kain-network` + `kain-sandbox` ([kain_aarch64_serial.log](file:///d:/KAIN%20CORP/KAIN_OS/evidence/phase1/kain_aarch64_serial.log), [kain_aarch64_phone_qemu.png](file:///C:/Users/kavin/.gemini/antigravity/brain/7d3a6ef0-d7f5-406c-ab0f-c54419a711d2/kain_aarch64_phone_qemu.png)).
  - `VERIFIED-ON-HARDWARE`: **None.** `UNVERIFIED`: Real phone flash, cellular call/SMS/data, audio routing, camera, battery drain, touchscreen, Waydroid.

### 3.8 Phone Summary Metrics
- **Verified Real-OS Completion:** **~36%** (14 of 39 tracked components `VERIFIED-ON-VM` in `aarch64` QEMU with Slint `kain-shell` + 9 native Slint apps at `390x844` & `768x1280` + 4-stage `kain-splash`, **0% `VERIFIED-ON-HARDWARE`**).
- **Top 10 Blockers:**
  1. No physical reference phone BSP (`pmbootstrap`/postmarketOS or Droidian/Halium) compiled — `mobile_aosp_fastboot.py` only creates synthetic stub images.
  2. No real cellular stack (`ModemManager`/`oFono`), VoLTE/IMS, or carrier-tested emergency calling (`112`/`911`).
  3. Portrait `kain_shell.c` clips on `768x1280` and lacks mobile home screen, dialer, lockscreen, and gesture navigation.
  4. No Wayland touch IME (`Squeekboard`/`Maliit`).
  5. No `Waydroid` (Android app container + Binder kernel config).
  6. Missing Wi-Fi (`iwd`), Bluetooth (`bluez`), GPS (`geoclue`), NFC, sensors (`iio-sensor-proxy`).
  7. Missing PipeWire phone audio + ALSA `UCM2` earpiece/mic/BT routing.
  8. Missing `libcamera` camera stack & vendor blobs.
  9. Missing native mobile apps inside `rootfs.ext4`.
  10. Zero real device flash/hardware testing (and bootloader unlock requires explicit owner approval + backup).
- **Next 5 Actions (in order):**
  1. Fix `kain_shell.c` responsive portrait layout (`768x1280` vertical stack + touch hit targets) and verify updated `kain_aarch64_phone_qemu.png`.
  2. Choose one concrete physical reference phone (e.g. PinePhone / PinePhone Pro, OnePlus 6, Pixel 3a, or Fairphone 5) and install `pmbootstrap` inside WSL2 Ubuntu.
  3. Build a real `postmarketOS` ARM64 image with `kain-compositor`, `kain-shell`, `ModemManager`, `PipeWire`, `iwd`, `bluez`, and `Waydroid`.
  4. Test the image on `pmbootstrap qemu` + verify `squeekboard`, Wi-Fi/modem-sim, and Waydroid APKs (`VERIFIED-ON-VM`).
  5. Back up the physical phone's stock firmware/userdata, obtain user confirmation, unlock bootloader, and flash (`VERIFIED-ON-HARDWARE`).

---

## 4. What I Need From the User
1. **Target Physical Hardware Selection & Ownership:**
   - **Laptop:** Confirm the exact Lenovo laptop model/CPU/Wi-Fi card (e.g., IdeaPad/ThinkPad/Legion model) so required `linux-firmware` Wi-Fi/GPU modules are bundled before any live USB test, and provide an empty **>= 8 GB USB pendrive** you agree to erase.
   - **Tablet:** Confirm whether you own an x86 UEFI tablet or an ARM tablet (exact model) — otherwise tablet remains QEMU/simulator-only.
   - **Phone:** Decide which unlockable reference phone you want to target (existing phone with unlocked bootloader, or purchase an open/supported test phone such as OnePlus 6/6T, Google Pixel 3a/7/8, Fairphone 5, or PinePhone). **Do not use your primary daily phone.**
2. **Explicit Unlock / Flash Approval & Data Backup:**
   - Written confirmation before running any disk partition/USB flash (`dd`/`Rufus`) or `fastboot flashing unlock` (bootloader unlock erases 100% of phone data).
3. **Physical Testing Actions (Cannot Be Automated Remotely):**
   - Rebooting the laptop into `F12` Boot Menu / `F2` UEFI settings to toggle Secure Boot, plugging in the phone over USB data cable in fastboot/ADB mode, and inserting a **test SIM card** for real carrier cellular/SMS/data verification.
4. **Accounts / Credentials (Later Phases Only):**
   - Carrier test SIM/VoLTE account, optional GitHub/package signing keys (if publishing public releases), and an optional self-hosted Continuum/UnifiedPush relay host if testing remote push/relay outside LAN.
