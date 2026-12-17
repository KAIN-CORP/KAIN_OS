# KAIN_OS Code Smells & Stub Audit (`CODE_SMELLS.md`)

> **Date:** 2026-12-17  
> **Branch:** `reality-reset`  
> **Pattern Searched:** `TODO|FIXME|stub|mock|placeholder|simulat|fake|hardcode|not implemented` (case-insensitive)  
> **Scope:** Active source & test trees (`*.py`, `*.rs`, `*.c`, `*.h`, `*.slint`, `*.sh`, `*.html`, `*.js`, `*.ts`, `*.toml`, `*.json`, `*.mk`, `Makefile`), excluding `legacy/`, `build/buildroot*`, `build/br-output*`, `build/test_*`, `boot/frames/`, `dist/`, `evidence/`, `.git/`, `target/`, `__pycache__/`, and `docs/`.

---

## 1. Summary Totals

- **Total Active Files Matched:** `79`
- **Total Line Hits:** `257`
- **Frozen in `legacy/` (excluded from active totals):** `tools/simulator/**`, `boot/kain_boot.py`, `boot/tools/capture_frames.py`, `boot/preview.html`, `tools/animations/kain_boot_animations.py`, `tools/splash/**`

---

## 2. Hits by Remediation Category

### Category A — Active Native OS / Apps / Boot / Build (High Priority Fixes in M3–M7)

| File | Hits | Sample Line(s) & Smell | Remediation Target |
| :--- | :---: | :--- | :--- |
| `services/updates/src/main.rs` | 12 | L85, L93, L214–254: QEMU file-based slot simulation (`/var/kain-update/`) writing stub bytes instead of verifying real signed rootfs image chunks | M7 (`test-images` / honest OTA scope in `INCOMPLETE.md`) |
| `apps/slint/crates/kain-apps/src/apps.rs` | 5 | L310, L341, L376, L436–439: Explicit `[MODEM SIMULATOR]` / `[MODEM-SIM]` mode in Phone/Messages when hardware WWAN is absent | Keep strictly gated behind explicit `[MODEM SIM]` user toggle; never auto-enable |
| `apps/slint/crates/kain-apps/ui/messages.slint` | 4 | L18, L23, L38, L71: `[MODEM SIMULATOR]` default banner, `SIM RX` button, placeholder input (plus hardcoded `+1-555-KAIN` on L31) | M3 (remove fake `+1-555-KAIN`; retain honest `[MODEM SIM]` tag) |
| `apps/slint/crates/kain-apps/ui/continuum.slint` | 3 | L55, L56, L61: `LineEdit` placeholder texts | M3 (defer standalone `kain-continuum` from primary dock) |
| `apps/slint/crates/kain-apps/ui/shell.slint` | 1 | L763: PIN `LineEdit` placeholder (`"PIN..."`) | M3 (acceptable input hint; remove hardcoded `"1234"` in `shell.rs:234`) |
| `apps/slint/crates/kain-apps/ui/terminal.slint` | 1 | L63: Command `LineEdit` placeholder | M3 (style dark input box; acceptable input hint) |
| `Makefile` | 2 | L71, L80: `"no Makefile yet (Phase 0 stub)"` warnings in `services` / `sdk` targets | M7 (replace with real `make test-all` T1–T9 targets) |
| `build/scripts/download-buildroot.sh` | 1 | L14: `BR_SHA256="PLACEHOLDER_REPLACE_WITH_REAL_SHA"` | M7 (populate verified Buildroot `2024.02.5` SHA-256) |
| `security/permissions/kain_portal.c` | 1 | L3: Comment referencing replacement of Python `permission_broker` simulation | M3 / M5 (wire `org.freedesktop.portal.Desktop` D-Bus shim) |
| `services/networking/network_daemon.c` | 1 | L3: Comment referencing replacement of hardcoded mock interfaces | Clean (historical comment only) |
| `services/settings/system_settings.json` | 2 | L104–105: `"/fake/a.jpg"`, `"/fake/b.jpg"` sample wallpaper paths | M3 (replace with real default wallpaper assets or empty array) |
| `services/store/installed_apps.json` | 2 | L57, L93: `"mastodon"`, `"todoist"` (matched `todo` substring) | Benign app IDs |
| `tools/release/build_baremetal_linux_usb.sh` | 1 | L229: `"fakeroot"` Buildroot tool invocation | Benign (`fakeroot` utility) |

*Note:* Additional active `FAKE` / hardcoded items that do not contain those literal keywords (discovered during `REALITY_AUDIT.md`) are also tracked for M3–M6:
- `apps/slint/crates/kain-apps/src/main.rs:33-36`, `shell.rs:268`, `apps/web/kain_web.c:146-152` (hardcoded `clips=0 overlaps=0`) -> M3, M6
- `apps/slint/crates/kain-apps/src/shell.rs:234` (hardcoded PIN `"1234"` fallback) -> M3
- `apps/slint/crates/kain-apps/src/universal.rs:35-51` (fabricated 3 portal grants), `160-169` (static 6-pkg catalog), `571` (`"kain-os-default-luks2-key"`) -> M3

