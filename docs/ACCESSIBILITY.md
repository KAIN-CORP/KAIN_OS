# KAIN_OS — Accessibility
**Version:** 1.0-aurora | **Status:** PLANNED (architecture designed, not implemented)
**Section:** 23 (assumed from v4 Addendum sections 22–26)

## Planned Accessibility Stack

| Feature | Technology | Status |
|---|---|---|
| Screen reader | espeak-ng + AT-SPI2 bus | PLANNED |
| Braille display | libbraille / BrlAPI | PLANNED |
| Switch access | evdev switch event mapping | PLANNED |
| High contrast mode | Obsidian token override (`high_contrast.json`) | PLANNED |
| Dynamic font scaling (100–300%) | Wayland fractional scaling + app reflow | PARTIAL |
| Color blind modes | Daltonism shader in compositor | PLANNED |
| Hearing aid (ASHA / HAP) | BlueZ ASHA profile | PLANNED |
| Closed captions | GStreamer closed caption pipeline | PLANNED |
| Motor: sticky keys / slow keys | libinput filter layer | PLANNED |
| Eye tracking | evdev gaze device interface | PLANNED |
| Magnification | Compositor zoom overlay | PLANNED |
| Minimum touch target | 48×48dp enforced in Obsidian token set | PARTIAL (design token set) |

## Design Principles
- All accessibility features enabled without an account or any cloud service
- Screen reader works in live mode, installer, and first-boot setup
- Font scale preference persists on the PERSIST partition
- All UI components in the Obsidian system expose AT-SPI2 accessibility roles

> [!NOTE]
> Status: PLANNED. The Obsidian v3 design token system reserves `a11y_*` tokens.
> Real implementation requires AT-SPI2 integration with the Wayland compositor.
