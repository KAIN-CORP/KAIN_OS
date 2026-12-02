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

## KAIN Web rendering engine
Real rendering engine embed (Chromium/CEF, WebView2, WebKit, Gecko) where
available on host; **not bundled** on this Windows host; falls back to real
HTTP(S) fetch. No engine source copied.

## Full SBOM
See `SBOM.json`.

---
*This notice reflects what this session added. Verify each external dependency's
license before redistribution.*
