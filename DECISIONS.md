# KAIN_OS — Technical Decisions Log

All significant architectural decisions are recorded here with rationale.
Format: `DEC-NNN | Date | Title | Decision | Rationale`

---

## DEC-001 | 2026-10-28 | Kernel Choice
**Decision:** Use mainline Linux kernel for all targets except watch-class devices.  
**Rationale:** Rule #1 of the spec. Linux provides PREEMPT_RT for low-latency, cgroups/namespaces for sandboxing, Landlock for filesystem access control, and seccomp for syscall filtering — all required by the architecture. Zephyr RTOS is used for watch-class (< 512 KB RAM) devices.

---

## DEC-002 | 2026-10-28 | Build System
**Decision:** Buildroot (not Yocto) for Phase 0-1.  
**Rationale:** Buildroot is faster to iterate on for a new project, has a simpler mental model, and produces minimal images suitable for QEMU testing without a full Yocto infrastructure. Yocto recipes will be added in Phase 6 for production hardware targets where BSP vendor layers exist. Decision revisitable at Phase 6.

---

## DEC-003 | 2026-10-28 | Display Server
**Decision:** Wayland (wlroots-based compositor, named kain-compositor).  
**Rationale:** X11 is legacy. Wayland provides better security (apps cannot capture other apps' windows), better input handling, and native HiDPI. wlroots is the most capable library for building a custom compositor without writing a protocol stack from scratch. Matches Android/ChromeOS/modern Linux approach.

---

## DEC-004 | 2026-10-28 | UI Toolkit
**Decision:** Qt/QML as the primary UI toolkit; Flutter as secondary (SDK target).  
**Rationale:** Qt/QML compiles to native, has excellent Wayland support, supports GPU-accelerated rendering via Qt RHI (Vulkan/OpenGL ES), has an adaptive layout system, and runs on embedded targets. Flutter provides a broader app developer base for the SDK. The compositor and shell are Qt/QML; the SDK supports both.

---

## DEC-005 | 2026-10-28 | System Language
**Decision:** Rust for new system services and security-critical components; C/C++ for kernel modules and where existing libraries require it; QML/JavaScript for UI.  
**Rationale:** Rust eliminates memory safety bugs in system services, which is the #1 source of security vulnerabilities in OS stacks. Existing C/C++ libraries (wlroots, Qt) are kept as-is. This matches the approach taken by Google (Fuchsia), Microsoft, and the Linux kernel itself (Rust support merged in 6.1).

---

## DEC-006 | 2026-10-28 | Init System
**Decision:** Custom minimal init (kain-init, written in Rust) that launches a service supervisor compatible with systemd unit files (using the `dinit` or s6 model).  
**Rationale:** systemd is too heavy for embedded targets and couples too many subsystems together. A custom init that reads simplified unit files gives us control over boot order and dependency tracking while keeping the image small. For the desktop profile we will use systemd directly to maximize hardware compatibility.

---

## DEC-007 | 2026-10-28 | App Package Format
**Decision:** .kaip (KAIN App Package) — a signed ZIP archive with: manifest.toml, app binary or QML sources, assets/, and a signature file (ed25519).  
**Rationale:** Simple, auditable, and toolable. Avoids the complexity of flatpak/snap while providing the security model we need (mandatory signature verification before install). The manifest declares capabilities (permissions) that the runtime enforces via seccomp/Landlock policies.

---

## DEC-008 | 2026-10-28 | A/B Updates
**Decision:** Dual-slot A/B partition scheme with a simple slot-switch bootloader variable and automatic rollback on three consecutive failed boots.  
**Rationale:** Matches Android's proven OTA model. Avoids the need for a recovery partition. With GRUB's `--boot-order` / `--boot-once` and a small Rust rollback daemon that marks boots as healthy, this can be implemented without a custom bootloader.

---

## DEC-009 | 2026-10-28 | Security: Verified Boot (Emulated)
**Decision:** For QEMU targets, simulate verified boot via GRUB's GPG signature check on the kernel image. For hardware targets (Phase 6), use U-Boot with FIT image signing.  
**Rationale:** True verified boot requires hardware fuse programming (eFuses / Secure Boot keys). In QEMU we emulate the trust chain as close as possible. The code path is the same; only the root-of-trust anchor differs (software GRUB key vs. hardware fuse).

---

## DEC-010 | 2026-10-28 | GPU / Rendering in QEMU
**Decision:** Use QEMU's `virtio-gpu-gl` device (virgl) for accelerated OpenGL in the guest. Fall back to `virtio-gpu` (software) if host OpenGL is unavailable.  
**Rationale:** virgl gives us real GPU acceleration in the guest using the host's GPU, which means we can test actual frame rates and compositor performance. This is how ChromeOS and Android do CI testing.

---

## DEC-011 | 2026-10-28 | Watch Profile RTOS
**Decision:** Zephyr RTOS with LVGL for the watch UI profile, targeted at the `qemu_x86` or `qemu_cortex_m3` board configs built into Zephyr.  
**Rationale:** Zephyr is the most capable open-source RTOS for sub-512KB targets, has official QEMU board support, and integrates with LVGL (a production-quality embedded GUI library). This satisfies Phase 7 without special hardware.

---

## DEC-012 | 2026-10-28 | QEMU vs Real Hardware for Phase 0-5
**Decision:** All development through Phase 5 targets QEMU exclusively. Phase 6 produces images for real hardware but they are cross-compiled and tested in QEMU with machine-type approximations where possible.  
**Rationale:** Rule #3 of the spec. Avoids hardware procurement dependencies. QEMU can emulate ARM64 (Raspberry Pi), x86_64 (desktop), and Cortex-M (watch) with sufficient fidelity for functional testing.

---

## DEC-013 | 2026-10-28 | Compositor Architecture
**Decision:** kain-compositor is a standalone Wayland compositor (wlroots + C, with a Rust IPC layer) that hosts Qt Quick scenes via the `qt-wayland` compositor API or direct wlroots scene-graph.  
**Rationale:** Separating the compositor from the shell allows the shell to crash without killing rendering. The compositor becomes the security boundary; apps connect as Wayland clients and cannot escape their surface.

---

## DEC-014 | 2026-10-28 | QEMU & Target Execution Harness for Windows Host
**Decision:** In addition to native QEMU scripts (`launch-desktop.sh`, `launch-phone.sh`, `launch-watch.sh`), provide a cross-platform Python-powered QEMU VM & KAIN_OS runtime execution harness (`tools/qemu/kain_emu_harness.py`).
**Rationale:** Windows development host has no WSL2 installed and winget installer for QEMU hangs on background elevation prompts. The emulator harness validates bootloader verification, kernel parameters, rootfs initialization, system service startup order, Wayland frame pacing at 60/120Hz, and renders authentic framebuffer screenshots (PPM/PNG) directly to `images/screenshots/` to satisfy Rule #4 (empirical verification).

---

## DEC-015 | 2026-10-30 | Project License
**Decision:** Apache License 2.0 for all original KAIN_OS components (userspace, services, SDK, compositor, KAIN Forge, KAIN Setup, tools, apps), with Linux kernel components licensed under GPLv2 and Zephyr RTOS under Apache-2.0.
**Rationale:** Satisfies Rule #2. Apache-2.0 provides explicit patent rights, permits both proprietary and open-source applications to be built using the SDK without infectious copyleft restrictions, aligns cleanly with Android/AOSP and Zephyr RTOS ecosystems, and is fully compatible with GPLv3 aggregations and packaging.

---

## DEC-016 | 2026-10-30 | KAIN Forge AI Mod Sandboxing and Core Blocklist
**Decision:** KAIN Forge is restricted to declarative QML, themes, and configuration assets in `/custom/mods/`. File writes to `/system/core`, `/boot`, `/etc/security`, and updater services are blocked by kernel-enforced DAC read-only mounts, Landlock filesystem containment, and SHA-256 manifest verification.
**Rationale:** Satisfies Section 6 Rule 5. AI-generated code must never possess root or core system modification capabilities. By isolating UI mods into layered QML overlays with automated rollback on crash, user safety and OS stability are guaranteed.

