# KAIN_OS "Reality Reset" — Deep Technical & Licensing Research (`docs/RESEARCH.md`)

**Date:** `2026-12-17`
**Scope:** Milestone M2 empirical & literature research across browser engines, office/PDF engines, local file indexers, Playwright automation protocols, UI frameworks, base Linux distributions (`Buildroot 2024.02.5` vs `Alpine` vs `Debian`), browser security update pipelines, and HEIC/RAW licensing.
**Local Verification Basis (`VERIFIED-ON-HOST`):** Package availability and versions inside `~/kain-build/buildroot-2024.02.5/package/` and `~/kain-build/br-output/{desktop,phone}/` were inspected directly in WSL2 `Ubuntu-24.04` on `2026-12-17`; host tools (`msedge.exe`, `EdgeWebView2 159.0.4402.55`, `playwright` Python, `rustc 1.100.1`, `QEMU 11.1.0`) were verified on Windows 11.

---

## 1. Browser Engines (Wayland `x86_64`/`aarch64`, Codecs, DRM, Extensions, Touch)

| Engine | Wayland Native (`x86_64` & `aarch64`) | YouTube VP9 / AV1 / H.264 & VA-API | Widevine DRM (`L3` / `L1`) | WebExtensions (`manifest.json`) | Touch Scroll & Pinch-Zoom | Buildroot `2024.02.5` Status (`VERIFIED-ON-HOST`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`Chromium` / `ungoogled-chromium`** | Yes via Ozone Wayland (`--ozone-platform=wayland`, `xdg-toplevel` + DMA-BUF). | Native FFmpeg/libvpx/dav1d + VA-API / V4L2 stateless hardware decode. | **L3** (`libwidevinecdm.so`, software CDM, capped ~720p–1080p on Linux; `ungoogled-chromium` strips auto-fetch so manual binary placement is required). **L1** requires OEM hardware TEE/CDM (unavailable on generic Linux). | Full MV3 (and legacy MV2 enterprise policy); massive extension ecosystem. | Native Ozone Wayland touch & smooth pinch-zoom. | **MISSING** in `package/`. Cross-building requires GN/Ninja + Depot Tools + >100 GB workspace & 32+ GB RAM. |
| **`Firefox ESR`** | Yes, native Wayland GTK3 backend (`MOZ_ENABLE_WAYLAND=1`). | Native FFmpeg/libvpx/dav1d + VA-API (`media.ffmpeg.vaapi.enabled`). | **L3** via Gecko GMP (`gmp-widevinecdm` auto-downloaded on standard Linux `x86_64`/`aarch64`). **L1** unavailable on standard Linux. | Full WebExtensions (MV2 & MV3); strong content-blocking API (`webRequestBlocking`). | Native Wayland APZ kinetic touch scroll & pinch-zoom. | **MISSING** in `package/`. Cross-building requires Mach/Rust/Clang/Node. |
| **`QtWebEngine`** | Yes via `qtwayland` (`qt6wayland` / `qt5wayland`). | Chromium Blink + FFmpeg/VA-API under Qt Multimedia/Chromium flags. | Same as Chromium (`libwidevinecdm.so` L3 only if compiled with proprietary codecs + external CDM). | None natively (C++/QML embedder hooks only; no Chrome Web Store). | QtQuick/Chromium touch & pinch-zoom via `qtwayland`. | **MISSING** in `package/` (`qt6` only ships `qt6base`, `qt6core5compat`, `qt6serialbus`, `qt6serialport`, `qt6svg`). |
| **`CEF` (Chromium Embedded Framework)** | Yes via Chromium Ozone Wayland (`--ozone-platform=wayland`). | Same as Chromium (must compile with `proprietary_codecs=true` for H.264/AAC). | L3 only if proprietary codecs + `libwidevinecdm.so` supplied; L1 unavailable. | Partial (`--enable-chrome-runtime` / Alloy runtime limits). | Ozone Wayland touch/pinch-zoom. | **MISSING** in `package/`. Heavy external tarball / Chromium build coupling. |
| **`WebKitGTK` (`2.44.2`) / `WPE WebKit` (`2.44.2`)** | **Yes** (`-DENABLE_WAYLAND_TARGET=ON` via `libgtk3` Wayland or WPE FDO/libwpe DMA-BUF). | **GStreamer `1.22.9`**: `gst1-plugins-good` (`vpx` VP8/VP9, `isomp4`, `matroska`), `gst1-libav` (FFmpeg `4.4.4` H.264/AAC), `dav1d` + `gst1-plugins-bad` (`hls`, `dash`, `opus`), `gst1-vaapi` (`libva` + `libva-intel-driver`), `pipewire` (`pipewiresink`). | **Not supported out-of-the-box.** Upstream WebKitGTK does not ship Google Widevine CDM (`L1` or `L3`); OpenCDM targets ClearKey/OEM-integrated PlayReady only. | **Partial / Embedder-led:** Native `WebKitUserContentFilterStore` (declarative JSON content/ad/tracker blocking) + `WebKitUserContentManager` userscripts + `WebKitWebExtension` C-API. Full Chrome/Firefox `manifest.json` store parity requires an Epiphany-style JS/API shim. | Native GTK3 Wayland `wl_touch` kinetic scroll & pinch-zoom gestures. | **EXISTS (`2.44.2`)** in `package/webkitgtk` & `package/wpewebkit`. Already built in `br-output/desktop`. Note: `webkitgtk.mk` sets `-DENABLE_WEB_RTC=OFF` and `-DENABLE_GEOLOCATION=OFF` by default unless patched. |

**Citations (Verified `2026-12-17`):**
- WebKitGTK Releases & Architecture: <https://www.webkitgtk.org/releases/>
- WPE WebKit Documentation: <https://wpewebkit.org/>
- GStreamer VA-API / WebKitGTK Media Pipeline: <https://gstreamer.freedesktop.org/documentation/vaapi/>
- ungoogled-chromium Design & Widevine Notes: <https://github.com/ungoogled-chromium/ungoogled-chromium>
- Mozilla Firefox Wayland / DRM Docs: <https://support.mozilla.org/en-US/kb/enable-drm>
- Chromium Widevine CDM Overview: <https://www.chromium.org/developers/design-documents/widevine/>

---

## 2. Office Document Engines (`LibreOfficeKit` vs `ONLYOFFICE` vs Rust Lightweight Parsers)

| Engine / Crate | License | Disk & RAM Footprint | Fidelity & Editing Capability | Buildroot `2024.02.5` & Rust Fit |
| :--- | :--- | :--- | :--- | :--- |
| **`LibreOfficeKit` (`lok::Office`)** | **MPL-2.0** (weak file-level copyleft; link-friendly). | **Heavy:** ~400–700+ MB installed suite; **150–300+ MB** baseline idle RAM + 50–200+ MB per concurrent document; single-process threading limits require worker process pooling. | Highest desktop layout fidelity across `.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, legacy `.doc`/`.xls`/`.ppt`. | **MISSING** in `package/` (`libreoffice` not packaged). Cross-compiling full LibreOffice inside Buildroot for `x86_64` + `aarch64` is multi-hour and bloats rootfs past `512 MB` phone targets. |
| **`ONLYOFFICE Document Builder`** | **AGPL-3.0** (strong network/distribution copyleft unless commercial OEM license purchased from Ascensio). | **Light–Moderate:** ~50–100 MB baseline RAM (`doctrenderer` / `x2t` SDK), smaller than full LibreOffice UI. | Strong OOXML (`.docx`, `.xlsx`, `.pptx`) node-tree editing & conversion via JS scripting (`CDocBuilder`). | **MISSING** in `package/`. AGPL-3.0 imposes strict source-disclosure requirements across linked/networked components; prebuilt binaries target `x86_64` glibc primarily. |
| **Rust Native Parsers (`calamine` + `docx-rs` + `pulldown-cmark` + `csv` + `zip`)** | **MIT** (all listed crates). | **Tiny:** <5 MB binary contribution; <20 MB RAM per open document; zero C++ runtime daemons. | Fast native read/parse for `.xlsx`/`.xls`/`.ods` (`calamine`), `.docx` read + structured paragraph/table edit (`docx-rs`), `.md`/`.txt`/code (`pulldown-cmark`), `.csv`, `.pptx`/`.epub` XML/ZIP inspection. Complex floating shapes/charts/macros have structural approximation limits (must show honest fidelity banner). | **Zero Buildroot C++ deps.** Compiles statically via Cargo for both `x86_64` and `aarch64`. Optional runtime detection can shell out to LibreOffice if installed later. |

**Citations (Verified `2026-12-17`):**
- LibreOfficeKit Architecture & MPL-2.0: <https://wiki.documentfoundation.org/Development/LibreOfficeKit>
- ONLYOFFICE Document Builder & AGPL-3.0 License: <https://github.com/ONLYOFFICE/DocumentBuilder>
- `calamine` Crate (MIT): <https://crates.io/crates/calamine>
- `docx-rs` Crate (MIT): <https://crates.io/crates/docx-rs>
- `pulldown-cmark` Crate (MIT): <https://crates.io/crates/pulldown-cmark>

---

## 3. PDF Engines (`PDFium` vs `MuPDF` vs `Poppler` vs `PDF.js`)

| Engine | License | Rendering Speed & Fidelity | Annotations / Merge / Split / Forms | Buildroot `2024.02.5` Status (`VERIFIED-ON-HOST`) |
| :--- | :--- | :--- | :--- | :--- |
| **`PDFium`** | **Apache-2.0 / BSD** (permissive). | **Top-tier** Skia rasterization; matches Chromium/Acrobat text & transparency fidelity. | Full forms, annotations, page manipulation via C/Rust (`pdfium-render` dynamic load). | **MISSING** in `package/`. Standalone cross-build requires GN/Ninja or third-party `pdfium-binaries` prebuilt `.so` per arch. |
| **`MuPDF`** (`1.22.0`) | **AGPL-3.0+** (or Artifex commercial license). | **Fastest** raw rasterizer (C Fitz engine); very compact. | Annotations, forms, redaction, `mutool` merge/split. | **EXISTS (`1.22.0`)** in `package/mupdf`, **but AGPL-3.0+** imposes strong copyleft unless proprietary exemption/commercial license is obtained. |
| **`Poppler`** (`22.12.0`) | **GPL-2.0+** (copyleft). | Good Cairo/Splash rendering; slower on heavy transparency masks. | Text extraction (`pdftotext`), rasterization (`pdftoppm`), form metadata; pairs cleanly with **`qpdf` (`10.5.0`, Apache-2.0 or Artistic-2.0)** for lossless merge/split/rotate/compress. | **BOTH EXIST** (`poppler 22.12.0`, `qpdf 10.5.0`) in `package/`. Running `qpdf` / `pdftotext` as subprocess helpers or permissive `PDF.js` avoids GPL linking viral issues in MIT/Apache apps. |
| **`PDF.js`** | **Apache-2.0** (permissive). | Good HTML5 Canvas + text-layer selection inside WebKitGTK/Chromium; memory spikes only on >500-page un-streamed PDFs unless lazy page virtualization is used. | Native viewer, text selection, search, zoom, print, form/annotation overlay in DOM; paired with **`qpdf` (`10.5.0`, Apache-2.0)** CLI/FFI in `kain-files-core` for lossless merge/split/rotate/compress/metadata scrub. | **Zero Buildroot C++ packages needed** (bundled static JS/WASM asset in `kain-files`). |

**Citations (Verified `2026-12-17`):**
- PDFium Source & License: <https://pdfium.googlesource.com/pdfium/>
- MuPDF License (AGPL-3.0 / Commercial): <https://mupdf.com/licensing.html>
- Poppler Project: <https://poppler.freedesktop.org/>
- QPDF (Apache-2.0): <https://github.com/qpdf/qpdf>
- Mozilla PDF.js (Apache-2.0): <https://mozilla.github.io/pdf.js/>

---

## 4. Local File Indexers (`Tantivy` vs `SQLite FTS5` vs `Recoll` / `Baloo`)

| Indexer | Language & License | Peak Indexing RAM (100k files) | Runtime / Idle RAM | Rust & Metadata Integration |
| :--- | :--- | :--- | :--- | :--- |
| **`SQLite FTS5`** (`rusqlite` + `sqlite 3.44.2`) | C / **Public Domain** (`rusqlite`: MIT). | **Low (~50–150 MB)** when batched in 1k–5k row transactions. | **Minimal (<20–40 MB)**; single `.db` file. | **Native SQL joins:** combines full-text search with tags, EXIF date/camera, size, checksums, favorites, and 30-day Trash in one transactional ACID store (`WAL` mode). `sqlite 3.44.2` already exists in Buildroot `2024.02.5`. |
| **`Tantivy`** | **Rust** / **MIT**. | **Low–Moderate (~100–300 MB)**, hard-capped via `IndexWriter::with_num_threads` heap budget (e.g. 50 MB). | **Very Low** (`mmap` segments managed by OS page cache). | **Sub-millisecond** Lucene-grade BM25 full-text & fuzzy/prefix queries directly in Rust (`cargo` crate; zero C++ Buildroot packages). |
| **`Recoll`** (Xapian) | C++ / GPL-2.0+. | **High (~500 MB–2 GB+)** depending on `idxflushmb`. | ~100–250 MB. | Heavy desktop daemon + external Python/C++ filter scripts; poor embedded Rust fit. |
| **`Baloo`** (LMDB) | C++ / LGPL-2.1+. | ~150–400 MB. | ~30–80 MB. | Tightly coupled to KDE Frameworks (`KF6`/`KFileMetaData`); unsuitable for Buildroot. |

**Citations (Verified `2026-12-17`):**
- SQLite FTS5 Extension: <https://sqlite.org/fts5.html>
- Tantivy Rust Search Engine: <https://docs.rs/tantivy/latest/tantivy/>
- `rusqlite` Crate: <https://github.com/rusqlite/rusqlite>
- Recoll / Xapian Memory Behavior: <https://www.recoll.org/usermanual/usermanual.html>

---

## 5. Playwright Automation Protocols (`Electron`, `CDP Attach`, `WebView2`, `WebKitGTK WebDriver`)

| Target Stack | Protocol | Playwright Python Support (`sync_api`) | Key Verification Findings (`2026-12-17`) |
| :--- | :--- | :--- | :--- |
| **Chromium / Microsoft Edge** | **CDP** (`--remote-debugging-port` / launch) | **First-class:** `p.chromium.launch(executable_path=...)` or `p.chromium.connect_over_cdp("http://127.0.0.1:9222")`. | Verified on Windows 11 host (`msedge.exe` launches cleanly under `playwright.sync_api`). Full DOM geometry (`getBoundingClientRect`), keyboard, touch emulation, network interception, media `video.currentTime` checks. |
| **Edge WebView2** (Windows) | **CDP** (`WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9222`) | **Supported via `connect_over_cdp()`** because WebView2 wraps Edge/Chromium. | Useful for Windows-only host preview (`boot/preview_win.py`), not available inside Linux/Buildroot OS images. |
| **Electron** | **CDP + Node IPC** | **First-class:** `_electron.launch()`. | Heavy (~150–300+ MB RAM, ~100+ MB disk); unavailable in Buildroot `2024.02.5`. |
| **Playwright WebKit** (Host) vs **`WebKitGTK` (`2.44.2`)** (OS Target) | Playwright internal WebKit IPC vs **W3C WebDriver** (`/usr/bin/WebKitWebDriver`) | **`connect_over_cdp()` is NOT supported for WebKit** (CDP is Chromium-only). Host tests use `p.webkit.launch()` or `p.chromium`; target `WebKitGTK` binary is automated via **`WebKitWebDriver`** (W3C WebDriver / Selenium 4) + in-app `GtkAllocation` telemetry. | Critical constraint: Playwright cannot attach over CDP to a running `WebKitGTK` GTK3 binary. Therefore, web/SPA UIs (`KAIN Files`, `KAIN Web` HTML pages) are tested directly with Playwright on host, AND the shipping `WebKitGTK` OS binary is verified inside QEMU via `WebKitWebDriver` (`BR2_PACKAGE_WEBKITGTK_WEBDRIVER=y`) + GTK layout/screenshot evidence. |

**Citations (Verified `2026-12-17`):**
- Playwright Python `connect_over_cdp`: <https://playwright.dev/python/docs/api/class-browsertype#browser-type-connect-over-cdp>
- Playwright WebView2 Remote Debugging: <https://learn.microsoft.com/en-us/microsoft-edge/webview2/how-to/debug-devtools>
- WebKitGTK WebDriver Support (`2.44` / `2.46`): <https://webkitgtk.org/2024/09/17/webkitgtk2.46.0-released.html>

---

## 6. UI Frameworks (`Tauri v2` vs `Electron` vs `Qt6/QML` vs `Slint` vs `Flutter Desktop`)

| Framework | Idle RAM | Binary / Image Footprint | Wayland Support | Playwright / CDP Testability | Buildroot `2024.02.5` Availability (`VERIFIED-ON-HOST`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`Slint` (`1.19.1` Rust)** | **~17–18 MB** (`VERIFIED-ON-VM` in `UI_TOOLKIT_DECISION.md`) | **~15 MB** multicall ELF (`~6 MB` SquashFS for 10+ applets) | **Native** (`winit-wayland`, `femtovg` GLES + `softbuffer` fallback) | **None** (native vector/software canvas; no DOM/CDP). | **Zero BR C++ deps** (Rust cross-compile against sysroot). Ideal for `kain-shell` & native utilities (`Settings`, `Terminal`, `Phone`, etc.). |
| **`Tauri v2`** | ~30–50 MB (uses system `WebKitGTK`) | ~3–15 MB app + `WebKitGTK` | Via `WebKitGTK` (`GDK_BACKEND=wayland`) | Web frontend testable via Vite/HTTP in Playwright; Tauri Rust IPC (`__TAURI_INTERNALS__`) is unavailable outside Tauri binary without an HTTP fallback bridge, and `WebKitGTK` lacks CDP on Linux. | `webkitgtk 2.44.2` & `libgtk3` exist, but Tauri CLI/Node build + `webkit2gtk-rs` sys-crate `aarch64` sysroot cross-build adds significant toolchain friction. |
| **`Electron`** | ~150–300+ MB | ~100–150+ MB per app | Via Chromium Ozone flags | **First-class** (`_electron` / CDP). | **MISSING** (no Chromium/Electron in Buildroot `2024.02.5`). Disqualified for 512 MB phone target. |
| **`Qt6 / QML`** | ~40–80 MB | ~180–350 MB runtime | **Tier 1** (`qt6wayland`) | **None** (no DOM/CDP; requires Squish/QTest). | **MISSING** (`qt6declarative`, `qt6wayland`, `qt6webengine` do not exist in Buildroot `2024.02.5`). |
| **`Flutter Desktop`** | ~50–90 MB (Dart VM + Skia/Impeller) | ~30–80 MB | Via GTK/GLFW layer | **None** (renders to canvas; no DOM/CDP). | **MISSING** (no Dart/Flutter engine package in Buildroot `2024.02.5`). |
| **Loopback Rust HTTP/WS + Single-SPA Web UI hosted in `WebKitGTK` (`libgtk3` Wayland)** | **~35–60 MB** (reuses OS `WebKitGTK` already needed by `KAIN Web`) | **~3–5 MB** Rust server/launcher + static HTML/JS/CSS | **Native** (`GDK_BACKEND=wayland`, `WEBKIT_DISABLE_DMABUF_RENDERER` fallback on VM) | **100% Native Playwright (`msedge`/Chromium/WebKit)** against the exact same HTTP-served UI & Rust core, **zero duplicate UI code**. | **100% PRESENT** (`webkitgtk 2.44.2` + `libgtk3` + `gstreamer1` + `sqlite`). |

**Citations (Verified `2026-12-17`):**
- Slint Toolkit: <https://slint.dev/>
- Tauri v2 Architecture: <https://v2.tauri.app/concept/architecture/>
- Electron Architecture: <https://www.electronjs.org/docs/latest/tutorial/process-model>

---

## 7. Base Distributions (`Buildroot 2024.02.5` vs `Alpine Linux` vs `Debian`)

| Dimension | `Buildroot 2024.02.5` (Current Baseline) | `Alpine Linux` (`apk`, `musl`) | `Debian` (`bookworm` / `trixie`, `apt`, `glibc`) |
| :--- | :--- | :--- | :--- |
| **`x86_64` & `aarch64` Browsers** | `webkitgtk 2.44.2` & `wpewebkit 2.44.2` built-in. **No** `chromium` or `firefox`. | `chromium` and `firefox-esr` in `community` repo for `x86_64` + `aarch64` (`musl`-patched). | Official `chromium` and `firefox-esr` packages in `main` for `amd64` + `arm64` (`glibc` native). |
| **C Library & Compatibility** | **Bootlin `glibc` stable** (configured on both `x86_64` and `aarch64` defconfigs). | **`musl` libc** — requires patches for Chromium/Firefox; breaks prebuilt `glibc` binaries (`libwidevinecdm.so`, proprietary drivers). | **`glibc` standard** — zero compatibility friction for browsers, DRM blobs, and desktop software. |
| **Image Size & Boot Speed** | **Smallest & fastest:** `208 MB` zstd SquashFS desktop (`666 MB` uncompressed tar); `229 MB` tar phone; boots directly into custom Rust `kain-init` PID 1. | Small–Medium (~150–250 MB with browser); OpenRC init. | Largest (~400 MB–1.2 GB+ with desktop browser + `apt`/`dpkg`/`systemd`). |
| **Security Backports** | **Manual:** Maintainer bumps `BR2_PACKAGE_*` versions or adds `BR2_GLOBAL_PATCH_DIR` patches and ships A/B image via `kain-update`. | Rolling per-branch updates in `community`/`main`; occasional lag on desktop browser zero-days vs Debian. | **Gold-standard Security Team** backporting CVEs to `firefox-esr` and `chromium` via `apt` (`security.debian.org`). |
| **Switching Cost for KAIN_OS** | **$0** — already extracted (`dl/` cached 150+ tarballs), `desktop` (`x86_64`) & `phone` (`aarch64`) already build and boot in QEMU with `kain-init`, `kain-compositor`, `kain-sandbox`, `kain-portal`, and Lenovo 83KF firmware. | **High (3–5+ days):** breaks `kain-init`/initramfs integration, requires `musl` port of `aarch64` binaries & desktop services, loses `glibc` binary compatibility. | **High (3–5+ days):** requires replacing Buildroot rootfs pipeline with `mmdebstrap`/live-build, adapting `kain-init` vs `systemd`, rewriting `build_baremetal_linux_usb.sh` and `post-build.sh`, and expanding `512 MB` phone images. |

**Citations (Verified `2026-12-17`):**
- Buildroot Manual: <https://buildroot.org/downloads/manual/manual.html>
- Alpine Linux Packages (`chromium`, `firefox-esr`): <https://pkgs.alpinelinux.org/packages?name=chromium> & <https://pkgs.alpinelinux.org/packages?name=firefox-esr>
- Debian Bookworm Packages (`chromium`, `firefox-esr`): <https://packages.debian.org/bookworm/chromium> & <https://packages.debian.org/bookworm/firefox-esr>

---

## 8. Browser Security Update Pipelines & CVE Tracking

- **WebKitGTK Security Advisories (WSA):** Official advisories (`WSA-YYYY-XXXX`) published at <https://webkitgtk.org/security.html> and <https://wpewebkit.org/security/> mapping Safari/WebKit CVEs to exact `webkitgtk` point releases (e.g., `2.44.x`, `2.46.x`, `2.48.x`).
- **Mozilla Foundation Security Advisories (MFSA):** <https://www.mozilla.org/en-US/security/advisories/> (tracks Firefox ESR point-release CVEs).
- **Chromium Releases Blog:** <https://chromereleases.googleblog.com/> (~4-week milestone cadence + out-of-band zero-day patches for `In the Wild` exploits).
- **Automated Vulnerability Feeds:**
  - **OSV (<https://osv.dev/>):** Machine-readable JSON advisories mapped to git commits/package versions (low false-positive rate).
  - **NVD (<https://nvd.nist.gov/>):** CPE + CVSS v3.1/v4.0 database (`cpe:2.3:a:webkitgtk:webkitgtk:...`; Buildroot `webkitgtk.mk` sets `WEBKITGTK_CPE_ID_VENDOR = webkitgtk` for `make pkg-stats`!).
  - **Buildroot `pkg-stats` + `cve-bin-tool`:** Built-in Buildroot `make pkg-stats` generates an HTML/JSON SBOM + CVE report directly from `WEBKITGTK_CPE_ID_VENDOR` and `package/*/*.mk` versions without external runtime agents.

---

## 9. HEIC & Camera RAW Licensing / Patent Status

| Format & Library | Software License | Patent Encumbrance & Distribution Risk | KAIN_OS Policy |
| :--- | :--- | :--- | :--- |
| **`libheif` (`1.17.6` in Buildroot) + HEVC / `x265`** | `libheif`: **LGPL-3.0+**; `x265` (encoder): **GPL-2.0+ / Commercial**; `libde265`: LGPL-3.0+. | **High patent encumbrance for HEVC (H.265):** Governed by multiple patent pools (Access Advance / HEVC Advance, MPEG LA / Via LA, Velos Media) + independent SEP holders. While AVIF decoding via `libheif` + `dav1d` (BSD-2-Clause, Alliance for Open Media royalty-free patent license) is **patent-unencumbered**, shipping HEVC/HEIC decode/encode binaries in commercial products carries patent-pool royalty exposure. | Ship **`AVIF` via `dav1d`** cleanly out-of-the-box; keep **HEIC/HEVC** disabled or isolated behind an explicit compile flag / documented patent notice (`KAIN_ENABLE_HEVC=0` default unless user/OEM supplies licensed codec or runs on host). |
| **`libraw` (`0.21.2` in Buildroot)** | Dual-licensed: **LGPL-2.1 OR CDDL-1.0**. | **Zero patent pools:** Decodes camera sensor RAW formats (`.CR2`, `.CR3`, `.NEF`, `.ARW`, `.RAF`, `.DNG`) via reverse-engineered format parsers derived from `dcraw`; shipped in main repos of Debian, Fedora, Arch, and Buildroot. | **Safe to enable directly** (`BR2_PACKAGE_LIBRAW=y`) in `KAIN Files` / Photos for RAW thumbnailing and non-destructive viewing. |

**Citations (Verified `2026-12-17`):**
- `libheif` Repository & License (`LGPL-3.0`): <https://github.com/strukturag/libheif>
- `x265` Licensing (`GPL-2.0` / Commercial): <https://x265.readthedocs.io/en/master/>
- `libraw` Dual License (`LGPL-2.1` / `CDDL-1.0`): <https://www.libraw.org/about>
- Alliance for Open Media AV1 Royalty-Free License: <https://aomedia.org/license/>

## 2026-12-21 · Removable media

[PinePhone boot priority](https://pine64.org/documentation/PinePhone/Installation/Boot_priority/) and [original PineTab](https://pine64.org/documentation/PineTab/_full/) document microSD startup. The original PinePhone cannot start from a live USB stick. [U-Boot sunxi](https://docs.u-boot.org/en/latest/board/allwinner/sunxi.html) specifies sector 16 for the combined SPL image with MBR. [Debian arm64](https://packages.debian.org/trixie/arm64/u-boot-sunxi/download) published the matching SHA-256 for 2025.01-3+deb13u1. The package contains both board binaries. [Kernel releases](https://cdn.kernel.org/releases.html) and [Buildroot releases](https://www.buildroot.org/download.html) are the upstream maintenance references. The local 6.6.37 and 2024.02.5 builds need a patch review before distribution.