---

### Category B — Host Python Services, Security, SDK, & Hardware Probers

| File | Hits | Sample Line(s) & Smell | Remediation Target |
| :--- | :---: | :--- | :--- |
| `sdk/kain_safe_install.py` | 8 | L4–95: Trial sandbox directory populated with `README_FAKE_DATA.txt` / `"fake-seed-only"` | Documented host trial fixture only; not shipped as OS sandbox |
| `sdk/kain_ui/system.py` | 7 | L7–94: `PermissionResult` `simulate=False` flag returning `"simulated"` when requested | Keep `simulate=False` default; deprecate Tk host UI helpers |
| `services/hardware/device_detector.py` | 6 | L3, L32, L125–128: `SIMULATED_PROFILES` & `DeviceDetector.simulate()` test harness | Test-only helper; ensure runtime uses real DMI/sysfs signals |
| `services/hardware/kain_device_detect.py` | 5 | L7, L234–270: `SIMULATED_DEVICES` & `detect_simulated()` | Test-only helper |
| `services/accessibility/kain_accessibility_manager.py` | 4 | L140, L231, L402, L441: Simulated Live Caption, AssistiveTouch, Smart Invert, Sound Recognition | Replace with real `kain-access` / `AT-SPI2` + Slint/compositor flags (M3, M7) |
| `services/auth/kain_authd.py` | 4 | L30 (`"not implemented"` gaps note), L772, L873–874 (`simulate_reboot`) | Honest gap note; add `vault_seal`/`vault_unseal`/`is_unlocked` (M3) |
| `services/safety/kain_emergency_sos.py` | 4 | L45–70, L304: Simulated crash/fall detection & simulated GPS coordinates | Document as unverified host prototype in `INCOMPLETE.md` |
| `services/store/kain_app_catalog.py` | 4 | L33 (`mastodon`), L70 (`todoist`), L241–244 (`tools/simulator/kain_*_browser.py` stale paths) | Update/deprecate stale `tools/simulator` paths or point to `legacy/simulator/` |
| `services/auth/kain-authctl.py` | 1 | L73: `"reboot": "simulate_reboot"` command mapping | Test helper |
| `services/auth/virtual_fprint.py` | 1 | L107: Virtual fingerprint touch simulation | Explicitly labeled virtual fixture (83KF has no HW reader) |
| `services/bridge/kain_bridge.py` | 1 | L80: Comment (`"never fakes this"`) | Clean |
| `services/hal/kain_host.py` | 1 | L7: Comment (`"never fake success"`) | Clean |
| `interfaces/hal/sensors.h` | 2 | L23, L29: `is_mock`, `set_mock_data` HAL interface fields | Guard behind test flag; never enable in production OS |
| `interfaces/hal/modem.h` | 1 | L29: `is_mock` HAL interface field | Guard behind test flag |
| `sdk/kain_ui/components.py` | 2 | L140, L144: Tk `search_bar` `placeholder` param | Legacy Tk helper |
| `security/network/kain_crypto_comms.py` | 2 | L55, L150: Simulated 20ms PCM encrypted audio frame | Host crypto self-test |
| `security/boot/verified_boot.py` | 1 | L4: Simulates & validates root-of-trust signature chain | Document real `dm-verity` gap in `INCOMPLETE.md` |
| `security/firewall/kain_firewall_audit.py` | 1 | L56: Simulated test packets | Audit unit helper |
| `security/privacy/kain_permission_broker.py` | 1 | L9: Comment (`"never faked"`) | Clean |
| `shell/personalization/wallpaper_engine.py` | 2 | L193, L197: `VIDEO_LOOP (placeholder)` frame generator | M3/M7: implement or remove `VIDEO_LOOP` placeholder |
| `shell/wm/kain_window_manager.py` | 1 | L297: Comment (`"thumbnail placeholders"`) | Host WM model |

---

### Category C — Host CLI Tools, Packaging, & Legacy Launchers

