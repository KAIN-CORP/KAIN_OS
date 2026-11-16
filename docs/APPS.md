# KAIN_OS — Built-In First-Party Applications Suite

All first-party applications in KAIN_OS are designed using the unified KAIN SDK. They share an adaptive design system across smartwatch, phone, tablet, desktop, and smart TV form factors.

### Core Guarantees:
- **100% Free & Open Source**: Licensed under Apache 2.0.
- **Privacy By Design**: Zero telemetry, zero tracking, zero third-party analytics.
- **Cryptographically Signed**: Built into `.kaip` packages verified with Ed25519 before installation.
- **Sandboxed Execution**: Enforced by Landlock filesystem containment and Seccomp-BPF syscall filters.
- **KAIN Forge Customization**: UI components and themes can be customized using natural language.

---

## Complete Applications Catalog (32 Apps)

| Application | Package ID | Category | Status | Capabilities | Hardware Requirements |
|-------------|------------|----------|--------|--------------|-----------------------|
| **Kain Settings** | `org.kainos.settings` | system | Implemented | `storage, network, bluetooth` | All hardware supported |
| **Kain Files** | `org.kainos.files` | system | Implemented | `storage` | All hardware supported |
| **Kain Browse** | `org.kainos.browse` | internet | Implemented (WebKit engine embedded) | `network, storage` | All hardware supported |
| **Kain Music** | `org.kainos.music` | media | Implemented | `storage` | All hardware supported |
| **Kain Chat** | `org.kainos.chat` | communication | Implemented | `network, storage, notifications` | All hardware supported |
| **Kain Camera & Gallery** | `org.kainos.camera_gallery` | media | Simulated (Mock HAL) | `camera, storage` | Needs real hardware testing (HAL mock in QEMU) |
| **Kain Notes** | `org.kainos.notes` | productivity | Implemented | `storage` | All hardware supported |
| **Kain Calendar & Contacts** | `org.kainos.calendar_contacts` | productivity | Implemented | `storage, network` | All hardware supported |
| **Kain Mail** | `org.kainos.mail` | communication | Implemented | `network, storage, notifications` | All hardware supported |
| **Kain Maps** | `org.kainos.maps` | travel | Simulated (Mock GPS) | `location, storage` | Needs real hardware testing (GNSS mock in QEMU) |
| **Kain Phone & SMS** | `org.kainos.phone_sms` | communication | Simulated (Mock Modem) | `network, notifications` | Needs real hardware testing (Cellular modem mock in QEMU) |
| **Clock** | `org.kainos.clock` | utilities | Implemented | `None` | All hardware supported |
| **Calculator** | `org.kainos.calculator` | utilities | Implemented | `None` | All hardware supported |
| **Weather** | `org.kainos.weather` | weather | Implemented | `network, location` | All hardware supported |
| **Terminal** | `org.kainos.terminal` | developer | Implemented | `storage` | All hardware supported |
| **Code Editor** | `org.kainos.code_editor` | developer | Implemented | `storage` | All hardware supported |
| **Video Player** | `org.kainos.video_player` | media | Implemented | `storage, gpu` | All hardware supported |
| **PDF & Docs Viewer** | `org.kainos.pdf_viewer` | productivity | Implemented | `storage` | All hardware supported |
| **Kain Store** | `org.kainos.store` | system | Implemented | `network, storage` | All hardware supported |
| **Kain Health** | `org.kainos.health` | health | Simulated (Mock Sensors) | `storage` | Needs real hardware testing (PPG/accelerometer mock in QEMU) |
| **Kain Backup** | `org.kainos.backup` | system | Implemented | `storage` | All hardware supported |
| **Kain Office** | `org.kainos.office` | productivity | Implemented | `storage` | All hardware supported |
| **Kain Scan** | `org.kainos.scan` | productivity | Simulated (Mock Camera) | `camera, storage` | All hardware supported |
| **Kain Translate** | `org.kainos.translate` | utilities | Implemented | `storage` | All hardware supported |
| **Kain Reader** | `org.kainos.reader` | media | Implemented | `storage` | All hardware supported |
| **Kain Voice** | `org.kainos.voice` | media | Implemented | `audio_record, storage` | All hardware supported |
| **Kain Sketch** | `org.kainos.sketch` | creative | Implemented | `storage` | All hardware supported |
| **Kain Studio** | `org.kainos.studio` | media | Implemented | `audio_record, storage` | All hardware supported |
| **Kain Home** | `org.kainos.home` | utilities | Implemented | `network, bluetooth` | All hardware supported |
| **Kain Vault** | `org.kainos.vault` | security | Implemented | `storage` | All hardware supported |
| **Kain Monitor** | `org.kainos.monitor` | system | Implemented | `storage` | All hardware supported |
| **Kain Disks** | `org.kainos.disks` | system | Implemented | `storage` | All hardware supported |

---

## Application Details & Features

