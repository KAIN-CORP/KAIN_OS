# Legacy Prototypes & Frozen Shims (`legacy/`)

Per KAIN_OS "Reality Reset" (Requirement R1 & Approval Gate A), Windows Tkinter prototypes and legacy host boot/splash shims were frozen here via `git mv` (no deletions) so active OS development targets real Linux Wayland/Slint/Web/DRM components cleanly:

- `legacy/simulator/` — Frozen from `tools/simulator/` (`kain_live_desktop.py`, `kain_omniviewer.py`, `kain_chrome_browser.py`, `kain_edge_browser.py`, `kain_firefox_browser.py`).
- `legacy/boot/` — Frozen from `boot/kain_boot.py`, `boot/tools/capture_frames.py`, `boot/preview.html`.
- `legacy/animations/` — Frozen from `tools/animations/kain_boot_animations.py`.
- `legacy/splash/` — Frozen from `tools/splash/` (`ignition_daemon.py`, `kain_audio_synth.py`, `kain_typewriter_splash.py`).

Do not add new features here. See `docs/REALITY_AUDIT.md` and `docs/INCOMPLETE.md`.
