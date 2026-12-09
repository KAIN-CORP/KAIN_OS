# KAIN_OS Host Toolchain & Verification Ledger

**Host OS:** Windows 11 Home Single Language (`10.0.26300 N/A Build 26300`)  
**Hardware:** LENOVO 83KF (`LENOVO QGCN36WW`), Intel Core Ultra 9 285H  
**Workspace:** `d:\KAIN CORP\KAIN_OS`  

## 1. Installed & Verified Host Tools

| Tool | Observed Version | Path / Package | Status |
| :--- | :--- | :--- | :--- |
| QEMU (`x86_64`) | `QEMU emulator version 11.1.0 (v11.1.0-12130-ge470268ff4)` | `C:\Program Files\qemu\qemu-system-x86_64.exe` | `VERIFIED-ON-VM` (booted Alpine `x86_64`) |
| QEMU (`aarch64`) | `QEMU emulator version 11.1.0 (v11.1.0-12130-ge470268ff4)` | `C:\Program Files\qemu\qemu-system-aarch64.exe` | `VERIFIED-ON-VM` (booted Alpine `aarch64`) |
| QEMU UEFI Firmware | `edk2-x86_64-code.fd` (`3,653,632` B), `edk2-aarch64-code.fd` (`67,108,864` B) | `C:\Program Files\qemu\share\` | `VERIFIED-ON-VM` (`edk2-stable202408` observed on serial) |
| Git | `git version 2.56.0.windows.2` | `C:\Program Files\Git\cmd\git.exe` | `VERIFIED` |
| Python | `Python 3.11.9` (`Pillow 13.0.0`, `Tk 8.6`, `pytest 9.2.0`) | `C:\Program Files\Python311\python.exe` | `VERIFIED` |
| GNU Make | `GNU Make 4.4.1` (Built for Windows32) | `%LOCALAPPDATA%\Programs\make\bin\make.exe` | `VERIFIED` (`make test` & `make screenshot` passed) |
| CMake | `cmake version 4.4.4` | `Kitware.CMake` (`WinGet`) | `VERIFIED` |
| Meson | `1.12.1` | `%APPDATA%\Python\Python311\Scripts\meson.exe` | `VERIFIED` |
| Ninja | `1.13.2.git.kitware.jobserver-pipe-1` | `%APPDATA%\Python\Python311\Scripts\ninja.exe` | `VERIFIED` |
| Rust Toolchain (Host) | `rustc 1.100.1 (20ddd0171 2026-11-25)`, `cargo 1.100.1`, `rustup 1.29.3` | `%USERPROFILE%\.cargo\bin\` | `VERIFIED` |
| Android Platform Tools | `adb 1.0.41` / `fastboot 37.0.2-16765528` | `Google.PlatformTools` (`WinGet`) | `VERIFIED` |
| WSL Platform App | `WSL 3.0.5.0`, `Kernel 6.18.58.1-1`, `WSLg 1.0.79` | `C:\Windows\system32\wsl.exe` | `PARTIAL` (app installed; VM Platform / distro inactive) |

## 2. Downloaded & Checksum-Verified Guest Test Media

| Image | Size (bytes) | Verified SHA-256 | Location |
| :--- | :--- | :--- | :--- |
| `alpine-virt-3.21.10-x86_64.iso` | `67108864` | `9b9b28535526b1972eb1e961a36203db3c011855801b93538ad721ee28a3123f` | `build/vm_images/alpine-virt-3.21.10-x86_64.iso` |
| `alpine-virt-3.21.10-aarch64.iso` | `79601664` | `119f78d3e6cb1412dc47acdb05c9b0b75147b4234b2b9d63a000eeb98bea4220` | `build/vm_images/alpine-virt-3.21.10-aarch64.iso` |

## 3. WSL2 / Linux Build Environment Blockers (Requires Admin + Reboot)

| Component | Current State | Exact Blocker & Resolution |
| :--- | :--- | :--- |
| **WSL2 `Virtual Machine Platform` + Ubuntu Distro** | `wsl --status` reports `WSL2 is unable to start since virtualization is not enabled on this machine. Please ensure the "Virtual Machine Platform" optional component is enabled...`; `wsl --list --verbose` reports `Windows Subsystem for Linux has no installed distributions.` (`wsl --install -d Ubuntu-24.04` failed: `The requested operation requires elevation`, `Wsl/ERROR_NOT_SUPPORTED`). Note: `systeminfo` shows `A hypervisor has been detected` (VBS active), so CPU virtualization is supported in hardware. | **Admin + Reboot needed.** Run in an **Administrator PowerShell**:<br>1. `wsl.exe --install --no-distribution` (and `dism /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart`)<br>2. **Reboot Windows** (or confirm VT-x is enabled in Lenovo UEFI BIOS if error persists after reboot)<br>3. After reboot, run `wsl --install -d Ubuntu-24.04` |
| **Linux Build Tools & Cross-Compilers** (`gcc`, `aarch64-linux-gnu-gcc`, `make`, `cmake`, `meson`, `ninja`, `git`, `rust`, `flex`, `bison`, `bc`, `libssl-dev`, `libelf-dev`, `cpio`, `rsync`, `libwlroots-dev`) | `UNVERIFIED / PENDING WSL2` | Will be verified and installed inside WSL2 Ubuntu via `apt-get` + `rustup` once Ubuntu launches cleanly. |