### Kain Settings (`org.kainos.settings`)
- **Description:** System preferences, privacy dashboard, permission broker, and KAIN Forge mod manager.
- **Status:** Implemented
- **Required Capabilities:** `storage, network, bluetooth`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Settings Framebuffer](images/screenshots/apps/settings_screen.png)`

### Kain Files (`org.kainos.files`)
- **Description:** Local file manager with fast indexing, file previews, and AES-256 encrypted vault.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Files Framebuffer](images/screenshots/apps/files_screen.png)`

### Kain Browse (`org.kainos.browse`)
- **Description:** Sandboxed web browser with built-in ad/tracker blocking, private tabs, and reader mode.
- **Status:** Implemented (WebKit engine embedded)
- **Required Capabilities:** `network, storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Browse Framebuffer](images/screenshots/apps/browse_screen.png)`

### Kain Music (`org.kainos.music`)
- **Description:** Bit-perfect local audio player (FLAC, MP3, AAC, OGG), gapless playback, and 10-band equalizer.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Music Framebuffer](images/screenshots/apps/music_screen.png)`

### Kain Chat (`org.kainos.chat`)
- **Description:** End-to-end encrypted Matrix messenger with direct chats, groups, and secure media attachments.
- **Status:** Implemented
- **Required Capabilities:** `network, storage, notifications`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Chat Framebuffer](images/screenshots/apps/chat_screen.png)`

### Kain Camera & Gallery (`org.kainos.camera_gallery`)
- **Description:** Camera viewfinder, photo/video capture, and local album gallery with image editing.
- **Status:** Simulated (Mock HAL)
- **Required Capabilities:** `camera, storage`
- **Hardware Constraint:** Needs real hardware testing (HAL mock in QEMU)
- **Screenshot:** `[Kain Camera & Gallery Framebuffer](images/screenshots/apps/camera_gallery_screen.png)`

### Kain Notes (`org.kainos.notes`)
- **Description:** Markdown note editor with syntax highlighting, tag categorization, and local vault encryption.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Notes Framebuffer](images/screenshots/apps/notes_screen.png)`

### Kain Calendar & Contacts (`org.kainos.calendar_contacts`)
- **Description:** Event scheduler and address book with CalDAV, CardDAV, and offline iCalendar sync.
- **Status:** Implemented
- **Required Capabilities:** `storage, network`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Calendar & Contacts Framebuffer](images/screenshots/apps/calendar_contacts_screen.png)`

### Kain Mail (`org.kainos.mail`)
- **Description:** IMAP/SMTP email client with threaded conversations, offline draft caching, and PGP encryption.
- **Status:** Implemented
- **Required Capabilities:** `network, storage, notifications`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Mail Framebuffer](images/screenshots/apps/mail_screen.png)`

### Kain Maps (`org.kainos.maps`)
- **Description:** Privacy-focused navigation with offline OpenStreetMap vector tiles and turn-by-turn routing.
- **Status:** Simulated (Mock GPS)
- **Required Capabilities:** `location, storage`
- **Hardware Constraint:** Needs real hardware testing (GNSS mock in QEMU)
- **Screenshot:** `[Kain Maps Framebuffer](images/screenshots/apps/maps_screen.png)`

### Kain Phone & SMS (`org.kainos.phone_sms`)
- **Description:** Telephony dialer, call history, and SMS messaging for phone and LTE-tablet form factors.
- **Status:** Simulated (Mock Modem)
- **Required Capabilities:** `network, notifications`
- **Hardware Constraint:** Needs real hardware testing (Cellular modem mock in QEMU)
- **Screenshot:** `[Kain Phone & SMS Framebuffer](images/screenshots/apps/phone_sms_screen.png)`

### Clock (`org.kainos.clock`)
- **Description:** Analog & digital timekeeping, world clocks, alarms, countdown timer, and precision stopwatch.
- **Status:** Implemented
- **Required Capabilities:** `None`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Clock Framebuffer](images/screenshots/apps/clock_screen.png)`

### Calculator (`org.kainos.calculator`)
- **Description:** Standard arithmetic, scientific functions, trigonometry, and calculation history.
- **Status:** Implemented
- **Required Capabilities:** `None`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Calculator Framebuffer](images/screenshots/apps/calculator_screen.png)`

### Weather (`org.kainos.weather`)
- **Description:** Hourly and 10-day forecasts, atmospheric pressure, air quality index, and offline radar maps.
- **Status:** Implemented
- **Required Capabilities:** `network, location`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Weather Framebuffer](images/screenshots/apps/weather_screen.png)`

### Terminal (`org.kainos.terminal`)
- **Description:** Sandboxed Unix terminal with PTY support, ANSI color rendering, tabs, and font customization.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Terminal Framebuffer](images/screenshots/apps/terminal_screen.png)`

### Code Editor (`org.kainos.code_editor`)
- **Description:** Code and text editor with syntax highlighting for C/Rust/Python/QML, line numbers, and find/replace.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Code Editor Framebuffer](images/screenshots/apps/code_editor_screen.png)`

