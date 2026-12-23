
# KAIN_OS: FINISH THE PROJECT COMPLETELY (the final all-in-one master prompt)

Paste this whole document into a coding AI that can VIEW IMAGE FILES, run shell commands, use WSL2, QEMU, and Playwright, and search the web. Open D:\KAIN CORP\KAIN_OS first. Do not ask me questions. When something is ambiguous, decide, write the decision and the reason in `docs/DECISIONS.md`, and continue. The only things you wait for are physical steps that only I can do (booting real hardware, unlocking a phone).

---

## 0. MISSION

Finish KAIN_OS as one real operating system family for **laptop, tablet, and phone** (one universal image that detects the device it boots on and becomes the right OS). It must feel like a product made by a careful human design and engineering team, not an AI demo. It combines:

- **From iOS:** design polish and consistency, spring-physics motion, haptics and sound design, strict privacy indicators, a strong permission model, hardware-backed security (secure element/TPM style), Continuity between devices, Focus modes, widgets, a calm and uncluttered feel.
- **From Android:** simplicity and speed to learn, back gesture and quick settings, share sheet and intents, notification channels, default-app choice, customization, work/private profiles, runs Android apps (Waydroid).
- **From Windows:** window management (snap layouts, tiling, virtual desktops, multi-monitor), global search (Ctrl+K), keyboard-first productivity, a proper Task Manager, Settings that finds anything, compatibility (Windows apps through Wine/Proton where possible).
- **From Linux:** a real terminal and shell, package manager, containers, SSH, scripting, open standards (Wayland, PipeWire, systemd-class service management, nftables), file system power, tiling mode, hackable configuration, reproducible builds.

**Performance goal ("fastest and most efficient"):** I cannot accept a claim without proof, so this means *measured* targets (section 4). You must benchmark KAIN_OS against Ubuntu, Android, and Windows where possible on the same hardware or VM and publish honest numbers. If a target is missed, say so and fix it.

## 1. RULES OF ENGAGEMENT

1. **You must be able to read image files.** If you cannot view PNG screenshots, stop and tell me. Counting non-blank pixels is not inspection.
2. **TEST EVERYTHING FIRST (Phase 0), THEN BUILD.** Before editing anything, run and view the current state of all builds, apps, boot paths, and tests, and write a baseline report. Only then start hands-on editing and building.
3. **Evidence or it did not happen.** Never claim anything works unless you ran it and looked at the result. After each step state in plain words what you saw and give the evidence path. Label every item `VERIFIED-ON-VM`, `VERIFIED-ON-HOST`, `VERIFIED-ON-HARDWARE`, or `UNVERIFIED`. `VERIFIED-ON-HARDWARE` stays at 0% until I send results from a real device.
4. **No fake data, no placeholder UI, no marketing claims.** Every number, label, and icon has a real source or is visibly marked `SIMULATED`. No words like "unbreakable", "military grade", "100% secure".
5. **One writer.** Create `.agent.lock` (your name and time); if a fresh lock from another agent exists, stop and tell me. Use your own git identity, work on branch `finish-kain`, commit in small steps with clear human-style messages.
6. **Never write to a real disk, USB drive, or phone yourself.** Provide the commands and wait. My Windows SSD (Disk 0, the NVMe drive) must never be touched.
7. **Do not rebuild what mature open source already does.** Integrate browsers, PDF/office engines, codecs, indexers, input methods, modem stacks, and Android containers. Keep licenses compliant (`THIRD_PARTY_NOTICES.md`).
8. **Root causes only.** No workarounds that hide errors. If the legacy Windows Tk shell is in the way, freeze it under `legacy/` (no new features).
9. Keep `docs/INCOMPLETE.md`, `docs/BUGS.md`, `docs/DECISIONS.md`, `docs/FEATURES.md`, and `docs/TEST_RESULTS.md` current at every step.

## 2. "HUMAN MADE, NOT AI MADE" CRAFT STANDARD

This is a hard requirement, tested in review.
- **A single design language** named in `docs/DESIGN_LANGUAGE.md`: Obsidian Neon (pure black base, restrained neon accents used with intent, quiet by default). Write the principles, the grid (4/8 pt), a type scale, a custom icon set drawn on one grid with consistent stroke, color tokens, elevation, radii, and motion curves (spring physics for gestures, ease curves for state changes). No random gradients, no stock-looking glassmorphism everywhere, no emoji used as icons, no lorem ipsum.
- **Hand-tuned details:** optical alignment of icons and text, consistent baselines, proper truncation, tabular numbers for clocks and meters, thoughtful empty states with real helpful copy, undo for destructive actions, subtle haptics and sound for key actions, correct focus rings, drag affordances, and press/hover states on everything.
- **Real copywriting:** plain, specific, friendly text. No filler phrases like "seamlessly", "leverage", "supercharge". Error messages say what happened and what to do next.
- **Opinionated defaults:** few settings visible first, advanced ones one level down, search finds any setting. Fewer, better apps.
- **Engineering craft:** readable code, small modules, meaningful names, comments only where they explain why, unit tests next to code, no dead code, no giant generated files in the repo, consistent formatting (rustfmt/clippy, clang-format), documentation written plainly.
- **Review gate:** after each major screen or app, you open the screenshots at phone, tablet, and laptop sizes and critique them as a senior designer would (alignment, hierarchy, density, contrast, consistency). Fix before moving on. Put a contact sheet at `docs/review/index.html`.

## 3. PHASE 0: TEST EVERYTHING FIRST (baseline, no edits except test tooling)

Produce `docs/BASELINE_REPORT.md` from real runs:
1. Confirm toolchain (WSL2, QEMU x86_64 and aarch64, cross compilers, Rust, Playwright and its browsers). Install anything missing.
2. Build and boot every existing image in QEMU (laptop x86_64 live USB/ISO, tablet x86_64 and aarch64, phone aarch64): reaches login or shell, serial log clean, services ACTIVE. Record boot times and sizes.
3. Run every existing test suite (`make test`, auth tests, boot tests, layout tests, legacy suites separately labeled). Record pass/fail honestly.
4. Run the six-size screenshot matrix (390x844, 768x1280, 820x1180, 1180x820, 1366x768, 1920x1080; light and dark) for the shell and every app. **View every screenshot** and list each defect (overlap, clipping, misalignment, fake data, dead button).
5. Reality audit: for every visible label, number, and icon on every screen, record its data source and mark `REAL`, `STORED`, or `FAKE`. Known problems today: windows overlap and clip, text collides inside apps (browser result line over first bullet, off-center button labels, phone text overflowing cards, path text colliding with sort arrows), the browser is a fake `search://` text list, the heartbeat boot port is wrong (HUD label over the bpm number, giant detached diamond, subtitle through the letters, circles behind the text), weather/battery/signal/"Shield OK" look hard-coded, duplicate auth cores existed, and marketing strings existed.
6. Web and codebase research (section 15) and a code search for `TODO|FIXME|stub|mock|placeholder|simulat|fake|hardcode|not implemented`.
7. Security baseline: run the existing attack tests inside QEMU, CVE and SBOM scan of the image.
8. Performance baseline: boot time, idle RAM, idle CPU, app launch, frame time.
Then write the prioritized fix list. Only after this report exists do you start building.

## 4. ARCHITECTURE AND PERFORMANCE TARGETS (measured, not claimed)

