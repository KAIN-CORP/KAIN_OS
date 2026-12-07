# KAIN_OS Architecture v2.0 — Production Convergence Specification (`docs/ARCHITECTURE_V2.md`)

**Status:** Architectural Blueprint & Engineering Specification  
**Target Release:** KAIN_OS v2.0  
**Scope:** Gap-closing specification bridging [ARCHITECTURE.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/ARCHITECTURE.md) and [SCORECARD.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/SCORECARD.md) from current Python/host implementation (`7.60 / 10` weighted) to verified bare-metal multi-device parity (`10.00 / 10` target weighted) while retaining `10/10` Openness.

---

## 1. System Kernel, Userspace & Trust Boundaries

KAIN_OS v2.0 eliminates the split between desktop/tablet/mobile Linux distributions by compiling one shared core around strict privilege boundaries:

```text
+------------------------------------------------------------------------------+
| Tier 4: App & Mod Sandbox (Zero Rootfs Write, Namespaced, Seccomp/Landlock)  |
|  Native .kaip | Flatpak/Flathub | Waydroid (Android) | Wine/Proton | WASM UI |
+------------------------------------------------------------------------------+
| Tier 3: Unified Wayland Shell (kain-compositor on wlroots 0.18 + Qt6/QML)    |
|  DRM/KMS Scanout | AT-SPI2 Bridge | Token Engine | Input (Touch/Pen/Gaze)    |
+------------------------------------------------------------------------------+
| Tier 2: Memory-Safe System Daemons (Rust, #![forbid(unsafe_code)] core)      |
|  kain-init (PID 1) | kain-permissiond | kain-firewalld | kain-updated | HAL  |
+------------------------------------------------------------------------------+
| Tier 1: Immutable Verified Root Filesystem (/usr ro via dm-verity A/B)       |
+------------------------------------------------------------------------------+
| Tier 0: Linux 6.12 LTS PREEMPT_RT + TPM 2.0 / TEE + User-Owned Secure Boot  |
+------------------------------------------------------------------------------+
```

---

## 2. Gap-Closing Technical Specifications (All 12 Scorecard Dimensions)

### 2.1 Security Architecture (`8 → 10`)
- **Hardware Root of Trust & User-Owned Secure Boot**:
  - **x86_64 / ARM64 UEFI**: TPM 2.0 measured boot measuring firmware, bootloader (`PCR 0–7`), kernel, initramfs, and `dm-verity` root hash (`PCR 11`). Keys for LUKS2 `/data` volume are sealed against TPM2 PCR policy via `systemd-cryptenroll` / `tpm2-tools`.
  - **User Key Ownership**: On initial setup or via `kain-keymgr`, users can enroll their own PK/KEK/db UEFI keys (`sbctl`) or MOK (Machine Owner Key) without relying on a vendor-locked key, preserving `10/10` Openness.
  - **ARM64 Mobile**: Uses device TEE (`OP-TEE` / Android `StrongBox`/`Keymaster` HAL) on bootloader-unlockable reference targets; user-controlled AVB2 (`avbtool`) signing keys allow custom kernel/system builds on unlocked hardware.
- **Immutable A/B Root Filesystem**: Dual partitions (`system_a`, `system_b`, read-only SquashFS/EROFS with `dm-verity` Merkle tree blocks verified inline by the kernel). Only `/var`, `/etc` (overlay with signed factory defaults), and `/home` (`/data` LUKS2 `aes-xts-plain64` 512-bit key + `argon2id` KDF) are writable.
- **Memory-Safe System Daemons**: Privileged PID 1 (`kain-init`), permission broker (`kain-permissiond`), keystore (`kain-keyd`), firewall daemon (`kain-firewalld`), OTA updater (`kain-updated`), and IPC broker (`kain-ipcd`) are implemented in Rust with `-C control-flow-guard`, full RELRO, stack-clash protection, and PIE.
- **Capability Sandboxing & MAC**: Every app runs inside unprivileged `user`/`mnt`/`pid`/`net`/`ipc` namespaces, governed by:
  1. **AppArmor / SELinux** mandatory access control policies per `.kaip` manifest.
  2. **Landlock LSM** filesystem path confinement (strictly scoped to `/data/app/<id>` + brokered portal FDs).
  3. **Seccomp-BPF** syscall allowlist rejecting `ptrace`, `kexec_load`, `bpf`, and raw socket creation.
  4. **Explicit IPC Capabilities** enforced by `PermissionBroker` (`camera`, `mic`, `location`, `contacts`, `storage`, `network`, `usb`) with runtime prompts and instant revocation.

