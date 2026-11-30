# KAIN_OS Bug Log (`docs/BUGS.md`)

| ID | Component | Symptom | Root Cause | Fix & Regression Test | Status |
|---|---|---|---|---|---|
| `BUG-001` | `tests/personalization/test_personalization_suite.py` | `python -m unittest discover -s tests` crashes with `SystemExit: 0` | Module-level `sys.exit(0)` executes on import | Wrapped summary exit in `if __name__ == "__main__":` + `TestPersonalizationSuite` | Fixed (Phase 2) |
| `BUG-002` | `services/settings/settings_store.py` & `kain_live_desktop.py` | Settings lacked SQLite persistence & search | UI used local `self.settings` dict | Added SQLite `SettingsStore` with schema migrations, search, and live UI persistence (`tests/services/test_settings_and_ipc.py` 2/2 PASS) | Fixed (Phase 5) |
| `BUG-003` | `tools/simulator/kain_live_desktop.py` | `camera`, `weather`, `clock`, `calendar`, `mail`, `messages`, `store`, `photos` show placeholder card | Missing per-app implementations in `render_real_app_body()` | Implement real interactive apps backed by App SDK & system services | Open (Phase 6) |
| `BUG-004` | `tools/simulator/kain_live_desktop.py` | Mobile widgets show static `"KAIN Sky · 22°"` and `"Shield · 0 Leaks"` | Hardcoded strings in `render_mobile_pulse()` | Query live weather service + real firewall/network audit status | Open (Phase 4–6) |
| `BUG-005` | `ui/layout_engine.py` & `tools/simulator/kain_live_desktop.py` | No automated UI overlap / overflow regression test across resolutions | Hardcoded mobile grid & missing geometry assertions | Added `ui/layout_engine.py` (`compute_mobile_grid`, `clamp_laptop_window`, `truncate_ellipsis`) + `tests/ui/test_layout_overlaps.py` (4/4 PASS) | Fixed (Phase 3) |
| `BUG-006` | `tools/setup/kain_boot_setup.py` & `services/init/kain_boot_manager.py` | Boot verification not covered by automated test suite | Missing boot-chain & recovery verification tests | Added `KainBootManager` + `tests/boot/test_boot_stability.py` (4/4 PASS) | Fixed (Phase 2) |
