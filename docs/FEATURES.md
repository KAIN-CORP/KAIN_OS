# KAIN_OS Feature Register

> Every row states what is real, how it is checked, and its limit. A feature is
> only "implemented" when a test or a captured machine state proves it.
> Hardware rows are `NOT PRESENT` unless a device was actually touched.

Legend: **BUILT** = code + automated test on this host. **PARTIAL** = state or
logic only. **NOT BUILT** = no code. **BLOCKED** = needs hardware we do not have.

---

## 1. Authentication and security

| Feature | Status | Evidence / test | Limit |
| :--- | :--- | :--- | :--- |
| `kain-authd` credential core (merged) | **VERIFIED-ON-VM (x86_64)** | 26 host tests + 10/10 in-VM checks | PAM and D-Bus proven; polkitd, TPM2 and aarch64 still open |
| PIN policy (length, common, repeated, sequential) | **BUILT** | `test_common_and_sequential_pins_rejected` | 4-digit PINs are inherently weak; policy is a floor |
| Password/passphrase policy + strength meter | **BUILT** | `test_password_policy_and_strength` | Local heuristic, not a breach-corpus check |
| Pattern policy | **BUILT** | `test_pattern_policy` | Points are hashed as text, not a graphical UI |
| Brute-force throttle (5 failures, 30 s, 60 s, cap 1 h) | **BUILT** | `test_exponential_throttle_enforced_in_service` | Wall clock can be moved by an attacker with physical access |
| Fingerprint enroll / verify / rename / delete | **BUILT (virtual)** | `test_fingerprint_requires_pin_after_reboot`, `test_five_bad_touches_lock_biometrics_until_pin`, `test_guided_enrollment_six_captures_and_vector_unlock` | Virtual fixture only; no libfprint hardware |
| Biometrics invalid after reboot | **BUILT** | `test_fingerprint_requires_pin_after_reboot` | Uses kernel boot id; on host it is per-process |
| Biometrics expire after 24 h | **BUILT** | `test_fingerprint_expires_after_24h` | Clock is trusted |
| Biometric lockout after 5 failures | **BUILT** | `test_five_bad_touches_lock_biometrics_until_pin` | — |
| Replay rejection on virtual reader | **BUILT** | `test_virtual_device_replay_rejected` | Fixture only |
| Duress PIN -> decoy + panic lock | **BUILT** | `test_duress_pin_opens_decoy_and_panic_lock` | No wipe; decoy profile content is not implemented |
| Private Space gate (hidden until auth) | **BUILT** | `test_private_space_hidden_until_unlock` | Not a separate encrypted volume yet |
| Per-app lock gate | **BUILT** | `test_app_lock_gate` | Gate only; compositor does not call it yet |
| Lockdown state (biometrics/USB/network/camera/mic/notifications) | **PARTIAL** | `test_lockdown_requires_pin_and_sets_flags` | Flags change; nftables/rfkill/USB enforcement not wired |
| Permission timeline + tamper-evident chain | **BUILT** | `test_permission_timeline_is_hash_chained` | Local file; an attacker with root can replace the whole chain |
| Permission broker (once / while-using / revoke / receipts / auto-revoke) | **BUILT (policy core)** | `test_feature_modules.py` | Portal/PipeWire enforcement not wired |
| Audit log + tamper detection | **BUILT** | `test_audit_chain_detects_tamper` | Not remote-attested |
| Local socket API | **BUILT** | `test_local_socket_round_trip_and_token` | Development transport; no peer credential check on AF_UNIX |
| PAM / polkit / D-Bus integration | **NOT BUILT** | — | Production requirement for lock screen and sudo |
| TPM2 + LUKS2 PIN unlock | **NOT BUILT** | — | Needs initramfs work; no encrypted root yet |
| FIDO2 / WebAuthn passkeys | **NOT BUILT** | — | Needs libfido2 + authenticator UI |
| Hardware fingerprint | **NOT PRESENT** | Lenovo PSREF 83KF003PKG says "No fingerprint reader" | If a USB ID appears, re-test with libfprint |
| Face unlock (IR) | **NOT BUILT** | — | No IR camera on the target laptop |
| Find My Device | **NOT BUILT** | — | Needs a relay and a phone |
| Hardware kill switches | **NOT BUILT** | — | No documented switch on 83KF |

