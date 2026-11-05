# KAIN_OS Changelog

All notable changes to KAIN_OS will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]
### Added
- Obsidian v3 design language integration (True-Black `#000000` base, Nova `#7C5CFF` accent).
- "Ignition" vector boot animation daemon with DRM/KMS splash support.
- "Pulse Pill" dynamic status indicator expanding for system alerts and media.
- Parallel track architecture and stable interface headers under `/interfaces`.
- Release ladder structure: R0 "Spark", R1 "Ember", R2 "Flame", R3 "Blaze", R4 "Aurora".
- Empirical evidence tracking under `/evidence/<phase>/`.
- `make resume` workflow automation.

---

## [0.1.0-alpha] - 2026-10-30
### Added
- Minimal bootable Linux 6.6 PREEMPT_RT kernel configuration.
- `kain-init` PID 1 system service supervisor and unit parser.
- `kain-compositor` wlroots-based Wayland GPU compositor with 60/120Hz frame pacing.
- Capability-based Permission Broker and Landlock/Seccomp sandbox enforcement.
- AES-256-XTS envelope storage encryption and ed25519 `.kaip` bundle signer.
- A/B atomic partition update daemon with 3-strike automatic rollback watchdog.
- `kain-sdk` and `kain-pkg` package management toolchain.
- KAIN Forge AI self-modification engine with isolated preview sandboxing and hard core blocklist.
- Full catalog of 21 built-in applications with screenshot proofs.
- Release builder generating x86_64 live ISO, Raspberry Pi 4/5, and PinePhone images.
