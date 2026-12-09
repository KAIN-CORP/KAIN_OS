# KAIN_OS Host & WSL2 Toolchain Verification Ledger

**Host OS:** Windows 11 Home Single Language (`10.0.26300 N/A Build 26300`)  
**WSL2 Environment:** `Ubuntu 24.04.5 LTS (Noble Numbat)` on `Linux 6.18.58.1-microsoft-standard-WSL2 x86_64`  
**Workspace:** `d:\KAIN CORP\KAIN_OS` (`/mnt/d/KAIN CORP/KAIN_OS`)

## 1. Windows Host Tools

| Tool | Observed Version | Path / Package | Status |
| :--- | :--- | :--- | :--- |
| QEMU (`x86_64`) | `QEMU emulator version 11.1.0 (v11.1.0-12130-ge470268ff4)` | `C:\Program Files\qemu\qemu-system-x86_64.exe` | `VERIFIED-ON-VM` |
| QEMU (`aarch64`) | `QEMU emulator version 11.1.0 (v11.1.0-12130-ge470268ff4)` | `C:\Program Files\qemu\qemu-system-aarch64.exe` | `VERIFIED-ON-VM` |
| QEMU UEFI Firmware | `edk2-x86_64-code.fd`, `edk2-aarch64-code.fd` (`edk2-stable202408`) | `C:\Program Files\qemu\share\` | `VERIFIED-ON-VM` |
| Git / Python / Make | `git 2.56.0`, `Python 3.11.9`, `pytest 9.2.0`, `GNU Make 4.4.1` | Host `PATH` | `VERIFIED` |
| CMake / Meson / Ninja | `cmake 4.4.4`, `meson 1.12.1`, `ninja 1.13.2` | Host `PATH` | `VERIFIED` |
| Rust (Host) | `rustc 1.100.1`, `cargo 1.100.1`, `rustup 1.29.3` | `%USERPROFILE%\.cargo\bin\` | `VERIFIED` |
| Android Platform Tools | `adb 1.0.41` / `fastboot 37.0.2-16765528` | `Google.PlatformTools` | `VERIFIED` |

## 2. WSL2 (`Ubuntu-24.04`) Linux Build & Cross-Compilation Toolchain

| Tool / Library | Observed Version / Package | Status |
| :--- | :--- | :--- |
| `gcc` / `g++` | `gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0` | `VERIFIED` |
| `aarch64-linux-gnu-gcc` | `aarch64-linux-gnu-gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0` | `VERIFIED` |
| `make` / `cmake` | `GNU Make 4.3`, `cmake version 3.28.3` | `VERIFIED` |
| `meson` / `ninja` | `meson 1.3.2`, `ninja 1.11.1` | `VERIFIED` |
| `git` | `git version 2.43.0` | `VERIFIED` |
| Rust (WSL2) | `rustc 1.100.1 (20ddd0171 2026-11-25)`, `cargo 1.100.1` | `VERIFIED` |
| Rust Targets | `x86_64-unknown-linux-gnu`, `x86_64-unknown-linux-musl`, `aarch64-unknown-linux-gnu` | `VERIFIED` |
| Kernel / Buildroot Deps | `flex`, `bison`, `bc`, `cpio`, `rsync`, `unzip`, `file`, `dwarves`, `libssl-dev`, `libelf-dev`, `libncurses-dev`, `musl-tools`, `grub-efi-amd64-bin`, `grub-pc-bin`, `xorriso`, `mtools`, `dosfstools`, `e2fsprogs` | `VERIFIED` |
| Wayland / `wlroots` | `wlroots 0.17.1`, `wayland-server 1.22.0`, `libinput 1.25.0`, `xkbcommon 1.6.0`, `wayland-protocols 1.45` | `VERIFIED` |

## 3. Downloaded & Checksum-Verified Guest Test Media

| Image | Size (bytes) | Verified SHA-256 | Location |
| :--- | :--- | :--- | :--- |
| `alpine-virt-3.21.10-x86_64.iso` | `67108864` | `9b9b28535526b1972eb1e961a36203db3c011855801b93538ad721ee28a3123f` | `build/vm_images/alpine-virt-3.21.10-x86_64.iso` |
| `alpine-virt-3.21.10-aarch64.iso` | `79601664` | `119f78d3e6cb1412dc47acdb05c9b0b75147b4234b2b9d63a000eeb98bea4220` | `build/vm_images/alpine-virt-3.21.10-aarch64.iso` |
