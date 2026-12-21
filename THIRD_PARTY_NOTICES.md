# Third-Party Notices (`THIRD_PARTY_NOTICES.md`)

KAIN_OS is Apache-2.0. Original KAIN assets and original code only; **no
Google / Microsoft / Apple / Meta logos, icons, trademarked names, or
proprietary assets**; no third-party logos copied.

## Cinematic boot animation
- **Inspiration / techniques** studied from public CodePen concepts: neon logo
  stroke draw, SVG path animation, particle convergence, glowing loader rings,
  gradient bloom, glitch-to-clean reveals, aurora/mesh-gradient backgrounds,
  shader gradients. **No code was copied.** All KAIN boot code in
  `boot/kain_boot.py`, `boot/themes/`, `boot/preview.html`, and
  `boot/tools/capture_frames.py` is **original KAIN_OS** (Apache-2.0).
- **CodePen license check**: CodePen defaults to MIT for pens, but per project
  rule **nothing was reused**, so no attribution/license carryover is required.
  No unclear-license code was copied. If any snippet is later added, verify
  its license and record attribution here.
- **KAIN diamond mark** "◆ KAIN": original KAIN_OS glyph.
- **Startup chime**: `media/audio/boot/boot_chime.wav` — **"KAIN Studio Audio —
  Boot Chime"**, part of this repository (Apache-2.0 KAIN_OS project). Shutdown
  `media/audio/boot/shutdown_click.wav`. Not third-party.
- **Fonts**: system `Segoe UI` / `Consolas` on Windows; OS-provided. No fonts
  bundled.

## KAIN App SDK
`sdk/kain_app_sdk.py`, `sdk/kain_ui/*` — original KAIN_OS, Apache-2.0. No
third-party component library bundled.

## Runtime dependencies (not relicensed; required to run)
- Python 3.11+ (PSF license)
- Tkinter 8.6 (Python/Tk license)
- Pillow 13 (HPND/MIT-CMU) — screenshots / icons / frames
- (On Linux image) Linux kernel (GPL-2.0), Qt/QML (LGPL/GPL where used),
  NetworkManager, BlueZ, PipeWire, UPower, ModemManager, GStreamer — see
  `SBOM.json`, `LICENSE`, project `NOTICES`. These run as separate system
  components; KAIN_OS code remains Apache-2.0.

## KAIN Web rendering engine (inbuilt browser, user-requested Chrome/Chromium)
- **Engine**: real **Chromium/Chrome** rendering engine embed, NOT a text
  results list. Launcher `tools/simulator/kain_chrome_browser.py` prefers an
  installed `chrome`/`chromium`/`google-chrome` executable (app-mode
  `--app=URL`), then **pywebview WebView2 Chromium** (`edgechromium`,
  `kain_edge_browser.py`), then honest **real-HTTP(S) fetch** fallback. On
  this host `msedge.exe` (Chromium) is found; standalone Chrome is not
  installed; WebView2 Chromium verified `--test`. **No Chrome/Google source,
  logo, icon, trademarked name, or proprietary asset is copied.**
- **Branding**: app name is **KAIN Web**; no Chrome/Google logo or trademarked
  name. `chrome` app id aliases the inbuilt browser. Using a Chromium engine
  does not make this "Google Chrome".
- **Default quick links**: Example, Wikipedia, Python, Search KAIN.
- **Engine license**: Chromium (BSD-3-Clause + others), Chrome (proprietary
  binary, separate process; not relicensed), WebView2 (Microsoft runtime,
  separate), **not relicensed**; KAIN_OS code remains Apache-2.0. Verify before
  redistribution. No engine source copied. See `SBOM.json`.

## Authentication / privacy addendum (2026-12-13)
- **New KAIN code is original** (Apache-2.0): `services/auth/kain_authd.py`,
  `services/auth/virtual_fprint.py`, `services/auth/kain-authctl.py`,
  `security/privacy/kain_permission_broker.py`,
  `services/system/kain_pulse.py`, `services/system/kain_blackbox.py`,
  `services/backup/kain_time_machine.py`, `sdk/kain_safe_install.py`, and the
  tests in `tests/security/test_kain_authd.py` and
  `tests/security/test_feature_modules.py`. **No third-party code was
  copied.** Research (docs/FEATURE_RESEARCH.md) studied official docs;
  techniques were re-implemented.
- **Verification level:** the auth core plus the PermissionBroker, Pulse,
  Black Box, Time Machine and Safe Install logic pass **33 host tests**. They
  are **not** QEMU/VM-tested and have no hardware evidence, and no UI calls
  them yet. Do not read the tests as proof of portal, PipeWire, btrfs or
  sandbox enforcement.
- **Target Linux components** (documented, not yet imported into the image;
  keep their own licences — verify before redistribution): libfprint /
  fprintd (LGPLv2+), PAM (BSD-style), polkit (LGPL), xdg-desktop-portal
  (LGPL), PipeWire (MIT), nftables (GPLv2), WireGuard (GPLv2), tpm2-tools
  (BSD-3), libfido2 (BSD-2), bubblewrap (LGPL), restic (BSD-2), btrfs-progs
  (GPLv2), whisper.cpp (MIT), Piper/piper-phonemize (MIT), Orca (LGPL).
- **The auth core uses only the Python standard library** (PBKDF2, HMAC,
  hashlib, socket). It does not import `cryptography`.
- The fingerprint detector in `tools/hwreport/kain-hwreport` matches public
  USB vendor IDs from the libfprint list
  (https://fprint.freedesktop.org/supported-devices.html); no vendor firmware
  or proprietary template code is included.

## Full SBOM
See `SBOM.json`.

---
*This notice reflects what this session added. Verify each external dependency's
license before redistribution.*

## 21 December · Mobile development builds

Debian u-boot-sunxi arm64 2025.01-3+deb13u1 provides the board SPL and U-Boot including firmware. The builder extracts the package copyright file alongside each build. See [Debian source and licensing](https://packages.debian.org/source/trixie/u-boot). The Linux 6.6.37 kernel and its display modules come from the matching Buildroot Linux source tree. These are internal evaluation artifacts. Complete license review and prepare corresponding source, build configuration and notices for all distributed components before public distribution.
