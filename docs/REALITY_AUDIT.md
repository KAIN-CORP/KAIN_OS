# KAIN_OS Reality Audit (`REALITY_AUDIT.md`)

> **Date:** 2026-12-17  
> **Branch:** `reality-reset`  
> **Rule:** Every visible label, number, badge, and icon in both frozen Windows Tk prototypes (`legacy/`) and active QEMU Wayland/Slint/GTK3/framebuffer builds is audited against its actual code data source and assigned a strict verdict:
> - **`REAL`** — backed by live kernel/OS telemetry, hardware probe, filesystem/PTY/socket/HTTP response, or monotonic/realtime clock.
> - **`STORED`** — backed by durable local disk storage (`SQLite`, TSV/config/notes files).
> - **`FAKE`** — hardcoded literal, fabricated fallback row, unmeasured `0` report, synthetic placeholder number, or misleading capture.
>
> Verification tags follow R1 Rule 2: `VERIFIED-ON-VM`, `VERIFIED-ON-HOST`, `VERIFIED-ON-HARDWARE`, or `UNVERIFIED`.

---

## 1. Visual & Runtime Ground Truth Summary

- **Legacy Windows Tk Builds (`legacy/simulator/`):** Frozen from `tools/simulator/` into `legacy/simulator/` (Approval Gate A; zero deletions). Mix real host Windows queries (`HardwareProbe`, `DeviceDetector`, `SettingsStore` SQLite, local disk) with simulated phone/SMS/launcher chrome and static placeholder cards (`KAIN <Title> / Ed25519 Signed Sandboxed App (.kaip)`).
- **Current Linux Wayland/Slint/GTK3/Splash Builds (QEMU `x86_64` & `aarch64`):**
  - Core apps read real Linux interfaces (`/proc`, `/sys`, `statvfs`, `/dev/ptmx`, `/dev/video*`, `CLOCK_REALTIME`, `WebKitGTK 2.44.2`), **except** for critical `FAKE` / broken items uncovered in this audit:
    1. **Hardcoded `clips=0 overlaps=0`** in `apps/slint/crates/kain-apps/src/main.rs:33-36`, `shell.rs:268`, and `apps/web/kain_web.c:146-152` without measuring any widget bounds.
    2. **Hardcoded PIN `"1234"` fallback** in `apps/slint/crates/kain-apps/src/shell.rs:234` when `/run/kain/auth.sock` is absent.
    3. **Fabricated default portal grants** in `apps/slint/crates/kain-apps/src/universal.rs:35-51` (`camera`, `files`, `network` = `ALLOW`) if `kain-portal --list` fails/returns empty, plus static 6-item `catalog_packages()` in `universal.rs:160-169`, plus hardcoded `"kain-os-default-luks2-key"` in `universal.rs:571`.
    4. **Hardcoded placeholder phone string** `"+1-555-KAIN (Local Store)"` in `apps/slint/crates/kain-apps/ui/messages.slint` (`slint_kain-messages_1366x768.png`), and volatile `/tmp/kain-messages.tsv` / `/tmp/kain-notes` fallback when `/var/lib/kain` is unwritable.
    5. **Raw developer debug string** (`battery_present=0 | battery_pct=-1 | charging=0 | backlight_present=0 | backlight_dev= | backlight_pct=-1 | cpu_temp_c=42.5`) rendered verbatim in `kain-settings` (`images/screenshots/kain_app_settings_qemu.png`).
    6. **Severe layout & theming defects** verified in screenshots:
       - `images/screenshots/kain_tablet_aarch64_820x1180_qemu.png`: top-bar `SLATE` and `TV` pills overlap the green `"wlroots DRM | LANDLOCK + LSM..."` status pill and collide with `Bell(2)`.
       - `images/screenshots/shell_verify_390x844.png` & `images/screenshots/kain_aarch64_phone_qemu.png`: giant empty vertical void inside `QUICK APPS` and `MOBILE PULSE` cards (`ScrollView` stretches child `VerticalLayout`).
       - `images/screenshots/slint_kain-phone_phone_390x844.png`: clipped header `"KAIN PHONE NO CELLULAR MODEM D..."` at `390px` width plus blank box above dock.
       - `images/screenshots/kain_web_webkitgtk_qemu.png`: bright cream/beige Adwaita `GtkNotebook` tab bar (`"KAIN_OS Web — Local En... x"`) clashing with dark Obsidian Neon UI.
       - `images/screenshots/kain_app_files_slint_qemu.png`: bright white `sctk-adwaita` CSD titlebar on Slint windows; `slint_kain-notes_1366x768.png`, `slint_kain-terminal_1366x768.png`, and `slint_kain-messages_1366x768.png` show bright grey unstyled `TextEdit`/`LineEdit` widgets inside dark cards.
       - `images/screenshots/kain_web_about_test.png`: shows bare `kain-shell` desktop instead of `KAIN Web` (misleading screenshot artifact).
       - `images/screenshots/kain_tv_x86_64_1920x1080_qemu.png`: shows kernel panic (`EXT4-fs (vda): bad geometry: block count 409600 exceeds size of device (30968 blocks)` -> `VFS: Unable to mount root fs on "/dev/vda"`).
       - `images/screenshots/splash_1_diamond_draw.png`, `splash_3_wordmark_reveal.png`, `splash_4_ready.png`: `kain-splash` renders a cyan-violet diamond + blocky `FONT5X7` `"KAIN_OS"` with a vertical split seam in the radial bloom — **NOT** the Heartbeat ECG animation in `boot/themes/heartbeat/index.html`.
       - `boot/frames/heartbeat_laptop_4200.png`: captured an IDE editor window instead of the boot canvas due to `ImageGrab.grab` screen-coordinate capture (`legacy/boot/capture_frames.py`).

