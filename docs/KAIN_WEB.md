# KAIN Web Edition — Browser-Hosted Demonstration & Web Runtime
**Version:** 1.0-aurora | **Status:** PLANNED (WebAssembly / containerized web demo)
**Section:** 22 (from v4 Addendum DEC-017)

## Overview

KAIN Web Edition provides an instant, zero-install interactive preview of KAIN_OS running entirely in modern web browsers (Chrome, Firefox, Safari, Edge) using WebAssembly (Wasm) and WebGPU/WebGL2.

## Key Capabilities

1. **Instant Interactive Preview:**
   - Evaluates KAIN_OS Obsidian v3 UI in browser without modifying host device.
   - Ideal for tablets, Chromebooks, and restricted corporate machines.

2. **Core Sandboxed Environment:**
   - Emulated in-memory filesystem (IndexedDB persistence).
   - Demonstrates core apps (Calculator, Clock, Notes, Settings, Terminal).

3. **Privacy First:**
   - Runs 100% client-side in browser worker threads.
   - Zero telemetry, zero analytics tracking.

## Technical Stack
- **Compositor Demo:** WebGPU canvas renderer matching Obsidian v3 design tokens.
- **Runtime:** Python WebAssembly (Pyodide) / Rust WebAssembly module.
- **Networking:** WebRTC for simulated KAIN Connect / Continuum pairing with local devices.

## KAIN Web inbuilt browser (Chromium/Chrome engine)
The **KAIN Web** app is the inbuilt browser on a **real Chromium/Chrome rendering engine** (	ools/simulator/kain_chrome_browser.py, pywebview WebView2 Chromium kain_edge_browser.py, installed Chrome/Chromium executable app-mode, honest real-HTTP fallback). NOT a text results list. **Branding KAIN Web; no Chrome/Google logo or trademarked name.** Default quick links: Example, Wikipedia, Python, Search KAIN. chrome app id aliases inbuilt browser. On this host standalone Chrome is not installed; WebView2 Chromium verified --test. Not all Chrome features implemented; see KNOWN_LIMITS.md.
