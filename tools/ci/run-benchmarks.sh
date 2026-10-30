#!/usr/bin/env bash
# KAIN_OS — Benchmark Runner
# Runs all benchmark tests and appends results to BENCHMARKS.md
# Usage: ./tools/ci/run-benchmarks.sh

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

echo "[BENCH] Running KAIN_OS benchmarks..."

if [ -d "$ROOT_DIR/tests/benchmark" ]; then
    for script in "$ROOT_DIR/tests/benchmark"/*.sh; do
        [ -f "$script" ] || continue
        name="$(basename "$script" .sh)"
        echo "[BENCH] Running: $name"
        bash "$script" | tee "/tmp/bench-${name}.txt"
    done
else
    echo "[BENCH] No benchmark scripts found. (Phase 8 not yet complete)"
fi

echo "[BENCH] Done."
