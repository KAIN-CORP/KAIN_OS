# Decisions

## 2026-12-21 · Mobile boot

Use separate microSD images for the original Allwinner A64 PinePhone 1.2 and PineTab. They can share an ARM64 kernel but need different SPL firmware, device trees and panels. Keep QEMU virt separate. Boot by partition identifier so Linux does not depend on MMC numbering. Build regular files only and keep the internal eMMC out of the installation workflow. Never infer physical compatibility from QEMU. This targets the explicit mobile request while failed baseline checks remain open.

## 2026-12-21 · Panel variants

The default Linux pinetab device tree identifies a development sample. The Early Adopter uses a different DSI panel. Build both separately with the matching driver. Keep controller mmc2 disabled in Linux and select the root by PARTUUID. The board loaders remain untested.