**Targets (record actual numbers next to each in `docs/PERFORMANCE.md`):**
- Laptop cold boot to usable shell: 8 s or less on NVMe (stretch 5 s); resume from sleep: under 1 s; shutdown: under 3 s.
- Phone cold boot to lock screen: 15 s or less; wake to lock screen: under 300 ms.
- App cold launch (cached): under 300 ms for Settings, Files, Terminal, Calculator; browser window under 1 s.
- UI frame time: 60 fps minimum, 120 fps where the panel supports it, less than 1% dropped frames in scrolling and animation tests; touch-to-photon latency under 50 ms on phone and tablet.
- Idle RAM after boot (shell only): laptop under 700 MB, phone under 500 MB; idle CPU under 2%; no process wakes the CPU needlessly (powertop-style audit).
- Battery: define a reference workload and report idle drain per hour; beat Ubuntu defaults on the same hardware or explain why not.
- Image size: laptop base image under 2 GB with compression, phone under 1.5 GB (state what is included).
**How to get there (evaluate each, keep what measures better):** a minimal parallel init (`kain-init`) with dependency-driven startup and no sleeps, trimmed kernel config, zstd SquashFS/EROFS root with readahead, zram, preloading of the shell and hot apps, lazy start of services (socket activation), GPU-composited UI with damage tracking, profile-guided and link-time-optimized builds of the shell and core apps, io_uring for file IO in the Files core, cgroup v2 CPU/IO/memory control per app, tuned scheduler settings for interactive tasks, avoiding runtimes that cost memory when native code does the job, and one shared UI runtime for all native apps.
**Honesty clause:** do not write "fastest OS" anywhere. Publish a benchmark table with methodology, the machines used, and the raw data.

## 5. DEVICES: ONE IMAGE, THREE EXPERIENCES (+ detection)

**Device detection engine** (runs early in boot and on hardware change): probe firmware/DMI/device-tree, CPU arch, RAM, GPU, storage, battery; display size, resolution, DPI, refresh, notch/hinge; input (touch, stylus, keyboard, touchpad, mouse, gamepad, remote); cellular modem/SIM, NFC, GPS, sensors, lid sensor. Weighted scoring chooses Phone, Tablet, or Laptop (Watch/TV/Auto are documented stubs, not built now). Low confidence: ask once at first boot, remember, allow manual override. **Live switching:** tablet + keyboard dock becomes laptop mode; phone + external monitor becomes desktop mode; foldable hinge and 2-in-1 flip; open apps keep their state with an animated transition. Detection under 1 s, logged with the signals and scores, tunable thresholds in `docs/DEVICE_DETECTION.md`, a device simulator with fake hardware profiles and tests for edge cases (VM, headless, ties, hot-plug).

**KAIN Mobile (phone):** 4-column home grid with no overlapping labels, widget stacks, app library, folders, search; gesture navigation (home, back, recents, edge swipes); lock screen with notification stack and quick actions; pull-down shade and quick settings; status bar with dynamic pill; split screen, picture-in-picture, one-handed mode, always-on display; touch keyboard with prediction and swipe typing (Tamil, Hindi, English); telephony (calls, SMS/MMS, dual SIM/eSIM, VoLTE, emergency calling), data limits, hotspot, aggressive battery management, sensors (auto-rotate, proximity, flip to silence), camera-first launch, haptics.
**KAIN Tab (tablet):** wider grid, persistent dock, today view, split view (2 and 3 apps), floating windows, slide-over, app switcher with previews, drag and drop between apps, stylus (pressure, tilt, palm rejection, handwriting to text, quick note from lock screen), keyboard and trackpad mode, two-pane layouts in every app, kids profile.
**KAIN Desktop (laptop):** top bar with Horizon / Pulse / Slate workspaces, KAIN menu, global search (Ctrl+K), system tray, notification center, quick panel; dock or taskbar; a real window manager (floating and tiling, snap layouts, maximize, minimize, virtual desktops, overview, alt-tab with previews, multi-monitor with per-monitor scaling); touchpad gestures; keyboard-first control with customizable shortcuts; real battery and lid behavior, power profiles, thermal control; installer wizard, dual-boot friendly, recovery.
Every app is **adaptive**: one codebase reflowing between phone (single pane, bottom navigation), tablet (two panes), and laptop (panes, toolbar, tabs, shortcuts).

## 6. CORE OS (what any real OS must have)

Verified boot chain (firmware, bootloader, kernel, init, services, session) with signed images, boot splash, boot log viewer, recovery and safe mode, automatic fallback after repeated failures, factory reset, A/B updates with rollback and delta OTA, installer (partitioning, ESP, LUKS2), `kain-init` service manager with dependency order, crash restart, watchdog, per-service logs; process scheduler and isolation, memory management with zram/swap and OOM handling, app lifecycle (launch, suspend, resume, terminate, restore), background limits, IPC bus with permissions and an intents/share-sheet system, journaling filesystem with per-user homes, trash, indexing, snapshots, file-based encryption and full-disk encryption, signed app packages with sandboxing (namespaces, Landlock, seccomp, cgroups), per-app scoped storage with a content-sharing service, power management (sleep, hibernate, suspend-to-RAM, wake locks, governors, thermal), time sync, logging and crash dumps, multi-user and guest mode, parental controls and Screen Time, backup and restore, reproducible builds.

## 7. SECURITY, AUTHENTICATION, AND PRIVACY (iOS-grade ideas on open parts)

- **`kain-authd`** (one service, wired through PAM, polkit, and D-Bus): PIN/password/passphrase/pattern policy, strength meter, throttling enforced in the service (not the UI), biometric rules (PIN required after reboot, after 24 h, and after 5 failures), audit log with hash chain.
- **Fingerprint** (fprintd + libfprint): guided multi-finger enrollment, rename and delete fingers, lockout and fallback, use for lock screen, login, password manager, passkeys, permission approvals, sudo, app lock, Safe Folder, and purchase confirmation. **Never use a fingerprint alone to decrypt the disk.** In QEMU use libfprint's virtual test driver and label it clearly. My Lenovo 83KF does not list a fingerprint reader, so fingerprint stays `UNVERIFIED-ON-HARDWARE` until a supported reader is tested; research and list supported USB readers. Optional face unlock only with IR hardware, off by default, warned as weaker.
- **Passkeys and security keys** (FIDO2/WebAuthn), TPM2 + LUKS2 unlock with PIN (test with swtpm), key zeroization in lockdown mode, recovery key with QR, Secure Boot signing and MOK enrollment, dm-verity rootfs.
- **Permission broker** (xdg-desktop-portal): allow once / while using / deny, real camera, mic, and location indicators from PipeWire/kernel state, a **permission timeline** and daily **privacy receipts**, auto-revoke unused permissions.
- **Private Space and App Lock** (separately encrypted, hidden from recents, search, and notifications), **Lockdown mode** (one tap), **duress PIN to a decoy profile** with a panic gesture (document legal and safety caveats), tamper and theft protection with an end-to-end encrypted, self-hostable **Find My Device**.
- **Network privacy:** per-app network control (nftables + cgroup v2), always-on VPN with kill switch (WireGuard), private DNS (DoT/DoH), system-wide tracker blocking with a "blocked today" view, MAC address randomization, clipboard guard with auto-clear, metadata scrubber for photos and documents, USB data blocker when locked.
- **Offline first, no telemetry by default, no ads, no forced accounts.**
- Each security feature gets a threat model and an **attack test run inside the VM** (try to break it). Record in `docs/SECURITY_VERIFICATION.md`. Security updates pipeline and CVE scan in CI.