### 2.2 Privacy by Default (`9 → 10`)
- **Zero-Telemetry Kernel & Userspace**: Default builds omit all telemetry/analytics endpoints and outbound health pings (`CrashReportOptIn=false` immutable default; `CONFIG_AUDIT` logs rotate locally on encrypted `/var/log` only).
- **Per-App Network & Sensor Firewall**:
  - `kain-firewalld` attaches cgroupv2 `sk_cgroup` filters and `nftables` sets mapped to each app ID. Inbound unsolicited connections drop silently (`policy drop`) by default; outbound rules block known tracker/telemetry lists and enforce per-app egress permissions.
  - **DNS Leak & Kill-Switch Enforcement**: `systemd-resolved` / local DoT-DoH proxy enforces encrypted DNS (`port 853` / `443` via user-selectable Quad9/Mullvad/custom resolver); `nftables` drops raw external `UDP/TCP :53` packets outside loopback and active WireGuard VPN tunnel (`wg0`).
  - **Sensor Gatekeeping**: PipeWire (`audio`/`camera` streams) and `libcamera` require an active `kain-permissiond` capability lease; compositor renders hardware-synced green (camera) / orange (mic) indicators inside a protected layer-shell surface that apps cannot occlude.
- **Identifier & MAC Randomization**: `iwd`/`NetworkManager` randomize MAC addresses per SSID/scan (`mac_addr=random`, suppressed DHCP hostname/DUID). `/etc/machine-id` is never exposed to apps; `kain-ipcd` derives per-app deterministic pseudonyms via `HMAC-SHA256(device_secret, app_id)` resettable per app.
- **Reproducible Builds**: Deterministic C/Rust/Buildroot toolchains clamp `SOURCE_DATE_EPOCH`, strip host build paths (`-fdebug-prefix-map`), pin all source tarballs by SHA-256, and emit `in-toto` SLSA Level 3 provenance attestations verifiable via `diffoscope`.

### 2.3 Performance — Boot & UI (`7 → 10`)
- **Cold-Boot Targets**:
  - UEFI/Firmware POST -> bootloader handoff: `<= 400 ms`
  - Kernel decompression + `initramfs` (`lz4`/`zstd`) + `dm-verity` mount: `<= 450 ms`
  - Parallel Rust `kain-init` service dependency graph -> `kain-compositor` first frame: `<= 350 ms`
  - **Total Cold Boot to Interactive Shell**: `<= 1,200 ms` (x86_64 NVMe) and `<= 1,500 ms` (ARM64 UFS 3.1).
- **Zero-Copy Wayland/GPU Pipeline**: `kain-compositor` (`wlroots 0.18` DRM/KMS backend) uses explicit `linux-dmabuf-v1` buffer sharing and hardware plane direct scanout for fullscreen/video surfaces (zero GPU blit copies). UI rendering executes on Vulkan (`vello`/`skia` or Qt6 RHI Vulkan) with OpenGL ES 3.2 and `pixman` fallbacks.
- **Frame Pacing & Memory Profiles**: Uses `wp_presentation` feedback to schedule frame commits ahead of hardware VSync (`<= 8.33 ms` at 120 Hz, `<= 16.66 ms` at 60 Hz) with `< 0.5%` dropped frames (`< 1%` hard gate). Memory subsystem enables `zram` (`zstd`, `50%` physical RAM), MGLRU (Multi-Gen LRU), and cgroupv2 app freezing after `30s` background idle (`<= 140 MB` Desktop, `<= 110 MB` Tablet, `<= 95 MB` Phone idle RSS).

