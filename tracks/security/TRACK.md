# Track: Security & Isolation Architecture

**Track Owner:** Principal Security Architect  
**Status:** Active  
**License:** Apache-2.0  

## Scope & Deliverables
- Hardware root-of-trust anchor and verified boot chain simulation with user-enrollable keys (MOK).
- Per-application container sandboxing via Linux user namespaces, Landlock filesystem jails, and Seccomp-BPF.
- Capability-based Permission Broker providing runtime prompts, one-time grants, and Privacy Cockpit timeline.
- Cryptographic storage management: AES-256-XTS envelope encryption with Argon2id key derivation and fscrypt.
- Cryptographic Ed25519 package signer and verifier (`.kaip`).
- One-gesture Lockdown Mode (drops biometrics, isolates networking, unbinds USB data, wipes keys from RAM).

## Interfaces Provided
- `interfaces/security/boot.h`: Kernel integrity verification and MOK enrollment.
- `interfaces/security/sandbox.h`: Landlock rule builder and Seccomp BPF program loader.
- `interfaces/security/permission.h`: Capability verification, capability requests, audit log queries.
- `interfaces/security/crypto.h`: Master key wrapping and volume unlock routines.
- `interfaces/security/lockdown.h`: System-wide panic lockdown trigger and state query.