## 8. SHELL AND SYSTEM UI

Home screen, dock, lock screen, notification shade and center (grouping, inline reply, history, notification intelligence: summaries, quiet hours, snooze), quick settings, widgets, wallpapers (including a live heartbeat-wave wallpaper option), global search, clipboard history and snippets, Quick Capture (note, voice, screenshot, scan from anywhere including the lock screen), screenshots and screen recording with markup and scrolling capture, drag and drop everywhere, context menus, volume/brightness HUDs, power menu, on-screen keyboard (swipe typing, emoji, voice typing, clipboard), Focus modes with smart Do-Not-Disturb, battery and thermal brain (real per-app accounting, adaptive charging limit, "why is my battery draining"), Storage Doctor, Travel and Guest modes.

## 9. BUILT-IN APPS (small set, each excellent; no fake apps)

**Removed as separate apps (folded into KAIN Files):** Docs, Sheets, Slides, Reader, OmniViewer/"WPS Office", Studio/media player, Notes, Photos/Gallery.

**P1 (ship in v1, must be real and tested):**
1. **KAIN Files: the all-in-one (WPS Office + Google Files + Google Photos).** Build it standalone first, test it hard with Playwright (or the chosen driver), then embed it and make it the system file manager, file chooser portal, default opener, share target, and Trash handler.
   - *File management:* local storage, USB/SD with safe eject, SMB shares, cloud folders later; list, grid, and column views; tabs; breadcrumbs; sort and filter; search by name, type, size, date, and content (local index); copy, move, rename, delete to trash and restore, compress and extract (zip, tar, 7z), batch rename, properties, checksums, drag and drop, open-with, undo; categories, Recent, Favorites, Tags; storage analyzer, junk and duplicate cleaner (always confirm); Safe Folder (encrypted, unlocked via `kain-authd`); offline nearby share (end-to-end encrypted).
   - *Viewer:* images (JPG, PNG, WebP, HEIC, GIF, SVG, RAW basics), video (MP4, MKV, WebM, hardware decode), audio with mini player and background play, PDF (pdfium or mupdf: zoom, search, outline, selection, night mode), Word/Excel/PowerPoint and OpenDocument shown with correct layout via an existing engine (LibreOffice headless/Kit or equivalent; compare fidelity and size), code with syntax highlighting, Markdown rendered, JSON/XML/CSV tables, EPUB, archives browsed in place.
   - *Editor (honest v1 scope):* text/code/Markdown with undo, search and replace, auto-save; CSV/spreadsheet cells and formulas through a proper engine; DOCX basic editing saved back without destroying formatting; PPTX view, reorder, edit text, present mode; PDF annotate, fill forms, sign, merge, split, rotate, compress; image editor (crop, rotate, straighten, adjust, filters, markup, resize, non-destructive with Revert); quick notes and voice notes as plain files. Anything not editable in v1 is documented as view-only. Do not fake editing.
   - *Photos:* timeline, albums, Favorites, Trash (30 days), search by date, place (EXIF), camera, type; local Memories; duplicate finder; video trim; slideshow; share; encrypted backup to a folder or self-hosted server.
   - *Quality:* open a 10,000-file folder in under 1 s (virtualized lists), disk-cached thumbnails, no UI freeze above 100 ms, bounded memory while scrolling 100,000 photos, atomic saves, crash-safe and resumable operations.
2. **KAIN Web: a real browser.** Do not write an engine. Decide with evidence (`docs/BROWSER_DECISION.md`) among branded Chromium/ungoogled-chromium, Firefox ESR, QtWebEngine, CEF, WebKitGTK/WPE (weigh YouTube, codecs, hardware decode, extensions, security updates, size, licenses, Playwright automation). Features: tabs (reorder, groups, pinned, search, sleeping), omnibox with suggestions, bookmarks, history, find in page, zoom, reader mode, print/PDF, translate, spell check including Tamil and Hindi, DevTools, view source, desktop/mobile site switch, download manager (progress, pause/resume, safe-download warnings, lands in KAIN Files), install-as-app for PWAs, extensions where the engine allows (document limits), ad and tracker blocking, password manager and passkeys via `kain-authd`, private window, per-site permissions through the OS broker, DoH, site isolation and sandbox on, no telemetry, sync and tab handoff (end-to-end encrypted), responsive UI for all three devices. YouTube must load and play (video time advances, quality switch, captions, fullscreen, picture-in-picture, audio routing, media keys). Do not build ripping of YouTube videos (violates their terms); direct file downloads are supported. DRM (Widevine) generally needs Google's proprietary module and a license, so document what works and what does not. **A browser needs fast security updates:** build the update pipeline and show the engine version in About; do not call it ready without it.
3. **Settings** (searchable, as deep as Android, iOS, and macOS settings): Wi-Fi, Bluetooth, Cellular, VPN, Hotspot, Airplane, Display, Wallpaper/Themes (Obsidian Neon, Light, Dark, auto, high contrast, accents), Boot animation (Heartbeat or Simple), Lock screen, Home screen, Sound/Haptics, Notifications, Focus, Screen Time, Battery, Storage, Apps and permissions, Accounts and sync, Passwords and passkeys, Privacy and Security (permission dashboard, timeline, receipts, firewall, lockdown), Biometrics, Find My Device, Accessibility, Language and Region (Tamil, Hindi, English first-class), Keyboard and Input, Date and Time, Updates, Backup and Reset, Developer options, Emergency SOS and medical ID, Users and Guest, About. Every toggle changes real system state and persists across reboots.
4. **KAIN Terminal (the Linux power tool):** real PTY, tabs and split panes, themes, fonts, history search, SSH, package manager integration, containers (podman/distrobox style), scripting, a friendly default shell with completions, and a developer mode (Git, compilers, emulator for phone/tablet/laptop profiles).
5. **Phone/Dialer, Messages, Contacts:** real call and SMS paths through ModemManager (VM simulator clearly labeled), call screen with mute/speaker/hold/merge, incoming-call UI, call log, block and spam warning, speed dial, emergency calling, dual SIM; Messages with threads, unread badges, search, attachments, reactions, replies, and an end-to-end encrypted KAIN chat protocol alongside SMS/MMS; Contacts with vCard and CardDAV.
6. **Camera and Lens** (libcamera/UVC; photo, video, portrait, night, timer, grid; OCR, QR, document scan), **Clock** (alarms, world clock, stopwatch, timer), **Calculator** (basic, scientific, programmer, converters), **Task Manager** (real CPU, RAM, GPU, disk, network per process, kill, priority), **Shield** (folded into Settings > Security: real scans and permission audit, no fake "0 Leaks").

**P2 (build after P1 is verified):** Mail (IMAP/SMTP/OAuth, threads, search, push), Calendar (all views, recurrence, CalDAV), Maps (OpenStreetMap, offline, directions), Weather (KAIN Sky, live API), Passwords/Keychain manager UI, KAIN Store (browse, install, update, uninstall, permission review, sandbox summary), Wallet, Voice Assistant (local, wake word and dictation, plug-in hook for my own AI model project, on-device by default), Android app support (Waydroid with window, clipboard, notification, and permission bridges; document known limits like Play Integrity and DRM), Windows app support (Wine/Proton, FEX or box64 on ARM), live captions (whisper.cpp), screen reader (Orca + Piper), braille (BRLTTY).

