# KAIN_OS Device Support & Hardware Tiers

KAIN_OS follows a tiered hardware support model inspired by Android's partner program,
but fully open-source and community-maintainable.

## Tier Definitions

| Tier | Description | Requirement |
| :--- | :--- | :--- |
| **Tier 1 — Fully Supported** | First-party tested, all features verified | Automated CI images, weekly regression runs |
| **Tier 2 — Community Supported** | Boots and runs core features, community maintained | At least one successful boot report |
| **Tier 3 — Partial / Experimental** | May boot with hacks, limited functionality | Community interest, no official support |

---

## Tier 1 — Fully Supported Targets

### Desktop & Laptop (x86_64)

| Device Class | Architecture | Kernel | GPU | Status | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Standard UEFI PC (Generic) | x86_64 | Linux 6.6 PREEMPT_RT | virtio-gpu / Mesa | ✅ IMPLEMENTED (SIMULATED in QEMU) | Reference target |
| Laptop (Generic Ultrabook) | x86_64 | Linux 6.6 PREEMPT_RT | Intel i915 / AMD AMDGPU | ✅ IMPLEMENTED (SIMULATED in QEMU) | Power daemon tested |

### Single Board Computers (AArch64)

| Device | SoC | Architecture | Kernel | Status | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Raspberry Pi 4 Model B | BCM2711 (Cortex-A72) | AArch64 | Linux 6.6 | ✅ IMPLEMENTED (image generated, needs RPi HW) | 4GB+ recommended |
| Raspberry Pi 5 | BCM2712 (Cortex-A76) | AArch64 | Linux 6.6 | ✅ IMPLEMENTED (image generated, needs RPi HW) | PCIe 2.0 for NVMe |

### Open Mobile Platforms

| Device | SoC | Architecture | Kernel | Status | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| PinePhone Pro | RK3399S (Cortex-A72/A53) | AArch64 | Linux 6.6 | ✅ TIER 1 (image generated, needs HW validation) | Open modem firmware |
| PinePhone (Original) | Allwinner A64 | AArch64 | Linux 5.15 | ✅ TIER 1 (image generated) | Allwinner open driver |

---

## Tier 2 — Community Supported

| Device | Architecture | Expected Issues | Contact |
| :--- | :--- | :--- | :--- |
| Framework Laptop 13 / 16 | x86_64 | Fingerprint reader needs libfprint integration | Community |
| Librem 5 | i.MX 8M (AArch64) | Cellular modem firmware open | Community |
| OnePlus 6/6T | Snapdragon 845 | Requires Halium adaptation layer | Community |
| Fairphone 4/5 | Snapdragon 750G | Partial mainline kernel support | Community |

---

## Tier 3 — Experimental

| Device | Architecture | Status |
| :--- | :--- | :--- |
| Android x86_64 VM | x86_64 | Boots in QEMU, graphics in progress |
| Apple M1 (Asahi) | AArch64 | Needs Asahi Linux kernel patches |

---

## Smartwatch — Zephyr RTOS Tier

| Platform | MCU | RTOS | Status |
| :--- | :--- | :--- | :--- |
| Generic Round LCD (nRF5340) | ARM Cortex-M33 | Zephyr 3.6 | ✅ SIMULATED (LVGL emulation in QEMU) |
| PineTime | nRF52832 | Zephyr 3.6 | PLANNED (community hardware) |

---

> **Status labels:** `IMPLEMENTED` = built and tested in emulation; `SIMULATED` = emulation only; `PLANNED` = design complete, not built; `NEEDS REAL HARDWARE TESTING` = requires physical device verification.
