# KAIN_OS Adaptive Device Detection (`docs/DEVICE_DETECTION.md`)

## 1. Weighted Scoring Pipeline (`services/hardware/device_detector.py`)

At boot and on hardware hot-plug events, `DeviceDetector.detect_and_score(signals)` evaluates:
- **Display**: diagonal inches (`diagonal_in`), resolution, touch support (`has_touch`), stylus (`has_stylus`), external display count.
- **Input**: physical keyboard (`has_keyboard`), mouse/touchpad (`has_pointer`), remote/gamepad.
- **Connectivity & Sensors**: cellular modem (`has_cellular`), hinge/fold state (`hinge_mode`), vehicle CAN bus (`has_can_bus`), wrist sensors (`has_wrist_sensors`).

### Profile Scoring Rules
- **MOBILE**: `+50` if `has_cellular`, `+30` if `has_touch`, `+35` if `diagonal_in <= 7.0`, `-40` if `has_keyboard and not has_cellular`.
- **TABLET**: `+35` if `has_touch`, `+35` if `7.0 < diagonal_in <= 13.5`, `+20` if `has_stylus`, `-25` if `has_keyboard and not detachable_keyboard`.
- **LAPTOP**: `+40` if `has_keyboard`, `+30` if `has_pointer`, `+25` if `diagonal_in >= 11.0`, `+20` if `external_displays > 0 and has_cellular` (DeX-style desktop dock).
- **WATCH**: `+70` if `diagonal_in <= 2.5 and has_wrist_sensors`.
- **TV**: `+70` if `diagonal_in >= 32.0 and not has_touch and not has_keyboard`.
- **AUTO**: `+80` if `has_can_bus`.

If confidence margin `< 15`, `needs_user_choice = True` so first-boot can confirm and persist the user's choice.
