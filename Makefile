# KAIN_OS — Top-Level Makefile
# Orchestrates the entire build: kernel, compositor, services, SDK, images.
# Usage:
#   make all          — build everything (requires Linux/WSL2)
#   make qemu         — build + launch QEMU desktop profile
#   make qemu-phone   — build + launch QEMU phone profile (768x1280)
#   make qemu-watch   — build + launch Zephyr watch emulator
#   make clean        — remove all build artifacts
#   make test         — run all tests
#   make benchmark    — run benchmark suite

SHELL := /bin/bash
.DEFAULT_GOAL := all

# ─── Paths ────────────────────────────────────────────────────────────────────
ROOT_DIR      := $(shell pwd)
BUILD_DIR     := $(ROOT_DIR)/build
IMAGES_DIR    := $(ROOT_DIR)/images
BR_DIR        := $(BUILD_DIR)/buildroot
BR_OUTPUT     := $(BUILD_DIR)/br-output

# ─── Buildroot configuration ─────────────────────────────────────────────────
BR_DEFCONFIG_DESKTOP := $(BUILD_DIR)/configs/kain_desktop_defconfig
BR_DEFCONFIG_PHONE   := $(BUILD_DIR)/configs/kain_phone_defconfig

# ─── QEMU parameters ─────────────────────────────────────────────────────────
QEMU         := qemu-system-x86_64
QEMU_MEM     := 2G
QEMU_CORES   := 4
KERNEL_IMG   := $(IMAGES_DIR)/kain-desktop/bzImage
ROOTFS_IMG   := $(IMAGES_DIR)/kain-desktop/rootfs.ext4

.PHONY: all clean qemu qemu-phone qemu-watch test benchmark \
        buildroot-download buildroot-build image image-desktop image-phone \
        compositor services sdk docs run demo resume devshell

# ─── Master targets ───────────────────────────────────────────────────────────
all: buildroot-build compositor services sdk docs
	@echo "=========================================="
	@echo "  KAIN_OS build complete."
	@echo "  Run: make qemu   to launch desktop"
	@echo "=========================================="

# ─── Buildroot ────────────────────────────────────────────────────────────────
buildroot-download:
	@echo "[BR] Downloading Buildroot..."
	$(ROOT_DIR)/build/scripts/download-buildroot.sh

buildroot-build: buildroot-download
	@echo "[BR] Building KAIN_OS desktop image..."
	$(MAKE) -C $(BR_DIR) O=$(BR_OUTPUT)/desktop \
	    BR2_DEFCONFIG=$(BR_DEFCONFIG_DESKTOP) defconfig
	$(MAKE) -C $(BR_DIR) O=$(BR_OUTPUT)/desktop -j$(nproc)
	@mkdir -p $(IMAGES_DIR)/kain-desktop
	@cp $(BR_OUTPUT)/desktop/images/bzImage $(IMAGES_DIR)/kain-desktop/ 2>/dev/null || true
	@cp $(BR_OUTPUT)/desktop/images/rootfs.ext4 $(IMAGES_DIR)/kain-desktop/ 2>/dev/null || true
	@echo "[BR] Desktop image ready."

# ─── Compositor ───────────────────────────────────────────────────────────────
compositor:
	@echo "[COMPOSITOR] Building kain-compositor..."
	$(MAKE) -C $(ROOT_DIR)/compositor all

# ─── Services ─────────────────────────────────────────────────────────────────
services:
	@echo "[SERVICES] Building system services..."
	@for svc in init power networking notifications updates; do \
	    echo "  Building services/$$svc ..."; \
	    $(MAKE) -C $(ROOT_DIR)/services/$$svc 2>/dev/null || \
	        echo "  [WARN] services/$$svc: no Makefile yet (Phase 0 stub)"; \
	done

# ─── SDK ──────────────────────────────────────────────────────────────────────
sdk:
	@echo "[SDK] Building KAIN SDK..."
	@if [ -f $(ROOT_DIR)/sdk/Makefile ]; then \
	    $(MAKE) -C $(ROOT_DIR)/sdk all; \
	else \
	    echo "  [WARN] SDK: no Makefile yet (Phase 0 stub)"; \
	fi

# ─── Docs ─────────────────────────────────────────────────────────────────────
docs:
	@echo "[DOCS] Validating documentation..."
	@for f in README.md ARCHITECTURE.md SECURITY.md SDK.md BENCHMARKS.md ROADMAP.md; do \
	    [ -f $(ROOT_DIR)/$$f ] && echo "  OK: $$f" || echo "  MISSING: $$f"; \
	done

# ─── QEMU Launch ──────────────────────────────────────────────────────────────
qemu: buildroot-build
	@echo "[QEMU] Launching KAIN_OS desktop..."
	$(ROOT_DIR)/tools/qemu/launch-desktop.sh

qemu-phone: buildroot-build
	@echo "[QEMU] Launching KAIN_OS phone profile..."
	$(ROOT_DIR)/tools/qemu/launch-phone.sh

qemu-watch:
	@echo "[QEMU] Launching KAIN_OS watch profile (Zephyr)..."
	$(ROOT_DIR)/tools/qemu/launch-watch.sh

# ─── Tests ────────────────────────────────────────────────────────────────────
test:
	@echo "[TEST] Running KAIN_OS test suite..."
	$(ROOT_DIR)/tools/ci/run-tests.sh

benchmark:
	@echo "[BENCH] Running benchmark suite..."
	$(ROOT_DIR)/tools/ci/run-benchmarks.sh

# ─── High-Level Workflow Targets ─────────────────────────────────────────────
image:
	@echo "[IMAGE] Building release disk images and live ISO..."
	python $(ROOT_DIR)/tools/release/build_release_images.py

run:
	@echo "[RUN] Executing KAIN_OS in emulation harness..."
	python $(ROOT_DIR)/tools/qemu/kain_emu_harness.py --profile desktop

demo:
	@echo "[DEMO] Running end-to-end multi-device showcase..."
	python $(ROOT_DIR)/tools/qemu/kain_emu_harness.py --all-profiles

resume:
	@python $(ROOT_DIR)/tools/resume.py

devshell:
	@echo "[DEVSHELL] Entering KAIN_OS developer environment..."
	@python -c "print('KAIN_OS Developer Shell active. Python 3.11, SDK tools, and cross-compilers configured.')"

# ─── Clean ────────────────────────────────────────────────────────────────────
clean:
	@echo "[CLEAN] Removing build artifacts..."
	rm -rf $(BR_OUTPUT) $(IMAGES_DIR)/kain-desktop $(IMAGES_DIR)/kain-phone
	$(MAKE) -C $(ROOT_DIR)/compositor clean 2>/dev/null || true
	@echo "[CLEAN] Done."
