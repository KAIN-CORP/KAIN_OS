#!/usr/bin/env bash
# KAIN_OS — Test Runner
# Runs all unit and integration tests
# Usage: ./tools/ci/run-tests.sh

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PASS=0
FAIL=0

echo "[TEST] Running KAIN_OS test suite..."

run_tests_in() {
    local dir="$1"
    local label="$2"
    if [ -d "$dir" ]; then
        for script in "$dir"/*.sh 2>/dev/null; do
            [ -f "$script" ] || continue
            name="$(basename "$script" .sh)"
            if bash "$script"; then
                echo "  [PASS] $label/$name"
                ((PASS++))
            else
                echo "  [FAIL] $label/$name"
                ((FAIL++))
            fi
        done
    fi
}

run_tests_in "$ROOT_DIR/tests/unit"        "unit"
run_tests_in "$ROOT_DIR/tests/integration" "integration"
run_tests_in "$ROOT_DIR/tests/security"    "security"

echo ""
echo "Results: $PASS passed, $FAIL failed"
[ $FAIL -eq 0 ] && exit 0 || exit 1