---

## 2. Legacy Windows Tk & Phone Simulator Audit (`legacy/simulator/`)

All legacy Tk screens live in `legacy/simulator/kain_live_desktop.py` (3,568 lines) and `legacy/simulator/kain_omniviewer.py` (338 lines). Status: **Frozen in `legacy/` (`VERIFIED-ON-HOST` via Tk self-test; not shipped in Linux OS images).**

### 2.1 `Home` (Top Bar, Horizon Desktop, Mobile Pulse, Tablet Slate)
- **Code:** `legacy/simulator/kain_live_desktop.py:1411-1662, 2421-2571`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| Top bar mode pills (`Horizon`, `Pulse`, `Slate`), theme pill, Search, Setup, Shield/Lock, Full/Win | In-memory `self.device_mode`, `self.theme_name`, `self.fusion.lockdown.is_locked_down` | `REAL` (host state) | Interactive Tk host switcher |
| `◆ KAIN_OS` / `Active: <app>` | `self.active_window` looked up in `self.app_defs` | `REAL` (host state) | — |
| `CPU <pct>% <bat>% ⚡/🔋 <date/time>` (`Horizon` status strip) | `HardwareProbe.live_metrics()` (`psutil` / WMI / `GetSystemPowerStatus`) + `datetime.now()` | `REAL` (on host) | Host Windows telemetry, not Linux OS |
| Right HUD CPU sparkline & RAM/Disk (`Free: <GB> · <N>pt`) | `self.cpu_history`, `self.live_hw` from `HardwareProbe` | `REAL` (on host) | — |
| Studio Now Playing mini-card (`♪ KAIN Studio Audio` + equalizer bars) | `self.audio_tracks` (`media/audio/`) + `math.sin(self.eq_frame)` decorative bars | `REAL` track / `FAKE` bars | Equalizer bars use sine wave, not FFT audio amplitude |
| `Mobile Pulse` status bar `5G <bat>%` | `"5G "` hardcoded prefix + `live_hw["battery_pct"]` | `FAKE` (`5G` label) / `REAL` (`bat%`) | `"5G"` badge is hardcoded even on Wi-Fi laptop |
| `Mobile Pulse` `Shield: OK` widget | `self.settings.get("stealth_firewall")` boolean | `FAKE` (`OK` label) | Static `"OK"` when boolean is true; no real packet filter on Windows |
| `Tablet Slate` `"Lenovo Tab · ZUI 16"` + `"PC Mode"` + `"Wi-Fi · <bat>%"` | Hardcoded branding strings (`kain_live_desktop.py:2511-2516`) | `FAKE` | Hardcoded Lenovo ZUI 16 / Wi-Fi strings |

