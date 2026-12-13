# KAIN_OS Incomplete Work (`docs/INCOMPLETE.md`)

Nothing below is silently dropped. Each item has a reason and a plan.
Labels: `VERIFIED-ON-VM` / `VERIFIED-ON-HARDWARE` / `UNVERIFIED`.
This model has no image input: **no screenshot in this project has been
visually inspected by the agent in recent sessions**; visual QA needs a
vision-capable reviewer.

## Addendum (fingerprint security + researched features)

### Built and VM-tested this session
- `kain-authd` policy core + virtual fingerprint fixture + credential
  policy/throttling + biometric gating (reboot/24h/5-fails) + lockdown /
  Private Space / app-lock / duress-decoy state + hash-chained audit log.
- Fingerprint hardware detector + `kain-hwreport` section. Host verdict:
  **FACE_IR_ONLY** (Lenovo 83KF unit: no fingerprint reader; IR camera + TPM2,
  no fingerprint device to Windows).
- Permission broker: grants, timeline, Privacy receipts, auto-revoke,
  honest indicator states.
- KAIN Pulse explainer, Black Box recorder, Settings Time Machine,
  Safe Install profiler/trial sandbox.
- Docs: `FEATURE_RESEARCH.md`, `FEATURES.md`, `SECURITY_VERIFICATION.md`.

### Not done (with plan)
| Item | Why not done | Plan |
|---|---|---|
| Real fingerprint enrol/unlock via fprintd | No reader on this host; Windows has no fprintd | Boot KAIN Linux on a libfprint-supported reader (ELAN/Synaptics/Goodix/FocalTech…); wire D-Bus verify; enrol; mark VERIFIED-ON-HARDWARE with VID:PID |
| Settings enrolment UI (live fingerprint map, multi-touch) | UI work + no vision for QA in this session | Build in `sdk/kain_ui` + shell Settings; capture at 390/820/1920 with vision agent |
| PAM / polkit / D-Bus production daemon wiring, sudo via biometric | Linux-image integration | `kain-authd` systemd unit + `pam_fprintd` stack on target image; attack-test in VM |
| Face unlock (IR/Howdy) | IR camera present but Howdy not packaged/verified | Package Howdy-class stack; keep off-by-default; never for disk/admin |
| TPM2 + LUKS2 sealed unlock + recovery QR kit | Needs target LUKS/TPM enrolment | `systemd-cryptenroll` flow on hardware; recovery-kit print test |
| Passkeys / FIDO2 manager + E2EE sync | Needs libfido2 + KAIN ID sync service | Implement credential store; sync only with explicit opt-in |
| Per-app network enforcement (nftables/cgroup v2) | Windows host cannot enforce | Generate + test rule rendering in VM; enforce on Linux image; own attack tests |
| Always-on VPN kill switch, tracker DNS filter, MAC randomization | Same | WireGuard + resolved/DNS filter on image; leak tests |
| Clipboard guard in compositor | Needs Wayland compositor hooks | Implement secure-paste protocol handling; portal prompts |
| Universal search index, Focus/notification intelligence, battery-brain accounting | Multi-service features | Build on Tracker/localsearch, Calendar, UPower/cgroup accounting |
| Full accessibility (Orca reader, whisper.cpp captions, voice control, magnifier) | Large subsystems | Integrate Orca/Piper/whisper.cpp; screen-reader pass per screen |
| Continuum (handoff/clipboard/file-drop/notifications, phone-as-webcam, 2nd display) | Transport not built | mDNS + E2EE relay (self-hostable); local-network-first tests |
| KAIN Vitals ECG ingest | Owner device not present | USB/BLE/serial ingest + Pulse renderer; no medical claims |
| Find My Device (locate/lock/erase) | Relay service not built | Self-hostable E2EE relay; theft-resistance settings |
| Kids/guest/parental-control UI + enforcement | Profile system incomplete | Transient profiles + DNS/usage enforcement, local-only |
| Developer-mode polish (containers/SSH/emulator hardening) | Partial scaffolding only | Podman/SSH/QEMU profile matrix tests |

## Earlier master-prompt gaps (still open)
Full rebuild of all 21 built-in apps to reference parity (Phone telephony,
Messages E2EE, Web browser feature completeness, Mail IMAP/OAuth, Calendar
sync, Contacts CardDAV, Files full operations, Notes OCR/sketch, Office
suites, Reader annotation, Camera/Lens pipelines, Photos editor/search,
media casting, Maps routing/offline, Apps parity) — each remains `PARTIAL`
per `docs/APP_STATUS.md` / `docs/OS_REQUIREMENTS_MATRIX.md`.
OS-core items requiring Linux+Hardware (real Wi-Fi/BT/cellular/audio/camera/
sensors HAL, GPU compositor, OTA, encryption at rest for all profiles,
multi-user login, WCAG-verified accessibility, full TA/HI/RTL localisation)
remain `PARTIAL`/`SIMULATED` on this Windows host.

## Definition-of-done gaps for this addendum
- Fingerprint flow VERIFIED-ON-HARDWARE: **not met** (no reader detected).
- All P1 privacy/security features *enforced* (not just modelled): **not met**.
- Pulse + ≥5 unique features built: **met at logic layer** (Pulse, receipts/
  timeline, Black Box, Time Machine, Safe Install) — UI integration pending.
- Every feature with phone/tablet/laptop UI + viewed screenshots: **not met**
  (no image input; UI integration pending).
