# KAIN_OS Real-OS Execution Status

Tracking honest, runtime-verified progress toward booting KAIN_OS on real VMs and physical hardware without faking simulated checks.

Status taxonomy:
- `VERIFIED-ON-VM`: Booted in real QEMU (`x86_64` or `aarch64`) with serial log + inspected PNG screendump.
- `VERIFIED-ON-HARDWARE`: Tested and verified on target bare-metal laptop or phone hardware.
- `UNVERIFIED`: Not yet executed on real QEMU or hardware (or blocked on hardware/carrier/approval).

## Step 1: Toolchain Verification (`VERIFIED`)

| Deliverable | Component / Evidence | Verification Status | Notes |
| :--- | :--- | :--- | :--- |
| QEMU `x86_64` & `aarch64` (`11.1.0`) + EDK2 UEFI firmware | [TOOLCHAIN.md](TOOLCHAIN.md) | `VERIFIED-ON-VM` | `qemu-system-x86_64.exe` & `qemu-system-aarch64.exe` v11.1.0 installed and booted Alpine 3.21.10 and KAIN_OS. |
| Windows Host Tools (`make`, `cmake`, `meson`, `ninja`, `git`, `python`, `rust`, `adb`, `fastboot`) | [TOOLCHAIN.md](TOOLCHAIN.md) | `VERIFIED` (host) | GNU Make `4.4.1`, `rustc`/`cargo` `1.100.1`, `cmake` `4.4.4`, `meson` `1.12.1`, `ninja` `1.13.2`, `adb`/`fastboot` `37.0.2`. |
| WSL2 `Ubuntu-24.04` (`gcc 13.3.0`, `aarch64-linux-gnu-gcc 13.3.0`, `make 4.3`, `cmake 3.28.3`, `meson 1.3.2`, `ninja 1.11.1`, `rustc 1.100.1`, kernel/Buildroot deps, `wlroots 0.17.1`) | [TOOLCHAIN.md](TOOLCHAIN.md) | `VERIFIED` (WSL2) | Installed & version-checked via `wsl -d Ubuntu-24.04`; Rust Linux `gnu`/`musl`/`aarch64` targets installed. |

## Step 2: Stock Linux QEMU Boots (`VERIFIED-ON-VM`)

| Deliverable | Artifact / Command | Verification Status | Evidence |
| :--- | :--- | :--- | :--- |
| Stock Alpine Linux `x86_64` UEFI boot | `make screenshot` | `VERIFIED-ON-VM` | [qemu_x86_64_boot.png](../images/screenshots/qemu_x86_64_boot.png) (`Welcome to Alpine Linux 3.21`, `Linux 6.12.115-0-virt`) and [qemu_x86_64_serial.log](../evidence/phase0/qemu_x86_64_serial.log). |
| Stock Alpine Linux `aarch64` UEFI boot | `make screenshot` | `VERIFIED-ON-VM` | [qemu_aarch64_boot.png](../images/screenshots/qemu_aarch64_boot.png) (`Welcome to Alpine Linux 3.21`, `Linux 6.12.115-0-virt (aarch64)`) and [qemu_aarch64_serial.log](../evidence/phase0/qemu_aarch64_serial.log). |

## Step 3: KAIN_OS `x86_64` Linux Kernel, Rootfs & Services Boot (`VERIFIED-ON-VM`)

| Deliverable | Component / Evidence | Verification Status | Notes |
| :--- | :--- | :--- | :--- |
| Linux `6.6.37` kernel compiled from `kernel/configs/kain-kernel.config` | [build_baremetal_linux_usb.sh](../tools/release/build_baremetal_linux_usb.sh) (`images/kain-desktop/bzImage`, `13M`) | `VERIFIED-ON-VM` | `Linux kain-os 6.6.37 #2 SMP PREEMPT_DYNAMIC x86_64` booted with Landlock + AppArmor + `virtio-gpu-pci`. |
| Buildroot `2024.02.5` `rootfs.ext4` (`512M`) | [kain_desktop_defconfig](../build/configs/kain_desktop_defconfig), [post-build.sh](../build/board/post-build.sh) | `VERIFIED-ON-VM` | Includes `mesa3d` (`virgl`/`softpipe`), `wayland`, `wlroots 0.16.2`, `seatd`, `eudev`, `cryptsetup`, `libseccomp`, `nftables`. |
| `kain-init` (Rust PID 1) + C daemons (`kain-power`, `kain-network`, `kain-notifications`) | [qemu_bench.py](../tools/qemu/qemu_bench.py) `--profile kain-desktop` | `VERIFIED-ON-VM` | [kain_x86_64_qemu_boot.png](../images/screenshots/kain_x86_64_qemu_boot.png) and [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log). |

## Step 4: Native `wlroots` Compositor & Wayland Shell (`VERIFIED-ON-VM`)

| Deliverable | Component / Evidence | Verification Status | Notes |
| :--- | :--- | :--- | :--- |
| `compositor/src/main.c` compiled against `wlroots 0.16.2` (and `0.17.1`) | [main.c](../compositor/src/main.c), [Makefile](../compositor/Makefile) | `VERIFIED-ON-VM` | Dual-version compatibility; DRM/KMS + libinput + pixman renderer. |
| Native Wayland client `kain-shell` (`xdg-shell` + `wl_shm`) | [kain_shell.c](../shell/wayland/kain_shell.c), [Makefile](../shell/wayland/Makefile) | `VERIFIED-ON-VM` | Reads live `/proc/uptime`, `/proc/meminfo`, `/proc/*/comm` + `/proc/*/exe`, renders Obsidian Neon Horizon desktop at `1280x720` over `virtio-gpu-pci`. |
| Live QEMU `virtio-gpu` Wayland boot screenshot | [qemu_bench.py](../tools/qemu/qemu_bench.py) `--profile kain-desktop` | `VERIFIED-ON-VM` | [kain_wayland_shell_qemu.png](../images/screenshots/kain_wayland_shell_qemu.png) and updated [kain_x86_64_qemu_boot.png](../images/screenshots/kain_x86_64_qemu_boot.png). |

