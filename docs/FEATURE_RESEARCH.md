# KAIN_OS Feature Research — Security, Privacy, Productivity, Accessibility

> Research date: **2026-12-13**. Every claim below is linked to a source.
> Status words: **VERIFIED** (source read), **UNVERIFIED** (not tested here),
> **NOT PRESENT** (hardware/spec says it does not exist).
> This document does not claim that any feature is built. Built items are in
> [FEATURES.md](FEATURES.md).

---

## 0. Headline hardware finding (read this first)

**The target laptop is a Lenovo Yoga Pro 7 14IAH10, machine type 83KF. The
official Lenovo PSREF entry for model 83KF003PKG says: "Fingerprint Reader: No
fingerprint reader".**

Source: Lenovo PSREF, *Yoga Pro 7 14IAH10 — Model 83KF003PKG*, published
2025-11-11: <https://psref.lenovo.com/Detail/Yoga_Pro_7_14IAH10?M=83KF003PKG>

Consequences:

1. There is no fingerprint hardware to test on this laptop. Hardware
   fingerprint is therefore **NOT PRESENT / NOT APPLICABLE**, not merely
   "UNVERIFIED".
2. A fingerprint reader cannot be supported by adding a driver. Do not buy a
   USB reader for daily unlock and call it integrated; USB readers have no
   secure channel to the firmware and can be unplugged.
3. The only honest hardware path is:
   - test the virtual reader in QEMU (software flow), and
   - if a reader is later needed, choose a machine whose exact USB ID is on the
     libfprint supported list, then test `fprintd-enroll`.
4. At first boot, `kain-hwreport` now prints the detected reader (USB ID and
   driver support) or prints **NO FINGERPRINT READER FOUND**. This removes
   guesswork.
5. **Check your exact unit anyway.** Lenovo ships several configurations under
   one machine type. Run `lsusb` and look for `27c6:`, `04f3:`, `06cb:`,
   `138a:`, `10a5:` or `1c7a:`. If a reader appears, the PSREF entry for your
   exact model does not apply.

### Reader support reality (Linux, libfprint/fprintd)

