# KAIN_OS — THREAT MODEL
**Version:** 1.0-aurora | **Date:** 2026-11-14 | **Methodology:** STRIDE
**Status:** PARTIAL — architecture threat model complete; formal red-team assessment requires production deployment.

---

## 1. Assets

| Asset | Sensitivity | Protection Goal |
|---|---|---|
| User data (files, contacts, messages) | Critical | Confidentiality, Integrity |
| Cryptographic keys (LUKS master key, app signing key) | Critical | Confidentiality |
| Boot chain (bootloader, kernel, initramfs) | Critical | Integrity |
| App sandbox boundaries | High | Integrity, Isolation |
| Secure Enclave / keystore | Critical | Confidentiality |
| Biometric templates | Critical | Confidentiality |
| Network traffic | High | Confidentiality, Integrity |
| Telemetry opt-in state | Medium | Integrity (user choice) |
| System update packages | High | Integrity, Authenticity |
| Permission grant database | High | Integrity |

---

## 2. Trust Boundaries

```
[ Physical Hardware ]
        │
        ▼
[ UEFI / Bootloader ] ◄─── Trust Anchor: Secure Boot key
        │
        ▼
[ Linux Kernel + dm-verity ] ◄─── Root of Trust: TPM / platform key
        │
        ├── [ System Services (systemd, PipeWire, iwd) ]
        │       └── Privilege: restricted via capabilities + Landlock
        │
        └── [ App Sandbox ] ◄─── Trust Boundary: seccomp-BPF + Landlock
                └── [ App Process ]
                        └── Trust: code-signed .kaip, permission broker
```

---

## 3. STRIDE Threat Analysis

### S — Spoofing

| Threat | Target | Mitigation | Status |
|---|---|---|---|
| Fake app pretending to be system UI | User | Ed25519 code signing on all .kaip packages | Simulated |
| Rogue BLE device spoofing KAIN Connect | User data | LESC pairing, 6-digit numeric comparison | Planned |
| Bootloader spoofing (Evil Maid attack) | Boot integrity | Verified boot + dm-verity | Simulated |
| Phishing via malicious app overlay | Credentials | App sandbox prevents overlay without permission | Simulated |
| ARP spoofing on LAN (Continuum) | Handoff data | TLS 1.3 with certificate pinning on Continuum channel | Simulated |

### T — Tampering

| Threat | Target | Mitigation | Status |
|---|---|---|---|
| Malicious system partition modification | Kernel / system | dm-verity hash tree; tamper triggers rollback | Simulated |
| OTA package replacement (MITM) | Update integrity | Ed25519-signed update manifests; HTTPS pinning | Simulated |
| Memory tampering of running app | App sandbox | Seccomp-BPF blocks ptrace; ASLR + PIE enforced | Simulated |
| Filesystem access from app to /system | System files | Landlock LSM: /system read-only, /custom/mods sandboxed | Simulated |
| Log file injection (evidence tampering) | Evidence | Logs are append-only; CI checksums all evidence files | Partial |

### R — Repudiation

| Threat | Target | Mitigation | Status |
|---|---|---|---|
| App denying permission usage | Privacy audit | Permission broker writes tamper-evident audit log | Simulated |
| Developer denying malicious app | App integrity | App signing keys tied to developer identity in KAIN Store | Planned |
| User denying data access consent | Legal/compliance | Consent timestamps stored in protected DB | Planned |

### I — Information Disclosure

| Threat | Target | Mitigation | Status |
|---|---|---|---|
| Cold-boot attack on RAM key | LUKS master key | Key zeroization in <100ms lockdown; memory encryption (future) | Simulated |
| Screen content leak from background app | User data | Compositor restricts screenshot API to foreground | Planned |
| Sensor data exfiltration by background app | Biometric/location | Permission broker revokes sensors when app backgrounded | Simulated |
| Network traffic sniffing | User traffic | DNS-over-HTTPS; app-level TLS enforced | Planned |
| Clipboard sniffing by background app | Clipboard data | Clipboard access requires foreground permission | Planned |
| Kernel pointer leak via /proc | Kernel internals | kernel.kptr_restrict=2 enforced in lockdown | Simulated |

### D — Denial of Service

| Threat | Target | Mitigation | Status |
|---|---|---|---|
| App consuming all CPU | System responsiveness | cgroup v2 CPU quota per app sandbox | Planned |
| OOM bomb (fork bomb) | System stability | systemd MemoryMax + pids limit per unit | Planned |
| Malicious USB device (BadUSB) | System | USB data disabled on lockdown; USBGuard whitelist | Simulated |
| Flooding Continuum discovery | Network | mDNS rate limiting; pairing required before data transfer | Simulated |
| OTA update failure loop | System availability | A/B partition: failed boot auto-reverts to known-good slot | Simulated |

### E — Elevation of Privilege

| Threat | Target | Mitigation | Status |
|---|---|---|---|
| App escaping sandbox via kernel exploit | Kernel | Seccomp-BPF drops dangerous syscalls; io_uring blocked | Simulated |
| Gaining CAP_NET_ADMIN via app | Network config | Capability drop in app sandbox; only system services retain caps | Simulated |
| Exploiting SUID binary | Root access | Minimal SUID binaries; mount with nosuid | Planned |
| Polkit privilege escalation | Admin actions | Polkit rules: only signed system apps request elevated actions | Planned |
| Bootloader unlock without user auth | Full disk access | Bootloader unlock requires physical button + passphrase | Planned |

---

## 4. Residual Risks

| Risk | Severity | Notes |
|---|---|---|
| Zero-day kernel exploit | Critical | Mitigated by fast kernel updates; irreducible residual risk |
| Supply chain compromise of dependencies | High | SBOM tracking + reproducible builds (planned) |
| Physical device seizure + cold-boot | High | Emergency lockdown helps; memory encryption requires hardware support |
| BLE pairing downgrade attack | Medium | Requires BLE 4.2+ LESC enforcement at driver level |
| Timing side-channels in crypto | Medium | Use constant-time implementations (cryptography library) |
| App store review bypass | Medium | AI-assisted review planned; human review required at launch |

---

## 5. Out of Scope

- Supply chain attacks on the CI/CD infrastructure (beyond SBOM + reproducible builds)
- Nation-state adversaries with physical silicon-level access
- Social engineering attacks on users
- Vulnerabilities in third-party apps (covered by sandbox, not OS)

---

## 6. Security Contact

See `security.txt` and `GOVERNANCE.md` for responsible disclosure process.
