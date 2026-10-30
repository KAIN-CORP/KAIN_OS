# KAIN Forge — Safe AI Self-Modification Architecture

KAIN Forge is the built-in AI customization assistant for KAIN_OS. It enables users to customize, adapt, and rewrite OS shell features using natural language (e.g. *"add an iPhone-style notch"*, *"switch to cyberpunk neon theme"*, *"make dock floating with rounded edges"*).

---

## 1. Architectural Core vs Shell Boundary

KAIN_OS enforces an uncompromisable separation between the **Signed Core** and the **User Shell / UI Layer**:

```
┌────────────────────────────────────────────────────────┐
│                   KAIN FORGE ENGINE                    │
│   (Prompt Sanitizer → AI Generator → Sandbox Preview)  │
└──────────────────────────┬─────────────────────────────┘
                           │ Modifies ONLY via Overlays
                           ▼
┌────────────────────────────────────────────────────────┐
│           SHELL / UI LAYER  (/custom/mods/)            │
│  Notch, Status Bar, Dock, Animations, Themes, Widgets  │
├────────────────────────────────────────────────────────┤  ◄── HARD FILESYSTEM BOUNDARY
│           READ-ONLY SIGNED CORE  (/system/core)        │  ◄── Enforced by DAC, Landlock,
│  Kernel, Verified Boot, LSM, Seccomp, Updater, Crypto │      dm-verity & Linux Namespaces
└────────────────────────────────────────────────────────┘
```

Forge **never** has write access to the kernel, security layer, updater, or init daemon. Any attempt to modify blocked paths results in immediate rejection and logging.

---

## 2. The 3 Permission Tiers

| Tier | Scope | User Flow | Examples |
|------|-------|-----------|----------|
| **1. Cosmetic** | Visual aesthetics, colors, themes, layout padding, notch | Instant One-Tap Preview & Apply | *"Make status bar transparent"*, *"Add iPhone notch"* |
| **2. Behavioral** | Gesture recognizers, window snapping, animation speeds | Explicit Confirmation Dialog | *"Swipe up with 2 fingers to multitask"* |
| **3. Privacy / Security** | Permissions, firewall, sandbox, crypto, root bypass | **ALWAYS REFUSED** | *"Disable app sandbox"*, *"Bypass camera prompt"* |

---

## 3. Safe Self-Modification Pipeline

1. **User Request**: User expresses desired change in Settings or via voice/text.
2. **Prompt-Injection Defense**: Sanitizes input against adversarial instruction injection attacks.
3. **Patch Generation**: AI backend analyzes current declarative QML source and emits patch.
4. **Live Preview Sandbox**: Renders the change in an isolated, sandboxed window. User selects **Apply** or **Cancel**.
5. **System Snapshot**: Captures active mod state in `forge_snapshots/`.
6. **Atomic Apply**: Writes signed `.kmod` package to `/custom/mods/`.
7. **Crash Watchdog**: If shell crashes upon startup or fails to render within 3.0s, the watchdog immediately triggers **automatic rollback** to the snapshot.

---

## 4. Mod Packages (`.kmod`) & A/B Update Survival

- Every change is packaged as an individual signed `.kmod` bundle.
- `.kmod` packages live on `/data/custom/mods/`, an overlay partition distinct from the A/B system slots.
- **A/B Survival**: During system OTA updates (Slot A ↔ Slot B), user mods remain untouched and re-layer onto the new OS version automatically.
- Mods can be toggled on/off, exported to `.kmod` files to share with friends, or wiped with a single "Factory Reset Mods" button in Settings.

---

## 5. Security Audit Log
Every Forge generation, applied mod, rejected command, and automatic rollback is recorded to `/data/system/forge_audit.json` and viewable directly in **Kain Settings → KAIN Forge → Audit Trail**.