### 2.4 UI / UX Polish (`7 → 10`)
- **Unified Token-Driven Design System**: `ui/themes/tokens.json` compiles at build time into native C++/QML/Rust/GTK/CSS headers containing exact color values (`Obsidian Neon`, `Aether Glass`, `Solaris Amber`, `Nordic Frost`), `4 px` base spatial grid, modular typography scale (`Inter` + `JetBrains Mono`), SVG iconography on strict `24x24`/`48x48` pixel grids, and physics spring constants (`stiffness`, `damping`, `mass`).
- **Single Cohesive Toolkit & Mandatory HIG**: All first-party and `.kaip` SDK apps compile against Qt6/QML (`KainUI` module) talking directly to `kain-compositor` (`xdg-shell`, `wlr-layer-shell`, `xdg-decoration`). The SDK compiler runs automated HIG verification checks enforcing safe-area insets, minimum `48x48 dp` touch targets on Pulse/Slate, `36x36 px` window control spacing on Horizon, and consistent Escape/Back navigation stacks.

### 2.5 Stability (`7 → 10`)
- **Atomic A/B Updates & Automatic Rollback**: `kain-updated` writes delta payloads (`zchunk`/`ostree`) to the inactive root/kernel slot (`B` when running `A`), flips GPT boot priority with `tries=3`, and reboots. On boot, `kain-init` resets `tries=0` and marks the slot `healthy` only after `kain-compositor`, `kain-firewalld`, `kain-ipcd`, and `NetworkManager` signal readiness (`sd_notify READY=1`). Three consecutive panics/timeouts auto-revert to the prior healthy slot with `/data` intact.
- **Fault-Isolated Process & Compositor Tree**: Apps never share address space with `kain-compositor`. Each app runs under isolated cgroup `memory.max` / `cpu.max` budgets; `kain-watchdog` captures core dumps locally (if enabled), cleanly drops the orphaned Wayland surface, and shows an inline reload card without interrupting sibling apps.
- **72-Hour Continuous Soak & Regression Gate**: Automated CI runs 72-hour headless/QEMU stress loops (continuous window spawn/snap/resize/close, network drop/reconnect, OTA fail/rollback injection, suspend/resume cycles) checking RSS stability (`<= 1%` drift over 72h) and zero unhandled panics.

### 2.6 Openness (`Maintain 10`)
- **Licensing**: Apache-2.0 for KAIN_OS shell/SDK/services, GPLv2 for Linux kernel configs/drivers, MIT/BSD compatible dependencies audited in `SBOM.json` and `THIRD_PARTY_NOTICES.md`.
- **Unlockable Hardware & User Keys**: Desktop/Tablet ship UEFI key enrollment instructions (`kain-keymgr --enroll-user-key`); Mobile targets strictly bootloader-unlockable reference devices (`fastboot flashing unlock`) with downloadable device trees and kernel source tarballs.
- **Unrestricted Sideloading**: `kain-pkg install <pkg>.kaip`, `flatpak install`, and `adb install` allow local user packages freely (unsigned packages display a clear signature-unverified prompt rather than a hard corporate block).

