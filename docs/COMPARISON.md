# KAIN_OS — Feature Comparison Table
**Version:** 1.0-aurora | **Date:** 2026-11-14
Labels: **Implemented** | **Simulated** | **Partial** | **Planned** | **N/A**

> All "Implemented" claims backed by evidence in `/evidence/`. All "Simulated" claims run correctly in Python emulation but need real hardware validation.

---

## Security

| Feature | KAIN_OS | iOS | Android | Windows | macOS | Linux | ChromeOS | HarmonyOS |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Verified Boot (dm-verity / Secure Boot) | **Simulated** | ✅ | ✅ | ✅ | ✅ | Partial | ✅ | ✅ |
| Hardware-backed encryption | **Planned** | ✅ | ✅ | ✅ TPM | ✅ T2/M | ❌ | ✅ | ✅ |
| Full-disk encryption (LUKS2 AES-256) | **Simulated** | ✅ | ✅ | ✅ BitLocker | ✅ FileVault | ✅ | ✅ | ✅ |
| App sandbox (seccomp-BPF + Landlock) | **Simulated** | ✅ | ✅ | Partial | ✅ | Partial | ✅ | ✅ |
| Runtime permission prompts | **Simulated** | ✅ | ✅ | ✅ | ✅ | Partial | ✅ | ✅ |
| Permission revocation | **Simulated** | ✅ | ✅ | Partial | ✅ | ❌ | ✅ | ✅ |
| Code signing (Ed25519 .kaip) | **Simulated** | ✅ | ✅ | Partial | ✅ | ❌ | ✅ | ✅ |
| Emergency lockdown mode | **Simulated** | Partial | Partial | Partial | Partial | ❌ | Partial | Partial |
| RF-Kill (all radios off) | **Simulated** | ❌ | Partial | ❌ | ❌ | ✅ | ❌ | Partial |
| Memory key zeroization (<100ms) | **Simulated** | ✅ | ✅ | Partial | ✅ | ❌ | Partial | ❌ |
| Secure boot with rollback protection | **Simulated** | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ |

---

## Privacy

| Feature | KAIN_OS | iOS | Android | Windows | macOS | Linux | ChromeOS | HarmonyOS |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Zero telemetry by default | **Implemented** | Partial | ❌ | ❌ | Partial | ✅ | ❌ | ❌ |
| No advertising ID | **Implemented** | Partial | ❌ | ❌ | Partial | ✅ | ❌ | ❌ |
| No required account | **Implemented** | Partial | Partial | Partial | Partial | ✅ | ❌ | ❌ |
| Privacy Dashboard / audit log | **Simulated** | Partial | ✅ | ❌ | Partial | ❌ | ❌ | Partial |
| Camera/mic indicator LEDs | **Planned** | ✅ | ✅ | Partial | ✅ | Partial | ✅ | ✅ |
| Sensor access control | **Simulated** | ✅ | ✅ | Partial | ✅ | Partial | Partial | ✅ |
| DNS-over-HTTPS by default | **Planned** | ✅ | Partial | Partial | Partial | ❌ | Partial | Partial |
| Local AI (no cloud) | **Simulated** | Partial | Partial | Partial | Partial | ❌ | ❌ | Partial |
| E2EE messaging (Matrix) | **Simulated** | ✅ iMessage | Partial | ❌ | ✅ iMessage | ❌ | ❌ | Partial |

---

## Performance & System

| Feature | KAIN_OS | iOS | Android | Windows | macOS | Linux | ChromeOS | HarmonyOS |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Linux kernel (mainline) | **Implemented** | ❌ XNU | ✅ | ❌ NT | ❌ XNU | ✅ | ✅ | Partial |
| A/B atomic updates + rollback | **Simulated** | ✅ | ✅ | ❌ | ❌ | ❌ | ✅ | ✅ |
| Fast boot (<2s target) | **Simulated** | ✅ | Partial | ❌ | Partial | Partial | ✅ | ✅ |
| Spring-physics animation engine | **Simulated** | ✅ | ✅ | Partial | ✅ | ❌ | Partial | ✅ |
| 120 Hz adaptive refresh | **Planned** | ✅ | ✅ | ✅ | ✅ | Partial | Partial | ✅ |
| GPU Wayland compositor | **Partial** | ✅ | ✅ | ✅ DWM | ✅ Quartz | ✅ | ✅ | ✅ |
| Power efficiency tuning | **Partial** | ✅ | ✅ | Partial | ✅ | Partial | ✅ | ✅ |
| Memory compression (zram) | **Planned** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

---

## User Interface