## 10. THE BOOT ANIMATION: HEARTBEAT WAVE (faithful, black, realistic)

Reference page: https://claude.ai/artifact/T9LJveSD29hTx6K9EANMVs and the full reference code at the end of this document. **The reference is the only source of truth.**
1. Delete the broken Tk port. On the Windows host preview, run the SAME reference HTML in WebView2/Electron/CEF.
2. Add a deterministic `?t=SECONDS` mode to the reference (freeze time, render that exact frame). Capture golden frames with Playwright at T = 0.2, 0.7, 1.5, 2.5, 3.5, 4.6, 5.0, 5.4, 6.0, 8.0 s at 390x844, 820x1180, and 1366x768 into `boot/golden/`.
3. Port the signal model, timing, colors, and layout to the real boot environment (static C or Rust on `/dev/fb0` or DRM/KMS, no GPU needed). Progress and status text come from real `kain-init` stages; if boot is slow keep beating on the baseline, if fast finish quickly. When ready, the next R spike ignites the logo.
4. Verify against the goldens: SSIM at or above 0.95 per frame, plus a pixel diff, then look at the frames yourself. Layout rules: HUD label above the bpm number with spacing; logo is ONE text run "◆ KAIN" with a soft glow; subtitle "OBSIDIAN NEON" clearly below with at least 14 px gap; no concentric circles behind text (only the single shockwave ring during ignition); trace fades out before the wordmark is fully visible; pure black background; font sizes use sane clamps.
5. Deliver: frame strips of every stage on all three sizes, a reduced-motion variant, matching shutdown and restart animations, low-battery and charging screens, an optional lub-dub sound through ALSA (silent if no audio), measured boot-time overhead under 300 ms, a waveform unit test (peak positions, RR variability range, no NaN), and the Settings toggle Heartbeat/Simple.

## 11. UNIQUE KAIN FEATURES (the identity)

KAIN Pulse (a live heartbeat-style system health strip with plain-language anomaly explanations), **Continuum** (handoff of apps, tabs, and documents; shared clipboard; file drop; notification and call relay; phone-as-webcam; tablet-as-second-display; local-network-first, end-to-end encrypted), **KAIN Vitals** (optional health app that can ingest data from external devices, including my own portable ECG analyzer project, shown with the same monitor-style renderer; clearly marked not a medical device, no diagnosis claims), Black Box recorder (rolling 30-minute system trace, secrets scrubbed, exportable), Time Machine for settings and apps (snapshot before every update, one-tap rollback), Safe Install (plain-language sandbox profile before install, trial sandbox with fake data), adaptive focus layouts, permission timeline and privacy receipts, local AI helper hooks (notification summaries, file search by meaning) on-device by default with opt-in for any network model. In `docs/FEATURE_RESEARCH.md` add at least 15 more researched, genuinely useful ideas with honest feasibility; build the ones that are real.

## 12. LINUX-POWER AND WINDOWS-PRODUCTIVITY EXTRAS

Package manager with atomic updates and rollback, containers and a Linux dev environment one command away, tiling mode and configurable dotfiles, shell scripting automation (Shortcuts-like automations built on it), Snap layouts and window groups, Task Manager and Resource Monitor, game mode (priority and compositor bypass), printing and scanning, remote desktop (RDP/VNC client and server), SSH/SFTP in Files, disk utility, network utility with real diagnostics, screen reader and magnifier, system-wide dark/light scheduling.

## 13. HARDWARE ENABLEMENT

HAL with clean interfaces; real stacks wired: GPU (Mesa, DRM/KMS), Wi-Fi (iwd or NetworkManager + firmware), Bluetooth (BlueZ; A2DP/HFP/LE Audio), audio (PipeWire + UCM), camera (libcamera/UVC), touchpad and touch (libinput gestures, palm rejection, stylus), battery/charging (UPower), brightness, suspend/resume, lid, sensors (iio-sensor-proxy, auto-rotate, proximity, light), GNSS, NFC, haptics, fingerprint (fprintd), thermal and fan, USB-C display, printing. Cellular (ModemManager/oFono, mmsd, SIM/eSIM, VoLTE/IMS, emergency calling that works without SIM and bypasses lock-screen blocks, flagged for carrier and regulatory certification before any public release). Phone port path: pick one well-supported reference phone from the postmarketOS/Droidian lists by research (document why), build its real image, and prepare, but do not flash, anything. `kain-hwreport` prints and saves a one-page report (GPU, Wi-Fi, Bluetooth, audio, touchpad, battery, fingerprint, IR camera, TPM, firmware needed and missing) from real enumeration, not guesses. Laptop target: Lenovo 83KF (Arc 140T, BE200, SOF/ALC287, I2C touchpad, TPM 2.0). Prepare the live USB package and `docs/FIRST_HARDWARE_BOOT.md`; I will run it and send photos and the report.

## 14. ACCESSIBILITY AND LANGUAGES

Screen reader (AT-SPI2 tree on every screen), magnifier, large text to 300%, color filters, high contrast, captions, voice and switch control, reduce motion, one-handed mode, dyslexia-friendly font, WCAG 2.2 AA checks. **Tamil, Hindi, and English are first-class** (HarfBuzz shaping verified in every app, Lohit or Noto fonts, input methods, locale formats), plus RTL support tested with a pseudo-locale.

## 15. RESEARCH (web search required, cite URL and date in `docs/RESEARCH.md`)

Current stable versions, known issues, and security status of: the Linux LTS kernel, Buildroot vs Alpine vs Debian as the userland base (decide with measurements of image size, build time, package availability, update story, and write `docs/STACK_DECISION.md`), wlroots, the UI toolkit (Slint vs Qt vs GTK vs Tauri/Electron for each app type; keep one native runtime for system apps and a web runtime only where a web engine is needed), browser engine options, LibreOffice/OnlyOffice embedding, pdfium/mupdf, Waydroid kernel requirements, ModemManager/oFono, UnifiedPush, PipeWire, libcamera, iwd, BlueZ, fprintd/libfprint supported readers, Lenovo 83KF Linux support (kernel needed, firmware blobs, suspend and touchpad quirks), postmarketOS/Droidian supported phones, Wine/Proton/FEX status, CVEs for everything shipped, licenses of all components and fonts. Prefer official docs; note conflicts and test them.

## 16. TEST PLAN (run everything, report everything; one command `make test-all`)

