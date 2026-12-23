# KAIN_OS — Incomplete Work Register (Reality Reset Baseline)

> **Updated:** **2026-12-17** (Branch: `reality-reset`)  
> **Rule:** Nothing here is a promise. Every claim cites an evidence path and carries `VERIFIED-ON-VM`, `VERIFIED-ON-HOST`, `VERIFIED-ON-HARDWARE`, or `UNVERIFIED`.

---

## 1. Reality Reset Baseline & App Consolidation (R1 §2.3)

### Frozen Legacy Prototypes (`legacy/`)
- Windows Tk desktop simulator (`tools/simulator/**`), legacy Tk boot shims (`boot/kain_boot.py`, `boot/tools/capture_frames.py`, `boot/preview.html`), Pillow animation script (`tools/animations/kain_boot_animations.py`), and splash shims (`tools/splash/**`) are **frozen** in `legacy/` (`git mv`, zero deletions per Approval Gate A).
- See `docs/REALITY_AUDIT.md` and `docs/CODE_SMELLS.md` for item-by-item `REAL` / `STORED` / `FAKE` verdicts and all 257 active code smell hits.

### Consolidated Core Application Set (9 Native Apps)
1. **`kain-files`** (`UNIFIED` target in M5) — All-in-one Files + Document/Media Viewer/Editor + Photos + `Notes` folder + `xdg-desktop-portal` `FileChooser` + encrypted Safe Folder + XDG Trash. Currently `VERIFIED-ON-VM` only as a minimal read-only directory lister (`apps/slint/crates/kain-apps/src/files.rs`).
2. **`kain-web`** (`VERIFIED-ON-VM` basic WebKitGTK `2.44.2` local page; full browser features `UNVERIFIED` until M6) — Multi-tab sandboxed browser (`apps/web/kain_web.c`). Currently has unstyled cream `GtkNotebook` tab bar and hardcoded `clips=0 overlaps=0`.
3. **`kain-settings`** (`VERIFIED-ON-VM` read-only sysfs + governor + prefs) — System, Network, Bluetooth, Display/Theme/Scale/Language, Boot Animation toggle, Security & Privacy (`Shield` portal/lockdown folded here in M3), Power, Accessibility, About/Update. Currently displays raw `/run/kain-power.status` `key=value` debug text (`kain_app_settings_qemu.png`).
4. **`kain-terminal`** (`VERIFIED-ON-VM`) — Real `/dev/ptmx` -> `/dev/pts/N` POSIX PTY + `/bin/sh`; lacks 2D VT100 terminal grid and dark `LineEdit` styling.
5. **`kain-calculator`** (`VERIFIED-ON-VM`) — Expression parser + persisted tape.
6. **`kain-phone`** (`VERIFIED-ON-VM`) — Real `mmcli`/WWAN probe + persisted `call_log.tsv` + explicit `[MODEM SIM]` toggle. Header clips at `390x844`.
7. **`kain-messages`** (`VERIFIED-ON-VM`) — Persisted UTF-8 threads + `[MODEM SIM]` tag. Contains hardcoded `"+1-555-KAIN"` header string (fix in M3) and unstyled grey `LineEdit`.
8. **`kain-camera`** (`VERIFIED-ON-VM` V4L2 probe) — Probes `/dev/video0..7` via `VIDIOC_QUERYCAP`; PipeWire viewfinder & physical capture `UNVERIFIED`.
9. **`kain-clock`** (`VERIFIED-ON-VM`) — `CLOCK_REALTIME`, stopwatch, persisted countdown timer.

### Consolidated / Folded Apps (Removed as Standalone Apps)
- `Docs`, `Sheets`, `Slides`, `Reader`, `OmniViewer / WPS Office`, `Studio`, `Notes` -> **folded into `KAIN Files`** (`Notes` becomes a `Notes` folder + Markdown/text editor inside `KAIN Files`).
- `Shield` (from `auth-integration` `universal.rs`) -> **folded into `kain-settings` > Security & Privacy**.

### Deferred Apps (Not Shipped in Primary Shell Dock)
- **`KAIN Store`** (`universal.rs` static 6-item catalog; `legacy/` web catalog) — Deferred until real signed `.kaip` / package repository backend exists.
- **`KAIN Continuum`** (`tools/continuum/kain_continuumd.c` + `universal.rs`) — Deferred until mDNS discovery + E2E encrypted QUIC/TLS transport is implemented and verified.
- **`KAIN Installer`** (`universal.rs` — currently hardcodes `"kain-os-default-luks2-key"` on L571 and lacks real guided NVMe partition UI) — Deferred until safe bare-metal installer verification.
- Legacy host-only prototypes (`Mail`, `Calendar`, `Maps`, `Health`, `Sky`) — Remain frozen in `legacy/simulator/`.

---

## 2. Current Verification & Test Baseline

- **Pytest Collection (`2026-12-17` on `reality-reset`):** `1,228` tests collected (`0` import errors after `legacy/` move).
  - `tests/unit/test_universal_os_subsystems.py`: **14 passed** (`VERIFIED-ON-HOST`).
  - `tests/ui/test_layout_overlaps.py` + `tests/unit/test_kain_boot.py` + `tests/store/test_app_catalog.py`: **14 passed** (`VERIFIED-ON-HOST`).
  - Last full `make test` run recorded in `docs/REMAINING_GAPS.md` (`2026-12-16`): `2 failed, 1219 passed` (`61.59s`).
