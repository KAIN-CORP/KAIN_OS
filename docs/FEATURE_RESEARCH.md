# KAIN_OS Feature Research (`docs/FEATURE_RESEARCH.md`)

Researched 2026-12-13. Status labels used throughout KAIN_OS: `VERIFIED-ON-VM`
(ran in QEMU/VM or host-process tests), `VERIFIED-ON-HARDWARE` (only with the
physical device named), `UNVERIFIED` otherwise. **No feature in this document is
claimed verified on hardware.**

Method note: the integrated web-search tool returned HTTP 402, so sources below
were fetched directly from official documentation sites with `webfetch`.
Access dates are 2026-12-13 unless a page shows its own published/updated date.

---

## 1. What the reference systems offer

### iOS / macOS (Apple)
- **Secure Enclave + biometrics gated by passcode.** Touch ID/Face ID are convenience unlocks; the passcode is still required after reboot, after 48h, after 5 failed biometric attempts, and for high-risk changes. Biometrics never replace the disk-encryption secret.
- **Lockdown Mode** (published 2026-09-14): extreme attack-surface reduction — blocks most message attachments/links, blocks complex web tech, blocks incoming calls/invites from unknown contacts, removes photo location on share, requires unlocked device for accessory/computer connections, disconnects from insecure Wi-Fi, disables 2G/3G, blocks configuration profiles/MDM enrolment. Per-app/site/contact exclusions exist and **reduce** protection.
- **App Privacy Report / permission prompts**: one-time and while-using grants, camera/mic/location indicators, per-app privacy nutrition labels, precise vs approximate location.
- **Find My**: locate/lock/erase with activation lock; offline-finding network.
- **Focus modes, notification summaries, Live Captions, Voice Control, AssistiveTouch.**

### Android (Pixel) / Samsung Knox
- **Runtime permissions** with rationale, one-time (“Only this time”) grants for location/camera/mic since Android 11, auto-reset of unused permissions, app hibernation, permanent denial after repeated denies.
- **Privacy Dashboard + indicators** (Android 12+): camera/mic/location use dots, 24h access timeline per app.
- **Hardware-backed keys / StrongBox, passkeys (FIDO2/WebAuthn), biometric prompt with `BIOMETRIC_STRONG` vs weak classes.**
- **Samsung Knox**: hardware root of trust, Knox Vault, TIMA, MDM/UEM, remote lock/wipe (Knox Guard), per-profile work space, attestation.
- Persistent complaints (see §2): forced Google account ads/telemetry in stock builds, notification spam, battery drain opacity, permission dialogs without plain-language consequences.

### HarmonyOS (Huawei)
- **Distributed security / device collaboration**, per-app permission grants with one-time options, privacy pop-ups, app sandbox, device-level “trusted device” unlock relay.
- Caveat for KAIN: many HarmonyOS security details are vendor-proprietary; KAIN must implement equivalents with open components (PAM/polkit/D-Bus, LUKS2+TPM2, WireGuard) rather than copying Huawei mechanisms.

### GrapheneOS (current features page, accessed 2026-12-13; page references 2026-11-18 kernel data)
The richest open-source reference for KAIN:
- **Network permission toggle** per app/profile (pretends network is down; blocks localhost cross-profile comms).
- **Sensors permission toggle** (zeroed sensor data + notification on blocked access).
- **Storage Scopes / Contact Scopes**: grant specific files/contacts instead of blanket permissions.
- **Secure Paste**: per-app clipboard read control; apps can read only what they set unless granted.
- **USB-C/pogo control when locked**: hardware + OS level, charging-only modes.
- **Wi-Fi privacy**: per-connection MAC randomization; DHCP state flushed on reconnect.
- **PIN scrambling, two-factor fingerprint unlock (fingerprint + PIN), longer passwords (128 chars), auto-reboot after locked timeout (default 18h), duress PIN/password wipes device+eSIMs.**
- **More secure fingerprint unlock: 5 total attempts** (vs Android’s recurring delays), app-only fingerprint mode.
- **Improved profiles**: up to 32 profiles, end-session (purge keys), install-available-apps, notification forwarding (off by default).
- **Encrypted backups, log viewer/crash reporter, private screenshots (EXIF strip), sandboxed Google Play, Vanadium hardened browser/WebView.**

