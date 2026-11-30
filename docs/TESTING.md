# KAIN_OS Testing & QA (`docs/TESTING.md`)

## Test Suites

Run all subsystem, layout, boot, security, and SDK tests:

```powershell
python tests/boot/test_boot_stability.py
python tests/ui/test_layout_overlaps.py
python tests/ui/test_ui_engine.py
python tests/services/test_settings_and_ipc.py
python tests/services/test_services_suite.py
python tests/hardware/test_hardware_probe.py
python tests/sdk/test_app_sdk_l10n.py
python tests/sdk/test_sdk_suite.py
python tests/security/test_security_suite.py
python tests/personalization/test_personalization_suite.py
python tests/wm/test_window_manager.py
python tests/safety/test_safety_accessibility.py
python tests/notifications/test_notification_suite.py
python tests/forge/test_forge_suite.py
python tools/simulator/kain_live_desktop.py --test
```
