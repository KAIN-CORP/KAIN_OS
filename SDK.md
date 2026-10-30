# KAIN_OS Application SDK & Developer Guide

Welcome to the **KAIN_OS Software Development Kit (SDK)**. KAIN_OS provides a unified developer model across all form factors: smartwatch, phone, tablet, laptop, desktop, and smart TV.

---

## 1. Architecture & App Bundle Format (`.kaip`)

Every KAIN_OS application is packaged as a `.kaip` (KAIN App Package) archive.
A `.kaip` bundle is a signed cryptographic archive containing:
```
my_app.kaip
├── manifest.toml        # Application identity, metadata, capabilities & entry point
├── qml/                 # Declarative Qt Quick user interface sources
│   ├── main.qml         # Primary entry point
│   └── components/      # Custom QML components
├── assets/              # High-DPI icons, graphics, audio, fonts
└── SIGNATURE.ed25519    # Ed25519 cryptographic signature of package digest tree
```

### `manifest.toml` Format
```toml
[app]
id = "org.kainos.weather"
name = "Kain Weather"
version = "1.0.0"
entry = "qml/main.qml"
author = "Acme Devs"
description = "Real-time atmospheric forecasts and radar maps."
category = "weather"
targets = ["watch", "phone", "tablet", "desktop", "tv"]

[capabilities]
required = ["network", "location"]
optional = ["notifications"]
```

---

## 2. Capabilities & Sandboxing
Applications run strictly inside unprivileged Linux namespaces with **Landlock** filesystem jails and **seccomp-bpf** syscall allowlists.

| Capability | Access Granted | Default Policy |
|------------|----------------|----------------|
| `network` | Outbound TCP/UDP sockets, DNS resolution | User Prompt |
| `location` | GNSS GPS and Wi-Fi geo-positioning | User Prompt |
| `camera` | Hardware camera stream via HAL | User Prompt |
| `audio_record` | Microphone audio input | User Prompt |
| `storage` | Private app vault at `/data/apps/<app_id>/` | Auto-Allowed |
| `bluetooth` | BLE peripherals and serial interfaces | User Prompt |
| `gpu` | VirtIO GPU / DRM hardware acceleration | Auto-Allowed |

---

## 3. Developer CLI (`kain-sdk`)

The SDK CLI provides a complete development workflow:

```bash
# 1. Create a new app project
python sdk/cli/kain_sdk.py new "My Calculator" --id org.kainos.mycalc

# 2. Build the app into a .kaip package
python sdk/cli/kain_sdk.py build ./My_Calculator --output ./dist

# 3. Sign the bundle with your Ed25519 developer key
python sdk/cli/kain_sdk.py sign ./dist/org.kainos.mycalc-1.0.0.kaip

# 4. Verify package cryptographic signature and tamper-resistance
python sdk/cli/kain_sdk.py verify ./dist/org.kainos.mycalc-1.0.0.kaip

# 5. Inspect package manifest and permissions
python sdk/cli/kain_sdk.py info ./dist/org.kainos.mycalc-1.0.0.kaip
```

---

## 4. Package Manager & Static Repository (`kain-pkg`)

KAIN_OS packages are distributed through free, static, decentralized repositories (e.g. GitHub Pages or any HTTP/HTTPS mirror).

```bash
# Initialize a static package repository
python sdk/cli/kain_pkg.py init-repo

# Publish a signed .kaip bundle into the repository
python sdk/cli/kain_pkg.py publish ./dist/org.kainos.mycalc-1.0.0.kaip

# Search available packages
python sdk/cli/kain_pkg.py search "calc"

# Install package securely into /data/apps/
python sdk/cli/kain_pkg.py install org.kainos.mycalc

# List locally installed sandboxed apps
python sdk/cli/kain_pkg.py list
```