### 2.7 Customization (`9 → 10`)
- **Schema-Validated Declarative Theming**: Custom themes load from `~/.config/kain/themes/*.json` validated against `schema/theme.v2.schema.json` (enforcing valid hex/RGBA values, minimum `4.5:1` foreground/background contrast, and clamped geometry radii). Custom compositor effects execute only inside bounded uniform parameters without modifying immutable `/usr`.
- **Modular Out-of-Process Shell Plugins**: Top-bar pills, Dynamic Capsule extensions, and Dock/Taskbar widgets compile to **WASM (WebAssembly Component Model via `wasmtime`)** inside strict memory/CPU-fuel budgets (`<= 16 MB` heap, `<= 2 ms` tick fuel) reading only explicitly granted IPC topics.
- **Scriptable Window & Workflow Automation**: `kainwm-ctl` exposes a versioned IPC socket supporting user-defined tiling rules, hotkeys, and workspace layouts without recompiling `kain-compositor`.

### 2.8 Device Coverage (`6 → 10`)
- **Multi-Architecture HAL (`libkainhal` + `org.kainos.HAL`)**: Unified D-Bus & C ABI supporting `x86_64`, `aarch64`, and `riscv64` across laptops, desktops, x86/ARM tablets, phones, and SBCs (Raspberry Pi 4/5, VisionFive 2).
- **Driver & Graphics Fallback Strategy**:
  1. **Tier A (Accelerated DRM/Vulkan)**: `amdgpu`, `i915`/`xe`, `freedreno/turnip`, `panfrost`, `v3d`, `virtio-gpu-gl`.
  2. **Tier B (OpenGL ES 3.2)**: Mesa Gallium drivers (`iris`, `radeonsi`, `lima`, `vc4`, `virgl`).
  3. **Tier C (Software Guaranteed Boot)**: `llvmpipe` / `pixman` DRM dumb-buffer scanout so any UEFI GOP or UEFI/DTB framebuffer boots to desktop without black screens.
- **Upstream-First Kernel Strategy**: Kernel configs derive cleanly from mainline Linux LTS + documented out-of-tree DTBs only where upstreaming is in progress.

### 2.9 Developer Experience (`8 → 10`)
- **Unified `kain-sdk` & Reproducible Dev Containers**: OCI image (`ghcr.io/kainos/sdk:2.0` pinned by SHA-256) bundling cross-compilers (`x86_64`, `aarch64`, `riscv64`), Qt6/QML/Rust toolchains, `kain-pkg`, and starter templates.
- **Cross-Profile Emulator & Hot-Reload**: `kain-sdk emu run --profile desktop|tablet|phone` boots real QEMU KVM/HVF/TCG images with virtio-gpu; QML/shader hot-reload watches source changes (`inotify`) and updates running emulator windows in `< 200 ms`.
- **First-Class Tooling & API Stability**: Integrated `gdb`/`lldb` attach, `tracy`/`perf` flamegraph capture, declarative `manifest.toml`, `KAIN_API_VERSION = 2` semantic versioning with compile-time deprecation warnings, and runnable starter apps compiled in CI on every commit.

### 2.10 Accessibility (`6 → 10`)
- **System Screen Reader & Braille**: `AT-SPI2` accessibility tree directly wired into `KainUI` and `kain-compositor`, driving offline neural TTS (`piper-tts`) + `brltty` USB/BLE Braille display output, navigable via keyboard, touch-explore, and hardware switches.
- **Live Captions & Alternative Inputs**: System-wide PipeWire audio tap feeds offline streaming `whisper.cpp` caption overlay (`< 350 ms` caption latency); `kain-compositor` natively supports `evdev` 1/2-switch scanning, configurable dwell-click, voice commands, and `v4l2`/IR gaze tracking input adapters.
- **Visual/Cognitive Modes & 300% Scaling**: Global DPI scaling from `100%` to `300%` using flex/flow layouts that wrap cleanly with zero text clipping; `wlroots` post-processing shaders apply protanopia/deuteranopia/tritanopia color correction, high-contrast `>= 7:1` AAA borders, OpenDyslexic typography, and reduced-motion curves.
- **Mandatory SDK A11y Linter**: `kain-sdk build` fails CI/packaging if any interactive widget omits an accessible label, keyboard focus index, or fails minimum contrast checks.

