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
