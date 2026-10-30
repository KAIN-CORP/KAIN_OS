# Contributing to KAIN_OS

Thank you for your interest in contributing to KAIN_OS — the independent, open-source, cross-device operating system family.

## Code of Conduct
Please review and adhere to our [Code of Conduct](CODE_OF_CONDUCT.md) in all interactions.

## Architectural Boundaries
KAIN_OS enforces a strict separation between the **CORE** and the **SHELL/UI LAYER**:
- **Signed Core (`/system/core`)**: Kernel configs, verified boot, sandbox policies, permission brokers, A/B updater. Changes here require thorough review, static analysis, and security verification.
- **Shell / UI Layer (`/system/ui`, `/custom/mods`)**: QML components, themes, animations, status bars, and KAIN Forge extensions.

## Development Workflow
1. Fork the repository and create your feature branch: `git checkout -b feature/adaptive-layout`
2. Follow our [Coding Standards](CODING_STANDARDS.md) for Rust, C, QML, and Python.
3. Verify all changes pass automated tests:
   ```bash
   make test
   ```
4. If modifying system services or the UI compositor, run benchmarks to ensure no latency regression:
   ```bash
   make benchmark
   ```
5. Submit a pull request with clear description and empirical test logs.

## Licensing
By contributing, you agree that your contributions will be licensed under the Apache License 2.0 (with Linux kernel components under GPLv2).