### macOS
- **TCC permission database**, per-app camera/mic/screen-recording/location grants, Gatekeeper/notarization, FileVault (LUKS equivalent), Touch ID gated by password after reboot/timeout/failures, Lockdown Mode (above), App Sandbox.

### Windows 11 (Microsoft Learn, updated 2026-11-17)
- **Windows Hello**: PIN/face/fingerprint/iris unlock **device credentials** (asymmetric keys in TPM/secure hardware); biometric data stored locally only; FAR/FRR requirements (fingerprint FAR <0.001–0.002%, FRR <10% with anti-spoofing); IR cameras required for face.
- **Hello for Business**: phishing-resistant FIDO2/passkeys, conditional access, TPM-backed keys.
- Lesson for KAIN: biometrics **unlock a key**; they do not *become* the disk key. PIN/passphrase remains the root secret or TPM+PIN sealed secret.

### Ubuntu Touch (UBports; releases through 2025-12-01)
- Libre mobile OS, phone-to-desktop convergence on external monitor, long-lived device support, community app store. Lesson: openness + convergence are valued; driver/kernel mainlining is the hard part.

### postmarketOS → now “Nura” (accessed 2026-12-13)
- Mainline-Linux mobile distribution on Alpine; no surveillance/upselling/walled gardens; contributing drivers upstream. Lesson: sustainability + user control; hardware enablement is the bottleneck, not UI.

### Tails (Tor Project, accessed 2026-12-13)
- Amnesic live system: leaves no trace on host, Tor-routed by default, safe defaults, digital-security toolbox. Lesson for KAIN Guest/Travel modes: ephemeral-by-default is a feature, not an afterthought.

### Qubes OS
- Security-by-compartmentalisation: disposable VMs, qubes-core-admin API, anti-forensic / secure-Qubes patterns. Lesson for KAIN: per-app/per-profile isolation (bubblewrap/Flatpak/Landlock) beats one big sandbox flag.

---

## 2. What users complain is missing or badly done (synthesis)

| Complaint theme | Evidence pattern | KAIN answer (priority) |
|---|---|---|
| Battery drain is opaque; “top apps” lists don’t explain *why* | All mobile OSes show % but not causal explanations | **Battery & thermal brain** with plain-word explainer (P1) |
| Notification overload; important alerts buried | Focus/DND exist but rules are per-app labyrinths | **Notification intelligence + digest + snooze-to-free-slot** (P1) |
| Privacy settings scattered across 6 screens; no plain-language receipts | Android/iOS improved dashboards, still fragmented | **Permission timeline + Privacy receipts, one-tap revoke** (P1) |
| Forced accounts, ads, telemetry by default | Stock Android/Windows/Harmony defaults | **Offline-first, no forced account/ads/telemetry** (P1) |
| File handling: duplicates, downloads chaos, no safe-cleanup guidance | Files apps show storage but not decisions | **Storage doctor** (P1/P2) |
| Clipboard leaks (apps read it silently) | Desktop+mobile historically permissive | **Clipboard guard + secure paste** (P1) |
| Biometric lockouts are surprising (“why does it want my PIN?”) | iOS/Android hide the 48h/5-fail/reboot rules | **Visible biometric state + reasons** in kain-authd (P1) |
| Lockdown/duress features are undiscoverable or dangerous if misunderstood | GrapheneOS duress wipes; Apple lockdown is all-or-nothing | **Decoy-first duress, explicit legal/safety warnings, no silent irreversible wipe by default** (P2) |
| Cross-device handoff is vendor-locked | Apple/Google ecosystems | **KAIN Continuum: local-network-first, E2EE, self-hostable relay** (P1/P2) |
| Accessibility features exist but toggles are easy to miss | Screen reader/magnifier/captions buried | **Accessibility first-run + shortcuts + live captions offline** (P1) |

---

## 3. Candidate features (ranked)

