# KAIN Authentication Service (`kain-authd`)

Status: **software flow VERIFIED on host tests; not yet wired to PAM/polkit/D-Bus; hardware fingerprint NOT PRESENT on the target laptop.**

| Item | Status |
| :--- | :--- |
| Credential policy (PIN 6-12/password/passphrase/pattern) | Implemented, tested (26 tests in `tests/security/test_kain_authd.py`) |
| Brute-force throttling in the service | Implemented, tested (5 failures, 30 s then 60 s, cap 1 h) |
| Fingerprint lockout rules (5 failures, reboot, 24 h) | Implemented, tested |
| Virtual fingerprint reader + guided 6-capture enrollment | Implemented (`virtual_fprint.py`), replay rejected |
| Duress PIN -> decoy profile + panic lock | Implemented, tested (no silent wipe) |
| Private Space / app lock gate | Implemented, tested |
| Lockdown state flags | Implemented, tested (state only; no kernel/USB enforcement yet) |
| Permission timeline + audit hash chain | Implemented, tested (tamper detected) |
| PAM / polkit / D-Bus integration | **Not implemented** |
| real fprintd/libfprint device | **Not implemented; no hardware on 83KF** |
| TPM2 + LUKS2 unlock, FIDO2 passkeys | **Not implemented** |

Run the demo:

```bash
python services/auth/kain_authd.py --store build/test_auth.json --demo
```

Run the tests:

```bash
python -m pytest tests/security/test_kain_authd.py -q
```

## Why the fingerprint cannot decrypt the disk at boot

At boot the disk key must come from somewhere the OS can read before any user
process exists. A fingerprint template stored on that same disk cannot protect
the key: an attacker with the disk can copy both. Phones solve this with a
secure element that releases the key only after a match. KAIN has no such
element on the tested hardware. The safe design is PIN/passphrase, or TPM2 +
PIN, in the initramfs. Fingerprint then unlocks the *session* after boot.

## Honest limits

- The store is a JSON file with `0600` permissions. Template entries are salted
  hashes, not encrypted blobs. Real at-rest protection needs LUKS2 or a TPM2
  sealed key (UNVERIFIED).
- The socket transport is for development. A local process that can read the
  store file or connect to the socket has the same authority as the user.
- "Lockdown" and "USB blocker" currently change service state and audit
  records. They do not yet call nftables, rfkill or USB gadget controls.
