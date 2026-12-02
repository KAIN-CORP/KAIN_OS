# KAIN_OS App SDK (`docs/APP_SDK.md`)

## 1. Shared SDK (`sdk/kain_app_sdk.py`)

Every KAIN_OS application uses `AppContext` for:
- **Per-App Sandboxed Storage**: `ctx.storage_dir` (`services/app_data/<app_id>/`)
- **Persistent Settings**: `ctx.settings` (`services/settings/settings_store.py`)
- **Permission-Checked IPC Bus**: `ctx.bus` (`services/ipc/kain_bus.py`)
- **First-Class Localization (`en`, `ta`, `hi`)**: `ctx.t(key)` / `tr(lang, key)`

## 2. Packaging & Signing (`sdk/cli/kain_pkg.py`)

Apps are distributed as `.kaip` packages signed with Ed25519 keys and indexed in `images/packages/`.
Android mobile/tablet builds are packaged via `mobile/kain_launcher_android/build_apk.py` into `dist/KAIN_OS_Launcher.apk`.

## KAIN App SDK component library (`sdk/kain_ui/`)
Shared, adaptive, original Obsidian Neon components used across apps:

- **Theming tokens** (`kain_ui.tokens`): light + dark palettes, Obsidian Neon
  (#7C5CFF violet, #00D2FF cyan, #FF6FB5 pink), **4-pt/8-pt grid** + `Space.snap`,
  `Radius`, `Type`, `Motion`, `Breakpoint` (phone<600 / tablet 600-900 / laptop
  ≥900 / tv; cols 4/8/12), `SafeArea`, `DEVICE_PROFILES`
  (phone 390x844, tablet 820x1180, laptop 1920x1080), `truncate_ellipsis`.
- **Components** (`kain_ui.components`, Tk-canvas rendering): `app_bar`,
  `bottom_nav`, `list_item`, `dialog`, `bottom_sheet`, `search_bar`, `fab`,
  `chip`, `avatar`, `toast`, `context_menu`, `button`, `card`, `rounded_rect`,
  `text`, `share_sheet`, **`empty_state` / `loading_state` / `error_state`**.
- **System** (`kain_ui.system`): **IPC** (`IpcBus`, `KainBus` fallback),
  **storage** (`AppStorage` per-app sandbox under `services/app_data/<id>/`),
  **permissions** (`PermissionManager`, honest grant/deny/simulated),
  **notifications** (`NotificationCenter`), **share sheet** (`share`, never
  silently delivers).
- **Keyboard + touch**: components sized ≥44px on touch; focusable controls;
  `Ctrl+K` command palette; `Esc`; reduced-motion.
- **Adaptive**: one codebase reflows phone/tablet/desktop; light + dark.

Example:
```python
import sdk.kain_ui as kain_ui
p = kain_ui.palette("obsidian_neon", dark=True)
kain_ui.app_bar(canvas, kain_ui.Rect(0,0,w,844), "KAIN Settings", p)
kain_ui.bottom_nav(canvas, body, [("⌂","Home"),("⚙","Settings")], 1, p)
```

Tests: `python -m tests.unit.test_kain_ui`. **Not all apps migrated yet (PARTIAL).**