Effort: S/M/L/XL. Risk: security/privacy/legal risk if implemented badly.
Devices: P=phone, T=tablet, L=laptop.

| # | Feature | What it does | Linux / OSS component | Devices | Hardware needed | Risk | Effort | Priority |
|---|---|---|---|---|---|---|---|---|
| F01 | **KAIN Authentication Service (`kain-authd`)** | One PAM/polkit/D-Bus broker for lock screen, login, app lock, sudo, passkeys, permission prompts | PAM, polkit, D-Bus, systemd | P/T/L | TPM (optional) | High if bypassable | L | **P1** |
| F02 | **Fingerprint unlock (fprintd/libfprint) + virtual reader** | Guided multi-capture enrolment, multiple fingers, rename/delete, 5-fail lockout, PIN required after reboot/24h/5-fails | libfprint, fprintd, `pam_fprintd` | P/T/L | Fingerprint reader (see §5) | High (template theft) | L | **P1** |
| F03 | **PIN/passphrase policy + service-side throttling** | Strength meter, common-PIN rejection, exponential backoff enforced in daemon not UI | PBKDF2/Argon2id (libsodium), PAM faillock | P/T/L | None | Med | M | **P1** |
| F04 | **Private Space + App Lock** | Separately-encrypted hidden space; per-app biometric/PIN lock; hidden from recents/search/notifications while locked | LUKS2 per-user keys, bubblewrap, portal | P/T/L | None (TPM helps) | High | L | **P1** |
| F05 | **Lockdown mode (one tap)** | Disable biometrics/USB-data/camera/mic until PIN; hide notification content; block new peers | kain-authd + PipeWire + nftables + USB policy | P/T/L | None | Med | M | **P1** |
| F06 | **Permission broker + timeline + Privacy receipts** | allow-once/while-using/deny prompts; camera/mic/location indicators from real kernel/PipeWire state; who/when timeline; daily plain-language receipt; auto-revoke unused | xdg-desktop-portal, PipeWire, auditd-style log | P/T/L | None | Med | L | **P1** |
| F07 | **Per-app network control** | Allow/deny Wi-Fi/data/LAN/VPN-only per app from sandbox manifest | nftables + cgroup v2 (systemd) | P/T/L | None | Med | L | **P1** |
| F08 | **Always-on VPN + kill switch + private DNS** | WireGuard/OpenVPN, per-app VPN, DoT/DoH, kill switch drops unencrypted packets | WireGuard, OpenVPN, resolved DoT/DoH | P/T/L | None | Med | L | **P1** |
| F09 | **System-wide tracker blocking + “blocked today”** | Local DNS filter + in-browser content blocking with live counter | dnsmasq/unbound + WebKit content-blocker | P/T/L | None | Low | M | **P1** |
| F10 | **MAC/hostname randomization + Wi-Fi/BT privacy scan** | Per-connection MAC rotation; randomized hostname; scan for trackers/rogue APs | NetworkManager, BlueZ, iw | P/T/L | Wi-Fi/BT | Low | M | **P1/P2** |
| F11 | **Hardware kill switches + software mute (camera/mic)** | Physical switch state + software override; visible indicators | GPIO/ACPI, PipeWire | P/T/L | Switch (laptop) / none (software) | Low | M | **P1** |
| F12 | **Clipboard guard** | Access alerts, sensitive auto-clear, secure-paste per app | Wayland clipboard protocols, portal | P/T/L | None | Med | M | **P1** |
| F13 | **Passkeys / FIDO2 + security keys** | WebAuthn passkeys, USB/NFC keys, E2EE sync across owner devices, biometric-gated manager | libfido2, WebAuthn, KAIN ID sync | P/T/L | TPM / security key (optional) | High | L | **P1** |
| F14 | **TPM2 + LUKS2 unlock with PIN** | Measured boot, sealed LUKS key, zeroization on lockdown, recovery-key QR flow | tpm2-tools, systemd-cryptenroll, LUKS2 | P/T/L | TPM 2.0 | High | L | **P1** |
| F15 | **Universal search (Ctrl+K / swipe-down)** | Apps/files/contacts/settings/calculator/clipboard; local index | Tracker/localsearch, SQLite FTS | P/T/L | None | Low | L | **P1** |
| F16 | **Focus modes + Smart DND + notification digest** | Per-mode app/contact rules; triggers by place/Wi-Fi/BT/time; digest delivery | Geoclue, NetworkManager/BlueZ events, scheduler | P/T/L | Location (optional) | Med | L | **P1** |
| F17 | **Notification intelligence (local)** | Grouping, summaries, quiet hours, per-app priority, snooze-to-free-slot via Calendar | On-device ranking (rules + local model hook) | P/T/L | None | Med | L | **P1** |
| F18 | **Battery & thermal brain** | Real per-app accounting, 80% charge-limit option, health %, “why draining” explainer with confidence | UPower, systemd-cgtop/cgroup accounting, ACPI | P/T/L | Battery + sensors | Low | L | **P1** |
| F19 | **Accessibility first** | Screen reader (Orca+Piper/eSpeak NG), live captions (whisper.cpp offline), magnifier, colour filters, one-handed, voice control, dyslexia font, TA/HI/EN | Orca, Piper, eSpeak NG, whisper.cpp | P/T/L | Mic (captions/voice) | Low | XL | **P1** |
| F20 | **Quick Note / Quick Capture** | One gesture from lock screen/home: text/voice/screenshot/scan into inbox | Portal screenshot, PipeWire audio, OCR plug-in | P/T/L | Mic/camera (optional) | Med | M | **P1** |
| F21 | **Storage doctor** | Duplicates, large files, cache cleaner, safe-to-delete suggestions | dupe tools (hashing), Files indexer | P/T/L | None | Low | M | **P2** |
| F22 | **Metadata scrubber** | Strip EXIF/location/device data from photos/docs before share, with preview diff | exiv2, pikepdf, Files portal | P/T/L | None | Low | M | **P2** |
| F23 | **Secure erase + encrypted backup / time-travel history** | Per-user encrypted snapshots (restic), btrfs subvolume history, restore | restic, btrfs, LUKS2 | P/T/L | None | High | L | **P2** |
| F24 | **Face unlock (IR only, off by default)** | Howdy-class IR face unlock behind explicit warnings; never for disk/admin | Howdy, IR camera, liveness caveats | L (T/P optional) | IR camera | High | L | **P2** |
| F25 | **Duress PIN decoy + panic lock** | Second PIN → decoy profile, silently locks real data; power-button panic locks + disables biometrics; **no irreversible wipe by default** | kain-authd profiles, input chord handler | P/T/L | None | High (legal/safety) | L | **P2** |
| F26 | **Find My Device (self-hostable, E2EE)** | Locate/ring/lock/erase; offline-capable; cannot disable without auth | KAIN ID relay (self-host), E2EE (Signal protocol / age) | P/T/L | Location radio | High | XL | **P2** |
| F27 | **Offline translation + offline maps** | Local MT models; OpenStreetMap packs, routing | LibreTranslate local, local LLM hook, OSRM/Valhalla offline | P/T/L | None (models = storage) | Low | XL | **P2** |
| F28 | **Local voice assistant hook** | Wake word + dictation on-device; plug-in API for owner’s AI project; nothing leaves device by default | openWakeWord, whisper.cpp, Vosk plug-in | P/T/L | Mic | Med | L | **P2** |
| F29 | **Reader/study tools** | PDF/EPUB annotation, TTS, focus timer, flashcards from highlights (local) | poppler, epub.js, Piper TTS | P/T/L | None | Low | L | **P2** |
| F30 | **Developer mode** | Terminal, package manager, Git, containers, SSH, profile emulators | PTY, podman, git, ssh, QEMU | T/L (P limited) | None | Med | L | **P2** |

