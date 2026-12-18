# KAIN_OS Stack & Base Distro Decision (`docs/STACK_DECISION.md`)

**Date:** `2026-12-17`
**Status:** Proposed for **Human Approval Gate B** (Milestone M2)
**Inputs:** `ORIGINAL_REQUEST.md`, `SPEC.md`, `docs/RESEARCH.md`, `docs/UI_TOOLKIT_DECISION.md`, and direct inspection of `~/kain-build/buildroot-2024.02.5/package/` (`VERIFIED-ON-HOST`).

---

## 1. Decision Summary

1. **Base OS Distribution (Gate B Recommendation): STAY on `Buildroot 2024.02.5` (`Bootlin glibc` on `x86_64` and `aarch64`)** rather than switching to Alpine Linux or Debian.
2. **System Shell & Native Utilities (`kain-shell`, `kain-settings`, `kain-terminal`, `kain-calculator`, `kain-phone`, `kain-messages`, `kain-camera`, `kain-clock`):** Keep **`Slint 1.19.1` (Rust) multicall `/usr/bin/kain-apps`** per `docs/UI_TOOLKIT_DECISION.md` (verified `17–18 MB` VmRSS on QEMU, Tamil/Hindi HarfRust shaping, `AT-SPI2` built-in).
3. **KAIN Files Architecture (Satisfying the Hard Dual-Target Constraint):**
   - **`apps/kain-files-core/` (Rust library crate):** Standalone, OS-independent core engine for atomic crash-safe file operations + undo journal, `SQLite FTS5` + `Tantivy` search/metadata index, disk thumbnail cache, XDG `.trashinfo` 30-day Trash, `kain-authd`-backed encrypted Safe Folder (`chacha20poly1305` + `argon2`), E2E encrypted LAN nearby share, batch rename, checksums, storage analyzer, duplicate/junk cleaner, USB/SD/SMB mount helpers, and document/media parsing (`calamine`, `docx-rs`, `pulldown-cmark`, `qpdf`, `libraw`).
   - **ONE Single UI Implementation (`apps/slint/crates/kain-files/` + embedded Obsidian Neon / Nordic Slate Web SPA):** `kain-files` embeds `kain-files-core`, runs a local-loopback (`127.0.0.1:<ephemeral_port>`) HTTP + WebSocket API server authenticated by a per-launch CSPRNG bearer token, and serves a **single responsive HTML/CSS/JS SPA** (consuming `ui/themes/tokens.json` tokens):
     - **On Host / CI (Playwright Automated Verification):** `kain-files --server-only` serves the exact production UI & real `kain-files-core` backend directly to **Playwright** (`msedge`/Chromium/WebKit) for full DOM geometry, keyboard-only, touch-emulation, and `tests/fixtures/files/` E2E testing.
     - **On Buildroot OS (`x86_64` & `aarch64`):** `/usr/bin/kain-files` launches the in-process `kain-files-core` server + a borderless `GTK3 + WebKitGTK 2.44.2` Wayland window (reusing `libwebkit2gtk-4.1.so` already shipped for `KAIN Web`), and supports `--chooser` mode for `kain-portal` `org.freedesktop.portal.FileChooser` and share-sheet/default-opener invocation.

---

## 2. Satisfying the Hard Dual-Target Constraint for `KAIN Files`

> **Constraint:** ONE single UI implementation that is BOTH Playwright-automated (DOM/CDP) AND runs cleanly inside Buildroot `x86_64` + `aarch64` OS images, backed by a separate Rust/C++ core library (`apps/kain-files-core`).

