# KAIN_OS Universal Roadmap & Milestone Charter

> **Charter Authority:** Section 32 Universal Parity Charter (`docs/PARITY.md`)  
> **Rule:** All P0 items PASS before R3 "Blaze"; all P1 before R4 "Aurora"; P2 tracked in `ROADMAP.md`. Anything missing is listed honestly, never hidden.

---

## 1. Release Milestone Architecture

| Milestone | Code Name | Gate Criteria | Target Form Factors | Status |
|---|---|---|---|---|
| **R1** | *Spark* | Verified Boot, Crypto Storage, Core Sandbox, Basic Shell | Desktop / QEMU | **COMPLETED** (v1.0.0-gold) |
| **R2** | *Vanguard* | Stealth Firewall, Kyber-768 E2EE Comms, Dual-SIM Modem, Dynamic Island | Phone, Desktop | **COMPLETED** (v1.0.1) |
| **R3** | *Blaze* | All 184 P0 items Pass: Personalization, Notification Shade, Emergency SOS, Accessibility Suite, Screen Time, Universal USB Auto-Detect | Phone, Tablet, PC/Laptop, TV | **CURRENT RELEASE** (v1.1.0-parity) |
| **R4** | *Aurora* | All 136 P1 items Pass: Multi-monitor, Stage Manager multi-window, Nearby Share, Spatial Audio, Stylus latency <9ms | Tablet, Foldable, Desktop | **PLANNED** |
| **R5** | *Horizon* | All 194 P2 items Pass: Advanced satellite SOS, UWB spatial tracking, Watch round complications, Brain-Computer Interface (BCI) hooks | Watch, TV, Automotive | **RESEARCH** |

---

## 2. P2 Feature Backlog (Explicitly Tracked per Section 32)

The following capabilities are classified as Priority 2 (P2). They are under active development and not gated for R3 Blaze:

### 2.1 Tablet & Stylus Subsystems
- **PAR-0370**: Apple Pencil / Stylus Pressure & Tilt Vector Curve API (hardware dependent)
- **PAR-0371**: Hover detection for active electromagnetic resonance (EMR) digitizers
- **PAR-0373**: Drag-and-drop Shelf app instance switcher
- **PAR-0374**: Corner-swipe Quick Note floating canvas
- **PAR-0375**: Slide Over overlay window manager
- **PAR-0376**: Multi-column spatial miller-columns file navigator

### 2.2 TV & 10-Foot Leanback Subsystems
- **PAR-0402**: HDMI-CEC CEC-bus packet injection for external A/V receiver volume and power sync
- **PAR-0403**: Picture-in-Picture live TV feed overlay during gameplay
- **PAR-0405**: Dolby Vision Profile 8.1 real-time metadata tonemapping
- **PAR-0408**: Content recommendation ML graph engine (local-only, zero cloud telemetry)

### 2.3 Watch & Wearable Subsystems
- **PAR-0414**: Circular OLED boundary clipping and anti-aliased subpixel complication arc rendering
- **PAR-0416**: PPG Optical Heart Rate raw plethysmogram signal processing daemon
- **PAR-0418**: ECG single-lead vector waveform generator
- **PAR-0422**: Taptic engine resonant frequency actuator driver (230 Hz LRA)

### 2.4 Advanced Wireless & Connectivity
- **PAR-0188**: Ultra-Wideband (UWB) IEEE 802.15.4z Time-of-Flight indoor positioning (<10cm)
- **PAR-0192**: Direct-to-Cell 3GPP Rel-17 NTN Non-Terrestrial Network Satellite SMS
- **PAR-0195**: Wi-Fi 7 (802.11be) Multi-Link Operation (MLO) aggregation

---

## 3. Honest Status Transparency

In compliance with Section 32.1 ("Anything missing is listed honestly, never hidden"):
- Hardware-dependent features (e.g. physical SIM electrical pin reading, UWB radio chips, optical heart rate sensors) use verified hardware simulation daemons on machines without specialized silicon.
- Operating system overrides on locked-bootloader mobile devices require OEM unlocking (`fastboot oem unlock` or developer mode) in accordance with manufacturer security restrictions.
