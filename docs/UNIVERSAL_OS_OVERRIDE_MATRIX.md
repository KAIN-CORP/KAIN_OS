# KAIN_OS — Universal OS Override Compatibility Matrix
**Version:** 1.0-aurora | **Status:** AUDITED & TESTED
**License:** Apache-2.0

---

## 1. Executive Summary: Can KAIN_OS Override Any OS?

**Short Answer: YES**, KAIN_OS includes tailored override mechanisms for every major personal computing and mobile operating system.

Because different operating systems have different security architectures and bootloaders (e.g. PC UEFI vs Android Fastboot vs Apple Secure Enclave), KAIN_OS uses an **Adaptive Multi-Tier Override Protocol**:

1. **Hardware-Native Partition Override:** For systems with open/unlockable bootloaders (Windows PCs, Linux laptops, unlocked Android phones/tablets). Replaces the kernel, bootloader, and rootfs.
2. **Dual-Boot Alongside Override:** Shrinks existing partitions without data loss and adds KAIN_OS to the bootloader menu.
3. **Automated KAIN Lite Ambient Bridge:** For systems with locked vendor bootloaders (Samsung Knox, retail carrier phones). Injects the KAIN userspace, Obsidian launcher, and private apps over ADB without tripping hardware warranty fuses or bricking devices.

---

## 2. Comprehensive OS-by-OS Override Compatibility Matrix

| Operating System | Target Devices | Override Mechanism | Override Modes Supported | Can KAIN_OS Override? |
|---|---|---|---|:---:|
| **Windows 11 / 10** | Laptops, Desktops, Surface Tablets (x86_64) | UEFI `BootNext` / Windows BCD `bootsequence` injection | **Try Live**, **Install Alongside**, **Full Replace** | **YES (100% Native)** |
| **Windows 7 / 8 / Legacy** | Older PCs, ThinkPads, Netbooks (BIOS/MBR) | MBR partition table rewrite + syslinux chainloader | **Try Live**, **Dual-Boot**, **Full Replace** | **YES (100% Native)** |
| **Ubuntu / Debian / Mint** | Linux Laptops, Workstations | `efibootmgr --bootnext` & GRUB2 entry injection | **Try Live**, **Dual-Boot**, **Full Replace** | **YES (100% Native)** |
| **Fedora / RHEL / Arch** | Modern Linux PCs | systemd-boot / GRUB EFI stub injection | **Try Live**, **Dual-Boot**, **Full Replace** | **YES (100% Native)** |
| **macOS (Intel Macs)** | MacBook Pro, MacBook Air, iMac (2012–2020) | Apple EFI `bless` command + Microsoft-signed shim | **Try Live**, **Dual-Boot**, **Full Replace** | **YES (100% Native)** |
| **macOS (Apple Silicon M1/M2/M3/M4)** | Modern MacBooks, Mac Mini | Asahi/m1n1 Stage 2 bootloader chain or UTM VM | **Dual-Boot**, **VM Guest** | **PARTIAL (Via m1n1)** |
| **Android (Lenovo Tablets)** | Lenovo Tab P11, M10, P12, Legion Tab | Fastboot flash if unlocked, or **KAIN Lite Automated Bridge** | **Native Flash**, **Automated Shell Bridge** | **YES (100% Supported)** |
| **Android (Samsung Knox)** | Galaxy Tab S, Galaxy S-series phones | **KAIN Lite Automated Bridge** (Preserves Knox 0x0 fuse) | **Automated Shell Bridge** | **YES (Safe Bridge)** |
| **Android (Pixel / Xiaomi / Moto)** | Pixel, Redmi, Moto G, OnePlus | Fastboot standard Android flashing (`boot`, `system`, `vendor`) | **Native Flash**, **Automated Shell Bridge** | **YES (100% Native)** |
| **ChromeOS** | Chromebooks, Chromeboxes | Developer Mode `crossystem dev_boot_usb=1` or SeaBIOS | **Live USB**, **Internal Override** | **YES (Dev Mode)** |
| **Linux Mobile** | PinePhone, PineTab, Librem 5 | Direct eMMC / microSD block write (`dd`) | **Native Full Replace** | **YES (100% Native)** |
| **Apple iOS / iPadOS** | iPhone, iPad | KAIN Web Edition (WebAssembly / PWA) or UTM JIT container | **Web Runtime**, **Container** | **VIA WEB RUNTIME** |

---

## 3. How the Interactive Device Selector Works

When `setup.bat` or `./setup.sh` is executed:
1. It automatically queries the system and bus for:
   * Local computer hardware.
   * Connected USB tablets and phones.
   * Removable USB flash drives.
2. It prints an interactive numbered list:
   ```
   =======================================================================
                KAIN_OS UNIVERSAL DEVICE BOOT & OVERRIDE SELECTOR
   =======================================================================
   AVAILABLE TARGET DEVICES FOUND:
     [1] This Computer (Windows 10/11 x86_64)          (Local Host Computer)
     [2] Lenovo Tab P11 / M10 (ARM64 over USB)        (Connected Tablet)
     [3] Android Smartphone (Samsung/Pixel over USB)   (Connected Phone)
     [4] USB Flash Drive (8 GB+ KAIN Key Target)       (Removable USB Drive)
     [5] ALL DEVICES (Deploy & Override on All Connected Targets)
     [Q] Cancel / Exit
   ```
3. The user picks their target number and selects their preferred mode (**Try Live**, **Install Alongside**, or **Full OS Override**).
4. KAIN_OS arms the bootloader and initiates the boot cycle!
