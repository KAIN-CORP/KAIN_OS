# KAIN_OS Developer Runbook (`docs/RUNBOOK.md`)

## 1. Stack & Entry Points
- **Language / Runtime**: Python 3.11.9 (`tkinter`, `Pillow`, `sqlite3`, `urllib`, `winsound`, `pywebview` with Microsoft Edge WebView2 `158.0.4370.45`).
- **Primary Desktop / Multi-Device Shell**: `tools/simulator/kain_live_desktop.py`
  - Launch live: `python tools/simulator/kain_live_desktop.py` (or `run_kain_os.bat` / `setup.bat`)
  - Launch fullscreen takeover: `python tools/simulator/kain_live_desktop.py --fullscreen`
  - Self-test: `python tools/simulator/kain_live_desktop.py --test`
- **Edge WebView2 Browser**: `tools/simulator/kain_edge_browser.py`
- **Android Phone/Tablet Launcher**: `mobile/kain_launcher_android/build_apk.py` -> `dist/KAIN_OS_Launcher.apk`
- **Windows Dual-Boot Setup**: `tools/setup/kain_boot_setup.py`

## 2. Live-View Screenshot & Drive Loop
- **Capture Screenshot (`tools/shot.py`)**:
  ```powershell
  python tools/shot.py --profile laptop_1920x1080 --screen desktop
  python tools/shot.py --profile small_laptop_1366x768 --theme "Nordic Frost" --screen light
  python tools/shot.py --profile tablet_820x1180 --screen home
  python tools/shot.py --profile phone_390x844 --screen home
  ```
  Outputs PNGs to `screens/<profile>_<screen>.png`.
- **Drive UI Actions (`tools/drive.py`)**:
  ```powershell
  python tools/drive.py --profile laptop_1920x1080 --app web --out screens/drive_web.png
  ```

## 3. Automated Test Suites
```powershell
python tests/boot/test_boot_stability.py
python tests/ui/test_layout_overlaps.py
python tests/services/test_settings_and_ipc.py
python tests/sdk/test_app_sdk_l10n.py
```