Each test has an ID, command, expected result, actual result, and evidence path. Failures become entries in `docs/BUGS.md` with root cause and fix.
- **T1 Build and boot:** clean builds for laptop x86_64, tablet x86_64/aarch64, phone aarch64; QEMU UEFI boot; services ACTIVE; 100-boot loop; safe mode, recovery, A/B rollback; live USB structure and checksums.
- **T2 Layout and visual:** the six-size matrix at 100% and 200%, light and dark, English/Tamil/Hindi. Automated checks: no clipped text, no overlap, nothing outside its parent, touch targets at least 44 px, contrast at least 4.5:1, font at least 12 px. Fail the build on any violation. Web UIs use Playwright bounding-box assertions and golden screenshots; native UIs use accessibility tree dumps plus QEMU screendumps. **You also view and critique the key screenshots.**
- **T3 Apps:** every feature of every app in every state (empty, loading, error, filled), persistence across restart, keyboard and touch, fuzzed rapid input, 10-minute memory growth. Classify each feature `REAL`, `STORED`, or `MOCK` in `docs/APP_STATUS.md`; shipped code may contain no `MOCK`.
- **T4 KAIN Files:** a corpus in `tests/fixtures/files/` with two real files per format, broken and huge files, Tamil/Hindi/emoji/long names; Playwright tests for browse, search, copy/move/delete/restore, rename, compress/extract, opening every format, editing and saving docx/csv/text and reopening, annotating a PDF, cropping an image, albums; fuzz zip/image/PDF/docx parsers; checksum integrity before and after operations.
- **T5 KAIN Web:** automated tests against the real engine with remote debugging: 10 tabs, YouTube playback (time advances), quality change, fullscreen, picture-in-picture, file download with checksum, PWA install, tracker blocking, camera permission grant and deny, bookmark persistence after restart, tab crash recovery, offline behavior. Record results with dates in `docs/BROWSER_TEST_RESULTS.md`.
- **T6 Boot animation:** golden-frame SSIM, timing, reduced motion, frame strips viewed.
- **T7 Security:** attack tests inside the VM (brute force with the UI bypassed, biometric refused after reboot, audit tamper detection, sandbox escape attempts, vault read from a sandboxed app, firewall rules, DNS leak block), TPM2 + LUKS2 with swtpm, fuzzing of parsers, SBOM and CVE scan, static analysis (clippy, cppcheck, shellcheck).
- **T8 Performance:** every target in section 4 measured and compared with Ubuntu/Android/Windows baselines; 24-hour VM soak with scripted interaction; memory leak and log growth checks.
- **T9 Accessibility and localization:** keyboard-only use, screen-reader tree dumps, 200% and 300% text, Tamil/Hindi shaping, RTL pseudo-locale.
- **T10 Hardware readiness:** live USB and `kain-hwreport` prepared for the Lenovo 83KF; fingerprint, IR camera, and TPM sections based on raw enumeration.
- **T11 CI:** one pipeline builds everything, boots in QEMU, runs all tests, uploads screenshots and logs to `evidence/`, and fails on any overlap, clip, console error, or MOCK in shipped code.

## 17. WORK ORDER (phases with exit criteria)

1. **Phase 0:** baseline testing (section 3). Exit: `BASELINE_REPORT.md`, fix list, reality audit.
2. **Phase 1:** repo hygiene (lock, branch, freeze Tk to `legacy/`, merge duplicate cores, remove marketing strings), research, stack and base-distro decision, design language and design tokens. Exit: decisions written, measurements attached.
3. **Phase 2:** boot animation rebuilt and verified against goldens (small, visible win).
4. **Phase 3:** core image: init, boot chain, performance work to hit targets, device detection and live profile switching, compositor and gestures, adaptive shell on all three sizes. Exit: six-size matrix clean, boot targets measured.
5. **Phase 4:** security core in the real image (authd, PAM, polkit, fingerprint with virtual reader, permission broker with real indicators, TPM2 + LUKS2, firewall, VPN), lock screen and Security settings UI. Exit: attack tests pass inside the VM.
6. **Phase 5:** KAIN Files standalone, then embedded as the system file manager and chooser. Exit: T4 passes and screenshots reviewed.
7. **Phase 6:** KAIN Web with a real engine, update pipeline, and T5 passing.
8. **Phase 7:** Settings, Terminal, Phone, Messages, Contacts, Camera, Clock, Calculator, Task Manager to P1 with real data. Then the unique features (Pulse, Continuum, Black Box, Time Machine, Safe Install, Vitals).
9. **Phase 8:** P2 apps and compatibility layers (Mail, Calendar, Maps, Weather, Store, Waydroid, Wine), accessibility stack, localization polish.
10. **Phase 9:** full retest (everything in section 16), alignment and craft review sweep, performance report, security report, `docs/INCOMPLETE.md`, `docs/DEVICE_COMPLETENESS.md`, three boot guides (laptop, tablet, phone) with VERIFIED labels, `docs/FINAL_REPORT.md` with a screenshot contact sheet and an honest scorecard.
11. **Hardware handoff:** prepare the live USB package and checklist; wait for my physical test results; update statuses honestly.
After every phase: run the full test suite, update docs, commit, and print what you saw, what you changed, and what is still broken.

## 18. DEFINITION OF DONE

All sections built to the extent verified; every test run and reported; every screenshot actually viewed; boot animation matches goldens; no fake data on any screen; apps consolidated as described; KAIN Files and KAIN Web real and tested; security features attack-tested in the VM; performance targets measured and published with honest comparisons; the three-device images boot in QEMU; hardware package ready for my Lenovo test; `docs/INCOMPLETE.md` complete and honest, with percentages that count only verified items.

## START NOW
Create the lock file and branch, confirm you can view images, then run Phase 0 completely before you edit anything. Report at the end of each phase with evidence paths and a plain description of what you saw. Do not ask me questions; log decisions in `docs/DECISIONS.md`.

## 19. DESIGN DISCIPLINE (design comes before the apps, and is checked after)

1. **Research and people.** Write `docs/design/PERSONAS.md` with at least six realistic personas (a student, a developer, a parent with kids, a person who relies on a screen reader, a low-bandwidth rural user, a privacy-sensitive professional), their top 10 tasks each, and the devices they use. Every app's feature list must trace to these tasks.
2. **Information architecture and flows.** Map the system: lock screen, home, app launch, multitasking, notifications, settings, file handling, sharing, search, accounts, setup. Draw flows for the 30 most common tasks (call someone, read a message, open a document, connect to Wi-Fi, take a photo, install an app, restore a backup, recover a forgotten PIN). Count taps and aim for the fewest.
3. **Design system.** `docs/DESIGN_LANGUAGE.md` plus code: tokens (color, type, space, radius, elevation, motion), a component library (buttons, lists, sheets, dialogs, sliders, toggles, tabs, toasts, menus, text fields, pickers), an icon set of at least 400 icons drawn on one grid with a consistent stroke, an illustration style for empty states, a sound pack (boot, unlock, notification, error, camera, charging; short, quiet, original), a haptics map, a motion spec (spring parameters, durations), a wallpaper set (static and live heartbeat), and brand assets (logo, wordmark, installer art). Fonts must have open licenses (OFL) and real Tamil, Hindi, and Latin coverage in multiple weights.
4. **Voice and tone guide and a copy deck.** All user-facing text lives in one string catalog, reviewed for clarity, brevity, and kindness.
5. **Prototype and review before heavy build.** For the shell, Files, Web, Settings, and lock screen: a hi-fi clickable prototype (HTML is fine) at three device sizes, reviewed with a design rubric.
6. **Design rubric (1 to 5 each, written scores in `docs/design/REVIEWS.md`):** hierarchy, alignment and spacing, consistency, density, contrast and legibility, motion quality, empty and error states, discoverability, touch ergonomics, delight without clutter. Every screen needs an average of at least 4.5 and no score below 4 before it counts as done. Run the rubric against screenshots at all six sizes, light and dark, in English, Tamil, and Hindi.
7. **Usability tests by script.** Write 20 task scripts (for example "set a PIN and enroll a finger", "find a PDF from last week and annotate it") and execute them with the automated driver, recording taps, time, and failures. Fix anything that takes more than 8 steps or fails.

