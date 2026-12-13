# Architecture Decision: auth service language

Status: **decided 2026-12-13**. Owner: KAIN OS. Scope: `kain-authd` in the
Buildroot image.

## Decision

Ship the existing Python core on a **minimal Buildroot Python 3.11 runtime** for
the first image integration. Keep the Rust port as the planned replacement when
one of the triggers below is met. Python stays the unit-test reference; the
shipping daemon is the same file, not a rewrite.

## Measurements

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

Notes:

- The Buildroot Python package is shared: other tools may use it later, so its
  16.3 MB is not charged to `kain-authd` alone.
- The Rust number is a no-dependency core. Adding D-Bus, PAM, JSON and audit
  crates would raise it; a realistic estimate is 1.5–3 MB, still far below 16.3 MB.
- The Python startup and RSS numbers were taken on the WSL2 host with the same
  CPython minor version, not inside the VM. They are labeled **MEASURED-HOST**,
  not `VERIFIED-ON-VM`.

## Why Python now

1. The merged core (1,043 lines, 26 tests) already exists and is tested. A Rust
   port would need a second full test pass plus PAM/D-Bus bindings before it
   could replace it.
2. The measured cost is small for this image: 2.4% of the rootfs, 10 MB RAM, and
   a one-time 13–36 ms at boot. It does not change the boot-critical path,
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
constants, and must pass all 26 auth tests through a compatibility client.

## Evidence

- `build/bench_kain/main.rs` — Rust benchmark source.
- Buildroot output: `~/kain-build/br-output/desktop/target/usr/lib/python3.11`.
- Test baseline: `python -m pytest tests/security/test_kain_authd.py -q` →
  26 passed.
