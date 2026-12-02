# KAIN_OS Requirements Matrix (`docs/OS_REQUIREMENTS_MATRIX.md`)

Status per profile: `REAL` | `SIMULATED` | `PARTIAL` | `N/A` | `MISSING`.
**Nothing is silently dropped.** This session added the App SDK, cinematic
boot, device detection, and verified 3-size screenshots; **many OS-level
features remain `PARTIAL`/`SIMULATED`** (see `docs/KNOWN_LIMITS.md`). On this
Windows host without Linux kernel + HAL, several are `SIMULATED`. **This model
cannot view screenshots**, so visual `REAL` is not claimed.

Real device here: Lenovo laptop, Windows, no cellular modem, no touchscreen,
no stylus, battery present. Phone/Tablet/Watch/TV = simulator.

Legend for cells: `REAL(host)` / `SIMULATED` / `PARTIAL` / `N/A`.

| Area / Required item | Phone | Tablet | Laptop | Notes / evidence |
|---|---|---|---|---|
| Boot & recovery + rollback | SIMULATED | SIMULATED | PARTIAL | `KainBootManager` A/B + SAFE_MODE + RECOVERY; `tests/boot`. Windows transitional |
| Cinematic boot animation | PARTIAL | PARTIAL | PARTIAL | `boot/kain_boot.py` + 3 themes + reduced-motion; real progress; **not visually verified**; `boot/frames` |
| Kernel scheduler/memory/IPC/drivers | SIMULATED | SIMULATED | N/A(host kernel) | Requires Linux build; `kernel/`, `compositor/`. Host OS on Windows |
| Init/service manager + watchdog | PARTIAL | PARTIAL | PARTIAL | `KainBootManager`; services init |
| Verified boot / secure boot / TPM | PARTIAL | PARTIAL | PARTIAL | `verified_boot`; OS secure-boot on real ISO; not on Windows host |
| Safe mode / factory reset | SIMULATED | SIMULATED | PARTIAL | `KainBootManager` + `factory_reset` |
| Encrypted user data | PARTIAL | PARTIAL | PARTIAL | `security/`, vault; OS-level needs Linux LUKS |
| Filesystems + external media | PARTIAL | PARTIAL | PARTIAL | reads/writes host FS; FAT/exFAT/NTFS/ext4 via host; safe-eject partial |
| Trash + storage manager | PARTIAL | PARTIAL | PARTIAL | Files app; trash partial |
| Backup snapshots + restore | PARTIAL | PARTIAL | PARTIAL | `ui/apps/backup`, `services`; `KainBootManager.factory_reset` backup |
| Wi-Fi (WPA2/3, enterprise, hotspot) | SIMULATED | SIMULATED | PARTIAL | `HardwareProbe` reads NICs; NetworkManager on Linux; Windows transitional |
| Bluetooth classic + LE | SIMULATED | SIMULATED | PARTIAL | `hal`, `services`; BlueZ on Linux |
| Ethernet | SIMULATED | SIMULATED | REAL(host) | host NIC |
| VPN (WireGuard/OpenVPN/IPsec) | SIMULATED | SIMULATED | SIMULATED | Settings UI; not verified on this host |
| Firewall per-app rules | SIMULATED | SIMULATED | PARTIAL | `security/firewall`; `run_shield_scan`; "0 Leaks" reflects checks honestly |
| Hotspot/tethering | SIMULATED | SIMULATED | SIMULATED | requires hardware + OS API |
| DNS/DHCP/IPv4-6 + diagnostics | PARTIAL | PARTIAL | PARTIAL | host networking |
| Cellular modem/SIM/eSIM | SIMULATED | SIMULATED | N/A | no WWAN on host; KAIN Phone real-call path documented; **not verified** |
| Calls/SMS/MMS/RCS | SIMULATED | SIMULATED | N/A | `phone_sms`/`phone`; ModemManager/ADB bridge; **not verified** |
| Emergency call/SOS + cell broadcast | SIMULATED | SIMULATED | N/A | interface; **not verified**; safety hard-lines hold |
| Compositor/vsync/VRR/HDR | PARTIAL | PARTIAL | PARTIAL | `compositor/`; host on Windows |
| Display scaling/fractional + multi-monitor | PARTIAL | PARTIAL | PARTIAL | `recompute_layout`; per-monitor on Linux |
| Night light + auto brightness | SIMULATED | SIMULATED | SIMULATED | Settings; real on Linux HAL |
| Complex scripts Tamil/Hindi/RTL/CJK | PARTIAL | PARTIAL | PARTIAL | i18n en/ta/hi `kain_app_sdk`; font rendering host |
| Audio mixer/routing/calls/recording | PARTIAL | PARTIAL | PARTIAL | `media`, PipeWire on Linux; host on Windows |
| Input touch/stylus/keyboard/touchpad/mouse/gamepad | PARTIAL | PARTIAL | PARTIAL | touch `touch_points`; stylus on Linux; host |
| IME multilingual + shortcuts | PARTIAL | PARTIAL | PARTIAL | `sdk` l10n; Ctrl+K; not full IME |
| Sensors (accel/gyro/proximity/light/GPS/magneto/baro/hall/lid) | SIMULATED | SIMULATED | PARTIAL | hall/lid inferred; real sensors need hardware + HAL |
| Camera pipeline + scanner + codecs | SIMULATED | SIMULATED | PARTIAL | Lens; `scan`; real camera needs HAL; **not verified** |
| Battery stats/health + profiles + charging + thermal | PARTIAL | PARTIAL | PARTIAL | `HardwareProbe` real battery on host; profiles partial |
| Sleep/hibernate + lid behavior | SIMULATED | SIMULATED | SIMULATED | OS-level |
| App sandboxing + permissions + runtime prompts | PARTIAL | PARTIAL | PARTIAL | `kain_ui.system.PermissionManager` honest; sandbox OS-level partial |
| Biometrics framework + keystore + screen lock | SIMULATED | SIMULATED | PARTIAL | PIN/password; Windows Hello on host; `security`; not verified |
| Password manager + passkeys | PARTIAL | PARTIAL | PARTIAL | KAIN Passwords/vault; passkeys partial |
| Find My Device + remote lock/wipe + anti-theft | SIMULATED | SIMULATED | SIMULATED | interface; **not verified** |
| Privacy dashboard + camera/mic indicators + audit log | PARTIAL | PARTIAL | PARTIAL | `docs`, shield; partial |
| KAIN ID + multi-user + kids/guest + parental + Screen Time | PARTIAL | PARTIAL | PARTIAL | multi-user partial; parental partial |
| Sync + encrypted backup/restore + migration + family sharing | SIMULATED | SIMULATED | SIMULATED | `kain_ui.system`; not verified |
| Setup wizard + OTA updates + rollback + package manager + App Store | PARTIAL | PARTIAL | PARTIAL | `setup`, `services/updates`, `store`; OTA on Linux |
| Notification framework + DND/focus + schedules + per-app | PARTIAL | PARTIAL | PARTIAL | `shell/notifications`, `kain_ui.system.NotificationCenter` |
| Shell home/lock + notification center + quick settings + search(Ctrl+K) | PARTIAL | PARTIAL | PARTIAL | `kain_live_desktop`, `shell/`; Ctrl+K |
| Multitasking snap/tile/virtual-desktop/split/PiP/floating | PARTIAL | PARTIAL | PARTIAL | `shell/wm`; `ui/wm`; **not fully verified** |
| Global search + widgets + clipboard history + screenshot/record + on-screen keyboard + voice typing | PARTIAL | PARTIAL | PARTIAL | partial; clipboard history partial; OSK/voice partial |
| Accessibility WCAG 2.2 AA (screen reader, magnifier, captions, contrast, switch, voice control, reduced motion) | PARTIAL | PARTIAL | PARTIAL | `kain_ui` safe areas + reduced motion; `docs/ACCESSIBILITY.md`; **not verified** |
| Localization EN/TA/HI + RTL + locale formats + per-app lang + pseudo-locale | PARTIAL | PARTIAL | PARTIAL | `kain_app_sdk` en/ta/hi; RTL/pseudo partial |
| KAIN Assistant + dictation + TTS + on-device search + voice hook | SIMULATED | SIMULATED | SIMULATED | hook for custom AI; `voice`; **not verified** |
| App platform SDK + manifest + lifecycle + intents + widgets + emulator + signing + compatibility | PARTIAL | PARTIAL | PARTIAL | `sdk/kain_app_sdk`, `sdk/kain_ui`, `sdk/cli`, `.kaip`; emulator partial |
| **Built-in apps (all layouts + states)** | PARTIAL | PARTIAL | PARTIAL | `docs/APP_STATUS.md`; 66/66 screenshots; **not full reference parity** |
| Cross-device pairing/handoff/clipboard/file-drop/notif-mirror/2nd-display/phone-as-webcam | SIMULATED | SIMULATED | SIMULATED | `docs/KAIN_CONNECT.md`; **not verified** |
| Developer tools SDK/emulator/debug-bridge/logs/profiler/crash-reporter | PARTIAL | PARTIAL | PARTIAL | `sdk`, `tools`, `docs/TESTING.md`; `KainBootManager` logs |
| Quality: layout checks + perf + security tests + per-device screenshots | PARTIAL | PARTIAL | PARTIAL | `tests/ui`, `tests/safety`, screenshot matrix; **no GPU fps measure; not visually inspected** |