### 2.2 `Lens` (Command Palette Search & Camera Snapshot)
- **Code:** `render_command_palette` (`kain_live_desktop.py:2596-2634`) and `camera` (`kain_live_desktop.py:2274-2283`)

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| Search input (`🔍 KAIN Universal Search — Apps, Files & Web (Ctrl+K)`) | Matches `self.app_defs` and `KainAppCatalog.search()` (`services/store/kain_app_catalog.py`) | `STORED` (apps only) | Title promises `"Apps, Files & Web"`, but code never searches files or web |
| 8 quick-launch tiles | First 8 entries of `self.app_defs` | `STORED` | — |
| `📷 KAIN Lens` (`Capture Screen` / `System Camera`) | `ImageGrab.grab` PNG snapshot / `os.system("start microsoft.windows.camera:")` | `REAL` (host Windows) | Windows-only shell delegation |

### 2.3 `Explorer` (File Browser)
- **Code:** `kain_live_desktop.py:833-849, 1668-1735`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| Path bar (`cwd`), `⬆ Up`, `▲`/`▼` pagination, file list (`📁`/`🎵`/`📄` + byte sizes) | `Path(self.explorer_cwd).iterdir()` and `ent.stat().st_size` | `REAL` | Reads actual host filesystem |
| Category chips (`All`, `Docs`, `Code`, `Audio`, `Images`, `Clean`) | Extension filter `_filter_explorer_entries()` | `REAL` | — |
| `Clean` view (`Disk Free: X GB / Y GB`) | `HardwareProbe` disk stats + `len(APP_CATALOG)` | `REAL` / `STORED` | Label says `"Google Files — Storage & Clean"` (legacy naming) |
| Inline text preview + `WPS View` / `Edit in Docs` | Reads UTF-8 slice of selected file; launches `kain_omniviewer.py` or switches to `docs` | `REAL` | Text preview only |

### 2.4 `Docs` (and `Sheets`, `Slides`, `Reader`)
- **Code:** `kain_live_desktop.py:1736-1849`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| `Docs`/`Reader` header (`📄 <fname> (<N> words)`), `Open`, `Save`, `tk.Text` body | Reads/writes UTF-8 text files (`docs_file`) via `filedialog` | `REAL` (plain text) | No `.docx` / `.pdf` formatting in `Docs`; consolidated into `KAIN Files` in Reality Reset |
| `Sheets` 5x4 grid, formula eval (`=SUM(...)`), CSV export | `self.sheets_data` + `_eval_sheet_cell()` + `csv.writer` | `REAL` (toy 5x4 grid) | In-memory 5x4 only unless CSV exported; consolidated into `KAIN Files` |
| `Slides` (`Slide X / Y`, `+ New`, `Edit`, `Prev`, `Next`) | In-memory `self.slides_data` list of `(title, body)` tuples | `STORED` (volatile) | Changes are lost on restart; consolidated into `KAIN Files` |

### 2.5 `OmniViewer`
- **Code:** `kain_live_desktop.py:2387-2403`, `legacy/simulator/kain_omniviewer.py:1-338`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| Launcher card (`KAIN WPS Office & OmniViewer`, tabs `Writer`/`Sheets`/`Slides`/`PDF/Code`) | Launches external `legacy/simulator/kain_omniviewer.py` process | `REAL` (host launcher) | Uses third-party `"WPS Office"` name; removed per R1 §2.3 |
| `kain_omniviewer.py` views (Code/Text, `.docx` XML text, `.xlsx` XML cells, `.csv`, `.zip`/`.kaip` listing, hex dump, `.wav` via `winsound`, image via PIL) | Python stdlib (`zipfile`, `xml.etree`, `csv`, `wave`, `winsound`) + PIL | `REAL` (basic parsers) | No real `.pdf` native renderer (delegates to Edge); no `.pptx` layout fidelity |

### 2.6 `Web`
- **Code:** `kain_live_desktop.py:1850-1930`, `legacy/simulator/kain_chrome_browser.py`, `kain_edge_browser.py`, `kain_firefox_browser.py`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| Tabs, Back/Forward/Reload, URL entry, bookmarks (`Google`, `YouTube`, `Wikipedia`, `GitHub`, `Bing`) | In-memory `self.web_tabs`, `self.web_history` | `REAL` (HTTP text) | Internal canvas uses `urllib` HTML-to-plain-text strip, not DOM rendering |
| `Edge` button / `Launch Firefox Browser` | Spawns `kain_edge_browser.py` (pywebview WebView2) or `kain_firefox_browser.py` | `REAL` (host delegate) | Windows-only delegation |