### 2.11 Multi-Device Continuity (`7 → 10`)
- **KainContinuity v2 Protocol (Open, E2EE, Local-First)**:
  - **Discovery & Transport**: `mDNS / DNS-SD` over LAN (`_kaincont._udp`), `BLE GATT` low-energy proximity beacon/wake, `Wi-Fi Direct (P2P)` for high-throughput file drops, and `QUIC` (`TLS 1.3`) multiplexed streams.
  - **Off-LAN Zero-Knowledge Relay**: Optional user-selected or self-hosted stateless relay (inspired by Syncthing/WireGuard DERP) forwarding solely `ChaCha20-Poly1305` ciphertext with rotating ephemeral node IDs.
  - **Cryptographic Identity**: Out-of-band QR/6-digit SAS pairing establishes an `Ed25519` trust root + `X25519 + ML-KEM-768 (Kyber)` hybrid session keys—requiring zero cloud account.
  - **Continuity Capabilities & Companions**: Bidirectional clipboard (`wl-clipboard` bridge), chunked resumable file drop, notification mirroring + call handoff, browser/document CBOR intent handoff, and open-source companion clients for Android (Kotlin), iOS (Swift `Network.framework`), Windows, macOS, and Linux (Rust/Tauri).

### 2.12 App Ecosystem (`3 → 10`)
- **Four-Layer Compatibility Architecture**:
  1. **Native `.kaip` Apps**: Signed Qt6/Rust/Python apps running directly on `kain-compositor`.
  2. **Linux Desktop Compatibility (`Flatpak` + `xdg-desktop-portal-kain`)**: Full Flathub runtime support where `xdg-desktop-portal-kain` translates file choosers, notifications, screen-share, and permissions to KAIN_OS native dialogs and `PermissionBroker`.
  3. **Android Compatibility (`Waydroid`)**: Containerized AOSP userspace sharing Linux kernel namespaces + Binder IPC (`binder_linux`), surfacing Android windows directly as native surfaces via `wlroots` `xdg-shell` (with MicroG optional open-source services).
  4. **Windows & Web Compatibility**: `Wine` / `Proton` / `DXVK` (with `FEX-Emu`/`box64` translation on ARM64) running in dedicated Landlock/cgroup sandboxes, plus sandboxed Chromium/WebKit PWAs and `WASI` web apps.
- **Federated Zero-Gatekeeping Store**: `kain-store` reads signed JSON/OCI repository indexes (default KAIN repo + user-added third-party repos), running automated `ClamAV` malware scans, SBOM checks, and signature verification cleanly before install.

---

## 3. Explicit Architectural Trade-Off Resolutions

### Trade-Off 1: Openness & Customization (`10`) vs. Security & Stability (`10`)
- **Conflict**: Allowing user root modification, arbitrary theming, kernel tweaking, and unrestricted sideloading traditionally compromises Verified Boot, breaks system updates, and lets plugins crash the desktop shell.
- **Concrete Resolution**:
  1. **Strict Partition Split (`/usr` vs `/var` + `/home`)**: The OS core (`/usr`, kernel, `kain-init`, `kain-compositor`) lives on an immutable `dm-verity` A/B image. Customization assets, shell plugins, Flatpaks, and user themes live exclusively under `/var` and `/home`. Updates atomically replace `/usr` without ever clobbering user customization.
  2. **User-Owned Hardware Keys**: Rather than locking UEFI Secure Boot or Android AVB2 to KAIN CORP private keys, `kain-keymgr` enables **owner-enrolled MOK/PK/AVB keys**. Out of the box, the OS enforces cryptographic boot verification (Security = 10); if the owner unlocks dev mode (`kain-dev unlock`), they re-sign with their own local key (Openness = 10).
  3. **Sandboxed Extension Plane**: UI customization uses schema-validated JSON (`tokens.json`) and fuel-limited `wasmtime` WASM plugins over IPC rather than dynamically loading `.so` modules into `kain-compositor` PID space. If a plugin faults 3 times, `kain-watchdog` unloads only that plugin; the compositor and rootfs remain 100% intact.

