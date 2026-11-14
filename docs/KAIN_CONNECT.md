# KAIN Connect — Companion Protocol Specification
**Version:** 1.0-aurora | **Status:** PARTIAL (spec complete; BLE stack requires real hardware testing)
**License:** Apache-2.0

---

## Overview

KAIN Connect is the official multi-device continuity protocol for KAIN_OS. It enables:
- **Watch ↔ Phone**: Health data, notifications, remote control, quick replies
- **Phone ↔ Tablet**: Universal Clipboard, session handoff, file relay
- **Phone/Tablet ↔ Laptop/Desktop**: Continuum desktop mode, shared input, display extension
- **Any ↔ TV**: KAIN Cast (Chromecast-compatible), screen mirror, remote control

Transport: BLE 5.0 (watch/phone short-range), Wi-Fi Direct P2P (high-bandwidth), mDNS/DNS-SD (LAN discovery).

---

## 1. Discovery — mDNS-SD

Devices advertise themselves via Multicast DNS (RFC 6762) + DNS-SD (RFC 6763):

```
Service type:  _kaincontinuum._tcp.local
TXT records:
  ver=1          # Protocol version
  form=phone     # Form factor: watch|phone|tablet|laptop|desktop|tv
  name=My Phone  # User-visible name
  cap=clip,hand,health,cast  # Capability flags
```

BLE advertisement (for watch/phone pairing):
```
AD Type: 0xFF (Manufacturer Specific)
Company ID: 0x4B41 ("KA" — KAIN_OS)
Payload: [ver:1][form:1][caps:2][device_id:8]
```

---

## 2. BLE GATT Service — KAIN Continuum Service

**Service UUID:** `0000KAIN-0000-1000-8000-00805F9B34FB`
(16-bit alias: `0xCA1A`)

### Characteristics

| UUID (short) | Name | Properties | Description |
|---|---|---|---|
| `0xCA01` | Device Info | Read | JSON: name, form, OS version, battery |
| `0xCA02` | Notification Stream | Notify | Push app notifications from phone to watch |
| `0xCA03` | Notification Action | Write | Watch-initiated action (dismiss, reply, open) |
| `0xCA04` | Clipboard | Read/Write/Notify | Universal clipboard sync payload |
| `0xCA05` | Session Handoff | Write | Serialized app state transfer (CBOR encoded) |
| `0xCA06` | Health Data | Notify | Heart rate, SpO2, steps, activity ring (watch→phone) |
| `0xCA07` | Remote Camera | Write | Trigger phone camera shutter from watch |
| `0xCA08` | Quick Reply | Write | Canned/voice reply to notification |
| `0xCA09` | Settings Sync | Read/Write | Sync do-not-disturb, theme, volume |
| `0xCA0A` | Ping/Keepalive | Read/Write | Latency probe and connection health |

---

## 3. Security

All KAIN Connect communications are secured at two layers:

### 3.1 BLE Pairing
- **Mode:** LE Secure Connections (LESC) — requires BLE 4.2+
- **MITM protection:** Numeric Comparison (6-digit code displayed on both devices)
- **Bond storage:** Keys stored in KAIN Secure Enclave (or keystore equivalent)
- **Key type:** P-256 ECDH for key exchange, AES-128-CCM for encryption

### 3.2 Application Layer
- All characteristic payloads are CBOR-encoded and HMAC-SHA256 signed
- Session tokens rotate every 24 hours
- Clipboard payloads encrypted with shared session key (AES-256-GCM)
- File relay uses chunked transfer with per-chunk SHA-256 verification

---

## 4. Continuum — Wi-Fi P2P Session Handoff

For large transfers (files, media state) the protocol upgrades to Wi-Fi Direct:

```
1. Device A sends HANDOFF_INIT on BLE 0xCA05
   Payload: { session_token, app_id, state_size, wifi_direct_info }

2. Device B acknowledges via BLE and connects to Wi-Fi Direct group

3. Full state transferred over TLS 1.3 socket (port 47200)
   - App name + version
   - Window state (scroll position, cursor, playback position)
   - Open files (optional, user-confirmed)

4. Device B launches app, restores state
5. Device A optionally suspends (user choice)
```

---

## 5. Capability Flags

| Flag | Meaning |
|---|---|
| `clip` | Universal Clipboard |
| `hand` | App Session Handoff |
| `health` | Health sensor streaming (watch only) |
| `cast` | KAIN Cast / screen mirror |
| `input` | Shared mouse/keyboard (Continuum desktop) |
| `cam` | Remote camera trigger |
| `file` | File relay |
| `notif` | Notification bridge |

---

## 6. Power Budget (Watch)

| Operation | Current Draw | Notes |
|---|---|---|
| BLE advertisement | ~0.5 mA avg | 1-second interval |
| BLE connected idle | ~1 mA | Slave latency = 4 |
| Health data notify | ~1.5 mA | 1 Hz, burst |
| Wi-Fi P2P transfer | ~80 mA peak | Auto-disconnect after 30s |
| Continuum active | ~15 mA | BLE + background |

---

## 7. Platform Status

| Feature | Status |
|---|---|
| mDNS-SD Discovery | SIMULATED (Python emulation passing) |
| BLE GATT service | PLANNED (requires BLE hardware) |
| Session Handoff (LAN) | SIMULATED |
| Clipboard Sync | SIMULATED |
| File Relay | SIMULATED |
| Health Streaming | PLANNED |
| Continuum Desktop | PLANNED |
| Remote Camera | PLANNED |

> [!NOTE]
> All simulated features are verified in `evidence/phase10/continuum.log` (10/10 PASS).
> BLE features require a physical device with BLE 5.0. Status: **NEEDS REAL HARDWARE TESTING**.
