# KAIN_OS App Status (`docs/APP_STATUS.md`)

Honest per-app status. **This session delivered the shared KAIN App SDK +
component library (`sdk/kain_ui/`), adaptive sizing + a 4/8-pt grid, the
cinematic boot animation, device detection, and a verified 3-size screenshot
matrix — NOT a full rebuild of every app to real-world reference parity.**

Environment note: **this model has no image input**, so screenshots are captured
and verified programmatically (non-blank, correct size, canvas item counts,
unit tests) but not visually inspected. See `docs/KNOWN_LIMITS.md`.

Screenshots: `screens/matrix/<app>_<device>.png`, contact sheet
`screens/matrix/CONTACT_SHEET.png`, report `screens/matrix/MATRIX_REPORT.json`
(66/66 ok at phone 390x844 / tablet 820x1180 / laptop 1920x1080).
App-level screenshot harness: `tools/screenshot_matrix.py`.

| App | App ID | Status | Features done (this session) | Tests | Screenshot |
|---|---|---|---|---|---|
| Settings | `settings` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/settings_phone.png, _tablet, _laptop` |
| Files / Explorer | `explorer` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/explorer_phone.png, _tablet, _laptop` |
| KAIN Phone | `phone` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/phone_phone.png, _tablet, _laptop` |
| KAIN Messages | `messages` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/messages_phone.png, _tablet, _laptop` |
| KAIN Web | `web` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/web_phone.png, _tablet, _laptop` |
| KAIN Mail | `mail` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/mail_phone.png, _tablet, _laptop` |
| KAIN Calendar | `calendar` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/calendar_phone.png, _tablet, _laptop` |
| KAIN Contacts | `calendar` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/calendar_phone.png, _tablet, _laptop` |
| KAIN Camera & Lens | `camera` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/camera_phone.png, _tablet, _laptop` |
| KAIN Photos | `photos` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/photos_phone.png, _tablet, _laptop` |
| KAIN Notes | `notes` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/notes_phone.png, _tablet, _laptop` |
| KAIN Clock | `clock` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/clock_phone.png, _tablet, _laptop` |
| KAIN Calculator | `calculator` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/calculator_phone.png, _tablet, _laptop` |
| KAIN Shell | `terminal` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/terminal_phone.png, _tablet, _laptop` |
| KAIN Maps | `maps` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/maps_phone.png, _tablet, _laptop` |
| KAIN Music / Video | `music` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/music_phone.png, _tablet, _laptop` |
| KAIN Docs/Sheets/Slides | `docs` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/docs_phone.png, _tablet, _laptop` |
| KAIN Reader | `reader` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/reader_phone.png, _tablet, _laptop` |
| KAIN Task Manager | `security` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/security_phone.png, _tablet, _laptop` |
| KAIN Shield | `security` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/security_phone.png, _tablet, _laptop` |
| KAIN App Store | `store` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/store_phone.png, _tablet, _laptop` |
| KAIN Sky | `weather` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/weather_phone.png, _tablet, _laptop` |
| KAIN Health | `health` | **PARTIAL** | Renders in shared shell; adaptive 3-size; empty/loading/error primitives available; real local data where backend exists | screenshot matrix 66/66 + `tests/unit/test_kain_ui.py` | `screens/matrix/health_phone.png, _tablet, _laptop` |


## Shared foundation delivered
- **KAIN App SDK + component library** `sdk/kain_ui/`: app bar, bottom nav, list
  items, dialogs, bottom sheets, search bar, FAB, chips, avatars, toasts,
  context menus, card, button, share sheet, **theming tokens (light+dark,
  Obsidian Neon)**, 4/8-pt grid + `Space.snap`, safe areas, breakpoints,
  ellipsis truncation, **empty/loading/error states**, keyboard+touch hooks.
- **System services** `kain_ui.system`: IPC (`IpcBus`, KainBus fallback),
  per-app `AppStorage`, `PermissionManager` (honest grant/deny/simulated),
  `NotificationCenter`, `share`.
- **Existing** `sdk/kain_app_sdk.py` retained.
- **Cinematic boot** `boot/kain_boot.py`, 3 themes, real progress, reduced
  motion, shutdown/low-battery/charging; Settings persistence
  `personalization.boot_animation` + `accessibility.reduced_motion`.
- **Device detection** `services/hardware/kain_device_detect.py` + simulator.

## NOT done (honest; see docs/KNOWN_LIMITS.md + OS_REQUIREMENTS_MATRIX.md)
- Full per-app rebuild to reference-app parity (Part 1 features per app).
- Real telephony/SIP, real Chromium/WebView2 embed for KAIN Web, real
  IMAP/SMTP/CalDAV, real camera sensors, real ModemManager/BlueZ/PipeWire on
  this Windows host, real GPU shader boot, real-time collaboration.
- Full migration of every app's drawing to `kain_ui.*` components.
- **Visual inspection** (this model cannot view images) and 60 fps GPU
  measurement; verified programmatically instead.