Rejected / dangerous as literally specified:
- **Fingerprint alone decrypts disk at boot** — *rejected*. A biometric match cannot reliably derive a cryptographic key on commodity readers, and templates must never be exportable. Correct design: PIN/passphrase or TPM2-sealed secret unlocks LUKS2; fingerprint only *authorises release* of the already-sealed key after credential gating (see §5).
- **Face unlock for disk decryption / sudo / purchases** — *rejected*. IR face is convenience-class; keep for low-risk unlock only, off by default.
- **Silent irreversible wipe on duress PIN by default** — *rejected as default*. GrapheneOS offers it, but for KAIN the default is decoy + lock; irreversible wipe requires separate explicit enrolment, delay, and legal/safety warnings. A duress feature that can be triggered accidentally/under coercion and destroys data without recourse is a safety hazard.

---

## 4. Twenty-plus ORIGINAL KAIN ideas (not copies)

Ranked by usefulness over novelty. “Feasible” = buildable with open-source parts on KAIN’s Linux base.

| # | KAIN idea | Why useful | Feasible? | Priority |
|---|---|---|---|---|
| K01 | **KAIN Pulse health strip** — live ECG-style strip (CPU/RAM/temp/network/battery) in heartbeat visual language; spikes explain themselves in plain words (“CPU 96% for 3 min — likely the video export in Studio”) | Turns telemetry into comprehension | Yes — HardwareProbe/UPower + explainer rules | **P1** |
| K02 | **Privacy receipts** — daily plain-language summary: “Maps used location 4×, Camera app used mic 0×, Tracker-blocker stopped 212 requests” + one-tap revoke | Privacy you can actually read | Yes — permission timeline (§F06) | **P1** |
| K03 | **Black Box recorder** — rolling last-30-min trace (crashes/logs/power/permission events), private data scrubbed, one-tap bug-report export | Debugging without surveillance | Yes — local ring-buffer JSONL + scrubber | **P1/P2** |
| K04 | **Settings/App Time Machine** — snapshot before every system/app update; one-tap rollback with diff view | Updates stop being scary | Yes — restic/btrfs snapshots + manifest hashes | **P1** |
| K05 | **Safe Install** — every app shows its sandbox profile in plain language before install; “trial sandbox” runs it on fake data first | Informed consent for installs | Yes — bubblewrap/Flatpak manifest rendering + fake-home trial | **P1** |
| K06 | **Battery Drain Courtroom** — per-app drain evidence (wakelocks, network, CPU) presented with confidence levels, not just % | Fixes “mystery drain” | Partial — needs cgroup accounting; confidence labels mandatory | **P1** |
| K07 | **Focus Guardian** — Focus modes trigger by place/Wi-Fi/BT/time; shell reorganises (hides distractions, enlarges active task) per mode+profile | Focus that adapts to context | Yes — Geoclue/NM/BT events + shell layout policy | **P1/P2** |
| K08 | **Notification Dietitian** — digest + “snooze to when I’m free” computed from Calendar free slots | Fewer interruptions, zero missed-important | Yes — Calendar integration, local rules | **P1** |
| K09 | **Clipboard Sentinel** — paste provenance (“copied from Passwords 2 min ago”), sensitive auto-expire, per-app read grants | Stops clipboard leaks | Yes — Wayland clipboard + portal | **P1** |
| K10 | **Confidence-labelled accessibility** — every a11y feature shows what it can/can’t do (e.g. captions confidence, screen-reader coverage) | Honest assistive tech | Yes — Orca/Piper/whisper.cpp metadata | **P1** |
| K11 | **Metadata Laundromat** — scrub EXIF/GPS/device IDs from photos/docs before share, with before/after diff and “keep location” explicit override | Sharing without leaking | Yes — exiv2/pikepdf | **P2** |
| K12 | **Offline-first Suitcase** — encrypted personal vault you can carry device-to-device on USB stick; no cloud account required | Ownership + migration | Yes — age/LUKS vault + restic | **P2** |
| K13 | **Guest Cloak** — temporary guest profile with ephemeral keys that auto-expire and wipe on timeout/logout | Lending a device safely | Yes — transient users/key purge (GrapheneOS ‘End session’ pattern) | **P2** |
| K14 | **Quick Capture Capsule** — lock-screen gesture opens a capture inbox (text/voice/screenshot/scan) triaged later | Capture now, organise later | Yes — portal + inbox queue | **P1** |
| K15 | **Study Pulse** — highlights → local flashcards + spaced repetition + focus timer, all offline | Learning without cloud SRS lock-in | Yes — poppler/epub + FSRS-style scheduler | **P2** |
| K16 | **Thermal Whisperer** — plain-word thermal/power explanations + 80% charge-limit policy + “why is it hot?” | Battery longevity users understand | Partial — needs thermal zones | **P1/P2** |
| K17 | **Permission Diet Coach** — finds unused/over-broad permissions and recommends least-privilege profiles (“Camera: while-using only”) | Continuous least-privilege | Yes — timeline analytics | **P1** |
| K18 | **Neighbourhood Watch (Wi-Fi/BT)** — privacy scan: rogue APs, tracking beacons, unexpected peers; local-only alerts | Physical-world privacy | Partial — needs monitor-mode Wi-Fi (often unavailable) | **P2** |
| K19 | **Recovery Beacon** — printable QR recovery kit for LUKS/passphrase/TPM reseal, with tamper-evident seal + warnings | Recovery without weak passwords | Yes — age-encrypted QR payload | **P1** |
| K20 | **Consent Receipt QR** — signed, exportable permission receipt an auditor/regulator can verify offline | Accountability you can hand to others | Yes — Ed25519-signed timeline export | **P2** |
| K21 | **Adaptive Continuum Capsule** — open apps/tabs/docs flow phone↔tablet↔laptop over local network, E2EE, self-hostable relay; phone-as-webcam; tablet-as-second-display | One ecosystem, no vendor cloud | Partial — mDNS + WebRTC + E2EE transport; large | **P1/P2** |
| K22 | **KAIN Vitals monitor-style ingest** — USB/BLE/serial health devices (incl. owner’s portable ECG project) rendered with Pulse strip; explicitly **not a medical device**, no diagnosis | Hobbyist/owner hardware, honest labels | Yes for display/ingest; **no** clinical claims | **P2** |
| K23 | **Study-time parental dashboard (local-only)** — screen-time/app limits/safe-browsing enforced locally; child profile never phones home | Parental controls without surveillance cloud | Partial — profiles + DNS filter + usage accounting | **P2** |
| K24 | **Audit-chain Settings** — tamper-evident hash-chained security log (unlocks/failures/permissions/USB/network) viewable/exportable in Settings | “Show me what happened” | Yes — append-only hash chain | **P1** |
| K25 | **One Image, Every Device morph** — same image detects dock/monitor/hinge and morphs profile live, preserving apps/state | The universal-OS promise | Partial — detection done; compositor morph is the hard part | **P1/P2** |

