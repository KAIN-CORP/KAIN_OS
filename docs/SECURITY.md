# KAIN_OS Security & Privacy (`docs/SECURITY.md`)

## Security Controls
- **Verified Boot & A/B Rollback**: `services/init/kain_boot_manager.py` tracks boot attempts and automatically rolls back to the alternate slot + Safe Mode after 3 consecutive boot failures.
- **Permission-Enforced IPC**: `services/ipc/kain_bus.py` enforces explicit per-app capability grants before dispatching intents.
- **Signed Packages**: `.kaip` packages are verified via Ed25519; `KAIN_OS_Launcher.apk` is signed via `apksigner` (`SHA256withRSA`).
- **Stealth Firewall & Privacy**: `security/firewall/kain_firewall_audit.py` + `sdk/kain_app_sdk.py` (`run_shield_scan`) audit firewall policy, active NICs, and package integrity. Crash/telemetry reporting is strictly opt-in (`security.telemetry_opt_in = False` by default).
- **Zero-Bypass Policy**: Privileged operations (such as Windows `bcdedit`) always use standard UAC elevation and never bypass OS access controls.
