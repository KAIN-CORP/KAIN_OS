# KAIN_OS Device Detection (`docs/DEVICE_DETECTION.md`)

`services/hardware/kain_device_detect.py`. Detects device class at every boot
and on hardware change; <1 s target (scoring is sub-ms; first real probe can
exceed 1 s on Windows due to WMI — see KNOWN_LIMITS); deterministic; logged;
safe fallback; manual override; re-detect; **simulator**.

## Signals
screen physical size (inches from px + DPI), resolution, DPI/scale, aspect,
refresh, notch/rounded, hinge/foldable, touchscreen `touch_points`, stylus,
keyboard, touchpad, mouse, gamepad, remote, cellular modem/SIM, NFC, GPS,
sensors, battery, lid sensor, CPU arch, RAM, VM vs hardware. Sourced from
`kain_hardware_probe.probe_all_hardware()`; failures are caught.

## Scoring (weights in `WEIGHTS`)
Weighted sum per profile `PHONE / TABLET / LAPTOP / WATCH / TV`. Examples:
- cellular modem + touch + diagonal <7" + no keyboard → **PHONE**
- touch + 7–13" + no keyboard → **TABLET**
- keyboard + pointer + lid + ≥13" or non-touch → **LAPTOP**
- explicit form `WATCH` or tiny square touch → **WATCH**
- explicit `TV` form or huge non-touch + no keyboard → **TV**

Ties / low confidence (`confidence < 0.15`): keep best, `reason=low_confidence`
(shell can ask once at first boot, remember, allow override). Probe failure →
`LAPTOP` + `safe_mode=true`. Safe mode + recovery from `KainBootManager`.

## Live switching (modeled; verify on hardware)
tablet + keyboard dock → Laptop; tablet − keyboard → Tablet; phone + external
monitor → desktop mode; foldable open/close → phone/tablet; hinge flip →
tablet/laptop; open apps preserved; animated transition. Simulator entries:
`tablet_kb`, `convertible`, `foldable`, `phone`, `tablet`, `laptop`, `watch`,
`tv`, `vm`, `headless`.

## Simulator
`detect_simulated(name)` / `SIMULATED_DEVICES`. `manual_override="PHONE"` etc.
Persisted result `services/init/device_profile.json` (`load_persisted()`).

## Status per profile (see OS_REQUIREMENTS_MATRIX.md)
Real detection on this Windows Lenovo = `LAPTOP`. Phone/Tablet/Watch/TV =
**SIMULATED** here (no such hardware). **Not visually verified.**