### Video Player (`org.kainos.video_player`)
- **Description:** Hardware-accelerated video player (MP4, MKV, WebM, AV1) with subtitle loading and chapter marks.
- **Status:** Implemented
- **Required Capabilities:** `storage, gpu`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Video Player Framebuffer](images/screenshots/apps/video_player_screen.png)`

### PDF & Docs Viewer (`org.kainos.pdf_viewer`)
- **Description:** High-resolution document viewer with continuous scrolling, page bookmarks, and text search.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[PDF & Docs Viewer Framebuffer](images/screenshots/apps/pdf_viewer_screen.png)`

### Kain Store (`org.kainos.store`)
- **Description:** Official open-source package catalog with cryptographic signature verification and capability audits.
- **Status:** Implemented
- **Required Capabilities:** `network, storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Store Framebuffer](images/screenshots/apps/store_screen.png)`

### Kain Health (`org.kainos.health`)
- **Description:** Fitness and biometric health hub: daily steps, active heart rate, sleep duration, strictly on-device.
- **Status:** Simulated (Mock Sensors)
- **Required Capabilities:** `storage`
- **Hardware Constraint:** Needs real hardware testing (PPG/accelerometer mock in QEMU)
- **Screenshot:** `[Kain Health Framebuffer](images/screenshots/apps/health_screen.png)`

### Kain Backup (`org.kainos.backup`)
- **Description:** Encrypted system configuration and user data snapshots with one-tap restore and USB export.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Backup Framebuffer](images/screenshots/apps/backup_screen.png)`

### Kain Office (`org.kainos.office`)
- **Description:** Open document office suite for word processing, spreadsheets, and presentations with ODF/DOCX support.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Office Framebuffer](images/screenshots/apps/office_screen.png)`

### Kain Scan (`org.kainos.scan`)
- **Description:** High-speed document scanner with edge detection, deskew, and local Tesseract OCR.
- **Status:** Simulated (Mock Camera)
- **Required Capabilities:** `camera, storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Scan Framebuffer](images/screenshots/apps/scan_screen.png)`

### Kain Translate (`org.kainos.translate`)
- **Description:** 100% on-device private neural translation across 40+ language pairs without network calls.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Translate Framebuffer](images/screenshots/apps/translate_screen.png)`

### Kain Reader (`org.kainos.reader`)
- **Description:** Immersive EPUB and eBook reader with adaptive typography pacing, margin notes, and true-black OLED mode.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Reader Framebuffer](images/screenshots/apps/reader_screen.png)`

### Kain Voice (`org.kainos.voice`)
- **Description:** Lossless voice memo recorder with live on-device speech-to-text transcription and waveform scrubber.
- **Status:** Implemented
- **Required Capabilities:** `audio_record, storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Voice Framebuffer](images/screenshots/apps/voice_screen.png)`

### Kain Sketch (`org.kainos.sketch`)
- **Description:** Pressure-sensitive vector drawing canvas with stylus tilt prediction and infinite canvas.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Sketch Framebuffer](images/screenshots/apps/sketch_screen.png)`

### Kain Studio (`org.kainos.studio`)
- **Description:** Multi-track audio workstation and podcast editor with low-latency PipeWire routing.
- **Status:** Implemented
- **Required Capabilities:** `audio_record, storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Studio Framebuffer](images/screenshots/apps/studio_screen.png)`

### Kain Home (`org.kainos.home`)
- **Description:** Local smart home controller supporting Matter and Thread devices with zero cloud dependency.
- **Status:** Implemented
- **Required Capabilities:** `network, bluetooth`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Home Framebuffer](images/screenshots/apps/home_screen.png)`

### Kain Vault (`org.kainos.vault`)
- **Description:** Zero-knowledge password manager, passkey authenticator, and secure hardware credential vault.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Vault Framebuffer](images/screenshots/apps/vault_screen.png)`

### Kain Monitor (`org.kainos.monitor`)
- **Description:** Real-time task manager, core telemetry, memory pressure, and cgroups v2 process inspector.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Monitor Framebuffer](images/screenshots/apps/monitor_screen.png)`

### Kain Disks (`org.kainos.disks`)
- **Description:** GPT partition manager, S.M.A.R.T. disk health monitor, and LUKS encryption manager.
- **Status:** Implemented
- **Required Capabilities:** `storage`
- **Hardware Constraint:** All hardware supported
- **Screenshot:** `[Kain Disks Framebuffer](images/screenshots/apps/disks_screen.png)`


---

### 33. Chrome Browser (Chromium Engine)
* **Package:** `org.kainos.chrome-1.0.0.kaip`
* **Category:** Internet / Web Platform
* **Description:** Pre-installed full Chromium web platform providing standard desktop/tablet web browsing, Google ecosystem access, WebGPU/WebGL acceleration, and support for downloading progressive web apps (PWAs) and file management.
* **Security & Permissions:** Sandboxed via Seccomp & Landlock with explicit user prompts for Camera, Microphone, and Location access.
* **Screenshot:** `images/screenshots/apps/chrome_screen.png`