### Trade-Off 2: Broad Device Coverage (`10`) vs. Apple-Tier Performance & UI Polish (`10`)
- **Conflict**: Apple controls one SoC/GPU line (`XNU` + `Metal`), letting it tune shaders and frame pacing tightly. Supporting x86_64, ARM64, RISC-V, GPUs from Intel/AMD/Qualcomm/ARM/Broadcom, and low-RAM SBCs risks stuttering, driver variance, and fragmented layouts.
- **Concrete Resolution**:
  1. **Capability-Tiered Rendering Contract**: At boot, `kain-hal` detects GPU hardware capabilities (`DRM` + `Vulkan` atomic modeset support) and assigns `Tier A` (DRM direct scanout + Vulkan hardware blur/springs), `Tier B` (OpenGL ES 3.2), or `Tier C` (`pixman`/`llvmpipe` software). Higher-cost blur/bloom passes degrade deterministically to pre-rendered rounded gradient panels (`KainVisuals` static cache) on Tier B/C so frame times remain strictly `< 16.66 ms` (`< 1%` frame drops) even without dedicated GPU hardware.
  2. **Single Adaptive Shell Binary**: Horizon (Laptop), Slate (Tablet), and Pulse (Phone) are layout/interaction state configurations of one `kain-compositor` + `KainUI` QML shell driven by viewport breakpoints and `libinput`/`IIO` sensors—never three separate codebases.

### Trade-Off 3: Zero-Telemetry Privacy (`10`) vs. Seamless Multi-Device Continuity (`10`)
- **Conflict**: Apple Continuity and Windows/Android sync rely on mandatory cloud accounts, central push servers, and persistent device telemetry IDs that track user behavior across devices.
- **Concrete Resolution**:
  1. **Accountless Cryptographic Pairing**: Devices generate local `Ed25519` + `X25519` + `ML-KEM-768` identities and pair directly via local camera QR scan or 6-digit SAS code over LAN/BLE—never requiring email, phone number, or vendor login.
  2. **Local-First Mesh + Zero-Knowledge Relay**: Clipboard, file drops, calls, and tab handoffs route directly over `QUIC` on LAN (`mDNS`), `Wi-Fi Direct`, or `BLE`. Only when peers are on separate NAT networks does traffic traverse a user-chosen or self-hosted stateless relay transporting strictly `ChaCha20-Poly1305` ciphertext packets with rotating ephemeral routing keys. Neither the relay nor KAIN CORP sees plaintext data or social-graph metadata.

---

## 4. Phased Implementation Plan (MVP → Daily Driver → 10/10 Target)

