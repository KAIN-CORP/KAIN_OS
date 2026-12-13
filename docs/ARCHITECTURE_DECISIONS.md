# Architecture Decision: auth service language

Status: **decided 2026-12-13**. Owner: KAIN OS. Scope: `kain-authd` in the
Buildroot image. This supersedes the earlier conflicting draft decisions; both
measurement sets are kept below.

## Decision

Ship the existing Python core on a **minimal Buildroot Python 3.11 runtime** for
the first image integration. Keep the Rust port as the planned replacement when
one of the triggers below is met. Python stays the unit-test reference; the
shipping daemon is the same file, not a rewrite.

## Measurements

### Set A — Buildroot target Python (measured by the image work)
Method: `build/bench_kain/main.rs` compiled with
`rustc -C opt-level=z -C panic=abort -C strip=symbols`; Python 3.11.8 built by
Buildroot 2024.02.5 for x86_64 (`make python3`, defconfig
`kain_desktop_defconfig`). Startup is the median of 200 `exec` runs measured
from WSL2 Ubuntu 24.04. RSS is `/usr/bin/time -v` maximum resident set.

| Metric | Python 3.11 (Buildroot target) | Rust (static core, size-optimized) |
| --- | --- | --- |
| Installed image bytes | **16,326,406** (16.3 MB: 15,896 B binary + 16,310,510 B stdlib) | **338,016** (330 KB) |
| Cold process startup | **12.6 ms** (`python3 -c pass`, host) | **0.47 ms** |
| Startup with auth imports | **35.5 ms** (`hashlib,json,socket,hmac,secrets`) | not built yet (same binary) |
| Peak RSS | **10,196 KB** (~10 MB) | **1,976 KB** (~1.9 MB) |
| Target rootfs | 669 MB (Python = **2.4%**) | — |

Notes: the Buildroot Python package is shared, so its 16.3 MB is not charged to
`kain-authd` alone. The Rust figure is a no-dependency core; adding D-Bus, PAM,
JSON and audit crates would raise it (realistic 1.5–3 MB, still below 16.3 MB).
Python startup/RSS are **MEASURED-HOST**, not `VERIFIED-ON-VM`.

### Set B — independent host-proxy check (this session)
Environment: WSL Ubuntu 24.04, Python 3.12.3, Rust 1.100.1; release + LTO +
stripped. Source: `services/auth/rust-bench/` (`sha256_vector` and
`pbkdf2_vector` unit tests pass); Python script `build/qemu_auth/auth_bench.sh`.

| Metric | Python 3.12 (proxy) | Rust prototype |
| --- | --- | --- |
| Runtime binary | 8,025,024 B | 339,192 B |
| Stdlib / support | 27 MB (`/usr/lib/python3.12`) | none |
| Pure startup | 0.09–0.15 s, ~19 MB RSS | < 0.01 s, 1.8 MB RSS |
| Startup + init + PBKDF2 200k | 0.22 s, 20,464 KB RSS | 0.17 s, 1,788 KB RSS |

Set B agrees on direction (Rust ~10–25× smaller/faster) but shows absolute Python
cost is modest on modern hardware, matching Set A.

### In-VM evidence for the Rust path
A Rust **subset** proof harness ran inside the real KAIN Linux image under QEMU
(kernel 6.12.121, root): **14/14 PASS** (PIN policy/auth, throttling, biometric
reboot gating, audit tamper, sandbox vault denial). Evidence:
`evidence/auth_vm/serial_auth_proof.log`. This proves the Rust direction is
viable; it is not the full daemon.

## Why Python now

1. The merged core already exists and is tested (33 tests: 26 auth + 7 feature
   modules). A Rust port would need a second full test pass plus PAM/D-Bus
   bindings before it could replace it.
2. The measured cost is small for this image: 2.4% of the rootfs, ~10 MB RAM,
   one-time 13–36 ms at boot. It does not change the boot-critical path,
   because the UI does not wait for the daemon to draw.
3. Shipping the tested code makes the security claims real now. A rewrite would
   leave authentication unshipped for another cycle.

## When to switch to Rust

Port when any trigger is met, and record the new numbers here:

- the image budget drops below 32 MB free, or a 16 MB Python is no longer
  acceptable;
- the daemon must run from initramfs before `/usr` is mounted;
- measured RSS inside the VM is above 32 MB, or startup above 150 ms;
- the Python runtime needs more than 3 security patches per release cycle.

The Rust port must keep the same socket protocol, audit format, and policy
constants, and must pass all 33 auth tests through a compatibility client.

## Evidence

- `services/auth/rust-bench/main.rs` + `src/bin/kain-auth-proof.rs` (Set B).
- `build/bench_kain/main.rs` (Set A).
- Buildroot output: `~/kain-build/br-output/desktop/target/usr/lib/python3.11`.
- In-VM proof: `evidence/auth_vm/`.
- Test baseline: `python -m pytest tests/security/test_kain_authd.py tests/security/test_feature_modules.py -q` → 33 passed.