## 20. DEVELOPER PLATFORM (an OS lives or dies by this)

KAIN SDK with stable, versioned APIs (notifications, files via portals, permissions, sharing/intents, widgets, background tasks, accounts, push, camera, location, payments hooks later), languages (Rust and C/C++ natively, web apps and PWAs, plus one cross-platform UI path chosen by evidence), the `kain` CLI (`new`, `build`, `run`, `test`, `sign`, `publish`, `emulate`), emulator profiles for phone, tablet, and laptop (QEMU-based, with touch and sensors simulation), app manifest and permission declaration format, signed `.kaip` packages, a documented API stability and deprecation policy, five complete sample apps (notes, weather, file tool, chat client, game), API reference and tutorials, a self-hostable **KAIN Store** backend (upload, automated review with static analysis and malware scan, signing, transparency log, ratings, updates, delta downloads), opt-in crash reporting, and a contributor guide.

## 21. SERVICES AND BACKEND (self-hostable, end-to-end encrypted by default)

KAIN ID (accounts, devices, recovery), sync (settings, contacts, calendar, notes, passwords, bookmarks, tabs), encrypted backup and restore, Find My Device network, push (UnifiedPush server plus an FCM-compatible bridge for Android apps), OTA update server (signed manifests, delta updates, staged rollouts, rollback, channels: stable, beta, dev), Continuum relay for devices that cannot connect directly, store backend. Deploy with a single `docker compose up`, with metrics, backups, a load test, and a security review. No service may read user content.

## 22. FAMILY, WORK, AND SHARED DEVICES

Multi-user and guest accounts, kids profiles (screen time, app and web limits, safe browsing, local-only reports), work profile separated from personal (separate storage, apps, and notifications), a lightweight policy mechanism (declarative file for encryption required, password rules, allowed apps, update windows, remote wipe), kiosk mode, shared-device fast user switching.

## 23. GAMING, MEDIA, AND PERIPHERALS

Game mode (CPU and GPU priority, notification suppression, compositor bypass for fullscreen), Vulkan and OpenGL via Mesa, gamepad mapping, Proton support path, low-latency audio, HDR basics where the display supports it, codecs (H.264, H.265, VP9, AV1, AAC, Opus, FLAC) with hardware decode, Bluetooth LE Audio, casting and screen mirroring using open protocols, printing and scanning (CUPS, driverless IPP, SANE), external displays and docks, USB4/Thunderbolt device authorization, Wi-Fi Direct, NFC, USB-C power delivery info, webcams, MIDI, drawing tablets.

## 24. INSTALLER, SETUP, AND RECOVERY

Graphical, accessible installer (language, keyboard, Wi-Fi, disk choice with a clear visual of what will be erased, encryption setup, account, privacy choices, theme), dual-boot-safe partitioning that never touches a disk without explicit confirmation, Secure Boot key and MOK enrollment helper, import from Windows (documents, browser data, photos) read-only, first-run setup assistant, recovery environment (repair boot, restore from backup, reset password with recovery key, factory reset, reinstall keeping data), bootable rescue USB.

## 25. RELEASE ENGINEERING AND SUPPLY CHAIN

Reproducible builds (verify with two independent builds and a diff), pinned dependencies with hashes, signing key policy (offline root key, release keys, rotation, documented in `docs/SECURITY.md`), SBOM in SPDX or CycloneDX, build provenance, vulnerability response policy (triage times, patch SLAs, advisories), LTS plan and versioning scheme, update channels, release notes template, crash and regression triage process, branch strategy, CI pipeline with caching and nightly full runs.

## 26. LEGAL, COMPLIANCE, AND RESPONSIBILITY (document honestly; do not claim certification)

License inventory and compliance (GPL source offer, attribution in `THIRD_PARTY_NOTICES.md`), trademark check (no copied logos or names from Apple, Google, Microsoft, Meta, Mozilla), codec and patent notes, privacy policy and terms drafts, data-protection mapping (India DPDP, GDPR), accessibility conformance statement, emergency-calling and radio regulatory notes (needs real certification before any public release; list exactly what), export-control note for cryptography, `SECURITY.md` with a disclosure process.

## 27. DOCUMENTATION AND COMMUNITY

User manual (task-based, with screenshots), admin and deployment guide, developer docs, architecture book (one chapter per subsystem with diagrams), troubleshooting guide, FAQ, boot and install guides for laptop, tablet, and phone with VERIFIED labels, contributing guide, code of conduct, glossary. Every command in every guide is executed verbatim by QA (docs as tests).

## 28. TRACEABILITY (so nothing in this spec is silently dropped)

Give every numbered requirement in this spec an ID (for example `S7.3`). Maintain `docs/ops/SPEC_COVERAGE.md` mapping each ID to its tasks, tests, evidence, and status (`verified`, `partial`, `blocked-on-human`, `not-feasible-with-reason`, `todo`). Coverage percentages count only `verified` items.

---

