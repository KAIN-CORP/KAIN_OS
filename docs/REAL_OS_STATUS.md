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
| Linux `6.12.121` kernel compiled from `kernel/configs/kain-kernel.config` | [build_baremetal_linux_usb.sh](../tools/release/build_baremetal_linux_usb.sh) (`images/kain-desktop/bzImage`, 14,239,232 bytes) | `VERIFIED-ON-VM` | [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log) records `Linux kain-os 6.12.121 #3` with Landlock + AppArmor + `virtio-gpu-pci`. |
| Buildroot `2024.02.5` `rootfs.ext4` (1,677,721,600 bytes) | [kain_desktop_defconfig](../build/configs/kain_desktop_defconfig), [post-build.sh](../build/board/post-build.sh) | `VERIFIED-ON-VM` | Includes `mesa3d` (`virgl`/`softpipe`), `wayland`, `wlroots 0.16.2`, `seatd`, `eudev`, `cryptsetup`, `libseccomp`, `nftables`. |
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
| Real QEMU networking + `kain-bootcheck` + update metadata probe | [network_daemon.c](../services/networking/network_daemon.c), [kain-bootcheck.c](../security/boot/kain-bootcheck.c), [updates/src/main.rs](../services/updates/src/main.rs) | `VERIFIED-ON-VM` (only the tested probes) | `kain-bootcheck` validates the VM kernel/security state, and `kain-network --once` sees QEMU DHCP. The updater's slot metadata behavior is not real A/B block-device updating or rollback. |

## Step 6: Generic ARM64 (`aarch64`) QEMU Profile (`VERIFIED-ON-VM` only)

| Deliverable | Component / Evidence | Verification Status | Notes |
| :--- | :--- | :--- | :--- |
| Generic ARM64 kernel (`Image`) + Buildroot `rootfs.ext4` | [build_arm64_phone_qemu.sh](../tools/release/build_arm64_phone_qemu.sh), [kain_phone_defconfig](../build/configs/kain_phone_defconfig), [kain-kernel-arm64.config](../kernel/configs/kain-kernel-arm64.config) | `VERIFIED-ON-VM` | Targets QEMU `virt`; it is not a phone kernel/image. |
| `qemu-system-aarch64` boot (`virt,gic-version=3`, `cortex-a72`, `virtio-gpu-pci 768x1280`) | [qemu_bench.py](../tools/qemu/qemu_bench.py) `--profile kain-phone` | `VERIFIED-ON-VM` | Fresh audit output in `build/qa_phone_cli_20261212/`; layout reported `clips=0 overlaps=0`. This does not validate physical phone hardware. |
| Physical phone boot / native KAIN phone image | No device-specific artifact or hardware evidence | `NOT AVAILABLE` | No phone ROM is available to flash. The synthetic files in the pendrive bundle are test-only and generated scripts refuse them. |

## Physical Hardware Validation Boundary

No physical flash or partition changes were performed. The laptop pendrive folder is a tools/source bundle, not a bootable USB by copying its files. The x86_64 raw image is the tested QEMU artifact; a physical PC test would require the owner to write it to a selected USB drive and choose it in firmware. No phone image exists, so there is no KAIN phone image to flash or recovery plan to validate.
