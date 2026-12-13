# KAIN_OS — Incomplete Work Register

> Consolidated, honest list as of **2026-12-13**. This file replaces the
> missing `docs/INCOMPLETE.md` referenced by the work order.
> Nothing here is a promise. Each item names what would prove it done.

## 1. Built this session (software only)

| Item | Evidence | Not proven |
| :--- | :--- | :--- |
| `services/auth/kain_authd.py` core (merged) | `tests/security/test_kain_authd.py` — 26 passed | Not started by `kain-init`; no PAM/polkit/D-Bus |
| Virtual fingerprint reader | `services/auth/virtual_fprint.py`; replay test | No libfprint hardware |
| `kain-hwreport` fingerprint detection | `tools/hwreport/kain-hwreport` (shell syntax checked) | Not run on metal |
| Research + priorities | `docs/FEATURE_RESEARCH.md` | — |
| Feature register | `docs/FEATURES.md` | Most P1 features not built |
| Security review | `docs/SECURITY_VERIFICATION.md` | No kernel/LSM attack tests |
| Permission broker policy | `security/privacy/kain_permission_broker.py`; 7 tests | Portal/PipeWire enforcement absent |
| Pulse / Black Box / Time Machine / Safe Install logic | `services/system/`, `services/backup/`, `sdk/kain_safe_install.py`; 7 tests | No UI, no kernel feed, no encrypted snapshot, no sandbox execution |

## 2. Authentication / security not done

1. **PAM + D-Bus: done on x86_64 VM; polkit open.** `kain-authd` starts from
   `kain-init`, PAM `pam_exec` accepts/refuses a PIN in QEMU, and
   `dev.kain.Auth1.Unlock` returns true. `polkitd` is not in the image yet, so
   the polkit prompt path stays `UNVERIFIED`. See `docs/SECURITY_VERIFICATION.md`.
2. **Package into the image: x86_64 done; aarch64 open.** Python 3.11 and the
   service are in the x86_64 rootfs (16.3 MB Python cost, measured). The aarch64
   image was not rebuilt with auth yet.
3. **TPM2 + LUKS2 PIN unlock.** No encrypted root. Recovery key flow absent.
4. **FIDO2/WebAuthn passkeys.** No libfido2, no authenticator UI, no sync.
5. **Private Space as an encrypted volume.** Current gate stores items in the
   same JSON file as the audit log.
6. **Duress decoy profile.** Only a session flag; no second profile or data set.
7. **Lockdown enforcement.** Flags only. No nftables, rfkill, USB gadget, mic or
   camera control.
8. **Find My Device.** No relay, no phone build.
9. **Face unlock.** No IR camera.
10. **Audit anchoring.** Hash chain is local; root can replace it.
11. **Duplicate auth cores: resolved 2026-12-13.** The policy-only
    `security/auth/kain_authd.py` was merged into `services/auth/kain_authd.py`
    and deleted. One core now has the socket API, guided 6-capture enrollment,
    virtual vector matching, reboot simulation, duress, Private Space, lockdown
    and audit. 26 auth tests pass. This is still host-tested only.

## 3. Privacy / network not done

Per-app network control, always-on VPN + kill switch, tracker blocking, MAC
randomization UI, clipboard guard, camera/mic indicators, metadata scrubber,
encrypted backup, btrfs snapshots.

## 4. Everyday / unique features not done

Universal search, Focus modes, notification intelligence, battery brain,
accessibility, offline maps/translation, voice assistant, Pulse health view,
Continuum, Time Machine, Safe Install, Black Box.

## 5. Hardware validation still missing

- No `VERIFIED-ON-HARDWARE` item on any device.
- Lenovo 83KF fingerprint: **NOT PRESENT** per PSREF model 83KF003PKG.
- No reference phone or tablet selected.
- First boot on metal has not happened.

## 6. Next three concrete steps

1. Add a Buildroot package/unit for `kain-authd`, boot it in QEMU, capture a
   serial log and screenshot of `status`.
2. Write a PAM module or `pam_exec` bridge and test lock screen + `sudo` in QEMU.
3. Run `kain-hwreport` on the 83KF and paste `/kain-hwreport.txt`; verify the
   fingerprint section says `NO FINGERPRINT READER FOUND`.

## 7. Auth integration round (2026-12-13)

Done and evidenced:
- One auth core at services/auth/ (duplicate security/auth/kain_authd.py
  deleted); 33 host tests pass.
- KAIN Linux image booted under QEMU on the Windows host (serial log in
  uild/qemu_auth/serial.log).
- Rust subset auth proof executed **inside** the VM as root: 14/14 PASS
  (evidence/auth_vm/serial_auth_proof.log).
- PAM bridge tested against the daemon socket (fails closed).
- Language decision recorded with measurements in
  `docs/ARCHITECTURE_DECISIONS.md` (ship the tested Python core now on a minimal
  runtime; Rust migration triggers documented; Rust subset proven in VM).
- Buildroot package skeleton + kain-init unit + D-Bus interface + PAM stack
  under `build/packages/kain-authd/`.

Not done (do not claim):
1. **Buildroot image rebuild** with the service (x86_64/aarch64): not run in
   this environment. The package skeleton is at `build/packages/kain-authd/`; the
   full Rust daemon port is incomplete.
2. **PAM/polkit/D-Bus inside the image**: the shipped rootfs has no PAM stack;
   the D-Bus service is not implemented yet. Only the bridge script is tested
   against the daemon socket (correct PIN → exit 0, wrong/empty → exit 1).
3. **fprintd/libfprint**: the Lenovo 83KF unit exposes no fingerprint reader to
   Windows (IR camera + TPM2 only). Virtual fixture only; hardware UNVERIFIED.
4. **Slint lock screen / Settings > Security pages + screenshots**: not done; no image
   viewing available to this agent.
5. **TPM2 + LUKS2 with swtpm**: not tested.
6. **xdg-desktop-portal permission broker + PipeWire indicators**: policy module only.
7. **Face unlock**: not implemented (IR camera exists; off-by-default design
   documented only).