- **QEMU VM Profiles (from `docs/REMAINING_GAPS.md` & `images/screenshots/` inspection):**
  - `kain-live-uefi` (`x86_64`): `VERIFIED-ON-VM` (`images/screenshots/kain_live_uefi_ovmf.png`).
  - `kain-tablet-aarch64` (`aarch64`, `820x1180`): Boots (`VERIFIED-ON-VM`), **FAILS visual layout** (top bar pills overlap in `kain_tablet_aarch64_820x1180_qemu.png`).
  - `kain-phone` (`aarch64`, `768x1280` & `390x844`): Boots (`VERIFIED-ON-VM`), **FAILS visual layout** (`QUICK APPS` stretched void in `kain_aarch64_phone_qemu.png`, `shell_verify_390x844.png`; clipped phone header in `slint_kain-phone_phone_390x844.png`).
  - `kain-tv` (`x86_64` dedicated image): **BROKEN** — `images/screenshots/kain_tv_x86_64_1920x1080_qemu.png` ends in `Kernel panic - not syncing: VFS: Unable to mount root fs on "/dev/vda"` (truncated `121 MB` `rootfs.ext4`).
  - `kain-desktop` (`x86_64`), `kain-tablet-x86_64`: `UNVERIFIED` in last sprint log (`docs/REMAINING_GAPS.md`).
- **Boot Splash (`boot/splash/kain_splash.c`):** `VERIFIED-ON-VM` on `/dev/fb0`, but **NON-COMPLIANT** with Heartbeat ECG design (`boot/themes/heartbeat/index.html`) — renders diamond + `FONT5X7` + vertical bloom seam (`images/screenshots/splash_1_diamond_draw.png`). Needs full rebuild + SSIM >= 0.95 verification in M4.
- **Physical Hardware (`VERIFIED-ON-HARDWARE`):** **0% (None) across Laptop (Lenovo 83KF), Tablet, Phone, and TV.** First boot on metal has not happened.

---

## 3. Open Subsystem Gaps (Pending M2–M7)

1. **Architecture & Browser Decisions (M2 / Gate B):** `docs/RESEARCH.md`, `docs/STACK_DECISION.md`, and `docs/BROWSER_DECISION.md` not yet written.
2. **Compositor Layering, Shell Layout & Fake Telemetry Removal (M3):**
   - Pin `kain-shell` to bottom layer and enforce `/run/kain/workarea.json` margins in `compositor/src/main.c`.
   - Remove hardcoded `"1234"` PIN fallback (`shell.rs:234`), hardcoded `clips=0 overlaps=0` (`main.rs`, `shell.rs`, `kain_web.c`), fabricated portal grants (`universal.rs:35-51`), hardcoded `"+1-555-KAIN"` (`messages.slint`), and raw debug `power_str` (`settings.rs`).
   - Fix `820x1180` top-bar pill overlap, `390x844`/`768x1280` `ScrollView` stretching, white `sctk-adwaita` CSD titlebars, and unstyled light-grey Slint `LineEdit`/`TextEdit` controls.
   - Add `IsUnlocked`, `VaultSeal`, `VaultUnseal`, `LockdownEnter`, `LockdownExit` D-Bus methods in `services/auth/kain-authd-dbus.c` and `org.freedesktop.Notifications` bridge.
3. **Heartbeat Boot Animation (M4):** Deterministic `?t=SECONDS` capture in `boot/themes/heartbeat/index.html`, Playwright golden frames (`boot/golden/`), and C/Rust framebuffer/DRM `kain-splash` port achieving SSIM >= 0.95 and `<300 ms` boot overhead.
4. **KAIN Files All-in-One Suite (M5):** Rust/C++ core (`apps/kain-files-core`), `tests/fixtures/files/` corpus, viewers/editors/Photos/`Notes` folder, XDG `.trashinfo`, `kain-authd` Safe Folder, `kain-portal` `FileChooser` D-Bus wiring, Playwright + performance tests (`<1s` for 10k files).
5. **KAIN Web Sandboxed Browser (M6):** Fix cream `GtkNotebook` tab bar, real `GtkAllocation` geometry check, bookmarks/history/downloads, content filter ad/tracker block, `kain-portal` permissions, `kain-authd` vault, PipeWire audio, YouTube/HTML5/HLS + PWA Playwright E2E, security update pipeline.
6. **OS Packaging, Security & `make test-all` T1–T9 (M7):**
   - **PAM/polkit:** `polkitd` not yet staged in Buildroot image.
   - **TPM2 + LUKS2 / `dm-verity`:** No encrypted root or verified boot root hash tree yet.
   - **Cellular Telephony & Waydroid:** No `ModemManager`/`oFono`/VoLTE/112 or `Waydroid`/LXC container runtime in rootfs.
   - **Accessibility & Localization:** Dynamic EN/தமிழ்/हिन्दी switching across all UI + `AT-SPI2` (`at-spi2-core`) verification pending.
   - **Lenovo 83KF Hardware Readiness:** Lenovo 83KF (`83KF003PKG`) has **no fingerprint reader** (IR camera + TPM2 only); hardware validation pending user physical device run (`kain-hwreport`).

## 2026-12-21 · UNVERIFIED

Physical testing of [three A64 microSD builds](MOBILE_SD_BOOT.md), secure console defaults, verified boot, modem, input and power remain open. [Phase 0 failures and missing coverage](BASELINE_REPORT.md) block release.


## 22 December 2026 · M0 retest

UNVERIFIED · Service health, authentication across all images, six-size theme matrix, built-in Firefox, merged SaveIt and Files, hardware, security and performance gates remain open. See ops/STATE.md.

23 December · Clean Buildroot rebuild, unprivileged desktop, Windows-to-WSL localhost test reliability, missing Files icons and guest integration remain open. See LAPTOP_CONSOLE_CHECK.md.