### 2.7 `Settings`
- **Code:** `kain_live_desktop.py:2010-2051`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| Search bar, 4 theme buttons, settings rows + toggles | `SettingsStore` SQLite (`services/settings/kain_settings.db`) | `STORED` | Real SQLite persistence on host; toggles like `cellular_5g`/`stealth_firewall` do not control real OS hardware on Windows |

### 2.8 `Calc`
- **Code:** `kain_live_desktop.py:1995-2009`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| Expression display + keypad (`AC`, `±`, `%`, `÷`, `×`, `-`, `+`, `=`, `0-9`, `.`) | `self.calc_display` evaluated in Python | `REAL` | Working host calculator |

### 2.9 `Notes`
- **Code:** `kain_live_desktop.py:1981-1994`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| Multiline `tk.Text` + `Save Note to Disk` | Reads/writes `services/settings/kain_notes.txt` | `STORED` | Consolidated into `KAIN Files` (`Notes` folder) per R1 §2.3 |

### 2.10 `Shell` (Tk Terminal)
- **Code:** `kain_live_desktop.py:1960-1980`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| Command output + `Run` entry | `_run_shell_command()` runs real `subprocess` / built-ins (`kainfetch`, `status`, `pwd`) | `REAL` (command pipe) | Not a PTY (`no interactive readline/curses`) |

### 2.11 `Sky` (Weather)
- **Code:** `kain_live_desktop.py:2204-2214`, `sdk/kain_app_sdk.py:74-100`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Notes |
| :--- | :--- | :---: | :--- |
| `☁️ KAIN Sky — <city>`, `<temp_c>°C`, `<desc>`, `Humidity: <h>% · Wind: <w> km/h` | `urllib.request` GET `https://wttr.in/?format=j1` with offline fallback (`"--"`, `"Offline"`) | `REAL` (when online) / honest fallback | No fake hardcoded weather numbers remain (`BUG-004` fixed) |

### 2.12 Other Legacy Tk Screens (`Phone`, `Messages`, `Shield`, `Store`, `Health`, `Mail`, `Calendar`, `Photos`, `Fallback`)
- `Phone` (`2052-2094`): Hardcoded default `"+1-555-0199"`, static `self.phone_recents` / `self.phone_contacts` -> **`FAKE`** (simulated dialer).
- `Messages` (`2231-2273`): Displays `"(E2EE)"` badge on static in-memory `self.msg_threads` -> **`FAKE`** (`E2EE` claim is unbacked).
- `Shield` (`2215-2230`): Calls `run_shield_scan()` reading local `.kaip` files & host NICs (`REAL`), but displays `"ACTIVE (Zero-Leak Policy)"` for a boolean toggle (`FAKE` enforcement claim).
- `Store` (`2348-2386`): `KainAppCatalog` (`105+` web shortcuts persisted in `installed_apps.json`) -> **`STORED`** web bookmarks, not native packages.
- `Else` fallback (`2411-2417`): Static `"Ed25519 Signed Sandboxed App (.kaip)"` card -> **`FAKE`**.

---

## 3. Current QEMU Wayland / Slint / GTK3 / Splash Builds Audit

Inspected screenshots in `images/screenshots/` directly via `read_file` alongside source code in `apps/slint/crates/kain-apps/`, `apps/web/kain_web.c`, `boot/splash/kain_splash.c`, and `compositor/src/main.c`.