| Vendor / USB ID | Chip family | Status | Source |
| :--- | :--- | :--- | :--- |
| Goodix `27c6:55b4` | GF3268 | Working (Arch, Debian, Ubuntu, Fedora) | [community driver table](https://github.com/jedbillyb/linux-fingerprint-drivers) |
| Goodix `27c6:550a` | 550a | Working through vendor TOD blob | [laptop index](https://fprint.jedbillyb.com/docs/laptops) |
| FPC `10a5:9800` | match-on-host | Working | [community table](https://github.com/jedbillyb/linux-fingerprint-drivers) |
| Synaptics `06cb:009a` | Prometheus | Working | [community table](https://github.com/jedbillyb/linux-fingerprint-drivers) |
| ELAN `04f3:0c4c`, `0c6c` | match-on-chip | Working, some need forks | [ArchWiki fprint](https://wiki.archlinux.org/title/Fprint) |
| ELAN `04f3:0c80` | ARM-M4 | Partial, needs local patch | [issue #16](https://github.com/jedbillyb/linux-fingerprint-drivers/issues/16) |
| Goodix `27c6:6512` | — | Needs libfprint 1.94.9+ | [Linux Mint thread](https://forums.linuxmint.com/viewtopic.php?t=454134) |
| Older Validity `138a:0050` | — | Unreliable | [2026 status matrix](https://www.bigiron.cc/guides/fingerprint-reader-on-linux-the-fprintd-libfprint-status-matrix) |

libfprint 1.94.100 (2026-07-25) added: Egis ETU905, Synaptics PIDs 0x010D /
0x010E / 0x01A4, Goodix 27c6:6382 / 6984 / 6090, ELAN 0x0CB2, FPC 0x9B24.
Source: [libfprint-fpc-disum NEWS](https://github.com/gotenksIN/libfprint-fpc-disum/blob/main/NEWS).

`fprintd` + `pam_fprintd` work on a current kernel **only if libfprint lists the
exact USB ID**. On this project no physical reader exists, so the end-to-end
hardware claim stays **UNVERIFIED**.

### Reference phone and tablet

No reference phone has been chosen, so no phone fingerprint claim is possible.
Two documented examples show why per-device checking matters:

- Ubuntu Touch lists the Nothing Phone (1) as supported but states "The
  fingerprint reader doesn't work yet."
  Source: <https://ubports.com/reference-devices-1>
- postmarketOS (renamed Nura in September 2026) targets Linux enthusiasts and
  lists 254 devices in testing, with Android apps only through experimental
  Waydroid. Source: <https://postmarketos.org/> and
  <https://altphones.com/postmarketos>

Tablet: no physical tablet is owned or tested. Fingerprint support on tablets
is **UNVERIFIED / NOT PRESENT** until a model is selected.

---

## 1. What major systems offer (official sources)

| System | Security / privacy features worth copying | Source (date) |
| :--- | :--- | :--- |
| iOS / iPadOS | Stolen Device Protection (biometric with no passcode fallback, 1-hour delay away from home); Lockdown Mode; passkeys; tracker blocking; 6-digit passcode default | [Stolen Device Protection](https://support.apple.com/en-us/120340) (2026-12-01), [Lockdown Mode](https://support.apple.com/en-us/105120) (2026-09-14), [Privacy features](https://www.apple.com/privacy/features/) |
| Android 15–17 | Private Space (separate profile, hidden from recents/notifications/search when locked); theft protection; Identity Check; Advanced Protection; auto-revoke unused permissions; one-time contact picker | [Private Space AOSP](https://source.android.com/docs/security/features/private-space), [Android 17 blog](https://developer.android.com/blog/posts/android-17-is-here) (2026-06-16), [2026 security paper](https://services.google.com/fh/files/misc/2026_android_security_paper.pdf) |
| GrapheneOS | Hardened memory allocator, MTE, per-app sensors permission, storage/contact scopes, duress PIN wipe, PIN scramble, auto-reboot, USB-C port control when locked | [Features](https://grapheneos.org/features), [FSFE review](https://fsfe.org/activities/android/grapheneos.html) (2026-10-16) |
| HarmonyOS NEXT | TEE-isolated fingerprint processing; per-app keys; "super privacy mode"; screen-peeping protection; distributed authentication; key erasure on lock | [Security whitepaper](https://consumer.huawei.com/content/dam/huawei-cbg-site/cn/mkt/privacy/privary-new/250610/down/HarmonyOS%20NEXT%E5%AE%89%E5%85%A8%E6%8A%80%E6%9C%AF%E7%99%BD%E7%9A%AE%E4%B9%A6.pdf) (2025-04-10), [HarmonyOS 7](https://consumer.huawei.com/cn/harmonyos-7/) |
| macOS | FileVault, Gatekeeper/notarization, Lockdown Mode, passkeys, per-app privacy prompts | [Apple privacy control](https://www.apple.com/privacy/control) |
| Windows 11 | TPM 2.0 + Windows Hello, BitLocker, Smart App Control, Memory Integrity | User complaints dominate; see §2 |
| Ubuntu Touch | Linux phone, no Google services, convergence to desktop, edge-swipe shell | [Ubuntu Touch](https://www.ubuntu-touch.io/), [UBports 24.04-2.2](https://ubports.com/) (2026-10-25) |
| postmarketOS / Nura | Mainline Linux, multiple shells (Phosh, Plasma Mobile, GNOME, Sxmo), no telemetry | [v26.06 release](https://postmarketos.org/blog/2026/06/21/v26.06-release) (2026-06-21) |
| Tails | Amnesic live system, Tor by default, no trace on shutdown | [How Tails works](https://tails.net/about/index.en.html) |
| Qubes OS | Security by compartmentalization, Xen qubes, disposable VMs, sandboxed net/USB | [Security goals](https://www.qubes-os.org/security/goals/), [Architecture](https://www.qubes-os.org/doc/architecture/) |

### What people complain about (documented)

| Complaint | Evidence |
| :--- | :--- |
| Windows telemetry, ads in Start/Settings/lock screen, forced Microsoft account | [XDA, 2026-03-27](https://www.xda-developers.com/making-windows-11-usable-is-the-whole-problem), [Ars Technica, 2023-08-21](https://arstechnica.com/gadgets/2023/08/windows-11-has-made-the-clean-windows-install-an-oxymoron), [Windows Central poll, 2026-03-29](https://www.windowscentral.com/microsoft/windows-11/windows-11-mandatory-microsoft-account-community-reaction) |
| Notification overload and notification content leaking on lock screen | Android 17 now hides notifications, widgets and Quick Settings when marked lost ([Android article, 2026-09-21](https://www.android.com/articles/protect-your-device-with-secure-lock)) |
| Bad file handling / no real file manager on phones | Android 17 adds a system contact picker because broad permissions failed ([Android 17 blog](https://developer.android.com/blog/posts/android-17-is-here)) |
| Fingerprint readers that are "supported" but do not work | [Linux Mint thread](https://forums.linuxmint.com/viewtopic.php?t=454134), [Surface Laptop Go 2 issue](https://github.com/jedbillyb/linux-fingerprint-drivers/issues/16) |
| Battery drain with no explanation | KAIN has `kain-power` sysfs readings but no per-app accounting; this is a P1 gap in our own tree |
| Locked bootloaders block alternate OSes | Already documented in [REMAINING_GAPS.md](REMAINING_GAPS.md) §5 |

**Conclusion:** users do not mainly ask for more features. They ask for fewer
forced accounts, fewer ads, honest status, working hardware, and one place to
see and revoke access.

---

## 2. Candidate features and honest feasibility

Legend — Devices: P phone, T tablet, L laptop. Effort: S/M/L/XL.
Priority: P1 must-have, P2 strong, P3 later.

| # | Feature | What it does | Open-source component | Devices | Hardware | Risk | Effort | Prio |
| :-: | :--- | :--- | :--- | :-: | :--- | :--- | :-: | :-: |
| 1 | Unified authentication (`kain-authd`) | One PIN/biometric decision for lock, sudo, app lock, permissions | PAM, polkit, D-Bus, fprintd/libfprint | P/T/L | Reader (absent on 83KF) | High if bypassed | M | P1 |
| 2 | Fingerprint unlock | Enroll, verify, lockout, fallback | fprintd + libfprint + PAM | P/T/L | Supported reader | Medium | M | P1 |
| 3 | TPM2 + LUKS2 PIN unlock | Sealed disk key, recovery key | systemd-cryptenroll, tpm2-tools, cryptsetup | L | TPM 2.0 (83KF has firmware TPM) | High (bricking) | L | P1 |
| 4 | Passkeys + security keys | Phishing-resistant login | libfido2, WebAuthn, CTAP2 | P/T/L | USB/NFC key | Medium | L | P1 |
| 5 | Private Space | Hidden, separately protected profile | Linux user namespaces + LUKS + portal | P/T/L | none | Medium | L | P1 |
| 6 | App Lock | Per-app biometric/PIN gate | portal + compositor + authd | P/T/L | none | Low | M | P1 |
| 7 | Lockdown mode | Disable biometrics/USB/camera/mic/peers | nftables, rfkill, USB gadget, PipeWire | P/T/L | USB-C data control | Medium | M | P1 |
| 8 | Permission broker + timeline | Prompt, allow once, revoke, history | xdg-desktop-portal, PipeWire, Landlock | P/T/L | none | Medium | L | P1 |
| 9 | Per-app network control | Wi-Fi/mobile/VPN/LAN per app | nftables + cgroup v2 | P/T/L | none | Medium | M | P1 |
| 10 | Always-on VPN + kill switch | WireGuard/OpenVPN, DoT/DoH | WireGuard, systemd-resolved | P/T/L | none | Medium | M | P1 |
| 11 | System tracker blocking | DNS filter + WebKit content blocking | unbound/AdGuard Home, WebKit | P/T/L | none | Low | M | P1 |
| 12 | MAC/hostname randomization | Per-network identity | iwd, NetworkManager | P/T/L | Wi-Fi firmware | Low | S | P1 |
| 13 | Camera/mic kill switch + mute | Hardware/software disable with indicator | PipeWire, V4L2, rfkill | P/T/L | hardware switch on some | Low | M | P1 |
| 14 | Clipboard guard | Alerts, expiry, sensitive clear | Wayland data-device, portal | P/T/L | none | Low | M | P1 |
| 15 | Offline-first core apps | No account, no ads, local data | existing apps | P/T/L | none | Low | M | P1 |
| 16 | Universal search | Apps, files, settings, contacts, calc | Tracker/localsearch, SQLite FTS | P/T/L | none | Low | M | P1 |
| 17 | Focus modes + smart DND | Rules by app/contact/time/place | notification daemon | P/T/L | none | Low | M | P1 |
| 18 | Notification intelligence | Grouping, digest, snooze | local rules | P/T/L | none | Low | M | P1 |
| 19 | Battery/thermal brain | Per-app accounting, charge limit | cgroup v2, powercap, UPower | P/T/L | battery/ACPI | Low | M | P1 |
| 20 | Accessibility first | Orca, Piper/eSpeak, captions | Orca, whisper.cpp, Piper | P/T/L | mic for captions | Low | L | P1 |
| 21 | Secure erase + encrypted backup | Snapshots, restore | btrfs, restic | P/T/L | none | Medium | M | P2 |
| 22 | Metadata scrubber | Strip location before sharing | exiftool, mat2 | P/T/L | none | Low | S | P2 |
| 23 | Duress PIN / panic | Decoy + lock, optional delayed wipe | authd + LUKS | P/T/L | none | High (safety/legal) | M | P2 |
| 24 | Find My Device (self-hosted) | Locate/ring/lock/erase | custom relay + E2E crypto | P/T/L | modem/GPS | High | L | P2 |
| 25 | Offline maps / translation | Local data/models | OSM, Argos/Marian | P/T/L | storage | Low | L | P2 |
| 26 | Local voice assistant hook | Wake word, dictation | whisper.cpp, openWakeWord | P/T/L | mic | Low | L | P2 |
| 27 | Reader/study tools | PDF/EPUB, TTS, flashcards | MuPDF, eSpeak | P/T/L | none | Low | M | P2 |
| 28 | Kids/parental controls | Limits, filters, local only | authd + firewall | T/L | none | Low | M | P2 |
| 29 | Guest/travel mode | Hide profiles, limit data | authd + namespaces | P/T/L | none | Low | M | P2 |
| 30 | Universal drag/drop + share | Native + Waydroid | Wayland DnD, portal | P/T/L | none | Low | L | P2 |

**Rejected as not real or not honest**

| Idea | Why rejected |
| :--- | :--- |
| "Fingerprint decrypts the disk at boot with no PIN" | Without a secure element that releases the key after a match, the template and key sit on the same disk. Phones use a secure element; the 83KF has no reader and no documented equivalent. |
| "Unhackable / military-grade OS" | No test can prove this. Security claims must name an attacker and a test. |
| "AI antivirus that stops all malware" | Not measurable with open components on this project; local models give hints, not guarantees. |
| "Face unlock with a normal webcam is secure" | 2D cameras fail photo/video attacks. Only IR/depth (Howdy-class) is defensible, and even that has liveness caveats. |
| "Silent remote wipe by default" | Data-loss and legal risk. Wipe must be opt-in, delayed, authenticated and documented. |
| "Full Android app compatibility on day one" | Waydroid is experimental on postmarketOS too; no Binder/ART stack exists in our rootfs. |
| "Fingerprint on Nothing Phone (1)" | Ubuntu Touch itself says the reader does not work. |

---

## 3. New KAIN ideas (not copies), usefulness and feasibility

Each idea states why it helps and whether open-source parts can make it real.

1. **Heartbeat Provenance Ledger** — tie every boot, unlock and permission event
   to the Pulse heartbeat timeline. Why: an incident becomes "what happened
   around that beat", not a wall of logs. Real: Python hash chain (built in
   `kain-authd`) + Pulse renderer. Limit: local only; no remote attestation.
2. **Trust Ribbon** — one always-visible line: disk encrypted, VPN on, biometrics
   allowed, updates signed. Why: users cannot read six icons. Real: sysfs +
   authd status. Limit: needs honest "unknown" state; no fake green.
3. **Receipt-First Permissions** — every grant creates a keepable receipt with
   app, capability, time and a revoke button. Why: consent becomes auditable.
   Real: permission timeline (built) + portal. Limit: apps can still ask again.
4. **App Trial Sandbox** — run an unknown app with fake contacts/files for a
   trial period, then promote. Why: Safe Install becomes testable, not a label.
   Real: bubblewrap + tmpfs + Landlock. Limit: fake data can break some apps.
5. **Panic Posture (lock first, wipe later)** — 5 power presses lock, disable
   biometrics, charge-only USB, hide content; wipe is a separate delayed opt-in.
   Why: avoids irreversible loss in a false alarm. Real: authd state + nftables
   + USB gadget. Limit: firmware may reboot before 5 presses are counted.
6. **Offline Day** — a scheduled day with no network stack, enforced by
   nftables, exited with a deliberate ceremony. Why: restores attention and
   reduces exposure. Real: nftables + timer. Limit: breaks emergency calls if
   applied to the phone; must exempt 112/911.
7. **Semantic Time Machine** — btrfs snapshots plus local index: "what changed
   since Tuesday", restore one file. Why: updates and mistakes become
   reversible. Real: btrfs + Tracker. Limit: snapshot space; not on ext4.
8. **Battery Truth Ledger** — per-app energy from cgroup/rapl, with a plain
   "why" sentence. Why: "why is my battery draining" is a top complaint and we
   have no answer today. Real: cgroup v2, powercap, UPower. Limit: rapl is not
   per-app on all CPUs.
9. **Data Shadow Map** — show every place a photo/file was synced or exported.
   Why: users forget copies. Real: local index + sync ledger. Limit: cannot see
   copies made outside KAIN.
10. **Quiet Bell** — local importance ranking for notifications, with "why this
    was ranked here". Why: overload, without a cloud model. Real: rules +
    optional local model. Limit: ranking is heuristic and explainable, not
    perfect.
11. **Focus Geometry** — the shell changes layout (not just silences alerts)
    when a Focus mode starts. Why: attention is spatial. Real: Slint shell
    profiles. Limit: jarring if overdone; needs motion reduction.
12. **Clipboard Ferry with expiry** — E2E clipboard across own devices, with a
    TTL and per-app allowlist. Why: convenient without a permanent clipboard
    cloud. Real: WireGuard/QUIC + libsodium. Limit: needs two devices.
13. **Handoff Receipt** — when an app moves device, show exactly what moved and
    what stayed. Why: trust in Continuum. Real: sync ledger. Limit: app support.
14. **Decoy Private Space** — a plausible second hidden space opened by the
    duress PIN. Why: coercion resistance without a silent wipe. Real: second
    LUKS volume + authd. Limit: legal and safety caveats; must be documented.
15. **Passkey Recovery Kit** — printable QR plus split secret, offline by
    default. Why: passkey lockout is real. Real: libfido2 + Shamir (ssss).
    Limit: paper custody is the user's job.
16. **Pulse Anomaly Narrator** — plain words for a spike: "network rose because
    backup started". Why: graphs without meaning are noise. Real: proc/sysfs
    counters + rules. Limit: correlation, not causation.
17. **Hardware Truth Badge** — every setting shows "works here / untested here"
    from `kain-hwreport`. Why: stops fake toggles. Real: hwreport JSON. Limit:
    refresh only at boot or on demand.
18. **Black Box Ring Buffer** — last 30 minutes of logs/power/crash, scrubbed
    before export. Why: useful bug reports without leaking private data. Real:
    ring buffer + scrub rules. Limit: scrubbing can miss identifiers.
19. **Update Time Machine** — snapshot before every update, one-tap rollback.
    Why: updates break systems. Real: btrfs + A/B slots. Limit: kernel/driver
    rollback needs A/B.
20. **Consent Expiry Calendar** — permissions expire on a date the user picks
    and appear in the calendar. Why: consent should not be forever. Real:
    permission broker + calendar. Limit: some apps break at expiry.
21. **Sync Outbox Ledger** — visible outbox/inbox and conflict receipts. Why:
    offline-first sync is invisible today. Real: restic + local queue. Limit:
    conflict resolution still needs rules.
22. **Care Mode** — simplified shell for a dependent, local-only check-ins.
    Why: accessibility and family support without cloud accounts. Real: Slint
    profile + local network. Limit: not a medical or emergency service.
23. **Voice Dock with Model Inspector** — wake word and dictation, with the
    exact process, model hash and mic state visible. Why: voice assistants hide
    what is listening. Real: whisper.cpp + PipeWire. Limit: accuracy and power.
24. **Sandbox Bill of Materials** — each app's sandbox profile is versioned;
    an update shows a diff. Why: silent permission growth is a real attack.
    Real: manifest + sandbox generator. Limit: only covers KAIN-launched apps.
25. **Network Weather Map** — per-app flows drawn as weather, not packet logs.
    Why: makes exfiltration visible to non-experts. Real: conntrack + nftables
    counters. Limit: encrypted traffic hides content, not volume.
26. **Emergency Capsule** — medical/contact info readable from the lock screen
    without unlocking private data. Why: helps bystanders in an emergency.
    Real: separate unencrypted file + lock-screen UI. Limit: privacy trade-off,
    must be opt-in.

**Feasible with open-source parts today:** 1, 2, 3, 5, 6, 8, 10, 11, 15, 16,
17, 18, 20, 21, 23, 24. **Feasible with more work:** 4, 7, 9, 12, 13, 14, 19,
22, 25, 26.

---

## 4. Ranked top 15 (build order)

Ranking is usefulness first, novelty second.

| Rank | Feature | Priority | Why first |
| :-: | :--- | :-: | :--- |
| 1 | `kain-authd` software flow + policy + audit | P1 | Every other security feature depends on one decision point. |
| 2 | Permission broker + timeline | P1 | Highest daily privacy value; portal is mature. |
| 3 | Private Space + App Lock | P1 | Clear user value; can reuse authd. |
| 4 | Lockdown mode | P1 | One action for a bad situation. |
| 5 | Per-app network control + VPN kill switch | P1 | Kernel-enforced; no new hardware. |
| 6 | Tracker blocking + private DNS | P1 | Local and measurable. |
| 7 | Clipboard guard + camera/mic indicators | P1 | Visible trust signals. |
| 8 | Universal search | P1 | Daily productivity. |
| 9 | Battery/thermal brain | P1 | Answers a top complaint. |
| 10 | Focus modes + notification digest | P1 | Attention, offline rules. |
| 11 | Accessibility (Orca, captions, magnifier) | P1 | Required, not optional. |
| 12 | Pulse health view | P1 (unique) | Makes system state legible. |
| 13 | TPM2 + LUKS2 with PIN | P1 | Real disk protection on the laptop. |
| 14 | Passkeys + security keys | P1 | Phishing resistance. |
| 15 | Time Machine + Black Box | P2 | Recovery and diagnosis. |

Deferred because they need hardware or a second device: face unlock (IR camera),
Find My Device, Continuum, KAIN Vitals.

---

## 5. Honest limits of this research

- Vendor pages describe intent. Only a test on the exact device proves support.
- The Lenovo PSREF result is model-specific. Your unit may differ; `lsusb` at
  first boot is the authority.
- No physical phone, tablet or fingerprint reader was available. All hardware
  claims for those remain **UNVERIFIED**.
- Prices, availability and firmware blobs change. Re-check before purchase.

---

## 6. Sources (all read on 2026-12-13)

1. Lenovo PSREF, Yoga Pro 7 14IAH10, model 83KF003PKG (2025-11-11): <https://psref.lenovo.com/Detail/Yoga_Pro_7_14IAH10?M=83KF003PKG>
2. libfprint supported devices: <https://fprint.freedesktop.org/supported-devices>
3. ArchWiki, fprint (forks and PAM notes): <https://wiki.archlinux.org/title/Fprint>
4. Community fingerprint driver hub: <https://github.com/jedbillyb/linux-fingerprint-drivers>
5. Laptop-model fingerprint index: <https://fprint.jedbillyb.com/docs/laptops>
6. fprintd/libfprint status matrix (2026-06-02): <https://www.bigiron.cc/guides/fingerprint-reader-on-linux-the-fprintd-libfprint-status-matrix>
7. Apple, About Lockdown Mode (2026-09-14): <https://support.apple.com/en-us/105120>
8. Apple, About Stolen Device Protection (2026-12-01): <https://support.apple.com/en-us/120340>
9. Apple, Privacy features: <https://www.apple.com/privacy/features/>
10. AOSP, Private Space: <https://source.android.com/docs/security/features/private-space>
11. Android Developers, Android 17 is here (2026-06-16): <https://developer.android.com/blog/posts/android-17-is-here>
12. Android, 2026 security paper: <https://services.google.com/fh/files/misc/2026_android_security_paper.pdf>
13. Android, secure lock features (2026-09-21): <https://www.android.com/articles/protect-your-device-with-secure-lock>
14. GrapheneOS, Features: <https://grapheneos.org/features>
15. FSFE, GrapheneOS review (2026-10-16): <https://fsfe.org/activities/android/grapheneos.html>
16. Huawei, HarmonyOS NEXT security whitepaper (2025-04-10): <https://consumer.huawei.com/content/dam/huawei-cbg-site/cn/mkt/privacy/privary-new/250610/down/HarmonyOS%20NEXT%E5%AE%89%E5%85%A8%E6%8A%80%E6%9C%AF%E7%99%BD%E7%9A%AE%E4%B9%A6.pdf>
17. Huawei, HarmonyOS 7 (2026-11-24): <https://consumer.huawei.com/cn/harmonyos-7/>
18. Ubuntu Touch: <https://www.ubuntu-touch.io/>
19. UBports supported devices: <https://ubports.com/reference-devices-1>
20. postmarketOS v26.06 (2026-06-21): <https://postmarketos.org/blog/2026/06/21/v26.06-release>
21. postmarketOS/Nura overview (2026-10-15): <https://altphones.com/postmarketos>
22. Tails, How Tails works: <https://tails.net/about/index.en.html>
23. Qubes OS, Security design goals: <https://www.qubes-os.org/security/goals/>
24. Microsoft/Windows complaints: <https://www.xda-developers.com/making-windows-11-usable-is-the-whole-problem> (2026-03-27), <https://arstechnica.com/gadgets/2023/08/windows-11-has-made-the-clean-windows-install-an-oxymoron> (2023-08-21)
