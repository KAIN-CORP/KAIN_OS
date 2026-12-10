# KAIN_OS Real-OS Execution Status

Tracking honest, runtime-verified progress toward booting KAIN_OS on real VMs and physical hardware without faking simulated checks.

Status taxonomy:
- `VERIFIED-ON-VM`: Booted in real QEMU (`x86_64` or `aarch64`) with serial log + inspected PNG screendump.
- `VERIFIED-ON-HARDWARE`: Tested and verified on target bare-metal laptop or phone hardware.
- `UNVERIFIED`: Not yet executed on real QEMU or hardware (or blocked on toolchain/elevation).

## Step 1: Toolchain Verification (`VERIFIED`)

| Deliverable | Component / Evidence | Verification Status | Notes |
| :--- | :--- | :--- | :--- |
| QEMU `x86_64` & `aarch64` (`11.1.0`) + EDK2 UEFI firmware | [TOOLCHAIN.md](TOOLCHAIN.md) | `VERIFIED-ON-VM` | `qemu-system-x86_64.exe` & `qemu-system-aarch64.exe` v11.1.0 installed and booted Alpine 3.21.10. |
| Windows Host Tools (`make`, `cmake`, `meson`, `ninja`, `git`, `python`, `rust`, `adb`, `fastboot`) | [TOOLCHAIN.md](TOOLCHAIN.md) | `VERIFIED` (host) | GNU Make `4.4.1`, `rustc`/`cargo` `1.100.1`, `cmake` `4.4.4`, `meson` `1.12.1`, `ninja` `1.13.2`, `adb`/`fastboot` `37.0.2`. |
| WSL2 `Ubuntu-24.04` (`gcc 13.3.0`, `aarch64-linux-gnu-gcc 13.3.0`, `make 4.3`, `cmake 3.28.3`, `meson 1.3.2`, `ninja 1.11.1`, `rustc 1.100.1`, kernel/Buildroot deps, `wlroots 0.17.1`) | [TOOLCHAIN.md](TOOLCHAIN.md) | `VERIFIED` (WSL2) | Installed & version-checked via `wsl -d Ubuntu-24.04`; Rust Linux `gnu`/`musl`/`aarch64` targets installed. |

## Step 2: Stock Linux QEMU Boots (`VERIFIED-ON-VM`)

| Deliverable | Artifact / Command | Verification Status | Evidence |
| :--- | :--- | :--- | :--- |
| Stock Alpine Linux `x86_64` UEFI boot | `make screenshot` | `VERIFIED-ON-VM` | [qemu_x86_64_boot.png](../images/screenshots/qemu_x86_64_boot.png) (`Welcome to Alpine Linux 3.21`, `Linux 6.12.115-0-virt` `/dev/tty1`, `localhost login:`) and [qemu_x86_64_serial.log](../evidence/phase0/qemu_x86_64_serial.log). |
| Stock Alpine Linux `aarch64` UEFI boot | `make screenshot` | `VERIFIED-ON-VM` | [qemu_aarch64_boot.png](../images/screenshots/qemu_aarch64_boot.png) (`Welcome to Alpine Linux 3.21`, `Linux 6.12.115-0-virt (aarch64)` `/dev/tty1`, `localhost login:`) and [qemu_aarch64_serial.log](../evidence/phase0/qemu_aarch64_serial.log). |

## Step 3: KAIN_OS `x86_64` Linux Kernel, Rootfs & Services Boot (`VERIFIED-ON-VM`)

| Deliverable | Component / Evidence | Verification Status | Notes |
| :--- | :--- | :--- | :--- |
| Linux `6.6.37` kernel compiled from `kernel/configs/kain-kernel.config` | [build_baremetal_linux_usb.sh](../tools/release/build_baremetal_linux_usb.sh) (`images/kain-desktop/bzImage`, `13M`) | `VERIFIED-ON-VM` | `Linux kain-os 6.6.37 #2 SMP PREEMPT_DYNAMIC x86_64` booted with Landlock + AppArmor + `virtio-gpu-pci`. |
| Buildroot `2024.02.5` `rootfs.ext4` (`512M`) | [kain_desktop_defconfig](../build/configs/kain_desktop_defconfig), [post-build.sh](../build/board/post-build.sh) | `VERIFIED-ON-VM` | Includes `mesa3d` (`virgl`/`softpipe`), `wayland`, `wlroots 0.16.2`, `seatd`, `eudev`, `cryptsetup`, `libseccomp`, `nftables`. |
| `kain-init` (Rust PID 1) + C daemons (`kain-power`, `kain-network`, `kain-notifications`) | [qemu_bench.py](../tools/qemu/qemu_bench.py) `--profile kain-desktop` | `VERIFIED-ON-VM` | [kain_x86_64_qemu_boot.png](../images/screenshots/kain_x86_64_qemu_boot.png) (`virtio-gpu` console) and [kain_x86_64_serial.log](../evidence/phase1/kain_x86_64_serial.log) confirm `PID 1 /sbin/init` (`kain-init`), `kain-network`, `kain-power`, `kain-notifications`, `root` login, `uname -a`, `ps -ef`. |

## Steps 4–6: Wayland Compositor, Subsystems, Phone

| Step | Scope | Verification Status | Remaining Requirement |
| :--- | :--- | :--- | :--- |
| Step 4 | Compile `compositor/src/main.c` against `wlroots`, run in QEMU (`virtio-gpu`), capture KAIN shell screenshot | `IN-PROGRESS` | Fixing `wlroots 0.16/0.17` build, creating real native Wayland KAIN shell client, staging into `rootfs.ext4`, and booting in QEMU. |
| Step 5 | Replace Python simulations (sandbox, firewall, boot chain) with real Linux kernel/userspace enforcement on `x86_64` | `UNVERIFIED` | Gated on Steps 1–4. |
| Step 6 | Phone (`postmarketOS`/`Droidian`) build & test | `UNVERIFIED` | Gated on laptop image booting; requires user confirmation before any real device flash. |
