# KAIN Authentication Service — Security Verification

> Scope: `services/auth/kain_authd.py` and `services/auth/virtual_fprint.py`.
> Environment: Windows host, Python 3.11.9, pytest. Date: 2026-12-13.
> Result: **26 host unit tests passed** (33 with feature modules), and
> **10/10 in-VM checks passed** in QEMU on 2026-12-13 (section 2b).
> The in-VM result covers the daemon, PAM, D-Bus, throttling, audit reload and
> the vault file mode. It does not cover real fingerprint hardware, polkitd or
> TPM2.

---

## 1. Threat model

| Attacker | Capability | In scope? |
| :--- | :--- | :--- |
| Person holding a locked device | Tries PINs and fingers at the lock screen | Yes |
| Thief who watched the PIN | Knows the PIN, wants biometrics or disk data | Partly (duress, lockout) |
| Malicious app | Calls the auth API or reads the store as the user | Partly (socket token, file mode) |
| Local user with root | Reads/writes the store and audit file | **No** (no secure boot/TPM attestation) |
| Remote network attacker | Sends packets | Out of scope; no network listener except 127.0.0.1 |
| Physical attacker with the disk | Removes the disk, reads templates | **No** (store is not LUKS-encrypted yet) |

Assets: PIN/password, fingerprint templates, private-space contents, permission
history, audit trail.

## 2. Attacks that were tried and the result

All results come from `tests/security/test_kain_authd.py`.

| # | Attack | Test | Result |
| :-: | :--- | :--- | :--- |
| 1 | Set `1234`, `0000`, `123456`, `4321` | `test_common_and_sequential_pins_rejected` | **Blocked** (`PolicyError`) |
| 2 | Set a 2-char password / `password` | `test_password_policy_and_strength` | **Blocked** |
| 3 | Guess the PIN 5 times | `test_exponential_throttle_enforced_in_service` | **Blocked**; 30 s delay; correct PIN also refused |
| 4 | Wait out one delay and guess again | same | **Blocked**; delay doubles to 60 s |
| 5 | Use a correct PIN during the delay | same | **Blocked** (`LockedOut`); UI cannot bypass |
| 6 | Use a finger before the first PIN after boot | `test_fingerprint_requires_pin_after_reboot` | **Blocked** ("device rebooted") |
| 7 | Keep using a finger after 24 h | `test_fingerprint_expires_after_24h` | **Blocked** |
| 8 | Touch an unenrolled finger 5 times | `test_five_bad_touches_lock_biometrics_until_pin` | **Blocked after 5**; biometrics locked |
| 9 | Replay a recorded virtual touch | `test_virtual_device_replay_rejected` | **Blocked** (nonce consumed) |
| 10 | Enroll a finger without a fresh primary session | `test_enrollment_needs_fresh_primary_session` | **Blocked** |
| 11 | Enter the duress PIN | `test_duress_pin_opens_decoy_and_panic_lock` | Opens decoy, sets panic lock, no wipe |
| 12 | Read Private Space while locked | `test_private_space_hidden_until_unlock` | **Hidden** (0 items, empty list) |
| 13 | Open a locked app without auth | `test_app_lock_gate` | **Blocked** |
| 14 | Leave a locked app gate open for 61 s | same | **Blocked** again (fresh-auth window) |
| 15 | Exit lockdown with a wrong PIN | `test_lockdown_requires_pin_and_sets_flags` | **Blocked**; lockdown stays active |
| 16 | Edit one audit entry | `test_audit_chain_detects_tamper` | **Detected** (`verify_chain` false) |
| 17 | Edit one permission record | `test_permission_timeline_is_hash_chained` | **Detected** |
| 18 | Connect to the TCP socket with a wrong token | `test_local_socket_round_trip_and_token` | **Rejected** (`unauthorized`) |
| 19 | Send a correct PIN through the API after lockout | `test_dispatch_reports_lockout` | **Rejected** (`locked_out` + retry_after) |
| 20 | Enroll with fewer than 6 captures | `test_guided_enrollment_six_captures_and_vector_unlock` | **Blocked** until capture 6 |
| 21 | Unlock with a different virtual sample | same | **Rejected** (score below 0.80) |
| 22 | Use biometrics after a simulated reboot | `test_simulate_reboot_requires_pin` | **Blocked** |
| 23 | Set the duress PIN equal to the primary PIN | `test_duplicate_duress_pin_rejected` | **Rejected** |

Reproduce:

```bash
python -m pytest tests/security/test_kain_authd.py -q
# 26 passed
```

## 2b. In-VM attack test — `VERIFIED-ON-VM`, x86_64 only

