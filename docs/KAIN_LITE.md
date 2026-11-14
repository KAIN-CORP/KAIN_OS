# KAIN Lite — Android Bridge & Lightweight Runtime
**Version:** 1.0-aurora | **Status:** PLANNED
**License:** Apache-2.0

---

## Overview

KAIN Lite allows users to experience KAIN_OS on devices that cannot boot it natively:

1. **KAIN Launcher** — Android launcher APK delivering the KAIN_OS Obsidian UI shell on top of Android
2. **KAIN Shell** — Terminal-based KAIN_OS userspace via Termux/proot (no root needed)
3. **KAIN Container** — Full KAIN_OS userspace in a privileged Android container (rooted devices)

---

## 1. KAIN Launcher (APK — No Root)

A replacement Android launcher that renders the full KAIN_OS Obsidian v3 home screen, Pulse Pill, and app drawer.

### Requirements
- Android 10+ (API 29)
- 2 GB RAM minimum
- OpenGL ES 3.0 / Vulkan 1.0

### What It Provides
- Obsidian v3 home screen (true-black OLED, Nova #7C5CFF accent, Pulse Pill)
- KAIN_OS gesture navigation (swipe-up home, swipe-up-hold recents, swipe-left/right spaces)
- KAIN Notification Center overlay
- KAIN Control Center (swipe from top-right)
- KAIN universal search (swipe down)
- Adaptive wallpaper engine (depth layers)
- Quick Settings tiles matching KAIN_OS settings
- KAIN Connect companion integration (mDNS + BLE)

### What It Cannot Provide (Android Limitations)
- Kernel-level security (SELinux policy is Android's, not KAIN_OS)
- Verified Boot (relies on Android's verified boot)
- KAIN permission broker (uses Android's permission system)
- KAIN app sandbox (apps still run in Android's ART VM)

### Installation
```bash
# Download from kainos.dev/lite or build from source
adb install kain-launcher-1.0.apk
# Set as default launcher in Android Settings → Apps → Default Apps
```

---

## 2. KAIN Shell (Termux — No Root)

KAIN_OS core userspace tools running inside Termux on Android.

### What It Provides
```bash
# Install
pkg install kain-shell

# Available commands after install:
kain-fetch    # System information display (Neofetch-style)
kain-pkg      # KAIP package manager (install .kaip apps in userspace)
kain-forge    # KAIN Forge AI mod tool (Termux version)
kain-privacy  # Privacy dashboard CLI
kain-vault    # KAIN Vault encrypted storage (uses BoringSSL)
kain-connect  # KAIN Connect mDNS + clipboard daemon
```

### Architecture
```
Android (host kernel)
└── Termux (Android app, no root)
    └── proot (user-space chroot emulation)
        └── KAIN_OS userspace (Alpine-based, musl libc)
            ├── kain-shell tools
            ├── KAIP runtime
            └── KAIN Connect daemon
```

### Limitations
- No GPU compositor (terminal only)
- No Wayland/X11 (Android doesn't expose framebuffer to Termux without root)
- Performance overhead from proot (5–20% CPU penalty)

---

## 3. KAIN Container (Privileged — Root Required)

Full KAIN_OS Wayland session running inside an Android container using VirGL (GPU acceleration via Zink/Mesa).

### Requirements
- Rooted Android device
- Kernel with KVM support (some Snapdragon/MediaTek devices)
- VirGL-capable GPU driver

### What It Provides
- Full KAIN_OS desktop compositor (Wayland → VirGL → Android SurfaceFlinger)
- All KAIN_OS native apps
- Full KAIP package manager
- KAIN Forge
- Same UI as native KAIN_OS

### How to Use
```bash
# Install KAIN Container Manager
adb install kain-container-mgr.apk

# Download latest KAIN_OS container image
kain-container pull kainos-tablet-arm64-latest.oci

# Launch in a fullscreen Android Activity
kain-container run --display=virgl --audio=pipewire-android kainos-tablet-arm64-latest
```

---

## 4. Feature Comparison

| Feature | Native KAIN_OS | KAIN Launcher | KAIN Shell | KAIN Container |
|---|---|---|---|---|
| Obsidian v3 UI | ✅ Full | ✅ Full | ❌ CLI only | ✅ Full |
| Verified Boot | ✅ | ❌ Android's | ❌ | ❌ |
| KAIN Sandbox | ✅ | ❌ Android's | ✅ Partial | ✅ |
| KAIP Apps | ✅ | ❌ | ✅ Terminal | ✅ |
| KAIN Connect | ✅ | ✅ | ✅ | ✅ |
| Root required | ❌ | ❌ | ❌ | ✅ |
| GPU compositing | ✅ | ✅ (Android) | ❌ | ✅ VirGL |
| Zephyr Watch sync | ✅ | ✅ | ✅ | ✅ |
| A/B Updates | ✅ | ❌ | ❌ | ✅ |
| Privacy Dashboard | ✅ | ✅ Partial | ✅ CLI | ✅ |

---

## 5. Status

| Component | Status |
|---|---|
| KAIN Launcher APK design | PLANNED |
| KAIN Shell (Termux) tools | PARTIAL (Python scripts work on Windows/Linux hosts) |
| KAIN Container runtime | PLANNED |
| VirGL GPU path | PLANNED |
| KAIN Connect Android daemon | PLANNED |

> [!IMPORTANT]
> KAIN Lite targets Android 10+ and requires no Google services. It is 100% open source.
> The launcher design is PLANNED; the shell tools are the foundation already built in this repo.