| File | Hits | Sample Line(s) & Smell | Remediation Target |
| :--- | :---: | :--- | :--- |
| `tools/kain_key/kain_key_builder.py` | 23 | L2–88+: In-memory USB image simulator & `SHIM_EFI_MICROSOFT_SIGNED_PLACEHOLDER` / `MOK_DER` placeholders | Document as dry-run prototype; real USB build uses `build_baremetal_linux_usb.sh` |
| `tools/build_apps.py` | 13 | L11–170: Mock camera/GPS/modem HAL metadata | Legacy metadata builder |
| `tools/override/kain_override_protocol.py` | 7 | L105–431: `detect_connected_usb_devices(mock=True)` & `--dry-run` simulation | Ensure `mock=False` for real probes; keep `--dry-run` per Gate C |
| `tools/release/build_zip_distributable.py` | 6 | L2–62: Bundles `"tools/simulator"` (now `legacy/simulator`) | M7 (update release bundler to `legacy/simulator` or native binaries) |
| `setup.sh` | 5 | L2–23: Launches `tools/simulator/kain_live_desktop.py` | M7 (update to launch `legacy/simulator/` or QEMU/host launcher) |
| `tools/qemu/kain_emu_harness.py` | 5 | L7–516: `simulate_boot_sequence()`, plus stale `from tools.splash.ignition_daemon` import | M7 (consolidate onto `tools/qemu/qemu_bench.py`) |
| `tools/setup_wizard/kain_setup_wizard.py` | 5 | L5–273: `Status: SIMULATED`, `# simulated: S.M.A.R.T. OK`, `MOCK_BACKUP_IMAGE_` | Prototype only; never expose `"S.M.A.R.T. OK"` in real UI |
| `tools/continuum/kain_continuum.py` | 4 | L3–112: P2P handoff & ECDH simulation | Superseded by `tools/continuum/kain_continuumd.c` (deferred in M1/M3) |
| `tools/setup/kain_setup.py` | 4 | L8–173: Dry-run GPT backup simulation | Safe dry-run guard per Gate C |
| `tools/forge/kain_forge.py` | 3 | L208–225: `simulate_crash` test hook | Test hook |
| `tools/automation/kain_daily_sprint.py` | 2 | L521, L553: References `tools/simulator/` and fastboot staging stubs | M7 (align with Reality Reset) |
| `tools/bench/motion_bench.py` | 2 | L10, L97: 60/120Hz frame pacing simulation | Benchmark script |
| `tools/release/build_device_pendrives.py` | 2 | L210, L230: Copies `"tools/simulator"` | M7 (update path to `legacy/simulator`) |
| `tools/build_chrome_app.py` | 1 | L61: `"Launcher script & Mock Binary"` | Legacy script |
| `tools/drive.py`, `tools/screenshot_matrix.py`, `tools/shot.py`, `tools/setup/kain_boot_setup.py` | 4 | Reference moved `tools/simulator/kain_live_desktop.py` | Update to `legacy/simulator/kain_live_desktop.py` or retire in M7 |
| `tools/installer/kain_installer.py` | 1 | L62: Simulates GPT A/B scheme | Dry-run prototype |
| `tools/override/create_kain_pendrive.py` | 1 | L92: `--dry-run` simulation flag | Safe dry-run guard |
| `tools/release/test_rpi_matrix.py` | 1 | L38: Matrix Olm/Megolm simulation | Prototype |
| `tools/telephony/render_comms_proofs.py` | 1 | L151: `"rogue 2G fake cell tower"` text | Proof renderer |
| `tools/ui_showcase/render_ios_features.py` | 1 | L123: `"blur simulation"` comment | Showcase renderer |
| `mobile/kain_launcher_android/.../kain_launcher.html` | 5 | L92–235: HTML `<input placeholder="...">` attributes | Benign HTML hints |
| `mobile/sanctioned_deploy.py` | 1 | L512: Fastboot staging stubs note | Honest policy note |
| `site/app/app.js`, `site/app/index.html` | 4 | HTML `<input placeholder="...">` attributes | Benign HTML hints |

---

### Category D — Test Suite (`tests/`)

21 test files account for 58 hits (`test_device_detection.py` [13], `test_forge_suite.py` [7], `test_rollback.py` [7], `test_personalization_suite.py` [6], `test_sanctioned_phone_deploy.py` [6], `test_1000_prelaunch.py` [3], `test_release_readiness.py` [2], `test_feature_modules.py` [2], `test_kain_authd.py` [2], `test_services_suite.py` [2], `test_full_e2e_interactions.py` [2], `test_layout_overlaps.py` [2], `test_ui_engine.py` [2], `test_boot_stability.py` [1], `test_osdev_and_pendrives.py` [1], `test_launch_ready_e2e.py` [1], `test_app_catalog.py` [1], `test_kain_ui.py` [1]). Most are legitimate test doubles (`FakeTk`, `simulate_reboot`, `simulate_crash`) or assertions verifying safety guards (`--allow-stub-flash`). Note that `tests/boot/test_osdev_and_pendrives.py` and `tests/prelaunch/test_release_readiness.py` still assert `"tools/simulator/kain_live_desktop.py"` inside previously generated `dist/` bundles (to be updated alongside `tools/release/` in M7).