## APPENDIX: REFERENCE BOOT ANIMATION CODE (HTML/canvas, the source of truth for section 10)

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>KAIN_OS Heartbeat Boot v2</title>
<meta name="claude:search" content="Boot animation preview for KAIN_OS, a custom operating system. A realistic bedside-monitor ECG trace with a calibration pulse, medically shaped heartbeats with natural rate variation, fading phosphor trail, live bpm readout and optional heartbeat sound, ending as the last beat ignites a glowing KAIN diamond logo. Has Replay and Sound buttons.">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>💓</text></svg>">
<style>
:root{--bg:#000;--fg:#f5f3ff;--muted:#a78bfa;--accent:#ec4899;--green:#34d399}
@media (prefers-color-scheme:dark){:root{--bg:#000;--fg:#f5f3ff;--muted:#a78bfa;--accent:#ec4899}}
:root[data-theme="dark"]{--bg:#000;--fg:#f5f3ff;--muted:#a78bfa;--accent:#ec4899}
:root{box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}
html,body{height:100%;margin:0;background:var(--bg);color:var(--fg);font-family:"Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif;overflow:hidden}
canvas{position:fixed;inset:0;width:100%;height:100%;display:block}
#hr{position:fixed;left:5%;top:calc(64px + env(safe-area-inset-top,0px));pointer-events:none}
#hr .lead{font-size:11px;letter-spacing:.22em;color:var(--muted);text-transform:uppercase;opacity:.85}
#hr .num{display:flex;align-items:baseline;gap:10px;margin-top:4px;font-variant-numeric:tabular-nums}
#hr b{font-size:clamp(40px,8vw,64px);font-weight:300;color:var(--accent);text-shadow:0 0 14px rgba(236,72,153,.35);line-height:1}
#hr i{font-style:normal;font-size:13px;color:var(--muted);letter-spacing:.15em}
#heart{display:inline-block;color:var(--accent);font-size:clamp(22px,4vw,30px);transition:transform .28s cubic-bezier(.2,.9,.3,1.2);text-shadow:0 0 14px rgba(236,72,153,.8)}
#brand{position:fixed;left:0;right:0;top:50%;text-align:center;font-weight:700;font-size:clamp(34px,9vw,84px);letter-spacing:.6em;opacity:0;transform:translateY(-50%);text-shadow:0 0 18px rgba(236,72,153,.45),0 0 48px rgba(139,92,246,.3);pointer-events:none;padding-left:.6em;will-change:transform,opacity}
#brand small{display:block;margin-top:14px;font-size:clamp(11px,2.2vw,15px);letter-spacing:.35em;font-weight:400;color:var(--muted)}
#status{position:fixed;left:0;right:0;bottom:calc(48px + env(safe-area-inset-bottom,0px));text-align:center;font-size:13px;letter-spacing:.2em;color:var(--muted);text-transform:uppercase}
#bar{position:fixed;left:15%;right:15%;bottom:calc(30px + env(safe-area-inset-bottom,0px));height:2px;background:rgba(167,139,250,.2);border-radius:2px;overflow:hidden}
#bar i{display:block;height:100%;width:0;background:linear-gradient(90deg,#8b5cf6,#ec4899,#22d3ee);box-shadow:0 0 10px #ec4899}
.btns{position:fixed;top:calc(14px + env(safe-area-inset-top,0px));right:14px;display:flex;gap:8px}
.btns button{background:transparent;color:var(--fg);border:1px solid rgba(167,139,250,.5);border-radius:20px;padding:8px 16px;font-size:13px;cursor:pointer;opacity:.75}
.btns button:hover,.btns button:focus-visible{opacity:1;border-color:var(--accent);outline:none}
</style>
</head>
<body>
<canvas id="c" aria-label="Realistic heartbeat ECG boot animation"></canvas>
<div id="hr"><div class="lead">ECG · Lead II · 25 mm/s</div><div class="num"><span id="heart">♥</span><b id="bpm">--</b><i>bpm</i></div></div>
<div id="brand" aria-hidden="true">◆ KAIN<small>OBSIDIAN NEON</small></div>
<div id="status">Initializing monitor</div>
<div id="bar"><i id="fill"></i></div>
<div class="btns"><button id="snd" type="button">Sound off</button><button id="replay" type="button">Replay</button></div>
<script>
(function(){
var c=document.getElementById('c'),ctx=c.getContext('2d');
var brand=document.getElementById('brand'),statusEl=document.getElementById('status'),fill=document.getElementById('fill');
var hrEl=document.getElementById('hr'),bpmEl=document.getElementById('bpm'),heart=document.getElementById('heart'),barEl=document.getElementById('bar');
var reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
var W,H,dpr,grid,mm,pxPerSec,yArr,tArr;
var T0=.5, TC=4.6, MAXR=0;
var start,lastTau,nextR,pulse,soundOn=false,actx=null;

/* ---------- deterministic randomness so every boot is the same "person" ---------- */
function mulberry32(a){return function(){a|=0;a=a+0x6D2B79F5|0;var t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
var rng=mulberry32(7),beats=[];
(function(){var tR=1.15;while(tR<24){
  var resp=Math.sin(2*Math.PI*tR/4.6);                       /* respiratory sinus arrhythmia */
  var RR=.83*(1+.045*resp+.024*(rng()-.5));                   /* ~72 bpm with natural variability */
  beats.push({t:tR,RR:RR,ts:Math.sqrt(RR/.83),a:1+.04*resp+.03*(rng()-.5)});
  tR+=RR}})();
var tIgn=0;for(var i=0;i<beats.length;i++){if(beats[i].t>=TC-T0){tIgn=T0+beats[i].t;break}}

/* ---------- ECG model: sum of Gaussians for P, Q, R, S, T (times in seconds from R peak) ---------- */
function g(d,m,s){var x=d-m;return Math.exp(-(x*x)/(2*s*s))}
function sstep(x){x=x<0?0:x>1?1:x;return x*x*(3-2*x)}
function sig(tau){
  var v=0;
  /* 1 mV calibration pulse at the start of the strip, like a real monitor */
  v+=.7*sstep((tau-.12)/.012)*(1-sstep((tau-.42)/.012));
  for(var i=0;i<beats.length;i++){var b=beats[i],d=tau-b.t;if(d<-.45||d>.75)continue;var ts=b.ts;
    v+=b.a*(.14*g(d,-.19,.022)-.10*g(d,-.032,.0085)+1.0*g(d,0,.0125)-.20*g(d,.031,.011)+.30*g(d,.27*ts,.043*ts));}
  /* baseline wander (breathing) + tiny electrode noise */
  v+=.028*Math.sin(6.2832*.22*tau)+.012*Math.sin(6.2832*.61*tau+1.3);
  v+=.006*Math.sin(tau*131.7)+.004*Math.sin(tau*377.3+2.1)+.003*Math.sin(tau*811+.4);
  return v}
function env(tau){var e=0;for(var i=0;i<beats.length;i++){var d=tau-beats[i].t;if(d<-.3||d>.7)continue;e+=g(d,0,.05)+.55*g(d,.31,.06)}return e>1?1:e}

/* ---------- sizing, cached ECG paper grid ---------- */
function resize(){
  dpr=Math.min(window.devicePixelRatio||1,2);W=innerWidth;H=innerHeight;
  c.width=W*dpr;c.height=H*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);
  mm=Math.max(6,Math.min(W,H)/52);pxPerSec=W/3.2;MAXR=Math.hypot(W,H)*.6;
  yArr=new Float32Array(W+2);tArr=new Float32Array(W+2).fill(-999);lastTau=null;
  grid=document.createElement('canvas');grid.width=W*dpr;grid.height=H*dpr;
  var gx=grid.getContext('2d');gx.setTransform(dpr,0,0,dpr,0,0);
  var ox=0,oy=H*.52%mm;
  for(var x=ox,n=0;x<=W;x+=mm,n++){gx.strokeStyle=n%5===0?'rgba(139,92,246,.075)':'rgba(139,92,246,.028)';gx.lineWidth=n%5===0?1:.6;gx.beginPath();gx.moveTo(x,0);gx.lineTo(x,H);gx.stroke()}
  for(var y=oy,m=0;y<=H;y+=mm,m++){gx.strokeStyle=m%5===0?'rgba(139,92,246,.075)':'rgba(139,92,246,.028)';gx.lineWidth=m%5===0?1:.6;gx.beginPath();gx.moveTo(0,y);gx.lineTo(W,y);gx.stroke()}
}
addEventListener('resize',resize);

/* ---------- optional heartbeat sound (lub-dub) ---------- */
function thump(f0,f1,vol,when){
  var o=actx.createOscillator(),gn=actx.createGain();o.type='sine';
  o.frequency.setValueAtTime(f0,when);o.frequency.exponentialRampToValueAtTime(f1,when+.12);
  gn.gain.setValueAtTime(0,when);gn.gain.linearRampToValueAtTime(vol,when+.008);gn.gain.exponentialRampToValueAtTime(.001,when+.16);
  o.connect(gn);gn.connect(actx.destination);o.start(when);o.stop(when+.2)}
function lubdub(){if(!soundOn||!actx)return;var n=actx.currentTime;thump(72,44,.55,n);thump(88,52,.32,n+.3)}
document.getElementById('snd').addEventListener('click',function(){
  soundOn=!soundOn;this.textContent=soundOn?'Sound on':'Sound off';
  if(soundOn&&!actx){try{actx=new (window.AudioContext||window.webkitAudioContext)()}catch(e){soundOn=false}}
  if(actx&&actx.state==='suspended')actx.resume()});

/* ---------- colour helper: violet -> pink -> cyan ---------- */
var stops=[[139,92,246],[236,72,153],[34,211,238]];
function col(t){t=(t<0?0:t>1?1:t)*2;var i=t>=1?1:0,f=t-i,a=stops[i],b=stops[i+1];return[a[0]+(b[0]-a[0])*f|0,a[1]+(b[1]-a[1])*f|0,a[2]+(b[2]-a[2])*f|0]}
function clamp(x){return x<0?0:x>1?1:x}
var STAGES=[[0,'Initializing monitor'],[.15,'Starting services'],[.4,'Securing system'],[.62,'Connecting network'],[.82,'Loading apps'],[1,'Ready']];

function onBeat(b){
  pulse=1;bpmEl.textContent=Math.round(60/b.RR);
  heart.style.transform='scale(1.4)';setTimeout(function(){heart.style.transform='scale(1)'},120);
  lubdub()}

function frame(now){
  var t=reduce?9:(now-start)/1000,tau=t-T0;
  ctx.clearRect(0,0,W,H);
  var baseY=H*.52,amp=Math.min(H*.21,160);
  var introA=clamp(t/T0),out=clamp((t-tIgn)/.9);
  /* paper grid */
  ctx.globalAlpha=introA*(1-.65*out);ctx.drawImage(grid,0,0,W,H);ctx.globalAlpha=1;
  /* HUD + progress */
  var prog=clamp((t-T0)/(tIgn-T0));
  fill.style.width=(prog*100).toFixed(1)+'%';
  for(var s=STAGES.length-1;s>=0;s--){if(prog>=STAGES[s][0]){if(statusEl.textContent!==STAGES[s][1])statusEl.textContent=STAGES[s][1];break}}
  hrEl.style.opacity=(t>T0?1:0)*(1-clamp((t-tIgn)/.6));
  barEl.style.opacity=1-out;statusEl.style.opacity=1-out*.85;

  if(!reduce&&tau>=0){
    /* feed the strip: one sample per pixel of sweep, exactly like a monitor */
    var dt=1/pxPerSec;if(lastTau===null){lastTau=tau-dt}
    var guard=0;
    for(var tt=lastTau+dt;tt<=tau&&guard<400;tt+=dt,guard++){
      var x=Math.floor((tt*pxPerSec)%W);yArr[x]=baseY-amp*sig(tt);tArr[x]=tt;lastTau=tt}
    while(nextR<beats.length&&beats[nextR].t<=tau){if(t<tIgn+3)onBeat(beats[nextR]);nextR++}
    pulse*=.92;
    var headX=Math.floor((tau*pxPerSec)%W);
    /* beat flash behind the head */
    if(pulse>.02&&out<1){var hy=yArr[headX]||baseY;
      var gl=ctx.createRadialGradient(headX,hy,0,headX,hy,Math.min(W,H)*.45);
      gl.addColorStop(0,'rgba(236,72,153,'+(pulse*.12*(1-out))+')');gl.addColorStop(1,'rgba(0,0,0,0)');
      ctx.fillStyle=gl;ctx.fillRect(0,0,W,H)}
    /* phosphor trace: fresh = bright, old = faded, with the classic erase gap ahead of the head */
    var life=W/pxPerSec*.92,gap=Math.max(26,W*.035),CH=5;
    ctx.lineCap='round';ctx.lineJoin='round';ctx.globalCompositeOperation='lighter';
    for(var x0=0;x0<W-1;x0+=CH){
      if(tArr[x0]<-900)continue;
      var ahead=(x0-headX+W)%W;if(ahead>0&&ahead<gap)continue;
      var age=tau-tArr[x0];if(age<0||age>life)continue;
      var a=Math.pow(1-age/life,1.5)*(1-out);if(a<.02)continue;
      var cc=col(x0/W);
      ctx.beginPath();ctx.moveTo(x0,yArr[x0]);
      var ok=true;
      for(var j=1;j<=CH&&x0+j<W;j++){var xx=x0+j;if(tArr[xx]<-900||Math.abs(tArr[xx]-tArr[xx-1])>.06){ok=false;break}ctx.lineTo(xx,yArr[xx])}
      if(!ok&&j<2)continue;
      ctx.strokeStyle='rgba('+cc[0]+','+cc[1]+','+cc[2]+','+(a*.07).toFixed(3)+')';ctx.lineWidth=5;ctx.stroke();
      ctx.strokeStyle='rgba('+Math.min(255,cc[0]+40)+','+Math.min(255,cc[1]+40)+','+Math.min(255,cc[2]+40)+','+a.toFixed(3)+')';ctx.lineWidth=1.9;ctx.stroke()}
    ctx.globalCompositeOperation='source-over';
    /* bright writing head */
    if(out<1){var hy2=yArr[headX]||baseY,hg=ctx.createRadialGradient(headX,hy2,0,headX,hy2,16);
      hg.addColorStop(0,'rgba(255,255,255,'+(.95*(1-out))+')');hg.addColorStop(.35,'rgba(244,114,182,'+(.5*(1-out))+')');hg.addColorStop(1,'rgba(244,114,182,0)');
      ctx.fillStyle=hg;ctx.beginPath();ctx.arc(headX,hy2,16,0,7);ctx.fill()}
  }
  if(!reduce&&t<T0){ /* power-on dot */
    ctx.fillStyle='rgba(196,181,253,'+(.5+.5*Math.sin(t*14))+')';ctx.beginPath();ctx.arc(3,baseY,4,0,7);ctx.fill()}

  /* ignition: the last beat becomes the logo */
  var ig=reduce?1:clamp((t-tIgn)/1.3);
  if(ig>0){
    var e=reduce?0:env(tau),cx=W/2,cy=H/2,R=Math.min(W,H)*(.2+.18*ig+.05*e);
    var bg=ctx.createRadialGradient(cx,cy,0,cx,cy,R);
    bg.addColorStop(0,'rgba(236,72,153,'+(.30*ig*(.8+.2*e))+')');bg.addColorStop(.5,'rgba(139,92,246,'+(.14*ig)+')');bg.addColorStop(1,'rgba(34,211,238,0)');
    ctx.fillStyle=bg;ctx.fillRect(0,0,W,H);
    if(!reduce){var rr=sstep(clamp((t-tIgn)/1.4))*MAXR,ra=1-clamp((t-tIgn)/1.4);
      if(ra>0){ctx.strokeStyle='rgba(236,72,153,'+(.55*ra)+')';ctx.lineWidth=2.5;ctx.beginPath();ctx.arc(cx,cy,rr,0,7);ctx.stroke();
        ctx.strokeStyle='rgba(34,211,238,'+(.3*ra)+')';ctx.lineWidth=1.2;ctx.beginPath();ctx.arc(cx,cy,rr*.82,0,7);ctx.stroke()}}
    var wm=sstep(clamp((t-tIgn-.15)/1.0));
    brand.style.opacity=wm;brand.style.letterSpacing=(.6-.3*wm)+'em';brand.style.paddingLeft=(.6-.3*wm)+'em';
    brand.style.transform='translateY(-50%) scale('+(1+.035*e)+')';
  }
  if(!reduce)requestAnimationFrame(frame)}

function begin(){start=performance.now();nextR=0;pulse=0;lastTau=null;tArr.fill(-999);bpmEl.textContent='--';brand.style.opacity=0;
  fill.style.width='0%';statusEl.textContent=STAGES[0][1];
  if(reduce){bpmEl.textContent='72'}requestAnimationFrame(frame)}
document.getElementById('replay').addEventListener('click',begin);
resize();begin();
})();
</script>
</body>
</html>
```