## Per-device must-have gate (Part 5A)
On this host, **no profile can be called fully done**: many items are
`SIMULATED` (no phone/tablet/watch/TV hardware, no Linux kernel/HAL, no
cellular) or `PARTIAL`. See `docs/KNOWN_LIMITS.md`. Nothing marked `MISSING`
above; remaining work is `PARTIAL`/`SIMULATED` with a plan, not silently
dropped.

## Work order status (Part 10)
1. Live-view loop + boots: **done** (`tools/shot.py`, `tools/drive.py`,
   `tools/screenshot_matrix.py`; screenshot path; 66/66 + 54 frames). Boot
   failure fixed earlier; not re-triggered.
2. `OS_REQUIREMENTS_MATRIX.md` + `KNOWN_LIMITS.md`: **created**.
3. Device detection + profile loader + simulator: **done**
   (`kain_device_detect.py`).
4. Shared OS core: **partial**.
5. Shared tokens + layout + component library: **done** (`kain_ui`).
6. Laptop shell → Tablet → Phone: existing shell adaptive; **partial**.
7. Apps rebuilt 3 layouts priority order: **NOT complete** (`docs/APP_STATUS.md`).
8. HAL wiring + labeled simulators: **partial**.
9. Cross-device + per-device matrix + FINAL_REPORT: matrix created; final
   report `docs/FINAL_REPORT.md`.
