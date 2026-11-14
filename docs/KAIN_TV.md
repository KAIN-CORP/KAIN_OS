# KAIN TV — 10-Foot UI & Gaming Profile
**Version:** 1.0-aurora | **Status:** PLANNED
**Section:** 26 (assumed from v4 Addendum)

## Overview

KAIN_OS TV profile is the same OS with a 10-foot UI shell optimised for large screens viewed from 2–4 metres. No separate OS version — same kernel, same apps, same security model.

## UI Differences from Desktop

| Element | Desktop | TV |
|---|---|---|
| Navigation | Mouse + keyboard | D-pad / gamepad |
| Font size | 14–18dp base | 28–36dp base |
| Focus ring | 2px Nova border | 4px Nova border + glow |
| App grid | Icon dock + windows | Full-screen card grid |
| Status bar | Pulse Pill (top) | Bottom overlay |
| Settings | Layered panels | Horizontal card stack |

## Features (Planned)

- **KAIN Cast** receiver — Chromecast-compatible, AirPlay 2-compatible
- **HDMI-CEC** control — TV remote controls KAIN_OS
- **HDR10 / Dolby Vision** pass-through (hardware-dependent)
- **Gaming mode** — 4K@120Hz, low-latency compositor path, VRR (G-Sync / FreeSync)
- **KAIN Store — Gaming** — Steam flatpak integration, Proton layer, Vulkan
- **Controller support** — libinput gamepad, Steam Input API compatible
- **Screen mirroring** — Phone/tablet mirror to TV via KAIN Connect + Wi-Fi Direct

## Supported Platforms (Planned)

| Platform | Method |
|---|---|
| Any Linux-compatible TV stick | KAIN Key USB boot |
| Raspberry Pi 4/5 (via HDMI) | SD-card image |
| Android TV (rooted) | KAIN Container |
| Generic x86 mini-PC | KAIN Key or full install |

> [!NOTE]
> Status: PLANNED. TV form-factor rendering is included in the 6-profile emulator harness (evidence/phase1/form_factors/).
