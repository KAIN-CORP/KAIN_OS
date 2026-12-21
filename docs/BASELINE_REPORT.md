# Phase 0 baseline · 21 December 2026

Evidence is relative to [baseline21](../evidence/baseline21/). [Inspected contact sheet](../evidence/baseline21/review.png). This is a failed baseline with open coverage gaps. The checkout already had uncommitted app and test changes. VM captures reflect the existing binaries, which differ from the source.

## VERIFIED-ON-HOST

- Ubuntu 24.04 WSL2, GCC, ARM64 GCC, Cargo and rustc found. With KAIN_OS_ROOT exported, the incremental x86 Buildroot build produced a 1,677,721,600-byte filesystem (build.log). The original hook inferred /home/kavin through a symlink. The built filesystem was separate from the VM inputs.
- make test (make-test.log) took 219.99 s. 1,225 passed, 4 failed and 13 errored. Failures cover packaging, release signatures, legacy top bar and TV evidence. Three Files errors involved missing WSL fontconfig, ten involved the previous simulator. The legacy launcher still points into tools/simulator (legacy.log, 0/66). The native capture runner requests two themes independently.
- audit.txt contains 108 source matches. phone-packages.json has 105 Buildroot records including build dependencies. This inventory excludes local payloads added after Buildroot. The CVE scan stopped on missing aiohttp then on git rev-parse in an extracted Buildroot tarball (cve-retest.log).

## VERIFIED-ON-VM

Existing artifacts only. Elapsed seconds include serial probes and screenshot capture (runs.txt). They cannot measure boot latency.

|Profile|Harness seconds|What was visible|
|---|---:|---|
|Phone ARM64|15.95|Dashboard, five service rows and two launchers|
|Tablet ARM64|15.57|Two narrow panels and a large unused lower region|
|Tablet x86_64|36.55|Slate dashboard. Serial required a password. Layout probe failed|
|Desktop x86_64|21.26|Three panels and dock|
|UEFI IMG|44.31|Horizon dashboard|
|UEFI ISO|45.56|Blank frame despite successful layout report. DRM buffer import errors|
|Wayland apps|48.77|Files shows two rows and inspector. Settings exposes raw telemetry strings|

- auth.log shows ten passes and shutdown on the separate auth fixture. This says nothing about the shipping mobile authentication stack.
- matrix.log and matrix/ show the 390-wide status label colliding with branding, large empty panels on 768 and 820, and blank 1180, 1366 and 1920 frames despite zero reported clips. The extra TV image panicked mounting vda.

## Reality audit and priorities

1. Fail blank captures even if layout reports pass. Fix rendering and guest readiness before trusting geometry. Keep the x86 tablet login challenge intact.
2. Replace static assurances. In shell/wayland/kain_shell.c the firewall active caption is FAKE as telemetry. Kernel memory counters are REAL. In the Slint source the compositor name is static, uptime comes from read_uptime_sec (REAL), and saved theme preferences are STORED. Bell(2) in the older image needs reconciliation with the current notification model. See REALITY_AUDIT.md for earlier findings.
3. Repair packaging, isolate legacy checks and finish the per-control audit. Check actual launch and theme changes for every app, then correct spacing and touch targets.

## UNVERIFIED

Complete app and control coverage, full SBOM/CVEs, clean builds of every variant, power, frame pacing, comparative performance, input and physical hardware remain open. Hardware verification is 0%. This baseline does not authorize release.