---

## 5. Hardware reality: fingerprint readers

### Your Lenovo (host-probed 2026-12-13, Windows enumeration)
Probed live on this machine (Lenovo 83KF, Intel Core Ultra 9 285H):
- `Get-PnpDevice -Class Biometric` → **only** “Facial Recognition (Windows Hello) Software Device”. **No fingerprint-class device.**
- USB devices present: Intel Bluetooth (8087:0036), integrated camera + IR camera (30C9:00F6). **No fingerprint USB VID/PID.**
- ACPI scan: `INTC7001` is the **TPM 2.0**, not a fingerprint reader. No `ELAN7001`/`ELAN70A1` SPI fingerprint ACPI ID. No Goodix/Synaptics/ELAN/Focal fingerprint PnP entity.
- **Verdict for this unit: `FACE_IR_ONLY` (detector output; no fingerprint reader enumerated).** This is a statement about devices visible to Windows on this unit today (could reflect a no-reader SKU variant, BIOS-disabled reader, or a reader exposed only over an interface Windows isn’t showing). It is **not** a universal claim about every 83KF SKU. The definitive check is the Linux `kain-hwreport` USB/SPI/I2C scan on first KAIN boot (updated in this change), plus the Lenovo PSPEC for the exact sub-model.
- What the machine **does** have: **IR camera** (face-unlock capable hardware, Windows Hello face software device present) and **TPM 2.0**, 32 GB RAM, Intel Wi-Fi 7 BE200, 10-point touch. So F24 (IR face, off-by-default) and F14 (TPM2+LUKS2) are hardware-plausible here; F02 needs a reader that this unit does not currently expose.