## 2. Privacy and network

| Feature | Status | Limit |
| :--- | :--- | :--- |
| Per-app network control (nftables + cgroup) | **NOT BUILT** | Needs cgroup v2 per-app launch; firewall exists but not per-app |
| Always-on VPN + kill switch | **NOT BUILT** | WireGuard not staged |
| System tracker blocking | **NOT BUILT** | DNS filter not staged |
| MAC/hostname randomization | **PARTIAL (upstream)** | `iwd` supports it; no KAIN UI or test |
| Clipboard guard | **NOT BUILT** | Needs compositor data-device hook |
| Metadata scrubber | **NOT BUILT** | exiftool/mat2 not staged |
| Encrypted backup / snapshots | **NOT BUILT** | No btrfs install path |
| Offline-first apps | **PARTIAL** | Notes/files/clock/calculator store locally; no sync layer |

## 3. Everyday and unique features

| Feature | Status | Limit |
| :--- | :--- | :--- |
| Universal search | **NOT BUILT** | Needs a local index (Tracker/localsearch) |
| Focus modes / smart DND | **NOT BUILT** | Notification daemon only prints a banner |
| Notification intelligence | **NOT BUILT** | No `org.freedesktop.Notifications` implementation |
| Battery/thermal brain | **PARTIAL** | `kain-power` reads sysfs; no per-app accounting |
| Accessibility (Orca, captions) | **NOT BUILT** | No AT-SPI2/whisper.cpp in rootfs |
| KAIN Pulse health view | **BUILT (logic only)** | `services/system/kain_pulse.py`, `test_feature_modules.py` | No ECG-style UI strip; missing sensors report unknown |
| Continuum | **NOT BUILT** | Python simulation only |
| Time Machine (settings/app snapshots) | **BUILT (local files)** | `services/backup/kain_time_machine.py`, `test_feature_modules.py` | No btrfs/A-B, no encryption |
| Safe Install (plain words + trial dir) | **BUILT (rendering)** | `sdk/kain_safe_install.py`, `test_feature_modules.py` | Creates a trial dir; does not execute an app under bubblewrap |
| Black Box recorder | **BUILT (logic only)** | `services/system/kain_blackbox.py`, `test_feature_modules.py` | No kernel log/power feed yet; scrub is regex-based |
| Hardware truth report (`kain-hwreport`) | **BUILT (script)** | Adds fingerprint detection now; untested on metal |

## 4. What "done" would require for the P1 list

1. Package `kain-authd` into the Buildroot image with Python (or port to C/Rust),
   start it from `kain-init`, and expose a D-Bus interface.
2. Wire `pam_fprintd`-style PAM + polkit to it and test sudo/lock screen on QEMU.
3. Add portal-based permission prompts and a real camera/mic indicator from
   PipeWire state.
4. Enforce lockdown with nftables and USB gadget mode; test each flag.
5. Implement per-app network cgroups and test with a blocked app.
6. Add TPM2 + LUKS2 on a disposable VM disk and test recovery keys.
7. Only then claim P1 complete. None of that is claimed here.

## 2026-12-21 · VERIFIED-ON-HOST and VERIFIED-ON-VM

The [microSD builder](MOBILE_SD_BOOT.md) packages three A64 board variants. Their second partitions boot under QEMU virt. Hardware support remains UNVERIFIED.

## 2026-12-21 · Adaptive ARM64 home

VERIFIED-ON-VM · [Six viewport sizes and three board image root filesystems](../evidence/home/review.png) show the four-column launcher with the guest clock and date. The status area no longer crosses the workspace control in these captures. The [disconnected guest](../evidence/home/board-offline.png) reports No link. The network indicator reports Linux interface state only. No external reachability is inferred.


## 22 December 2026 · M0 retest

VERIFIED-ON-VM · The existing ARM SD development builds display the SaveIt shortcut in the launcher. See evidence/M0-06/pinephone-1.2. The x86 images still display a diagnostic view. No app parity claim.

23 December · VERIFIED-ON-VM · A read-only OVMF test verifies a serial password challenge, live overlay and shell mapping for the repacked IMG and ISO. See LAPTOP_CONSOLE_CHECK.md.