### 3.1 `kain-shell` (Horizon, Pulse, Slate, TV)
- **Code:** `apps/slint/crates/kain-apps/src/shell.rs`, `ui/shell.slint`, `compositor/src/main.c`
- **Inspected PNGs:** `kain_x86_64_qemu_boot.png`, `kain_live_uefi_ovmf.png`, `kain_tablet_aarch64_820x1180_qemu.png`, `kain_tablet_x86_64_1180x820_qemu.png`, `kain_aarch64_phone_qemu.png`, `shell_verify_390x844.png`, `shell_verify_tv_1920x1080.png`, `kain_tv_x86_64_1920x1080_qemu.png`
- **Status:** `VERIFIED-ON-VM` (`kain-live-uefi`, `kain-tablet-aarch64`, `kain-phone`), `UNVERIFIED` / **BROKEN** (`kain-tv` dedicated image kernel panics in `kain_tv_x86_64_1920x1080_qemu.png`)

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| Top bar mode pills (`HORIZON`, `PULSE`, `SLATE`, `TV`) | `shell.rs:144-184` (`mode_override`) | `REAL` | **`820x1180` overlap bug (`kain_tablet_aarch64_820x1180_qemu.png`):** `SLATE` & `TV` overlap status pill & `Bell(2)` (Fix M3) |
| Status pill (`wlroots DRM \| LANDLOCK + LSM \| BinderFS Active`) | `shell.rs:61-74` reads `/sys/kernel/security/lsm` & `/dev/binderfs/binder` | `REAL` | Overflows/overlaps at `820px` width (Fix M3) |
| `Bell(<n>)` + notification shade | `shell.rs:92-109` reads `/run/kain/notifications.tsv` or `/var/lib/kain/notifications.tsv` | `REAL` / `STORED` | Missing D-Bus `org.freedesktop.Notifications` bridge (Fix M3) |
| `OSK` (on-screen keyboard) | `shell.rs:247-252` | `FAKE` (input) | Only calls `kain-access --speak <key>`, does **not** inject text via `zwp_text_input_v3` (Fix M3) |
| `Lock` + PIN screen | `shell.rs:226-245` calls `kain-authctl`, **or falls back to `pin == "1234"`** | `FAKE` (fallback) | **CRITICAL:** Remove `"1234"` fallback; fail closed via `kain-authd` D-Bus/socket (Fix M3) |
| `MEM X/Y MB  UP Zs` | `kain_theme::read_mem_mb()`, `read_uptime_sec()` (`/proc/meminfo`, `/proc/uptime`) | `REAL` | — |
| `KERNEL & DISPLAY` card (`Linux 6.12.121`, `kain-compositor`, `Output: WxH virtio/DRM`, `Network: eth0:up`) | `/proc/sys/kernel/osrelease`, Slint `window().size()`, `/sys/class/net/*/operstate` | `REAL` | `Toolkit: Slint 1.19 Wayland + AT-SPI2` is static string (`AT-SPI2` runtime is not yet staged in Buildroot — `UNVERIFIED` claim) |
| `SYSTEM DAEMONS (LIVE)` rows (`kain-init`, `kain-compositor`, `kain-power`, `kain-network`, `kain-notifications` -> `ACTIVE`/`DOWN`) | `shell.rs:11-30, 119-141` scans `/proc/<pid>/comm` | `REAL` | Verified: `shell_verify_390x844.png` honestly shows `DOWN` for stopped daemons |
| `SECURITY & CONTINUITY` card (`LSM: LANDLOCK + LSM`, `Sandbox: Landlock v3 + Seccomp-BPF`, `Firewall: nftables active`, `Telemetry: ZERO`, `Tamil / Hindi Shaping: Active`) | Static text in `shell.slint` (`lsm-str` only used on first line; rest are hardcoded literals!) | `FAKE` (hardcoded) | `Firewall: nftables active` & `Sandbox:` are hardcoded in `shell.slint` without checking `nft` or `kain-portal`! (Fix M3) |
| `QUICK APPS` / `SLATE LAUNCHER` / Dock buttons (`Notes`, `Shield`, `Store`, `Sync/Continuum`, `Install`) | Hardcoded button grids in `shell.slint:293-319` | `CONSOLIDATE` | `phone`/`tablet` screenshots show giant vertical void inside `QUICK APPS` (`shell_verify_390x844.png`, `kain_aarch64_phone_qemu.png`). Consolidate to 9 core apps per R1 §2.3 (Fix M3) |
| `KAIN_SHELL_LAYOUT ... clips=0 overlaps=0` stdout/report | `shell.rs:268` hardcoded literal `"clips=0 overlaps=0"` | `FAKE` | Reported `clips=0 overlaps=0` even on `820x1180` where pills visibly overlap! (Fix M3) |
| `KAIN_OS TV 10-Foot Launcher` (`shell_verify_tv_1920x1080.png`) | `shell.slint` TV mode; footer says `HDMI-CEC: N/A (QEMU virtio)`, `4K@120Hz/VRR: Software Pixman (VM)` | `REAL` (host/shell test) / `BROKEN` (dedicated TV image) | Dedicated `kain-tv` image kernel panics (`kain_tv_x86_64_1920x1080_qemu.png`); `Notes` tile must be removed per R1 §2.3 (Fix M3, M7) |