### libfprint support (official list, fprint.freedesktop.org/supported-devices.html, accessed 2026-12-13)
Development-version drivers exist for large families, including:
- **ELAN**: many `04f3:09xx/0cxx` USB sensors, ELAN MOC (`04f3:0c7d…`), and SPI `ELAN7001`/`ELAN70A1` (with side-channel HID IDs).
- **Synaptics**: extensive `06cb:…` list.
- **Goodix MOC**: extensive `27c6:6xxx` list.
- **FocalTech MOC** (`2808:…`), **Egis/LighTuning MOC** (`1c7a:…`), **FPC MOC** (`10a5:…`), **Realtek MOC** (`0bda:5813/5816`, `2541:fa03`), plus older AuthenTec/Validity/UPEK/SecuGen/USB readers.
- **Unsupported / risky**: readers whose firmware does match-on-crystal behind a proprietary Windows-only stack with no libfprint driver; very new SKUs not yet in the list; SPI readers whose ACPI ID/HID side-channel pair isn’t listed; devices needing patched firmware blobs. The development list also warns some drivers may not be in the stable release — distribution/kernel version matters.
- **Integration**: fprintd exposes D-Bus API + `pam_fprintd`; GNOME Users panel is the reference enrolment UI. KAIN must integrate via fprintd/PAM, **never** by handling raw minutiae in Python app code.

