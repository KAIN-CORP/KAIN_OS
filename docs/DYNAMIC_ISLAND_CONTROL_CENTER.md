# KAIN_OS — Dynamic Island, Control Center & Notification Center Architecture
**Version:** 1.0-aurora | **Status:** IMPLEMENTED (QML Components & Full Visual Proofs)
**License:** Apache-2.0

---

## 1. Overview & iOS Parity

KAIN_OS integrates the fluid, gesture-driven interface elements popularized by iOS, enhanced with the **Obsidian v3 Design System** (True-Black `#000000` OLED optimization, Nova `#7C5CFF` neon accents, and spring-physics pacing).

This subsystem delivers:
1. **The Dynamic Island / Pulse Pill:** A floating morphing capsule at the top of the display that adapts to system activity, physical hardware notches, hole-punch cameras, or bezel-less screens.
2. **The Control Center:** A swipe-down translucent glass workspace containing 4-toggle wireless pods, vertical brightness/volume sliders, Now Playing media scrubber, and haptic quick action tiles.
3. **The Notification Center:** Grouped notification stacks by application with swipe-to-reply, dismiss actions, and full-screen clock.

---

## 2. Dynamic Island / Floating Pulse Pill (`ui/components/PulsePillIsland.qml`)

The island dynamically morphs between four primary states:

| State | Size (dp) | Visual Elements | Interactive Behavior |
|---|---|---|---|
| **Compact Capsule** | 130 × 36 | System clock, Nova pulse dot, green privacy sensor dot | Tapping expands to active app; long-press opens mini controller |
| **Now Playing Music** | 360 × 160 | Album art thumbnail, song title, artist, live audio equalizer waveform, scrubber bar, play/pause, next track, KAIN Cast | Full transport controls without leaving foreground app |
| **Active Phone / Continuum Call** | 360 × 80 | Contact avatar, caller name, call duration timer (green), red end-call button | One-tap hang up or switch to speakerphone |
| **Face ID / Secure Enclave** | 150 × 48 | Expanding green checkmark and "Face ID Verified" status badge | Animates upon credential approval, auto-contracts after 1.2s |

---

## 3. Control Center (`ui/components/ControlCenter.qml`)

Accessible via swipe down from the top-right corner of the screen:

* **2×2 Connectivity Glass Pod:**
  * **Wi-Fi 6E:** One-tap toggle, long-press to reveal nearby networks.
  * **Bluetooth 5.3:** Displays LDAC audiophile codec status.
  * **Cellular / 5G:** Data roaming and eSIM switch.
  * **Airplane Mode:** Hardware RF-kill toggle.
* **Now Playing Media Card:**
  * Song title, artist, album art, 60fps scrub bar, KAIN Cast / AirPlay output picker.
* **Vertical Sliders:**
  * **Display Brightness:** Smooth spring slider with ambient lux indicator.
  * **Audio Volume:** PipeWire master volume slider.
* **Quick Action Grid:**
  * Torch (Flashlight), Camera, Calculator, Low Power Mode, Focus / Do Not Disturb pill, Screen Recording.

---

## 4. Notification Center (`ui/components/NotificationCenter.qml`)

Accessible via swipe down from the top-left or top-center:

* **Lock Screen Time & Date:** 72pt high-contrast bold typography.
* **Notification Stacks:** Notifications grouped automatically by sender and application.
* **Swipe Actions:** Swipe left to dismiss or mute; tap to open application in foreground.

---

## 5. Visual Evidence Artifacts

Generated and verified in `evidence/phase17/`:
* `evidence/phase17/dynamic_island_showcase.png` (All 4 morphing island states)
* `evidence/phase17/control_center_showcase.png` (Translucent glass cards, vertical sliders)
* `evidence/phase17/notification_center_showcase.png` (Grouped notification cards)