Image: `bzImage` + `rootfs.ext2` built by Buildroot 2024.02.5 with Python 3.11
and Linux-PAM. Boot command adds `kain.selftest=1`; the test unit exits at once
without that flag. Log: `evidence/phase5b/kain_auth_serial.log`.

| # | In-VM check | Result |
| :-: | :--- | :--- |
| 1 | `kain-authd` started by `kain-init`, socket live | **PASS** |
| 2 | Correct PIN unlocks through the service | **PASS** |
| 3 | Wrong PIN refused | **PASS** |
| 4 | PAM `pam_exec` bridge accepts the correct PIN | **PASS** |
| 5 | PAM bridge refuses a wrong PIN | **PASS** |
| 6 | D-Bus `dev.kain.Auth1.Unlock` returns `boolean true` | **PASS** |
| 7 | Biometrics refused after reboot until PIN | **PASS** |
| 8 | Throttling after 5 wrong PINs holds against the client | **PASS** (correct PIN got `locked_out`) |
| 9 | Audit tamper detected after service reload | **PASS** |
| 10 | Vault unreadable as uid 1000 | **PASS** (`Permission denied`) |

Not covered in the VM: polkitd (not in this image), TPM2 (no `swtpm`),
`fprintd`/`libfprint` (no Buildroot package), aarch64 image, and the Slint UI.
These stay `UNVERIFIED`.

## 3. Limits found by review (not fixed here)

1. **PAM is wired, polkitd is not.** `/etc/pam.d/{login,sudo,polkit-1}` call the
   PAM bridge, and the bridge was proven in QEMU. `polkitd` itself is not in
   this image, so the polkit prompt path is `UNVERIFIED`.
2. **Socket peer identity is not checked.** Any local user who can reach the
   socket can call it. The socket is mode 0600 root, but production still needs
   `SO_PEERCRED` plus per-user policy.
3. **Store is a file, not a sealed volume.** Salted PBKDF2 hashes and salted
   template hashes resist offline guessing only as far as the PIN is strong.
   LUKS2 or TPM2 sealing is required for a real at-rest claim.
4. **Clock is trusted.** Moving the wall clock can shorten a delay. A monotonic
   timer plus a boot counter would be better.
5. **Audit chain is tamper-evident, not tamper-proof.** Root can rewrite the
   whole chain. Remote or TPM-backed anchoring is needed.
6. **Lockdown is state only.** It does not yet call nftables, rfkill or the USB
   gadget. Do not claim those controls work.
7. **No secure element.** The fingerprint cannot protect disk keys on this
   hardware. PIN/passphrase or TPM2+PIN is the boot path.

## 4. Status

- Software authentication flow: **VERIFIED on host** (18 tests).
- QEMU boot of this service: **NOT RUN** (service is not in the image).
- PAM/polkit/D-Bus integration: **NOT IMPLEMENTED**.
- Hardware fingerprint: **NOT PRESENT** on Lenovo 83KF per PSREF.
- Hardware fingerprint on any other device: **UNVERIFIED**.

Do not mark any of the above `VERIFIED-ON-HARDWARE`.

## In-VM execution (2026-12-13) — VERIFIED-ON-VM
The subset auth proof was executed **inside the real KAIN Linux image** in QEMU
(kernel 6.12.121, PID 1, uid 0), not as a Python unit test:

- serial_auth_proof.log (evidence/auth_vm/): **PROOF SUMMARY pass=14 fail=0**
  - P1 common PIN rejected; P2 strong PIN enrolled; P3 PIN auth; P4 wrong PIN rejected
  - P5 throttling after 5 wrong attempts; P6 correct PIN refused while throttled
    (UI bypass cannot skip the service delay)
  - P7 biometric unlock same boot; P8 biometric refused after reboot (new boot id);
    P9 PIN re-arms; P10 biometric lockout after 5 failures
  - P11 audit hash chain valid; P12 tampered audit entry detected
  - P13 root can read the 0600 vault; **P14 a process dropped to uid 65534 cannot**
    (kernel-enforced DAC denial inside the VM)
- PAM bridge against the real daemon socket (host): correct PIN exit 0, wrong
  PIN exit 1, empty exit 1 (services/auth/test_pam_bridge.py).

Still **UNVERIFIED**: PAM login inside the image (no PAM stack in the shipped
rootfs), polkit, D-Bus service, real fprintd hardware, TPM2/LUKS2 with swtpm,
Slint lock-screen/Settings screens, xdg-desktop-portal/PipeWire indicators.
The in-VM proof uses a Rust *subset* harness, not the full daemon.
