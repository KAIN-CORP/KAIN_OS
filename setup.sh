#!/usr/bin/env bash
# =====================================================================
# KAIN_OS Universal OS Override & Auto-Boot Setup Launcher
# Apache-2.0 | KAIN_OS Project
# =====================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==================================================================="
echo "            KAIN_OS UNIVERSAL OS OVERRIDE PROTOCOL"
echo "  Automated Boot Override for Laptop, Desktop, Tablet, and Phone"
echo "==================================================================="
echo ""

if ! command -v python3 &> /dev/null; then
    if ! command -v python &> /dev/null; then
        echo "[ERROR] Python 3 is required to run the OS Override Setup."
        exit 1
    else
        PY_CMD="python"
    fi
else
    PY_CMD="python3"
fi

"$PY_CMD" "$SCRIPT_DIR/tools/override/kain_override_protocol.py" "$@"
