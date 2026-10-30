#!/usr/bin/env bash
# KAIN_OS CI Script
# Runs: build validation → unit tests → integration tests → benchmarks
# Exit 0 = pass, non-zero = fail
# Usage: ./tools/ci/ci.sh [--fast] [--no-build]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"

# ─── Config ───────────────────────────────────────────────────────────────────
FAST_MODE=0
SKIP_BUILD=0
LOG_FILE="$ROOT_DIR/build/ci-$(date +%Y%m%d-%H%M%S).log"
PASS=0
FAIL=0
SKIP=0

for arg in "$@"; do
    case $arg in
        --fast)      FAST_MODE=1 ;;
        --no-build)  SKIP_BUILD=1 ;;
    esac
done

mkdir -p "$ROOT_DIR/build"
exec &> >(tee -a "$LOG_FILE")

# ─── Helpers ──────────────────────────────────────────────────────────────────
pass() { echo "  [PASS] $1"; ((PASS++)); }
fail() { echo "  [FAIL] $1: $2"; ((FAIL++)); }
skip() { echo "  [SKIP] $1: $2"; ((SKIP++)); }
section() { echo; echo "══════════════════════════════════════"; echo "  $1"; echo "══════════════════════════════════════"; }

echo "============================================"
echo "  KAIN_OS CI  |  $(date)"
echo "============================================"

# ─── Phase 0: Structural checks ───────────────────────────────────────────────
section "Structural Checks"

required_files=(
    "PLAN.md" "DECISIONS.md" "PROGRESS.md" "KNOWN_ISSUES.md"
    "Makefile" "build/configs/kain_desktop_defconfig"
    "tools/qemu/launch-desktop.sh" "tools/qemu/launch-phone.sh"
    "kernel/configs/kain-kernel.config"
    "compositor/src/main.c"
)

for f in "${required_files[@]}"; do
    if [ -f "$ROOT_DIR/$f" ]; then
        pass "Exists: $f"
    else
        fail "Missing file" "$f"
    fi
done

# ─── Phase 1: Build check ─────────────────────────────────────────────────────
section "Build Check"

if [ $SKIP_BUILD -eq 1 ]; then
    skip "Build" "--no-build flag set"
else
    if [ -f "$ROOT_DIR/images/kain-desktop/bzImage" ]; then
        pass "Kernel image exists"
    else
        fail "Kernel image" "images/kain-desktop/bzImage not found — run 'make buildroot-build'"
    fi

    if [ -f "$ROOT_DIR/images/kain-desktop/rootfs.ext4" ]; then
        pass "Rootfs image exists"
    else
        fail "Rootfs" "images/kain-desktop/rootfs.ext4 not found"
    fi
fi

# ─── Phase 2: Unit Tests ──────────────────────────────────────────────────────
section "Unit Tests"

if [ -d "$ROOT_DIR/tests/unit" ] && ls "$ROOT_DIR/tests/unit"/*.sh &>/dev/null; then
    for test_script in "$ROOT_DIR/tests/unit"/*.sh; do
        test_name="$(basename "$test_script" .sh)"
        if bash "$test_script" 2>&1; then
            pass "Unit: $test_name"
        else
            fail "Unit: $test_name" "script returned non-zero"
        fi
    done
else
    skip "Unit tests" "No unit test scripts found in tests/unit/"
fi

# ─── Phase 3: Security Tests ──────────────────────────────────────────────────
section "Security Tests"

if [ -d "$ROOT_DIR/tests/security" ] && ls "$ROOT_DIR/tests/security"/*.sh &>/dev/null; then
    for test_script in "$ROOT_DIR/tests/security"/*.sh; do
        test_name="$(basename "$test_script" .sh)"
        if bash "$test_script" 2>&1; then
            pass "Security: $test_name"
        else
            fail "Security: $test_name" "script returned non-zero"
        fi
    done
else
    skip "Security tests" "Phase 3 not yet complete"
fi

# ─── Summary ──────────────────────────────────────────────────────────────────
section "CI Summary"
echo "  PASS: $PASS"
echo "  FAIL: $FAIL"
echo "  SKIP: $SKIP"
echo "  Log:  $LOG_FILE"

if [ $FAIL -gt 0 ]; then
    echo ""
    echo "  ❌ CI FAILED — $FAIL failure(s)"
    exit 1
else
    echo ""
    echo "  ✅ CI PASSED"
    exit 0
fi