| Feature | KAIN_OS | iOS | Android | Windows | macOS | Linux | ChromeOS | HarmonyOS |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Adaptive multi-form-factor UI | **Simulated** | Partial | Partial | Partial | Partial | ❌ | Partial | ✅ |
| True-black OLED design | **Implemented** | ✅ | ✅ | Partial | Partial | Partial | Partial | ✅ |
| Dynamic status capsule (Pulse Pill) | **Simulated** | ✅ Dynamic Island | ❌ | ❌ | ❌ | ❌ | ❌ | Partial |
| Universal search | **Simulated** | ✅ Spotlight | ✅ | ✅ | ✅ Spotlight | Partial | ✅ | ✅ |
| Control Center | **Simulated** | ✅ | Partial | Partial | ✅ | Partial | Partial | ✅ |
| Notification Center | **Simulated** | ✅ | ✅ | ✅ | ✅ | Partial | ✅ | ✅ |
| Gesture navigation | **Simulated** | ✅ | ✅ | Partial | ✅ | Partial | Partial | ✅ |
| Multi-window / split-screen | **Planned** | Partial | ✅ | ✅ | ✅ | ✅ | Partial | ✅ |
| Virtual desktops (Spaces) | **Planned** | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ | Partial |
| Dark mode / Light mode | **Implemented** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Dynamic wallpaper layers | **Simulated** | ✅ | Partial | ❌ | Partial | ❌ | ❌ | Partial |

---

## Apps & Ecosystem

| Feature | KAIN_OS | iOS | Android | Windows | macOS | Linux | ChromeOS | HarmonyOS |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Built-in app suite (32 apps) | **Implemented** | ✅ | ✅ | ✅ | ✅ | Partial | ✅ | ✅ |
| App store / KAIN Store | **Simulated** | ✅ | ✅ | ✅ | ✅ | Partial | ✅ | ✅ |
| Sideloading / open install | **Implemented** | Partial (EU) | ✅ | ✅ | Partial | ✅ | Partial | Partial |
| Flatpak / sandboxed packages | **Planned** | ❌ | ❌ | Partial | ❌ | ✅ | ❌ | ❌ |
| .kaip package format | **Simulated** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| AI Modding SDK (Forge) | **Simulated** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Browser (Chromium/WebKit) | **Planned** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Office suite | **Simulated** | ✅ | ✅ | ✅ | ✅ | Partial | Partial | ✅ |
| Terminal / developer tools | **Implemented** | ❌ | Partial | ✅ | ✅ | ✅ | Partial | Partial |
| Gaming support | **Planned** | ✅ | Partial | ✅ | Partial | ✅ | ❌ | ✅ |

---

## Multi-Device & Connectivity

| Feature | KAIN_OS | iOS | Android | Windows | macOS | Linux | ChromeOS | HarmonyOS |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Continuum (device handoff) | **Simulated** | ✅ Handoff | ❌ | Partial | ✅ Handoff | ❌ | ❌ | ✅ |
| Universal Clipboard | **Simulated** | ✅ | ❌ | Partial | ✅ | ❌ | ❌ | ✅ |
| Watch companion protocol | **Partial** | ✅ watchOS | Partial | Partial | ✅ watchOS | ❌ | ❌ | ✅ |
| TV cast (KAIN Cast) | **Planned** | ✅ AirPlay | ✅ Cast | ✅ Miracast | ✅ AirPlay | Partial | ✅ | ✅ |
| Phone as desktop (Continuum) | **Planned** | ❌ | Partial | ✅ | ❌ | ❌ | ❌ | ✅ |
| File relay P2P | **Simulated** | ✅ AirDrop | Partial | Partial | ✅ AirDrop | ❌ | ❌ | ✅ |
| Hotspot / tethering | **Planned** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Wi-Fi 6E / BT 5.3 support | **Planned** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

---

## Developer & Open Source

| Feature | KAIN_OS | iOS | Android | Windows | macOS | Linux | ChromeOS | HarmonyOS |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Fully open source | **Implemented** | ❌ | Partial | ❌ | Partial (Darwin) | ✅ | Partial (Chromium) | Partial |
| Apache-2.0 license | **Implemented** | ❌ | Mixed | ❌ | ❌ | Mixed | Mixed | Mixed |
| SDK / build system | **Simulated** | ✅ Xcode | ✅ Android Studio | ✅ VS | ✅ Xcode | ✅ | ✅ | ✅ |
| KAIN Forge AI mod tool | **Simulated** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| CI / CD pipeline | **Partial** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| SBOM / dependency audit | **Implemented** | Partial | Partial | Partial | Partial | ✅ | Partial | ❌ |
| Community contributions | **Implemented** | ❌ | Partial | Partial | ❌ | ✅ | Partial | ❌ |

---

## Accessibility

| Feature | KAIN_OS | iOS | Android | Windows | macOS | Linux | ChromeOS | HarmonyOS |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Screen reader | **Planned** | ✅ VoiceOver | ✅ TalkBack | ✅ Narrator | ✅ VoiceOver | Partial | ✅ | ✅ |
| Dynamic font scaling | **Simulated** | ✅ | ✅ | ✅ | ✅ | Partial | ✅ | ✅ |
| High contrast mode | **Planned** | ✅ | ✅ | ✅ | ✅ | Partial | ✅ | ✅ |
| Switch access | **Planned** | ✅ | ✅ | ✅ | ✅ | Partial | ✅ | Partial |
| Color blind modes | **Planned** | ✅ | ✅ | ✅ | ✅ | Partial | ✅ | ✅ |
| Hearing device support | **Planned** | ✅ | ✅ | ✅ | ✅ | Partial | ✅ | ✅ |