## Step 5: Real Kernel Security, Network & Boot Subsystems (`VERIFIED-ON-VM`)

| Deliverable | Component / Evidence | Verification Status | Notes |
| :--- | :--- | :--- | :--- |
| Real Landlock ABI v3 + portable `libseccomp` + Namespaces runner | [kain-sandbox.c](../security/sandbox/kain-sandbox.c), [Makefile](../security/sandbox/Makefile) (`/usr/bin/kain-sandbox`) | `VERIFIED-ON-VM` | [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log): inside sandbox `CapEff: 0`, `NoNewPrivs: 1`, `Seccomp: 2`; `cat /etc/shadow` denied (`Permission denied`); `chroot /tmp /bin/true` denied (`Operation not permitted`); `--no-network` isolates netns (only `lo`/`sit0`, no `eth0`). |
| Kernel `nftables` Stealth Firewall & DNS Leak Blocker | [firewall.nft](../security/firewall/firewall.nft), [kain_firewall.c](../security/firewall/kain_firewall.c), [kain-firewall.toml](../services/init/units/kain-firewall.toml) | `VERIFIED-ON-VM` | Enabled built-in `CONFIG_NF_TABLES_INET`/`CONFIG_NFT_CT` in [kain-kernel.config](../kernel/configs/kain-kernel.config). Active `inet kain_shield` (`policy drop` input/forward) + `kain-firewall lock-dns` blocking outbound port 53 UDP/TCP. |
| Real sysfs + `getifaddrs()` networking & A/B `kain-update` + `kain-bootcheck` | [network_daemon.c](../services/networking/network_daemon.c), [kain-bootcheck.c](../security/boot/kain-bootcheck.c), [updates/src/main.rs](../services/updates/src/main.rs) | `VERIFIED-ON-VM` | Mounted `securityfs` in [main.rs](../services/init/src/main.rs); `kain-bootcheck` passes on `/proc/cmdline`, `capability,landlock,yama,apparmor`, PID 1, `inet kain_shield`, and honestly flags absent hardware TPM2/UEFI efivars (`UNVERIFIED-ON-HARDWARE`). `kain-network --once` prints real DHCP `eth0 10.0.2.15`. |

## Step 6: ARM64 (`aarch64`) Phone Build & QEMU Verification (`VERIFIED-ON-VM`, Real Flash Pending Approval)

| Deliverable | Component / Evidence | Verification Status | Notes |
| :--- | :--- | :--- | :--- |
| Linux `6.6.37` `aarch64` kernel (`Image`, `42M`) + Buildroot `rootfs.ext4` (`512M`) | [build_arm64_phone_qemu.sh](../tools/release/build_arm64_phone_qemu.sh), [kain_phone_defconfig](../build/configs/kain_phone_defconfig), [kain-kernel-arm64.config](../kernel/configs/kain-kernel-arm64.config) | `VERIFIED-ON-VM` | Cross-compiled `kain-init`, `kain-update`, `kain-power`, `kain-network`, `kain-notifications`, `kain-firewall`, `kain-sandbox`, `kain-bootcheck`, `kain-compositor`, `kain-shell` for `aarch64`. |
| `qemu-system-aarch64` boot (`virt,gic-version=3`, `cortex-a72`, `virtio-gpu-pci 768x1280`) | [qemu_bench.py](../tools/qemu/qemu_bench.py) `--profile kain-phone` | `VERIFIED-ON-VM` | [kain_aarch64_serial.log](../evidence/phase1/kain_aarch64_serial.log) passes `kain-bootcheck` (`capability,landlock,yama`), `kain-network --once` (`eth0 10.0.2.15`), and `kain-sandbox` blocking `/etc/shadow`. [kain_aarch64_phone_qemu.png](../images/screenshots/kain_aarch64_phone_qemu.png) shows `kain-shell` running on `aarch64` (note: `kain_shell` renders fixed `1280x720` SHM width, so `768x1280` portrait view currently clips horizontally). |
| Real hardware phone/laptop bare-metal boot | Physical phone / bare-metal laptop USB | `UNVERIFIED` | Requires full backup & explicit user approval before unlocking/flashing any physical device. Laptop UEFI pendrive files staged at `dist/pendrive/laptop_pendrive/`. |

## Backup & Recovery Plan (Required Before Any Real Device Flash)
1. **Phone**: Unlocking a phone bootloader (`fastboot flashing unlock`) wipes all userdata. Before flashing, back up photos/files/2FA/chat backups (`adb backup` / MTP / cloud), pull stock `boot.img`, `init_boot.img`, `vendor_boot.img`, and `dtbo.img` (or obtain factory firmware zip + EDL/fastboot flash-all script) so stock OS can always be restored via `fastboot flash`. Target supported open/Halium phones first (PinePhone / PinePhone Pro or postmarketOS/Droidian supported Pixel 3a / OnePlus 6 / Fairphone 5).
2. **Laptop/PC**: Create a full Macrium/Clonezilla image or Windows Recovery USB before repartitioning disks. Boot KAIN_OS live from USB first (`dist/pendrive/laptop_pendrive/`) before touching internal NVMe/EFI partitions.