### Reference phone/tablet
No specific reference phone/tablet unit was probed in this session. For planning: Pixel-class Android phones use hardware-backed Class-3 biometrics in a secure enclave/TEE — KAIN-on-Linux phones (postmarketOS/Nura-class) depend entirely on mainline kernel + libfprint support for that SoC’s sensor, which is device-specific and must be checked per handset (target: Pixel 3a-class community devices are Ubuntu Touch promoted; mainline support varies). **All phone/tablet fingerprint support is `UNVERIFIED` until a named device is probed with `kain-hwreport`.**

### Why fingerprint must not decrypt the disk alone
1. Commodity readers produce *matches*, not stable keys; fuzzy biometrics can’t be hashed into a LUKS passphrase.
2. Templates must stay inside the sensor/fprintd vault; exporting them to userland for key derivation destroys the security boundary.
3. Correct pattern (Android/iOS/Windows Hello): PIN/passphrase (or TPM2-sealed secret released by PIN) unwraps the storage key; biometric match *authorises use* of the sealed key for unlock, subject to credential-gating (after reboot / 24h / 5 failures → PIN first).

---

## 6. Ranked build order (this addendum)

1. **P1 foundation (this change):** `kain-authd` core service + virtual fingerprint device + credential policy/throttling + biometric gating + lockdown/private-space/app-lock state + tamper-evident audit chain; fingerprint hardware report (`kain-hwreport` + Python detector); permission broker timeline/receipts/auto-revoke with honest indicator states; KAIN Pulse explainer; Black Box recorder; Settings Time Machine; Safe Install profiler/trial sandbox.
2. **P1 next (Linux target):** wire authd to PAM/polkit/D-Bus + fprintd on a reader that libfprint supports; LUKS2+TPM2 enrolment; per-app nftables/cgroup enforcement; WireGuard kill-switch; tracker DNS filter; clipboard guard in compositor.
3. **P1/P2 ecosystem:** Continuum basics (E2EE local relay), universal search index, focus/notification intelligence, offline captions/translation hooks, accessibility completion.
4. **Hardware gate:** first KAIN boot on the Lenovo runs updated `kain-hwreport`; if a reader appears under Linux USB/SPI scan, enrol via fprintd and mark `VERIFIED-ON-HARDWARE (Lenovo 83KF, <VID:PID/ACPI>)`; otherwise fingerprint stays virtual-only and face (IR) remains off-by-default.

Every item above is tracked in `docs/FEATURES.md` (status + limits) and `docs/INCOMPLETE.md` (what remains). Security claims require attack tests in `docs/SECURITY_VERIFICATION.md`.
