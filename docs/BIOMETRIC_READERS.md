# Fingerprint readers and IR face unlock — research only

Status: **research, 2026-12-13**. Nothing here was bought, plugged in, or
enabled in the image. The target Lenovo 83KF has **no fingerprint reader**
(Lenovo PSREF for `83KF003PKG`), so all hardware paths are `UNVERIFIED`.

## Three USB readers that libfprint lists

Check the exact USB ID with `lsusb` before buying: vendors change internals
without changing the product name.

| Reader | Why it is on this list | Source and date |
| --- | --- | --- |
| **HID DigitalPersona 4500** (U.are.U 4500) | Long-standing `uru4000` driver; optical USB reader sold through HID's business store. IDs in the driver: `05ba:000a` (U.are.U 4000B) and the `045e:00bb/00bc/00bd/00ca` family. | libfprint supported-devices list (accessed 2026-12-13); `libfprint/drivers/uru4000.c`; HID product page (accessed 2026-12-13) |
| **SecuGen Hamster Pro 20** | Named as one of the few standalone USB readers on the libfprint list; sold to integrators rather than retail. | M. Vysny, "USB fingerprint readers on Linux", 2026-10-28; libfprint supported-devices list (accessed 2026-12-13) |
| **Microarray MAFP `3274:8012`** (sold as an external "Windows Hello" USB dongle, e.g. one FeinTech FPS00200 revision) | Supported by the new `mafpmoc` driver, merged 2026-06-18 and released in libfprint 1.94.100 (2026-07-26). Requires a distribution that ships that version or newer. | Launchpad bug #2170183, 2026-10-08; upstream commit `7cf358d4`; libfprint 1.94.100 release notes |

Also listed but not recommended as first choice: **NextBiometrics NB-1010-U /
NB-2020-U** (integrator channel, per the same 2026-10-28 survey).

What this means for KAIN OS: if a reader is added later, the supported path is
`libfprint` + `fprintd`, with a PAM module calling `fprintd`, not our virtual
reader. Buildroot 2024.02.5 in this tree has **no `fprintd` or `libfprint`
package**, so the QEMU proof uses the clearly labeled virtual reader only.

## IR camera for optional face unlock

Requirements if this is ever offered (it is **off by default** and warned as
weaker than PIN/fingerprint):

- A **UVC camera exposed through V4L2** with a separate IR stream and an IR
  emitter. A combo module usually shows two `uvcvideo` devices.
- Intel IPU6 / MIPI CSI cameras need a proprietary HAL and are not supported by
  Howdy today; check `dmesg | grep -i ipu6`.
- The emitter may need `linux-enable-ir-emitter` before frames are usable.
- Howdy uses a generic dlib visible-light face model on grayscale IR frames.
  It has **no liveness or depth check**; upstream says it is not as secure as a
  password and must not be the only method.

Sources: Howdy README (accessed 2026-12-13, "DO NOT USE HOWDY AS THE SOLE
AUTHENTICATION METHOD"); ArchWiki Howdy (accessed 2026-12-13); caffentrager
howdy-ir-camera-linux-guide (accessed 2026-12-13); Microsoft camera privacy
docs, 2024-12-18 (RGB+IR and anti-spoofing).

Rules for KAIN OS: face unlock may unlock the session only, never the LUKS
disk, never `sudo`, never a permission approval. It stays off until a user
enables it and sees the warning.
