# Track: Kernel & HAL

**Track Owner:** Senior Systems & Kernel Architect  
**Status:** Active  
**License:** Linux GPLv2 (Kernel) / Apache-2.0 (HAL abstractions)  

## Scope & Deliverables
- Mainline Linux 6.6+ LTS configuration with `PREEMPT_RT`, EEVDF scheduler tuning, cgroups v2, and zram.
- Hardened kernel security options: lockdown, KASLR, Landlock, Seccomp-BPF.
- Hardware Abstraction Layer (HAL) defining uniform C ABI interfaces for display, input, audio, power, modem, sensors, and GPU.
- Hardware target device tree configurations for x86_64, Raspberry Pi 4/5, PinePhone, and Zephyr RTOS watch profiles.
- Mock HAL drivers for QEMU emulation ensuring 100% testability on synthetic virtual hardware.

## Interfaces Provided
- `interfaces/hal/display.h`: Mode setting, buffer flipping, adaptive sync (60/120Hz).
- `interfaces/hal/input.h`: Evdev multi-touch, keyboard scancodes, gestures.
- `interfaces/hal/sensors.h`: Accelerometer, gyroscope, ambient light, biometric PPG heart-rate mock.
- `interfaces/hal/power.h`: CPU scaling governor, thermal zones, battery status.
- `interfaces/hal/modem.h`: Cellular modem AT command multiplexer and SIM state mock.
