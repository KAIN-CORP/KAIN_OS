# KAIN_OS — Section 27 "Type-In" Boot & Shutdown Animation
**Version:** 1.0-aurora | **Status:** IMPLEMENTED (KMS Vector Engine) / SIMULATED (Host Test)
**License:** Apache-2.0 / Audio CC0 Public Domain

---

## 1. Sequence Specifications & Timing

Section 27 replaces the earlier vector splash with the reference-accurate "Typewriter" boot experience:

```
  0.0s                1.0s               2.9s           4.2s        5.0s
   │                   │                  │              │           │
   ▼                   ▼                  ▼              ▼           ▼
[Black] ──► [Point] ──► [Type: "kain_os"] ──► ["by KAIN"] ──► [Chime] ──► [Lock Screen]
             (0.2s)    (0.2s/char + glow)     (75ms/char)     & Bloom       (<400ms)
```

### 1.1 Boot Sequence ("Typewriter")
1. **0.0s — Pure Black:** Displays `#000000` true black buffer.
2. **0.2s — Point of Light:** A single pure-white point of light fades in at display center (`evidence/ux/frames/boot_01_light_point.png`).
3. **1.0s — Cursor & Type-In:** Cursor blinks. Monospace wordmark `"kain_os"` types in letter by letter (approx. 0.20s apart). Each glyph fades up from a slight downward offset. The underscore (`_`) is rendered as an accent-colored bar (`#7C5CFF`) with a soft glow bloom (`boot_02_typing_kain.png` → `boot_04_typing_kain_os.png`).
4. **2.9s — Subtitle:** Line `"by KAIN CORP"` types in beneath it, dimmer (`#666677`) at 75ms per character (`boot_05_by_kain_corp.png`).
5. **4.2s — Chime & Bloom:** The underscore glow pulses once, then breathes slowly as hardware init completes. CC0 two-note soft chime (E5 → B5) plays (`boot_06_chime_bloom.png`).
6. **5.0s — Lock Screen Handoff:** Dissolves seamlessly into the Wayland lock screen in under 400ms without a black flash (`boot_07_dissolve_lockscreen.png`).
7. **Speed Rule (Never Delay Boot):**
   * If the OS is ready at 2.1s, the animation immediately cuts to the handoff dissolve (0ms added boot time).
   * If boot takes longer than 8.0s, the breathing glow continues and a calm status line appears: *"Starting desktop compositor and services…"* (`boot_08_calm_status_line.png`).

---

## 2. Reverse Shutdown Sequence

* Screen dims smoothly to 40% luminance.
* `"kain_os by KAIN CORP"` appears centered.
* Glyphs dissolve upward while the subtitle fades.
* The underscore collapses into a single point of light, which then snaps to black.
* A soft 28ms click-down sound plays (`evidence/ux/frames/shutdown_dissolve_collapse.png`, `media/audio/boot/shutdown_click.wav`).

---

## 3. Special Operating System States

| State | Visual Treatment | Frame Proof |
|---|---|---|
| **OS Update** | Wordmark + thin accent progress arc + *"Updating system software (Slot B), do not power off…"* | `state_update_progress.png` |
| **A/B Rollback** | Wordmark + amber underscore bar + *"Boot integrity check failed. Restoring previous known-good version…"* | `state_rollback_amber.png` |
| **Recovery** | Minimal high-contrast terminal with verified dm-verity hash status and maintenance menu | `state_recovery_terminal.png` |

---

## 4. Synthesized Sound Design (CC0 Public Domain)

Generated algorithmically via `tools/splash/kain_audio_synth.py` (zero external asset dependencies):

* **Key Click:** 12ms noise burst + 2200Hz tone with per-key pseudo-random pitch variation.
* **Underscore Key:** Deeper 900Hz tone with 30ms envelope decay.
* **Subtitle Keys:** Lighter 2800Hz clicks (8ms decay).
* **Chime:** E5 (659.25Hz) followed by B5 (987.77Hz, 200ms delay) with a 110Hz sub-swell.
* **Shutdown Click:** 450Hz descending tone with exponential decay.
* **Loudness Verification:** **Peak -3.51 dBFS** (safe headroom, zero clipping detected).
* **Audio Policy:** Audio is muted on laptops/desktops by default, enabled at low volume on phones/tablets, respects Do Not Disturb / Silent Mode, and never blocks boot if sound hardware is absent.

---

## 5. Form Factor Variants & Accessibility

* **Desktop & Laptop:** Monospace centered wordmark with subtle ambient glow.
* **TV (10-Foot):** Larger typography with expansive radial bloom (`variant_tv_ambient_bloom.png`).
* **Smartwatch (Round 390×390):** Radial ring layout with `"kain"` centered and the underscore forming the glowing outer bezel arc (`variant_watch_round.png`).
* **Phone (Vertical 1080×2400):** Vertical offset ratio preserving top-island space (`variant_phone_vertical.png`).
* **Reduced-Motion Mode:** Static wordmark fade only, no typewriter letter-by-letter rendering (`variant_reduced_motion_static.png`).

---

## 6. Benchmarks & Evidence Log

* **KMS/DRM Vector Render Overhead:** **6.25 ms** (Strictly within the <50 ms target).
* **Audio Track:** `media/audio/boot/kain_boot_soundtrack.wav` (5.2s, 44.1kHz 16-bit PCM).
* **Timeline Verification:** `evidence/ux/timeline_execution.log` (All speed rules verified).
* **Keyframe Visual Proofs:** 16 images in `evidence/ux/frames/`.
