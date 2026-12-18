# KAIN_OS Browser Engine & Verification Decision (`docs/BROWSER_DECISION.md`)

**Date:** `2026-12-17`
**Status:** Proposed for **Human Approval Gate B** (Milestone M2)
**Branding Rule:** **Zero trademarked browser branding** inside KAIN Web UI, window titles, or user-facing strings (brand strictly as **KAIN Web**; technical engine identifiers appear only in engineering docs and diagnostics).

---

## 1. Browser Engine Evaluation (Buildroot `2024.02.5` + `x86_64` & `aarch64`)

| Engine | Wayland (`x86_64` & `aarch64`) | Media (YouTube VP9/AV1/H.264 & VA-API) | Sandbox & Isolation | Extensions & Blocking | Touch & Pinch-Zoom | Buildroot `2024.02.5` Feasibility (`VERIFIED-ON-HOST`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`Chromium` / `ungoogled-chromium`** | Ozone Wayland (`x86_64` + `aarch64`) | Native FFmpeg/libvpx/dav1d + VA-API | Multi-process + Linux namespaces/seccomp | Full MV3 WebExtensions | Excellent | **MISSING** in BR `2024.02.5`. Cross-compiling requires GN/Ninja/Depot Tools + >100 GB workspace + 32+ GB RAM; practical only if switching to Debian at Gate B. |
| **`Firefox ESR`** | Native GTK3 Wayland (`x86_64` + `aarch64`) | Native FFmpeg/libvpx/dav1d + VA-API | Multi-process content + seccomp | Full MV2/MV3 WebExtensions | Excellent (APZ) | **MISSING** in BR `2024.02.5`. Cross-compiling Mach/Rust/Clang/Node in Buildroot is multi-day churn. |
| **`QtWebEngine`** | `qtwayland` | Chromium Blink/FFmpeg | Chromium sandbox | Embedder C++/QML only | Good | **MISSING** in BR `2024.02.5` (`qt6declarative`, `qt6wayland`, `qt6webengine` do not exist). |
| **`CEF`** | Ozone Wayland | Chromium/FFmpeg | Chromium sandbox | Partial / Alloy limits | Good | **MISSING** in BR `2024.02.5`; heavy external tarball + Chromium rebuilds. |
| **`WebKitGTK` (`2.44.2`)** **(CHOSEN)** | **Native GTK3 Wayland (`x86_64` & `aarch64`)** | **GStreamer `1.22.9`** (`gst1-plugins-good` VPX, `gst1-libav`/FFmpeg H.264/AAC, `dav1d` AV1, `gst1-vaapi` Intel/AMD HW decode) + `pipewire` | **`bubblewrap` (`0.8.0`) + `xdg-dbus-proxy` + `libseccomp`** (`BR2_PACKAGE_WEBKITGTK_SANDBOX=y`) | Native **`WebKitUserContentFilterStore`** (declarative ad/tracker blocking) + `WebKitUserContentManager` userscripts; documented non-parity with Chrome Web Store MV3 zips | Native GTK3 Wayland `wl_touch` kinetic scroll & pinch-zoom | **EXISTS (`2.44.2`)** in `package/webkitgtk` and is **already built** in `br-output/desktop`. Cleanest fit for both `x86_64` laptop/TV and `aarch64` phone/tablet (`512 MB` budget). |
| **`WPE WebKit` (`2.44.2`)** | WPE FDO Wayland | Same GStreamer `1.22.9` pipeline | Same `bwrap`/`seccomp` | Same WebKit core | Requires custom WPE input/chrome toolkit | **EXISTS (`2.44.2`)**, but lacks GTK3 widgets/accessibility/tabs already wired in `apps/web/kain_web.c`. |

### Decision: **`WebKitGTK 2.44.2` (`libgtk3` Wayland)** on `Buildroot 2024.02.5`
- Upgrades existing `apps/web/kain_web.c` (currently missing sandboxing, multimedia GStreamer flags in defconfig, PipeWire GStreamer plugin, dark `GtkNotebook` tab CSS, and real `GtkAllocation` layout telemetry) rather than rewriting the entire OS around Debian or spending weeks porting Chromium into Buildroot.

---

## 2. Resolution of Mandatory Engineering Requirements `(a)`–`(d)`

### `(a)` Playwright Automation Protocol for KAIN Web
Because **Playwright's `connect_over_cdp()` is strictly Chromium-only** (`docs/RESEARCH.md §5`) and does not attach to a running `WebKitGTK` GTK3 process, KAIN Web uses a **two-tier honest verification harness** (zero mocked outcomes):

1. **Tier 1 — Host Playwright Suite (`playwright.sync_api` via `msedge`/Chromium + Playwright `webkit` across `390x844`, `820x1180`, `1366x768`):**
   - Verifies KAIN Web's HTML/CSS/JS web surfaces (`about:kain`, new-tab/bookmarks/history/downloads/settings views, reader-mode transform, offline/live YouTube HTML5 `<video>` `video.currentTime` advancement, quality/captions/fullscreen toggles, tracker-blocking filter rules, PWA manifest + service-worker install flow, and DOM bounding-box layout constraints).
2. **Tier 2 — Target OS `kain-web` (`WebKitGTK 2.44.2` + `WebKitWebDriver`) Inside QEMU (`x86_64` & `aarch64`):**
   - Enable **`BR2_PACKAGE_WEBKITGTK_WEBDRIVER=y`** in all Buildroot defconfigs so `/usr/bin/WebKitWebDriver` is compiled natively alongside `WebKitGTK`.
   - `kain-web` exposes:
     - **Real GTK3 `GtkAllocation` geometry telemetry** (`emit_report()` walks the widget tree and measures actual child overlaps, clipped labels, and window containment — replacing the hardcoded `clips=0 overlaps=0`).
     - **`WebKitWebDriver` / Selenium-4 W3C WebDriver E2E** driving the real `kain-web` binary on Wayland inside QEMU for: 10-tab lifecycle & sleeping/crash recovery (`web-process-terminated` banner + reload), bookmark SQLite persistence across process restart, file download + SHA-256 checksum into `~/Downloads` (`kain-files`), `kain-portal` camera/mic permission grant/deny prompts (`permission-request` signal), DoH & HTTPS-first navigation, and Obsidian Neon dark chrome screenshots inspected via `read_file`.

---

### `(b)` Exact Buildroot `2024.02.5` Packages (`x86_64` & `aarch64`)
Verified directly against `~/kain-build/buildroot-2024.02.5/package/` on `2026-12-17`:

| Capability | Exact `Buildroot 2024.02.5` Symbol(s) | Verified Status | Target Profiles |
| :--- | :--- | :--- | :--- |
| **GTK3 Wayland + WebKitGTK** | `BR2_PACKAGE_LIBGTK3=y`, `BR2_PACKAGE_LIBGTK3_WAYLAND=y`, `BR2_PACKAGE_WEBKITGTK=y`, `BR2_PACKAGE_WEBKITGTK_HTTPS=y`, `BR2_PACKAGE_SHARED_MIME_INFO=y` | **EXISTS (`2.44.2`)** | Desktop, Tablet (`x86_64`/`aarch64`), Phone (`aarch64`) |
| **WebKitGTK Sandbox (Mandatory Fix)** | `BR2_PACKAGE_WEBKITGTK_SANDBOX=y` (selects `BR2_PACKAGE_BUBBLEWRAP=y`, `BR2_PACKAGE_XDG_DBUS_PROXY=y`, `BR2_PACKAGE_LIBSECCOMP=y`) | **EXISTS** (currently **OFF** in `desktop` `.config` — must enable!) | All graphical profiles |
| **WebKitGTK Multimedia + GStreamer** | `BR2_PACKAGE_WEBKITGTK_MULTIMEDIA=y`, `BR2_PACKAGE_WEBKITGTK_USE_GSTREAMER_GL=y`, `BR2_PACKAGE_GSTREAMER1=y`, `BR2_PACKAGE_GST1_PLUGINS_BASE=y`, `BR2_PACKAGE_GST1_PLUGINS_GOOD=y`, `BR2_PACKAGE_GST1_PLUGINS_GOOD_PLUGIN_VPX=y`, `BR2_PACKAGE_GST1_PLUGINS_BAD=y`, `BR2_PACKAGE_GST1_PLUGINS_BAD_PLUGIN_HLS=y`, `BR2_PACKAGE_GST1_PLUGINS_BAD_PLUGIN_DASH=y`, `BR2_PACKAGE_GST1_PLUGINS_BAD_PLUGIN_OPUS=y`, `BR2_PACKAGE_GST1_LIBAV=y`, `BR2_PACKAGE_DAV1D=y` | **EXISTS (`1.22.9`)** (currently **OFF** in `desktop` & `phone` — must enable!) | All graphical profiles |
| **Hardware Video Decode (`x86_64` VA-API)** | `BR2_PACKAGE_LIBVA=y`, `BR2_PACKAGE_LIBVA_INTEL_DRIVER=y`, `BR2_PACKAGE_GST1_VAAPI=y` | **EXISTS (`1.22.9`)** | `x86_64` Desktop / Tablet |
| **PipeWire Audio Output** | `BR2_PACKAGE_PIPEWIRE=y`, `BR2_PACKAGE_PIPEWIRE_GSTREAMER=y`, `BR2_PACKAGE_WIREPLUMBER=y` | **EXISTS (`0.3.81` / `0.4.8`)** (`PIPEWIRE_GSTREAMER` missing in `desktop` & missing entirely in `phone`/`tablet_arm64`) | All graphical profiles |
| **WebDriver Automation** | `BR2_PACKAGE_WEBKITGTK_WEBDRIVER=y` | **EXISTS** | All dev/test images (or test-overlay) |
| **Accessibility (`AT-SPI2`)** | `BR2_PACKAGE_AT_SPI2_CORE=y` | **EXISTS** | All graphical profiles |
| **Spellcheck (English + Tamil + Hindi)** | `BR2_PACKAGE_ENCHANT=y` (**EXISTS `2.3.3`**) + **`BR2_EXTERNAL` `hunspell`** (`build/packages/hunspell/`) + `en_US`, `ta_IN`, `hi_IN` `.dic`/`.aff` dictionaries in `/usr/share/hunspell/` | **`hunspell` MISSING in BR `2024.02.5`** (`enchant.mk` builds without backend unless `hunspell` is added via `BR2_EXTERNAL_KAIN_PATH`) | All graphical profiles |
| **Portals (`xdg-desktop-portal`)** | Custom `security/permissions/kain_portal.c` D-Bus `org.freedesktop.portal.Desktop` shim + `/usr/bin/kain-files --chooser` | **`xdg-desktop-portal` MISSING in BR `2024.02.5`** -> `kain-portal` implements the D-Bus portal natively | All graphical profiles |
| **WebRTC Note (`webkitgtk.mk` finding)** | Upstream BR `package/webkitgtk/webkitgtk.mk` line 25 hardcodes `-DENABLE_WEB_RTC=OFF`. Enabling WebRTC in M6/M7 requires `BR2_PACKAGE_GST1_PLUGINS_BAD_PLUGIN_WEBRTC=y`, `_DTLS=y`, `_SRTP=y` (`libnice` + `libsrtp` **exist** in BR `2024.02.5`) plus a `BR2_GLOBAL_PATCH_DIR` / `webkitgtk.mk` override toggling `-DENABLE_WEB_RTC=ON`. | Verified in `webkitgtk.mk` | Documented for M6/M7 |

> **Action Note for `aarch64` (`kain_phone_defconfig`, `kain_tablet_arm64_defconfig`):** Current `512M` `rootfs.ext4` size will need expansion (e.g. `1024M`–`1280M`) once `webkitgtk` + `gstreamer1` + `pipewire` are added to `aarch64` defconfigs.

---

### `(c)` Offline Local-Server HTML5 / HLS Media Fallback
Live `youtube.com` requests inside QEMU or CI runners frequently fail due to absent WAN routing, DNS filtering, or YouTube anti-bot challenges (`Sign in to confirm you're not a bot`). To guarantee reproducible, honest media verification:
1. **Primary Test (`LIVE-NETWORK`):** `tests/browser/` attempts real YouTube HTML5 playback and checks `video.currentTime > 1.0`, quality selector, captions toggle, and fullscreen transition.
2. **Documented Fallback (`OFFLINE-FALLBACK`):** If `youtube.com` is unreachable or returns a bot/consent gate, the test harness records the exact HTTP/network failure in `docs/BROWSER_TEST_RESULTS.md` (labeled `OFFLINE-FALLBACK`, never misrepresented as live YouTube) and launches a deterministic **local Python HTTP range-request server** (`127.0.0.1`) serving:
   - Real H.264/AAC `.mp4` and VP9/Opus `.webm` multi-bitrate fixtures (`360p` / `720p`)
   - Real segmented **HLS** (`.m3u8` master + media playlists + `.ts`/fMP4 segments) and **WebVTT** (`.vtt` English + Tamil + Hindi captions)
   - Exercises the exact same MSE/GStreamer/PipeWire/WebKitGTK video decoder, `video.currentTime` progression, quality switching, caption rendering, PiP, and fullscreen path.
3. **Rule Compliance:** Zero YouTube-ripping (`yt-dlp`, stream extractors, etc.) tools are shipped or invoked.

---

### `(d)` Browser Security Update Pipeline & Widevine DRM Limits

#### 1. Security Update Pipeline
- **Upstream Advisory Feeds Monitored:**
  - WebKitGTK Security Advisories (`WSA`): <https://webkitgtk.org/security.html>
  - NVD CPE feed (`cpe:2.3:a:webkitgtk:webkitgtk:2.44.2`) & OSV (<https://osv.dev/>)
  - Buildroot `make pkg-stats` (`WEBKITGTK_CPE_ID_VENDOR = webkitgtk` is already populated in `package/webkitgtk/webkitgtk.mk`) + offline `cve-bin-tool` / `SBOM.json` check in `make test-security` (T6).
- **Patch & Rebuild Cadence:**
  - **Critical / Actively Exploited CVEs:** Bump `WEBKITGTK_VERSION` (or apply targeted upstream WebKit cherry-pick patch under `build/patches/webkitgtk/`) and rebuild `x86_64` + `aarch64` A/B images within **<= 72 hours** of WSA disclosure.
  - **Routine Point Releases:** Monthly rebase onto the latest upstream `webkitgtk` `2.44.x` / `2.46.x` / `2.48.x` security release, verified by `make test-browser` + `make test-security` and delivered via `kain-update` A/B slot swap.

#### 2. Documented Widevine DRM Limits
- **Unsupported on Buildroot `WebKitGTK 2.44.2`:** Google's proprietary `libwidevinecdm.so` targets Chromium/Firefox CDM interfaces and requires non-free Google binary licensing. Upstream `WebKitGTK` does not include Widevine **L3** (software CDM, capped ~720p–1080p) or **L1** (hardware TEE).
- **Supported Media:** Unencrypted HTML5 `<video>`/`<audio>`, Media Source Extensions (MSE), HLS, DASH, WebM/VP9, AV1 (`dav1d`), H.264/AAC (`gst1-libav`/`gst1-vaapi`), and W3C ClearKey EME.
- **User Transparency:** `about:kain` and `KAIN Web` Settings -> Media/DRM state clearly that proprietary Widevine DRM streams (e.g., Netflix/Prime/Disney+ DRM) are unsupported in v1 on Buildroot/WebKitGTK (and would require a Gate B switch to Debian + Chromium/Firefox ESR for L3 software CDM, while L1 remains hardware-OEM-only).