| Candidate Architecture | Single UI Codebase? | Playwright DOM/CDP Automated? | Buildroot `2024.02.5` (`x86_64` + `aarch64`) Native? | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **Pure Slint (`kain-files.slint`)** | Yes | **NO** — Slint renders to Skia/softbuffer; exposes zero DOM and zero CDP/WebDriver. | Yes | **REJECTED** (fails Playwright requirement unless a duplicate Web UI were built). |
| **Electron** | Yes | Yes (`_electron` / CDP) | **NO** — Chromium/Electron absent from Buildroot `2024.02.5`; ~150–300 MB RAM breaks 512 MB phone target. | **REJECTED**. |
| **Qt6 / QML** | Yes | **NO** — no DOM/CDP; `qt6declarative`/`qt6wayland`/`qt6webengine` **do not exist** in Buildroot `2024.02.5`. | **NO** | **REJECTED**. |
| **Flutter Desktop** | Yes | **NO** — Skia/Impeller canvas; no Dart/Flutter in Buildroot `2024.02.5`. | **NO** | **REJECTED**. |
| **Tauri v2** | Mostly | Partial — frontend HTML works in Playwright, but `__TAURI_INTERNALS__` IPC breaks outside Tauri and `WebKitGTK` has no CDP on Linux; adds `webkit2gtk-rs` + Node cross-build coupling. | Fragile sys-crate cross-compile | **NOT SELECTED** (strictly inferior to direct loopback HTTP/WS + WebKitGTK). |
| **Rust `kain-files-core` + Loopback HTTP/WS + Unified Web SPA in `WebKitGTK` (`libgtk3` Wayland)** | **YES (100% identical HTML/CSS/JS + Rust API)** | **YES** — Playwright drives the live server via `127.0.0.1` (`msedge`/Chromium/WebKit) with full DOM bounding boxes, touch, keyboard, and file ops. | **YES** — `webkitgtk 2.44.2` + `libgtk3` + `gstreamer1` + `qpdf` + `sqlite` + `libraw` are **already in Buildroot `2024.02.5`**. | **CHOSEN**. |

### Security & Offline Hardening of the Loopback Architecture
- Binds **strictly** to `127.0.0.1:0` (OS-assigned ephemeral port) — zero `0.0.0.0` exposure.
- Requires a per-process 256-bit CSPRNG token (`X-Kain-Token` / `?token=` exchanged for `HttpOnly; SameSite=Strict` session + `Host: 127.0.0.1:<port>` & `Origin` validation) so untrusted tabs or local processes cannot access file endpoints.
- On target OS, runs inside `kain-sandbox` (`bubblewrap`/Landlock) with `kain-portal` path grants and `kain-authd` IPC for Safe Folder unlock/seal.

---

## 3. Document, PDF, Media & Indexer Sub-Stack (`kain-files-core`)

| Capability | Chosen OSS Library / Tool | License | Buildroot `2024.02.5` Impact | Honest Fidelity & Scope Limits |
| :--- | :--- | :--- | :--- | :--- |
| **Search & Metadata Index** | **`SQLite FTS5`** (`rusqlite` + `sqlite 3.44.2`) + **`Tantivy`** (Cargo crate) | Public Domain / **MIT** | `sqlite 3.44.2` already enabled; `tantivy` compiles via Cargo. | Sub-second 10k-file load (`<1 s`), `<100 ms` search, bounded-RAM streaming pagination for 100k photos (`WAL` + disk thumbnail cache). |
| **PDF View, Annotate, Merge/Split/Rotate/Compress** | **`PDF.js`** (embedded static Apache-2.0 asset) + **`qpdf` (`10.5.0`)** + **`poppler` (`22.12.0` CLI `pdftoppm`/`pdftotext`)** | **Apache-2.0** (`PDF.js`, `qpdf`), **GPL-2.0+** (`poppler` CLI subprocess) | Both `qpdf` and `poppler` **exist** in Buildroot `2024.02.5` (`mupdf` avoided due to `AGPL-3.0+`; `pdfium` absent). | Lazy page virtualization in `PDF.js` prevents memory blowups on large PDFs; `qpdf` performs lossless structural merge/split/rotate/linearize/compress without GPL linking. |
| **Office View & v1 Edit** | **`calamine`** (XLSX/ODS), **`docx-rs`** (DOCX), **`pulldown-cmark`** (MD), **`csv`**, **`zip`** (`Notes` = `~/Notes` Markdown folder) | **MIT** | Zero Buildroot C++ packages (`libreoffice` is absent in BR `2024.02.5` and adds ~400+ MB disk / 150–300+ MB RAM). | Supports full MD/TXT/code/CSV/Notes editing and structured DOCX/XLSX/PPTX viewing + basic DOCX/spreadsheet cell edits; displays an explicit fidelity banner noting complex OOXML macros/floating graphics/legacy binary `.doc`/`.ppt` limits (optional `LibreOfficeKit` hook if present). |
| **Images & Camera RAW** | Browser native PNG/JPEG/WebP/SVG + **`dav1d`** (AVIF) + **`libraw` (`0.21.2`)** | **BSD-2 / LGPL-2.1 or CDDL-1.0** | `libraw` & `dav1d` **exist** in Buildroot `2024.02.5`. | Non-destructive image edits (crop/rotate/exposure/metadata scrub) stored/exported cleanly; **HEIC/HEVC (`x265`) disabled by default** due to HEVC patent-pool risk (`docs/RESEARCH.md §9`). |
| **Video & Audio (Mini-Player + Background Play)** | HTML5 `<video>`/`<audio>` + **`GStreamer 1.22.9`** (`WebKitGTK`) + **`PipeWire 0.3.81`** (`ffmpeg` `4.4.4` CLI for trim/thumbnails) | LGPL / GPL | All **exist** in Buildroot `2024.02.5`. | Hardware VA-API decode on Intel/AMD + software VP9/AV1/H.264 fallback on QEMU. |
| **Safe Folder & Nearby Share** | **`chacha20poly1305`**, **`argon2`**, **`x25519-dalek`**, **`sha2`/`blake3`** (`ring`/RustCrypto) + `kain-authd` (`dev.kain.Auth1`) | MIT / Apache-2.0 | Pure Rust crates. | Loopback-tested E2E encrypted LAN transfer + crash-safe atomic writes (`write temp -> fsync -> rename`). |