| Phase | Scope & Focus | Concrete Deliverables & Engineering Exit Criteria |
|---|---|---|
| **Phase 1: MVP** *(Standalone Reproducible Core)* | Bootable Linux target replacing Python prototype core for x86_64 & ARM64 QEMU | 1. Rust `kain-init` (PID 1) + `kain-ipcd` booting in QEMU x86_64 & ARM64 `< 2.0s`.<br>2. `wlroots 0.18` `kain-compositor` rendering `KainUI` (`tokens.json`) at 60Hz locked.<br>3. `dm-verity` A/B rootfs + `GRUB2` (UEFI/BIOS + recovery) + automated rollback after 3 panics.<br>4. Flatpak `xdg-desktop-portal-kain` running Firefox/LibreOffice inside Wayland.<br>5. `AT-SPI2` screen reader hook + `100–200%` UI scaling verified in `tests/`. |
| **Phase 2: Daily Driver** *(Real Hardware + Compatibility + Continuity)* | Self-hosting on Lenovo Laptop + unlocked Reference Phone/Tablet | 1. Lenovo reference laptop bare-metal install: Wi-Fi 7, Intel Arc/i915 DRM/Vulkan, trackpad gestures, suspend/resume, TPM2 LUKS2 sealing + user MOK enrollment (`kain-keymgr`).<br>2. Reference Phone (`panther` Pixel 7 / `FP5`) flashable AOSP/Halium boot image + `ModemManager` calls/SMS + `Waydroid` Android container.<br>3. `Wine`/`Proton` sandbox running Win32 apps cleanly via `xdg-shell`.<br>4. `KainContinuity v2` (`QUIC`/`mDNS`/`BLE` + self-hosted relay) + Android/iOS/Windows/macOS/Linux companion apps.<br>5. Reproducible build pipeline passing `diffoscope` zero-diff on CI. |
| **Phase 3: 10/10 Target** *(Hardening, Scale & Sign-Off)* | Full compliance with every cell of Section 5 Verification Matrix | 1. Independent external penetration test + `Syzkaller`/`libFuzzer` fuzzing of IPC/compositor/HAL boundaries (`0` Critical/High findings).<br>2. 72-hour continuous chaos soak suite (`<= 1%` RSS drift, `0` compositor crashes) across Desktop, Tablet, Phone, and RISC-V.<br>3. Live `whisper.cpp` captions + `piper-tts` screen reader + 300% DPI + switch/gaze input audited against WCAG 2.2 AAA.<br>4. Complete Section 5 Verification Matrix green in CI; unlock `10/10` update to `SCORECARD.md`. |

---

## 5. Objective Pass/Fail Verification Matrix (Justification Gate for `10/10`)

No dimension in [SCORECARD.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/SCORECARD.md) may be incremented to `10` until the corresponding automated benchmark/audit below passes on real target hardware (`x86_64` Lenovo laptop, `ARM64` Pixel/Fairphone/Tablet, and `RISC-V` SBC) and produces signed artifacts in `/evidence/`.

