# Decisions

## 2026-12-21 · Mobile boot

Use separate microSD images for the original Allwinner A64 PinePhone 1.2 and PineTab. They can share an ARM64 kernel but need different SPL firmware, device trees and panels. Keep QEMU virt separate. Boot by partition identifier so Linux does not depend on MMC numbering. Build regular files only and keep the internal eMMC out of the installation workflow. Never infer physical compatibility from QEMU. This targets the explicit mobile request while failed baseline checks remain open.

## 2026-12-21 · Panel variants

The default Linux pinetab device tree identifies a development sample. The Early Adopter uses a different DSI panel. Build both separately with the matching driver. Keep controller mmc2 disabled in Linux and select the root by PARTUUID. The board loaders remain untested.

## 2026-12-21 · Launcher and authentication

Only the primary profile can unlock the shell. The daemon uses newline-delimited JSON and keeps its socket open. Read a single bounded message, check the nested authentication result, and keep the request off the UI thread. Remove the test PIN option. Hide the manual lock action when the service socket is absent to avoid an unrecoverable prompt. An external lock request still locks. Use existing ARM64 roots plus a freshly compiled multicall executable. Preserve earlier image files for comparison. Do not use them for new tests.


## 22 December 2026 · M0 retest

Use kain-main per Part A, which supersedes the embedded finish-kain instruction. Keep Git identity scoped to project commits. Use isolated archives for host tests because concurrent edits appeared during inventory. Archive tests exclude compiled prerequisites and pending edits. Treat existing ARM and x86 media as separate baselines.

23 December · Use the same required Unix login policy on every console. Serial device names do not establish a trusted user. Validate the policy and shadow fields before packaging and test the guest challenge separately. Keep authentication probes separate from debug-shell diagnostics.
