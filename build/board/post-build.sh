#!/usr/bin/env bash
# KAIN_OS Buildroot post-build hook: stages kain-init, C daemons, service units, and login config.
set -euo pipefail

TARGET_DIR="$1"
KAIN_ROOT="${KAIN_OS_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"

echo "[KAIN POST-BUILD] Staging KAIN_OS binaries into $TARGET_DIR (from $KAIN_ROOT)..."

install -d "$TARGET_DIR/sbin" "$TARGET_DIR/usr/bin" "$TARGET_DIR/etc/kain/services" "$TARGET_DIR/run/user/1000"

# Preserve busybox init as fallback and install kain-init as primary PID 1
if [ -f "$KAIN_ROOT/services/init/target/x86_64-unknown-linux-musl/release/kain-init" ]; then
    install -m 0755 "$KAIN_ROOT/services/init/target/x86_64-unknown-linux-musl/release/kain-init" \
        "$TARGET_DIR/sbin/kain-init"
    if [ -e "$TARGET_DIR/sbin/init" ] && [ ! -e "$TARGET_DIR/sbin/init.busybox" ]; then
        mv "$TARGET_DIR/sbin/init" "$TARGET_DIR/sbin/init.busybox" || true
    fi
    ln -sf /sbin/kain-init "$TARGET_DIR/sbin/init"
fi

# Install C daemons, compositor, and Wayland shell
for bin_path in \
    "$KAIN_ROOT/services/power/kain-power" \
    "$KAIN_ROOT/services/networking/kain-network" \
    "$KAIN_ROOT/services/notifications/kain-notifications" \
    "$KAIN_ROOT/compositor/kain-compositor" \
    "$KAIN_ROOT/shell/wayland/kain-shell"
do
    if [ -f "$bin_path" ]; then
        install -m 0755 "$bin_path" "$TARGET_DIR/usr/bin/$(basename "$bin_path")"
    fi
done

# Stage unit TOML files (tty1 runs compositor when installed, otherwise getty-tty1)
rm -f "$TARGET_DIR/etc/kain/services/"*.toml
for unit in kain-power.toml kain-network.toml kain-notifications.toml kain-getty-ttyS0.toml; do
    if [ -f "$KAIN_ROOT/services/init/units/$unit" ]; then
        install -m 0644 "$KAIN_ROOT/services/init/units/$unit" "$TARGET_DIR/etc/kain/services/$unit"
    fi
done
if [ -x "$TARGET_DIR/usr/bin/kain-compositor" ] && [ -f "$KAIN_ROOT/services/init/units/kain-compositor.toml" ]; then
    install -m 0644 "$KAIN_ROOT/services/init/units/kain-compositor.toml" "$TARGET_DIR/etc/kain/services/kain-compositor.toml"
elif [ -f "$KAIN_ROOT/services/init/units/kain-getty-tty1.toml" ]; then
    install -m 0644 "$KAIN_ROOT/services/init/units/kain-getty-tty1.toml" "$TARGET_DIR/etc/kain/services/kain-getty-tty1.toml"
fi

# Ensure hostname & issue exist
echo "kain-os" > "$TARGET_DIR/etc/hostname"
cat > "$TARGET_DIR/etc/issue" <<'EOF'
========================================
  KAIN_OS v0.1 (Linux 6.6 LTS x86_64)
  Init: kain-init (PID 1)
========================================
EOF
