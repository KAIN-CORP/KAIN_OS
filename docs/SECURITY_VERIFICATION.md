# KAIN_OS Security Verification (`docs/SECURITY_VERIFICATION.md`)

Attack-tested security claims for the addendum. Nothing is marked secure
without a breaking attempt. Labels: `VERIFIED-ON-VM` / `UNVERIFIED-ON-HARDWARE`.

## Threat models & attacks attempted

| # | Threat | Attacker has | Attack attempted (test) | Result |
|---|---|---|---|---|
| S01 | Online PIN brute force | Stolen device, lock screen only | Rapid wrong PINs against `authenticate_credential` | **Blocked**: service-side exponential throttle; correct PIN refused during backoff (`test_credential_success_and_throttling`) |
| S02 | Weak/common credentials | Same | Enrol `123456`, sequences, repeats, short passphrases | **Rejected** by policy (`test_pin_policy`, `test_passphrase_policy`) |
| S03 | Biometric guessing / presentation of wrong finger | Locked device | Repeated wrong virtual samples | **Blocked after 5 failures**: `CREDENTIAL_REQUIRED_AFTER_5_FAILURES`; credential success re-arms |
| S04 | “Biometric worked at 9am, still works after reboot/next day” | Unlocked-once device, later session | Reboot session + 24h clock advance | **Blocked**: `CREDENTIAL_REQUIRED_AFTER_REBOOT`, then `..._AFTER_24H` |
| S05 | Coerced unlock | Attacker forcing duress PIN | Enter duress PIN | **Decoy only**: returns `DURESS`, Private Space stays locked, **no data destroyed** (`test_lockdown_private_space_app_lock_and_duress`) |
| S06 | Lockdown bypass via biometric | Locked-down device | Fingerprint attempt in lockdown | **Blocked**: `LOCKDOWN` status; biometrics disabled |
| S07 | Audit-log tampering | Local file-write access | Edit a past audit record’s detail field | **Detected**: hash-chain verification fails (`test_audit_tamper_detected`) |
| S08 | Secret leakage via bug reports | Black Box export | Record `token=… password: …`, export redacted | **Redacted**: secrets absent from export (`test_pulse_blackbox_timemachine_safeinstall`) |
| S09 | Snapshot tampering before rollback | Modified snapshot files | `TimeMachine.rollback` re-verifies SHA-256 manifest (`verify`) and pre-backs-up current state | **Verified logic** in tests; rollback refused on hash mismatch (`verify` returns False) |
| S10 | Silent permission creep | Malicious/buggy app | Access without grant; idle grants | Access recorded denied without grant; unused grants auto-revoked (`test_permission_broker_timeline_receipts_autorevoke`) |
| S11 | Indicator spoofing ("camera is on" lies) | Unwired host | Query indicator with no provider | Honest `unknown` (active=None), never faked on |
| S12 | Disk decryption by fingerprint alone | Stolen powered-off device | Design review | **Rejected by design**: fingerprint never derives LUKS keys; PIN/TPM2-sealed secret required (see FEATURE_RESEARCH §5) |

## Test evidence
`python -m tests.security.test_kain_authd` → 9/9 PASS (2026-12-13).
Existing suites re-run in this session: boot stability, safety/accessibility,
security suite (spec-level), App SDK, boot animation, screenshot matrix —
see `docs/FINAL_REPORT.md`. Those suites verify code paths and policies;
they do **not** prove kernel Landlock/seccomp/nftables enforcement on this
Windows host.

## UNVERIFIED-ON-HARDWARE (do not claim secure until tested on target)
- Real fprintd enrolment/matching on a libfprint-supported reader.
- PAM/polkit/D-Bus integration; sudo approval via biometric.
- LUKS2 + TPM2 measured-boot sealing and recovery-key flow.
- nftables/cgroup per-app network enforcement; WireGuard kill switch.
- PipeWire/kernel camera-mic indicators; USB lockdown gating.
- Passkey/FIDO2 flows; Private Space at-rest encryption (LUKS per-user keys).
- Find My device / remote wipe (not implemented).
