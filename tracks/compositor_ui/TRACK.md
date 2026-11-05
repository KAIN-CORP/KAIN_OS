# Track: Compositor, UI Engine & Obsidian Design

**Track Owner:** Principal Graphics & UI/UX Architect  
**Status:** Active  
**License:** Apache-2.0 / MIT (wlroots integration)  

## Scope & Deliverables
- `kain-compositor`: Wayland compositor built on wlroots, supporting XDG shell, layer-shell, and virtio-gpu DRM buffer pacing.
- Strict 60/120Hz frame pacing with sub-8.3ms frame budget, zero tearing, and adaptive sync.
- Obsidian v3 Design System: True-black `#000000` base, `#0A0A0C` / `#121216` / `#1A1A20` elevations, Nova `#7C5CFF` accent.
- "Ignition" vector boot animation daemon with DRM/KMS splash support (under 50ms added boot time).
- "Pulse Pill" dynamic status area (collapses to hairline when idle, expands for media/calls/timers/Forge).
- 520/38 snappy, 300/30 smooth, and 180/26 gentle spring physics engine.
- Headless render test suite across watch, phone, tablet, laptop, desktop, and TV resolutions.

## Interfaces Provided
- `interfaces/ui/compositor.h`: Surface management, frame timing callbacks, layer-shell anchors.
- `interfaces/ui/pulse_pill.h`: Activity registration, pill expansion modes, priority routing.
- `interfaces/ui/ignition.h`: Boot splash stages, handoff callbacks, shutdown reverse animation.