| # | Dimension | Target | Objective Pass / Fail Benchmark & Audit Protocol |
|---:|---|---|---|
| 1 | **Security Architecture** | 10 | **A)** Modified `dm-verity` root block halts boot cleanly with TPM2 seal refusal.<br>**B)** Container escape test suite (`ptrace`, raw socket, `/etc/shadow` read, `chroot` breakout) returns `EACCES`/`EPERM` 100% across `.kaip`, Flatpak, Waydroid, and Wine.<br>**C)** Independent external audit logs `0` Critical/High CVEs in Rust privileged daemons.<br>**D)** User-enrolled custom UEFI MOK/PK boots cleanly (`kain-keymgr verify`). |
| 2 | **Privacy by Default** | 10 | **A)** 24-hour idle packet capture (`tcpdump` on upstream router) records **0** non-user-initiated outbound packets.<br>**B)** DNS leak test attempting raw `UDP/TCP :53` drops `100%` packets outside VPN.<br>**C)** Reproducible build (`make release && make verify-repro`) outputs `0` byte diff in `diffoscope` across two independent clean build hosts. |
| 3 | **Performance** | 10 | **A)** Logic-analyzer / kernel `bootchartd` measurement from UEFI handoff to first compositor frame `<= 1,200 ms` (x86_64 NVMe) and `<= 1,500 ms` (ARM64 UFS).<br>**B)** `wp_presentation` frame histogram over 10,000 UI frames at 120 Hz shows `p99 <= 8.33 ms` and `< 0.5%` dropped frames.<br>**C)** Idle cold-boot RAM RSS `<= 140 MB` (Desktop), `<= 110 MB` (Tablet), `<= 95 MB` (Phone). |
| 4 | **UI / UX Polish** | 10 | **A)** `tokens.json` validator confirms `100%` first-party apps consume shared design tokens (zero hardcoded colors/fonts).<br>**B)** Automated layout fuzz across `390x844`, `820x1180`, `1366x768`, `1920x1080`, `3840x2160` at `100%`–`300%` scale reports `0` overlapping widgets and `0` clipped text labels.<br>**C)** Dual-direction (`LTR`/`RTL`) visual snapshot test passes pixel tolerance. |
| 5 | **Stability** | 10 | **A)** Fault-injection test corrupting Slot B triggers automatic bootloader rollback to Slot A on next cycle with `0` bytes lost in `/data`.<br>**B)** Forced `SIGKILL` / `SIGSEGV` / OOM bomb inside an app terminates only that app container (`kain-compositor` uptime uninterrupted).<br>**C)** 72-hour automated chaos soak completes with `0` kernel panics, `0` shell restarts, and `<= 1%` daemon RSS growth. |
| 6 | **Openness** | 10 | **A)** `reuse lint` / license scanner verifies `100%` SPDX OSI-approved open-source headers across source tree and `SBOM.json`.<br>**B)** Fresh owner build boots on unlocked reference phone (`fastboot flashing unlock`) and UEFI laptop with custom enrolled key without vendor tokens.<br>**C)** Sideloaded unsigned `.kaip`/`.flatpak`/`.apk` installs cleanly after explicit user confirmation. |
| 7 | **Customization** | 10 | **A)** Installing 20 community WASM shell plugins + custom `theme.json` passes schema gate; deliberate infinite-loop WASM plugin hits fuel cap (`2 ms`) and unloads safely without dropping compositor FPS.<br>**B)** `dm-verity` root checksum remains `100%` unmodified after deep theming/plugin installation. |
| 8 | **Device Coverage** | 10 | **A)** Automated boot + smoke suite (`display`, `input`, `network`, `audio`, `suspend`) passes on `x86_64` Laptop, `x86_64` Desktop, `ARM64` Phone (`panther`/`FP5`), `ARM64` Tablet, `RPi 4/5`, and `RISC-V` SBC.<br>**B)** Forced Vulkan driver failure cleanly falls back to OpenGL ES / `pixman` scanout with desktop usable. |
| 9 | **Developer Experience** | 10 | **A)** Cold developer onboarding: clean container -> `kain-sdk new`, edit QML (hot-reload `< 200 ms`), `kain-pkg build`, boot in `kain-sdk emu` completes in `< 5 minutes` with zero manual dependency hunting.<br>**B)** API v1 compatibility test suite compiles and runs cleanly against v2 shell runtime. |
| 10 | **Accessibility** | 10 | **A)** Complete OS onboarding + core apps (Browser, Files, Settings, Phone, Messages) operated end-to-end with display off via `AT-SPI2` screen reader + keyboard/switch only.<br>**B)** Live `whisper.cpp` caption latency `<= 350 ms` locally (`0` network calls).<br>**C)** `kain-sdk lint --a11y` passes `0` violations at `100%` and `300%` scaling across all built-in apps. |
| 11 | **Multi-Device Continuity** | 10 | **A)** End-to-end latency over LAN/Wi-Fi Direct: clipboard sync `<= 150 ms`, 100 MB file drop sustains `>= 40 MB/s`, call/notification mirror `<= 250 ms`.<br>**B)** Wiretap capture on relay confirms `100%` `ChaCha20-Poly1305` ciphertext and zero persistent user/account identifiers.<br>**C)** Companion clients verified across Android, iOS, Windows, macOS, and Linux. |
| 12 | **App Ecosystem** | 10 | **A)** Automated compatibility runner launches top-20 real-world workloads natively (`.kaip`), via Flatpak (LibreOffice, GIMP, OBS), Waydroid (Android Messenger/Maps/WhatsApp APK), Wine/Proton (Win32 apps), and Chromium/WebKit PWAs with portal-brokered file open/save.<br>**B)** Federated third-party repo adds cleanly and verifies signature + malware scan pre-install. |