### 3.2 `kain-files`
- **Code:** `apps/slint/crates/kain-apps/src/files.rs`, `apps/slint/crates/kain-files/ui/files.slint`
- **Inspected PNGs:** `kain_app_files_slint_qemu.png`, `slint_kain-files_1366x768.png`
- **Status:** `VERIFIED-ON-VM` (minimal read-only directory lister only)

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| Path (`UP`, `/`, `/etc/kain`, `/usr/bin`), `DIR`/`FILE` rows, byte sizes | `fs::read_dir`, `fs::symlink_metadata` | `REAL` | Read-only directory listing only |
| Storage bar (`502 MB free / 974 MB`) | `libc::statvfs` | `REAL` | — |
| `INSPECTOR` (`Path`, `Entries`, `Size`, `Readonly`) | `fs::symlink_metadata` | `REAL` | Missing viewers, editors, photos, copy/move/trash/search/Safe Folder (Build in M5) |
| Window chrome (`kain_app_files_slint_qemu.png`) | `sctk-adwaita` white CSD titlebar (`"KAIN Files"`) | `DEFECT` | White CSD titlebar clashes with Obsidian Neon; `clips=0 overlaps=0` hardcoded in `main.rs:33` (Fix M3, M5) |

### 3.3 `kain-web`
- **Code:** `apps/web/kain_web.c` (220 lines)
- **Inspected PNGs:** `kain_web_webkitgtk_qemu.png`, `kain_web_about_test.png`
- **Status:** `VERIFIED-ON-VM` (local `file://` page rendered in WebKitGTK `2.44.2`; `kain_web_about_test.png` only shows `kain-shell`!)

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| URL bar, `<`/`>`/`R`/`+`, WebKit2GTK DOM viewport (`file:///usr/share/kain/web/index.html`) | `WebKitWebView` (`webkit2gtk-4.1`) | `REAL` | Missing bookmarks, history, downloads, ad/tracker block, `kain-portal` permissions, `kain-authd` passwords, YouTube/audio/fullscreen E2E |
| Cream/beige `GtkNotebook` tab bar (`"KAIN_OS Web — Local En... x"`) | Unstyled GTK3 Adwaita `notebook > header > tabs > tab` (`kain_web.c:170`) | `DEFECT` | Clashes harshly with dark UI (Fix M6) |
| `about:kain` / `index.html` badges (`Telemetry: ZERO`, `nftables inet kain_shield`) | Static HTML text (`kain_web.c:24-25`) | `FAKE` (static HTML) | Verify/bind real state or state scope honestly (Fix M6) |
| `emit_report()` `clips=0 overlaps=0` | Hardcoded literal (`kain_web.c:146-152`) | `FAKE` | Replace with real `GtkAllocation` overlap/clipping check (Fix M6) |

### 3.4 `kain-settings`
- **Code:** `apps/slint/crates/kain-apps/src/settings.rs`, `apps/slint/crates/kain-settings/ui/settings.slint`
- **Inspected PNGs:** `kain_app_settings_qemu.png`, `slint_kain-settings_1366x768.png`
- **Status:** `VERIFIED-ON-VM`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| `KAIN SETTINGS`, `EN` / `தமிழ்` / `हिन्दी` / `SYNC` buttons | `prefs.conf` (`lang=`) | `STORED` | Language switcher persists pref, but UI labels in apps don't switch dynamically yet (Fix M3, M7) |
| `Kernel`, `Memory`, `LSM Stack`, `Firewall` | `/proc/sys/kernel/osrelease`, `/proc/meminfo`, `/sys/kernel/security/lsm` | `REAL` | `Firewall` query checks `nft` or falls back cleanly |
| `NETWORK INTERFACES (/sys/class/net)` (`eth0 up 10.0.2.15`, `lo`, `sit0`) | `/sys/class/net/*/operstate`, `address`, `getifaddrs()` | `REAL` | Read-only display; no interactive `iwd`/Bluetooth UI yet (Fix M3) |
| `POWER & THERMAL PROFILE` text | Raw `/run/kain-power.status` (`battery_present=0 \| battery_pct=-1 \| ... \| cpu_temp_c=42.5`) | `REAL` / `UX DEFECT` | Raw debug `key=value` string with `-1` sentinels displayed directly to users (Fix M3) |
| `Power Save` / `Balanced` / `Performance` + `Motion: Full` | Writes `/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor` + `prefs.conf` | `REAL` / `STORED` | Missing Light/Dark theme toggle, `100%`/`200%` scale toggle, `Heartbeat`/`Simple` boot toggle, Privacy/Permissions page (Fix M3) |

