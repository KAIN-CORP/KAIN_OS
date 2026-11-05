# KAIN_OS Porting Guide

This guide documents how to bring KAIN_OS to a new hardware target. Following these steps produces a Tier 1–quality port.

## 1. Prerequisites

- Linux 6.x or higher mainline kernel with device tree support, **or** existing vendor kernel with patches backported.
- Working bootloader: U-Boot or GRUB2 with UEFI support.
- At minimum: display (DRM/KMS), storage (eMMC / NVMe / SD), and network (Wi-Fi or Ethernet).
- Open-source or openly licensed firmware for all required peripherals.

## 2. Port Checklist (Tier 1 Acceptance Criteria)

### Kernel & Boot
- [ ] Linux 6.x boots to userspace with open DTB
- [ ] dm-verity rootfs hash tree verified on boot (or equivalent Zephyr MCUboot on RTOS targets)
- [ ] A/B slot metadata stored in persistent partition (`/dev/kain-slot-metadata`)
- [ ] Secure Boot chain: UEFI MOK enrollment **or** U-Boot verified FIT image

### Display & Compositor
- [ ] DRM/KMS panel driver (or Zephyr display driver for watch targets)
- [ ] Mesa 3D (virgl or native GPU driver) for hardware-accelerated Wayland compositor
- [ ] 60 Hz minimum refresh rate; 120 Hz if panel supports it
- [ ] kain-compositor starts on Wayland display `/run/wayland-0`

### Storage & Security
- [ ] LUKS2 partition for `/data/user` and `/data/apps`
- [ ] Landlock LSM enabled in kernel config (`CONFIG_SECURITY_LANDLOCK=y`)
- [ ] Seccomp-BPF enabled (`CONFIG_SECCOMP_FILTER=y`)

### Networking
- [ ] Wi-Fi: iwd or NetworkManager with WPA3 SAE support
- [ ] Bluetooth: BlueZ 5.x or Zephyr BT host stack

### Audio (if applicable)
- [ ] PipeWire 0.3.x with wireplumber session manager
- [ ] ALSA UCM2 profile for the target's codec

### Power Management
- [ ] kain-power daemon reads `/sys/class/power_supply` for battery state
- [ ] Suspend/resume without data corruption

## 3. BSP Repository Layout

```
bsp/<target-codename>/
├── kernel/
│   ├── config          # defconfig fragment
│   ├── patches/        # Out-of-tree patches
│   └── dts/            # Device tree overlays
├── firmware/           # Wireless / GPU firmware blobs (license must be declared)
├── boot/
│   ├── grub.cfg        # or u-boot.env
│   └── signed/         # Pre-signed bootloader artifacts
├── BOARD.md            # Board-specific notes & known issues
└── CI.yml              # GitHub Actions / CI pipeline definition
```

## 4. Running in QEMU First

Before flashing hardware, validate with QEMU virtio targets:

```bash
# Desktop profile
python tools/qemu/kain_emu_harness.py --profile desktop

# Phone profile  
python tools/qemu/kain_emu_harness.py --profile phone

# Watch profile
python tools/qemu/kain_emu_harness.py --profile watch
```

All 6 form-factor profiles must generate valid evidence screenshots before proceeding to hardware.

## 5. PinePhone Port Reference (Tier 1 Example)

The PinePhone (Allwinner A64) is KAIN_OS's first open mobile Tier 1 target.

```
SoC:          Allwinner A64 (4× ARM Cortex-A53 @ 1.152 GHz)
RAM:          3 GB LPDDR3
Storage:      16 GB eMMC + microSD
Display:      5.99" 1440×720 IPS (panel driver: panel-simple)
GPU:          Mali-400 MP2 (Lima open-source driver in Mesa)
Modem:        Quectel EG25-G (open firmware: ModemManager + ofono)
Wi-Fi / BT:   Realtek RTL8723CS (rtl8723cs driver)
```

Kernel defconfig: `arch/arm64/configs/kain_pinephone_defconfig`

Known limitations:
- Camera (OV5640) requires a downstream patch not yet merged in mainline — SIMULATED.
- Hardware video decode (CEDRUS) needs firmware blob — PARTIAL.
- GPS (u-blox UBX-M8030) works with open protocol — IMPLEMENTED.

## 6. Submitting a New Port

1. Open an issue in the KAIN_OS hardware tracker with the board codename.
2. Submit BSP under `bsp/<codename>/` with BOARD.md documenting passing/failing features.
3. Add CI job to build and produce evidence screenshots automatically.
4. Once all Tier 1 checklist items pass in CI, the port graduates to Tier 1 status.
