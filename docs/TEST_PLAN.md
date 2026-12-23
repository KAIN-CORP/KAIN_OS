# KAIN_OS Verification & Test Plan (`docs/TEST_PLAN.md`)

**Revision:** `2026-12-22` (`M7_BUILDROOT_QEMU_DOCS`)  
**Verification Standard:** Every reported result MUST carry one of four explicit ground-truth tags:
- `VERIFIED-ON-VM`: Booted and exercised inside real QEMU (`x86_64` or `aarch64`) with serial logs and inspected PNG screendumps.
- `VERIFIED-ON-HOST`: Executed on the Windows 11 / WSL2 Ubuntu 24.04 development host (Python/pytest, Rust `cargo test`, Playwright).
- `VERIFIED-ON-HARDWARE`: Executed on physical target hardware (currently `0%` — pending owner bare-metal runs).
- `OFFLINE-FALLBACK` / `UNVERIFIED`: Deterministic local test fixture when live network/hardware is absent, or subsystem not yet validated.

---

## 1. Master Test Matrix (`make test-all`: T1–T9)

| Gate | Makefile Target | Command / Scope | Acceptance Criteria |
| :--- | :--- | :--- | :--- |
| **T1** | `make test-t1` | `python -m pytest tests/unit tests/boot tests/services tests/hardware tests/sdk tests/personalization tests/wm tests/safety tests/notifications tests/forge tests/store tests/prelaunch tests/ui -q` | All host unit, service, compositor, TV profile (`7/7`), personalization, and layout regression tests pass with `0` errors. |
| **T2** | `make test-t2` | `cargo test --manifest-path apps/kain-files-core/Cargo.toml` + `cargo test -p kain-theme --manifest-path apps/slint/Cargo.toml` | Rust core file engine (`atomic_save`, `undo`, `trash`, `FTS5+Tantivy`, `SafeFolder` ChaCha20-Poly1305/Argon2, `X25519` share, Zip-Slip, 60-file fixture corpus) and `kain-theme` WCAG AA contrast / `audit_layout` / `parse_power_status` unit tests pass `100%`. |
| **T3** | `make test-t3` | `python -m pytest tests/boot/test_heartbeat_ssim.py -v` | Native C `kain-splash` matches all 30 Playwright golden PNGs (`boot/golden/`) at `SSIM >= 0.95` and completes render+frame write in `< 300 ms` on Linux ext4/tmpfs. |
| **T4** | `make test-t4` | `python -m pytest tests/files -v` | KAIN Files (`kain-files --server-only`) passes security token / HTTP `206` range checks, `10,000`-file load `< 1 s` & search `< 100 ms`, and Playwright E2E across `390x844`, `820x1180`, `1366x768` (`0` clips, `0` overlaps, `>= 44 px` touch targets, all 60 valid/corrupted fixtures). |
| **T5** | `make test-t5` | `python -m pytest tests/browser -v` | KAIN Web passes zero-trademark checks, `x86_64` sysroot build check (`0` warnings), declarative `content_filter.json` ad/tracker blocking, PWA + Service Worker, Reader Mode, and live YouTube or `OFFLINE-FALLBACK` HTTP Range MP4/WebM/HLS + WebVTT playback across `390x844`, `820x1180`, `1366x768`. |
| **T6** | `make test-t6` | `python -m pytest tests/security -v` | `kain-authd` (`primary`/`duress` PINs, lockout, `VaultSeal`/`VaultUnseal`, `Lockdown`, hash-chained audit), `kain-portal`, `kain-sandbox`, and SBOM/CVE checks pass `100%`. |
| **T7** | `make test-t7` | Image integrity + `SHA256SUMS` check | Non-truncated `rootfs.ext4`, kernel (`bzImage`/`Image`), `initramfs.cpio.gz`, `rootfs.squashfs`, `.img`, and `.iso` verified across desktop, phone, tablet (`aarch64` & `x86_64`), and TV (`x86_64`). |
| **T8** | `make test-t8` | `python tools/qemu/qemu_bench.py --verify-matrix`, `--verify-apps`, `--verify-universal`, `--verify-installer-vm` | All 7 QEMU shell resolutions (`390x844`, `768x1280`, `820x1180`, `1180x820`, `1366x768`, `1920x1080`, `TV_10FT 1920x1080`), native Wayland `kain-settings`/`kain-files`/`kain-web`, `WebKitWebDriver`, `hunspell` (`en_US`/`ta_IN`/`hi_IN`), `qpdf`/`poppler`/`ffmpeg`, BinderFS, 5 IPC daemons, `kain-sandbox`, and OVMF GPT A/B virtual-disk install+boot pass with `clips=0 overlaps=0` and non-blank screendumps. |
| **T9** | `make test-t9` | Docs & git hygiene check | `docs/review/index.html`, `docs/TEST_PLAN.md`, and `docs/TEST_RESULTS.md` present; `0` tracked files `> 100 MB` in `git ls-files`. |

---

## 2. QEMU Profile Matrix & Visual Inspection Protocol

Every profile is booted in QEMU (`snapshot=on` for rootfs disks, virtual sparse disk only for `--verify-installer-vm`) and inspected directly from captured PNGs:

1. **`kain-desktop` (`x86_64`, `1280x720`)** — `LAPTOP_HORIZON` shell, `kain-compositor`, `kain-authd`, `kain-sandbox`, `kain-firewall`.
2. **`kain-live-uefi` (`x86_64`, OVMF `1366x768`)** — Live USB `.img` & hybrid `.iso` via `live_init` OverlayFS.
3. **`kain-phone` (`aarch64`, `768x1280` & `390x844`)** — `PHONE_PULSE` portrait layout, `kain-sandbox`, native ARM64 `kain-apps`/`kain-files`/`kain-web`.
4. **`kain-tablet-aarch64` (`aarch64`, `820x1180`)** — `TABLET_SLATE` portrait layout with collapsed `"SLATE ▾"` pill.
5. **`kain-tablet-x86_64` (`x86_64`, `1180x820`)** — `TABLET_SLATE` landscape layout.
6. **`kain-tv` (`x86_64`, `1920x1080`)** — `TV_10FT` 10-foot card launcher with `4px` focus ring and honest `HDMI-CEC: N/A (QEMU virtio)` / `4K@120Hz/VRR: Software Pixman (VM)` telemetry.

All VM screenshots are downscaled into compact review thumbnails under `docs/review/assets/vm/` and indexed in `docs/review/index.html` alongside `docs/review/assets/files/` and `docs/review/assets/browser/`.

---

## 3. Safety & Hardware Boundaries

- **R3 (No Exploits / No DRM Bypass):** Phone deployment uses sanctioned fastboot/DSU/Halium/APK paths only; locked/Knox/carrier devices remain on user-space `KAIN_OS_Launcher.apk`.
- **R4 (No Real Disks):** Installer tests target a temporary `4 GiB` sparse raw file inside `build/vm_images/` (`test_ab_install.img`), never physical NVMe/USB/phone devices.
- **Physical Hardware:** `VERIFIED-ON-HARDWARE` remains `UNVERIFIED` (`0%`) until the owner executes bare-metal boots on target devices (Lenovo `83KF`, unlockable test phone, HTPC).