### 3.5 `kain-terminal`
- **Code:** `apps/slint/crates/kain-apps/src/apps.rs:16-233`, `ui/terminal.slint`
- **Inspected PNGs:** `slint_kain-terminal_1366x768.png`, `slint_kain-terminal_pty_qemu.png`, `slint_kain-terminal_tablet_820x1180.png`
- **Status:** `VERIFIED-ON-VM`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| Output scrollback (`$ uname -a` -> `Linux kain-os 6.12.121 ...`), `CWD`, `PTY` name | Real `/dev/ptmx` -> `/dev/pts/N` POSIX PTY + `/bin/sh` + `/proc/<pid>/cwd` | `REAL` | `strip_ansi()` strips CSI/OSC sequences instead of implementing a 2D VT100 grid; `LineEdit` renders as bright light-grey bar (`slint_kain-terminal_1366x768.png`) |

### 3.6 `kain-calculator`
- **Code:** `apps/slint/crates/kain-apps/src/apps.rs:853-1010`, `ui/calculator.slint`
- **Inspected PNGs:** `slint_kain-calculator_1366x768.png`, `slint_kain-calculator_phone_390x844.png`
- **Status:** `VERIFIED-ON-VM`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| Expression, `= <result>`, keypad | Real recursive-descent expression parser (`eval_expr`) + persisted `history.txt` | `REAL` / `STORED` | Clean dark layout in screenshots |

### 3.7 `kain-phone`
- **Code:** `apps/slint/crates/kain-apps/src/apps.rs:236-374`, `ui/phone.slint`
- **Inspected PNGs:** `slint_kain-phone_1366x768.png`, `slint_kain-phone_log_qemu.png`, `slint_kain-phone_phone_390x844.png`
- **Status:** `VERIFIED-ON-VM`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| Status banner (`NO CELLULAR MODEM DETECTED (Lab / Wi-Fi only mode)`) | `probe_modem()` checks `/usr/bin/mmcli -L` & `/sys/class/net/{wwan*,rmnet*}` | `REAL` | **Clipped at `390x844`** (`"NO CELLULAR MODEM D..."` in `slint_kain-phone_phone_390x844.png`), plus large empty box above bottom dock (Fix M3) |
| Dialpad, `CALL`/`END`/`CLR`, `Recent Calls` | Persists `call_log.tsv`; refuses dial unless modem exists or explicit `[MODEM SIM]` toggle enabled | `REAL` / `STORED` | Honest `[MODEM SIM]` tagging |

### 3.8 `kain-messages`
- **Code:** `apps/slint/crates/kain-apps/src/apps.rs:376-453`, `ui/messages.slint`
- **Inspected PNGs:** `slint_kain-messages_1366x768.png`, `slint_kain-messages_db_qemu.png`, `slint_kain-messages_tablet_820x1180.png`
- **Status:** `VERIFIED-ON-VM`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| Header `"+1-555-KAIN (Local Store)"` | Hardcoded literal in `ui/messages.slint` | `FAKE` | Replace with real local device/modem status (Fix M3) |
| Message threads + `Store: /tmp/kain-messages.log` | `kain_store_dir("messages")` (`/var/lib/kain/messages` or `/tmp/kain-messages` fallback), `[MODEM-SIM]` labeled `SIM RX` button | `STORED` | `LineEdit` input box is unstyled bright grey (`slint_kain-messages_1366x768.png`) (Fix M3) |

