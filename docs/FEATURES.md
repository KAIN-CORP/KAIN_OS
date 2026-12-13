# KAIN_OS Features (`docs/FEATURES.md`)

Honest feature registry for the fingerprint-security + researched-features
addendum. Labels: `VERIFIED-ON-VM` (logic ran in host/VM tests),
`VERIFIED-ON-HARDWARE` (named physical device), `UNVERIFIED`.
This model has no image input, so UI screenshots are **not** visually verified.

## Authentication & biometrics

### KAIN Authentication Service (`security/auth/kain_authd.py`)
- What: single broker for PIN/passphrase, fingerprint gating, app lock,
  Private Space, lockdown, duress-decoy, tamper-evident audit chain.
- How: PBKDF2-HMAC-SHA256 credential vault (600k iterations default),
  service-side exponential throttling, PIN/passphrase strength policy
  (common/sequence PINs rejected), biometric allowed only same-boot +
  <24h since credential success + <5 biometric failures.
- Limits: PAM/polkit/D-Bus production wiring is Linux-image work; **not**
  verified here. Face unlock intentionally not implemented as a high-risk
  factor (see `docs/FEATURE_RESEARCH.md` F24).
- Status: **VERIFIED-ON-VM** (`tests/security/test_kain_authd.py`).

### Virtual fingerprint device
- What: deterministic synthetic matcher (`VirtualFingerprintProvider`) for
  QEMU/VM enrolment/unlock flow testing. Clearly labelled; stores only an
  averaged synthetic feature vector.
- Status: **VERIFIED-ON-VM**. Real matching via fprintd is
  **UNVERIFIED-ON-HARDWARE** (no reader enumerated on the Lenovo 83KF unit).

### Fingerprint hardware report
- What: `services/hardware/kain_fingerprint_report.py` +
  `tools/hwreport/kain-hwreport` section. Classifies USB VID:PID / SPI ACPI
  IDs against libfprint families.
- Host verdict (2026-12-13): **FACE_IR_ONLY** (no fingerprint reader; IR camera + TPM
  present; no fingerprint device). Re-run on KAIN boot for the Linux view.
- Status: detector **VERIFIED-ON-VM** (synthetic classify tests + live host run).

### Lockdown / Private Space / App Lock / Duress decoy
- What: one-tap lockdown disables biometrics + locks Private Space;
  Private Space unlock via credential or (gated) biometric; per-app lock
  requirements; duress PIN opens decoy and keeps real space locked.
- Limits: no irreversible wipe by default (legal/safety). USB/PipeWire/
  camera enforcement is Linux-image work.
- Status: **VERIFIED-ON-VM** (policy tests).

### Permission broker, timeline, Privacy receipts
- What: `security/privacy/kain_permission_broker.py` — once/while-using/
  always grants, access timeline (hash-stamped), daily plain-language
  receipts, auto-revoke after idle period, indicator states from an injected
  provider (`unknown` when unwired — never faked).
- Status: **VERIFIED-ON-VM**. Portal/PipeWire/kernel enforcement on Linux:
  **UNVERIFIED**.

## Unique KAIN features built (logic layer)

| Feature | Module | Status | Limits |
|---|---|---|---|
| KAIN Pulse health strip + explainer | `services/system/kain_pulse.py` | VERIFIED-ON-VM | Explainer is rule-based with confidence labels; per-app attribution needs cgroup accounting on Linux |
| Black Box recorder | `services/system/kain_blackbox.py` | VERIFIED-ON-VM | Local ring file only; scrubber covers secrets/emails, not arbitrary PII |
| Settings Time Machine | `services/backup/kain_time_machine.py` | VERIFIED-ON-VM | Local snapshots only; encrypted/cloud backends not wired |
| Safe Install profiler + trial sandbox | `sdk/kain_safe_install.py` | VERIFIED-ON-VM | Renders plain language + fake-seed trial dir; executes nothing; bubblewrap enforcement on Linux image |

## Researched but NOT yet built (see FEATURE_RESEARCH.md + INCOMPLETE.md)
Per-app nftables enforcement, WireGuard kill-switch enforcement, tracker DNS
filter enforcement, MAC randomization daemon, clipboard guard in compositor,
LUKS2+TPM2 enrolment flow, passkey/FIDO2 manager, universal-search index,
focus/notification intelligence, battery-brain accounting, full accessibility
stack (Orca/whisper.cpp live captions), Continuum transport, Find My relay,
offline translation/maps, parental controls, kids/guest profiles UI.
Each remains tracked with a plan in `docs/INCOMPLETE.md`; none is claimed done.

## Licences
New KAIN code in this addendum is original Apache-2.0. Target components
(libfprint/fprintd LGPL, PAM, polkit, xdg-desktop-portal, PipeWire, nftables,
WireGuard, tpm2-tools, libfido2, whisper.cpp, Piper, restic/btrfs) keep their
own licences — see `THIRD_PARTY_NOTICES.md`. No third-party code was copied;
research techniques were re-implemented.
