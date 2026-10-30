# KAIN_OS — Known Issues and Limitations

> Honest accounting of what is simulated, what has known gaps, and what needs real hardware.

---

## LIMIT-001 | Phase 0 | Build Environment: Windows Host
**Issue:** The development machine runs Windows. Buildroot and most Linux kernel build tools require a Linux/POSIX environment.  
**Mitigation:** All builds run inside WSL2 (Ubuntu) or a Linux Docker container. The repo lives on the Windows filesystem but is accessed via the WSL2 mount (`/mnt/d/KAIN CORP/KAIN_OS`). Scripts target the Linux environment within WSL2.  
**Status:** Active — WSL2 required for all build tasks.

---

## LIMIT-002 | Phase 1 | Verified Boot in QEMU
**Issue:** True hardware-backed verified boot requires eFuse programming or TPM. QEMU has no real secure boot fuse emulation beyond OVMF/UEFI Secure Boot.  
**Mitigation:** Using GRUB with GPG signature verification on the kernel. OVMF + Secure Boot keys enrolled to emulate the chain. This is functionally equivalent for software testing but not a hardware guarantee.  
**Status:** Active — will be resolved in Phase 6 with U-Boot FIT signing for real hardware.

---

## LIMIT-003 | Phase 1 | GPU Acceleration in QEMU
**Issue:** virgl (QEMU virtio-gpu-gl) requires the host to have OpenGL 3.3+ and Mesa. On some Windows hosts, virgl may not be available or may have driver issues.  
**Mitigation:** Primary build uses `virtio-gpu` (software rendering via llvmpipe). virgl is an opt-in flag in the QEMU launch script. Frame rate measurements under llvmpipe will be noted as software-rendered in BENCHMARKS.md.  
**Status:** Active — real GPU frame rate numbers require virgl or real hardware.

---

## LIMIT-004 | Phase 6 | No Physical Hardware Available
**Issue:** Phase 6 targets Raspberry Pi 4/5 and PinePhone. We cannot physically flash and boot these devices.  
**Mitigation:** Images are cross-compiled and validated for correctness (partition layout, bootloader config, kernel config) by booting in QEMU with `-machine raspi3b` (Pi 3 approximation) and `-machine virt` (ARM64 generic). Flashing instructions are written and reviewed against official documentation.  
**Status:** Active — will require a real device to fully validate Phase 6.

---

## LIMIT-005 | Zephyr Watch Profile | No Physical Watch Hardware
**Issue:** We have no smartwatch hardware. The "watch profile" runs on `qemu_x86` or `qemu_cortex_m3` targets built into Zephyr.  
**Mitigation:** The LVGL-based UI and watch app logic run correctly in the Zephyr QEMU emulator. The screen layout is sized to 240×240px (typical watch resolution). The only thing missing is real BLE and sensor hardware.  
**Status:** Active — acceptable per the spec ("QEMU or the Zephyr emulator").