### 3.9 `kain-camera`
- **Code:** `apps/slint/crates/kain-apps/src/apps.rs:572-653`, `ui/camera.slint`
- **Inspected PNGs:** `slint_kain-camera_1366x768.png`
- **Status:** `VERIFIED-ON-VM`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| `NO HARDWARE CAMERA DETECTED (/dev/video*)` | `scan_v4l2()` opens `/dev/video0..7` and runs `VIDIOC_QUERYCAP` ioctl | `REAL` | Honest empty state; `SHUTTER / CAPTURE` button remains active when no camera exists and only logs `"Capture skipped"` |

### 3.10 `kain-clock`
- **Code:** `apps/slint/crates/kain-apps/src/apps.rs:655-851`, `ui/clock.slint`
- **Inspected PNGs:** `slint_kain-clock_1366x768.png`, `slint_kain-clock_timer_qemu.png`
- **Status:** `VERIFIED-ON-VM`

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| Local clock (`08:39:43`, `2026-12-11 UTC`), world clocks (`IST`, `UTC`, `EST`, `JST`) | `libc::time()` + `gmtime_r()` (`CLOCK_REALTIME`) | `REAL` | — |
| `STOPWATCH` + countdown `Timer` | Monotonic `std::time::Instant` + persisted `timer_secs.txt` | `REAL` / `STORED` | — |

### 3.11 `kain-splash` (Boot Animation)
- **Code:** `boot/splash/kain_splash.c` (398 lines)
- **Inspected PNGs:** `splash_1_diamond_draw.png`, `splash_2_bloom_facet.png`, `splash_3_wordmark_reveal.png`, `splash_4_ready.png`, `splash_5_fade.png`, `splash_6_reduced_motion.png`
- **Status:** `VERIFIED-ON-VM` (runs on `/dev/fb0`), **FAILS R5 DESIGN SPEC**

| Visible Label / Number / Icon | Actual Data Source in Code | Verdict | Defects / Action |
| :--- | :--- | :---: | :--- |
| Diamond + inner diamond + `KAIN_OS` `FONT5X7` + radial bloom | `render_cinematic()` (`kain_splash.c:162-300`) | `REAL` (fb0) / **NON-COMPLIANT** | Renders wrong animation (diamond instead of Heartbeat ECG in `boot/themes/heartbeat/index.html`) + sharp vertical seam artifact in bloom (`splash_1_diamond_draw.png`) (Rebuild in M4) |
| `STAGE 1/4..4/4` & `BOOT PROGRESS <pct>%` | `/run/kain-boot-stage` (`1..4`, `fade`) | `REAL` | `kain-init` spawns sequentially; must meet `<300 ms` boot overhead & `SSIM >= 0.95` vs `boot/golden/` (M4) |

### 3.12 Apps Removed / Folded / Deferred from `auth-integration` (`universal.rs` & `notes`)
- **`kain-notes` (`apps.rs:455-570`, `slint_kain-notes_1366x768.png`):** Reads/writes real files (`STORED`), has bright grey `TextEdit` defect; **removed as standalone app** and folded into `KAIN Files` (`Notes` folder + Markdown editor) per R1 §2.3.
- **`kain-shield` (`universal.rs:15-157`):** Real `nft` & `kain-portal` probe, **EXCEPT** `load_portal_grants()` fabricates 3 fake `ALLOW` rows if `kain-portal --list` fails (`FAKE`). Folded into `kain-settings` > Security & Privacy (M3).
- **`kain-store` (`universal.rs:159-252`):** Static hardcoded 6-item `catalog_packages()` (`FAKE`). Deferred in `docs/INCOMPLETE.md` and removed from primary dock (M3).
- **`kain-continuum` (`universal.rs:254-398`):** Talks to `kain-continuumd` over TCP `:17160` (unencrypted/basic PIN; not mDNS/QUIC). Deferred in `docs/INCOMPLETE.md` and removed from primary dock (M3).
- **`kain-installer` (`universal.rs:400-739`):** Hardcodes `"kain-os-default-luks2-key"` on line 571 (`FAKE` / insecure default) and refuses real NVMe writes unless `--confirm-erase`. Deferred in `docs/INCOMPLETE.md` and removed from primary dock (M3).