---

## 4. Base Distribution Comparison & Costed Gate B Recommendation

| Criterion | Stay on `Buildroot 2024.02.5` **(RECOMMENDED)** | Switch to `Alpine Linux` (`apk`, `musl`) | Switch to `Debian` (`bookworm`/`trixie`, `apt`, `glibc`) |
| :--- | :--- | :--- | :--- |
| **Already Built & Cached (`2026-12-17`)** | **YES** (`~/kain-build/buildroot-2024.02.5/dl/` 150+ tarballs; `br-output/desktop` & `br-output/phone` already boot in QEMU). | No (0% built). | No (0% built). |
| **Engineering Migration Cost** | **Low (~0.5 day defconfig + `hunspell` `BR2_EXTERNAL` package)** | **High (~4–6 days):** `musl` port of `kain-init`/services/`aarch64` sysroot, breaks `glibc` blobs, rewrites release builders. | **High (~4–6 days):** replaces Buildroot rootfs pipeline with `mmdebstrap`, reconciles `kain-init` vs `systemd`, rewrites `build_baremetal_linux_usb.sh` + `post-build.sh`. |
| **Image Size (`desktop` / `phone`)** | **208 MB** SquashFS desktop / **229 MB** tar phone (fits `512M` phone `rootfs.ext4`). | ~180–260 MB. | ~500 MB–1.2 GB+ (exceeds current `512M` phone `rootfs.ext4`). |
| **Browser Availability** | `WebKitGTK 2.44.2` (`x86_64` + `aarch64`, sandbox + GStreamer + WebDriver). *No Chromium/Firefox ESR.* | `chromium` & `firefox-esr` (`x86_64` + `aarch64`, `musl`-patched). | Official `chromium` & `firefox-esr` (`amd64` + `arm64`, `glibc`, security backports). |
| **Custom Kernel `6.12.121` + Lenovo 83KF Firmware + `kain-init`** | **100% Native & Tested.** | Requires custom Alpine kernel packaging + initramfs rewrite. | Requires custom Debian `.deb` kernel/initramfs + `kain-init` integration. |

### Gate B Decision Prompt for User Confirmation
- **Recommended Choice:** **Stay on `Buildroot 2024.02.5`** (`Bootlin glibc`), enabling `WebKitGTK` sandboxing/multimedia/WebDriver, `PipeWire` GStreamer, `qpdf`/`poppler`/`libraw`/`ffmpeg`, and adding a lightweight `BR2_EXTERNAL` `hunspell` package (`build/packages/hunspell/`). This preserves 100% of existing kernel 6.12.121, Lenovo 83KF firmware, `kain-init`, `kain-compositor`, and `x86_64`/`aarch64` QEMU pipelines at minimal cost.
- **Alternative (Only if User Explicitly Overrides at Gate B):** Switch base distribution to **Debian (`bookworm` or `trixie`, `amd64` + `arm64`)** if binary `chromium` / Chrome Web Store extensions / Widevine L3 CDM / `apt` security backports are considered mandatory over Buildroot's compact footprint and existing build cache. (Alpine is **not** recommended over Debian due to `musl` incompatibilities with Widevine/proprietary blobs and browser patching.)
- **Action Rule:** Per **Human Approval Gate B**, **do not switch base distributions** without explicit user confirmation; if Buildroot `2024.02.5` is confirmed (or continuing on the default baseline per `SPEC.md`), M5–M7 proceed immediately on Buildroot `2024.02.5`.
