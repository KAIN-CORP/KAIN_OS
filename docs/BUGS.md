# KAIN_OS Bug Log (`docs/BUGS.md`)

| ID | Component | Symptom | Root Cause | Fix & Regression Test | Status |
|---|---|---|---|---|---|
| `BUG-001` | `tests/personalization/test_personalization_suite.py` | `python -m unittest discover -s tests` crashes with `SystemExit: 0` | Module-level `sys.exit(0)` executes on import | Wrapped summary exit in `if __name__ == "__main__":` + `TestPersonalizationSuite` | Fixed (Phase 2) |
| `BUG-002` | `services/settings/settings_store.py` & `kain_live_desktop.py` | Settings lacked SQLite persistence & search | UI used local `self.settings` dict | Added SQLite `SettingsStore` with schema migrations, search, and live UI persistence (`tests/services/test_settings_and_ipc.py` 2/2 PASS) | Fixed (Phase 5) |
| `BUG-003` | `tools/simulator/kain_live_desktop.py` | `camera`, `weather`, `clock`, `calendar`, `mail`, `messages`, `store`, `photos` showed placeholder card | Missing per-app implementations in `render_real_app_body()` | Implemented all built-in apps backed by `sdk/kain_app_sdk.py` (`--test` + `test_app_sdk_l10n.py` PASS) | Fixed (Phase 6) |
| `BUG-004` | `tools/simulator/kain_live_desktop.py` | Mobile widgets showed static `"KAIN Sky · 22°"` and `"Shield · 0 Leaks"` | Hardcoded strings in `render_mobile_pulse()` | Wired live weather (`wttr.in`), live Shield state, and real `HardwareProbe` battery (`layout_engine` + `kain_app_sdk`) | Fixed (Phase 6) |
| `BUG-005` | `ui/layout_engine.py` & `tools/simulator/kain_live_desktop.py` | No automated UI overlap / overflow regression test across resolutions | Hardcoded mobile grid & missing geometry assertions | Added `ui/layout_engine.py` (`compute_mobile_grid`, `clamp_laptop_window`, `truncate_ellipsis`) + `tests/ui/test_layout_overlaps.py` (4/4 PASS) | Fixed (Phase 3) |
| `BUG-006` | `tools/setup/kain_boot_setup.py` & `services/init/kain_boot_manager.py` | Boot verification not covered by automated test suite | Missing boot-chain & recovery verification tests | Added `KainBootManager` + `tests/boot/test_boot_stability.py` (4/4 PASS) | Fixed (Phase 2) |

| `BUG-007` | `tools/simulator/kain_live_desktop.py` | Screenshot profiles produced non-standard sizes (980x780 / 1120x800 / 1280x840) | `DEVICE_PRESETS` window sizes + `minsize(980,660)` | `DEVICE_PRESETS` phone=390x844, tablet=820x1180, laptop=1920x1080; `minsize(320,480)`; verified output dims | Fixed |
| `BUG-008` | `boot` | Boot was a 95ms typewriter "kain_os" splash, not cinematic, not tied to real progress | `run_boot_animation` simple `boot_step` timer | New `boot/kain_boot.py` `BootDirector` + `render_boot` staged pipeline; real `boot_mgr` progress; min 2.5s; reduced-motion; hold-`l` log; chime; shutdown/low-battery; 3 themes in `boot/themes/`; `tests/unit/test_kain_boot.py` PASS; 54 non-blank frames | Fixed |
| `BUG-009` | `sdk` | No shared component library / token system; per-app ad-hoc drawing caused overlap/clipping | Each app drew manually | `sdk/kain_ui/` tokens + components + system; `tests/unit/test_kain_ui.py` PASS | Fixed (foundation; full app migration PARTIAL) |
| `BUG-010` | `sdk/kain_ui/tokens.py` | Tk `invalid color name` for 8-digit-hex scrim | `#0B0A12CC`/`#FFFFFFCC` | Tk-compatible `scrim` colors | Fixed |
| `BUG-011` | `sdk/kain_ui/tokens.py` | 1920x1080 laptop misdetected as `tv` | `TV_MIN=1600` | `TV_MIN=3000` | Fixed |
| `BUG-012` | `services/hardware/kain_device_detect.py` | Watch simulator scored PHONE | Watch signals didn't dominate | Explicit `form==WATCH` returns WATCH | Fixed |


## 2026-12-21 · VERIFIED-ON-VM

The embedded tablet status line overlaps workspace controls at 800x1280. Clock and Store overflow at 390. The guest ignores the requested light appearance. Web captures show the dashboard. The ISO and three matrix frames were blank despite valid geometry. The new test rejects uniform frames. Rendering remains open. See [review](review/index.html).


## 22 December 2026 · M0 retest

VERIFIED-ON-VM · Release blocker. Both laptop live media accepted passwordless serial root. The x86 tablet harness assumes the same behavior and sends commands to a password challenge. See evidence/M0-03 and evidence/M0-04. VERIFIED-ON-HOST · Three Files failures remain in the snapshot, detailed in evidence/M0-02/retry.log.

VERIFIED-ON-VM · Serial harness retest in evidence/M0-04/guard stops at the tablet challenge. Both laptop probes still complete without a password (evidence/M0-03/guard). The harness fix does not change guest authentication.

23 December · VERIFIED-ON-VM · Serial root bypass fixed for desktop-7NCVo13h only. Reject the earlier media. Graphical root autostart remains open. VERIFIED-ON-HOST · Lohit renders both scripts but some Files sidebar glyphs are missing. See TEST_RESULTS.md.
