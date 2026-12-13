#!/usr/bin/env bash
# KAIN_OS Buildroot post-build hook: stages kain-init, C daemons, service units, and login config.
set -euo pipefail

TARGET_DIR="$1"
KAIN_ROOT="${KAIN_OS_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
KAIN_ARCH="${KAIN_TARGET_ARCH:-x86_64}"
KAIN_VARIANT="${KAIN_PROFILE_VARIANT:-default}"

if [ "$KAIN_ARCH" = "aarch64" ]; then
    RUST_TARGET="${KAIN_RUST_TARGET:-aarch64-unknown-linux-gnu}"
    SERIAL_UNIT="kain-getty-ttyAMA0.toml"
    HOSTNAME_STR="kain-phone"
    ISSUE_ARCH="ARM64 Phone"
else
    RUST_TARGET="${KAIN_RUST_TARGET:-x86_64-unknown-linux-musl}"
    SERIAL_UNIT="kain-getty-ttyS0.toml"
    HOSTNAME_STR="kain-os"
    ISSUE_ARCH="x86_64"
fi

if [ "$KAIN_VARIANT" = "tablet" ]; then
    HOSTNAME_STR="kain-slate"
    ISSUE_ARCH="$KAIN_ARCH Tablet (Slate)"
elif [ "$KAIN_VARIANT" = "tv" ]; then
    HOSTNAME_STR="kain-tv"
    ISSUE_ARCH="$KAIN_ARCH TV (10-Foot)"
fi

echo "[KAIN POST-BUILD] Staging KAIN_OS ($KAIN_ARCH / $RUST_TARGET) binaries into $TARGET_DIR (from $KAIN_ROOT)..."

install -d "$TARGET_DIR/sbin" "$TARGET_DIR/usr/bin" "$TARGET_DIR/etc/kain/services" "$TARGET_DIR/run/user/1000" \
    "$TARGET_DIR/run/dbus" "$TARGET_DIR/var/lib/iwd" "$TARGET_DIR/etc/iwd" \
    "$TARGET_DIR/var/kain-update" "$TARGET_DIR/data/apps" "$TARGET_DIR/lib/firmware"

# Enable iwd built-in DHCP network configuration for standalone Wi-Fi bring-up
cat > "$TARGET_DIR/etc/iwd/main.conf" <<'EOF'
[General]
EnableNetworkConfiguration=true
EOF

# Stage extra upstream firmware (Lenovo 83KF BE200 / i915-xe / IBT / SOF) if fetched
if [ -n "${KAIN_FW_EXTRA_DIR:-}" ] && [ -d "${KAIN_FW_EXTRA_DIR}" ]; then
    echo "[KAIN POST-BUILD] Overlaying upstream firmware from ${KAIN_FW_EXTRA_DIR}..."
    cp -af "${KAIN_FW_EXTRA_DIR}/." "$TARGET_DIR/lib/firmware/"
fi

# Preserve busybox init as fallback and install kain-init as primary PID 1
if [ -f "$KAIN_ROOT/services/init/target/$RUST_TARGET/release/kain-init" ]; then
    install -m 0755 "$KAIN_ROOT/services/init/target/$RUST_TARGET/release/kain-init" \
        "$TARGET_DIR/sbin/kain-init"
    if [ -e "$TARGET_DIR/sbin/init" ] && [ ! -e "$TARGET_DIR/sbin/init.busybox" ]; then
        mv "$TARGET_DIR/sbin/init" "$TARGET_DIR/sbin/init.busybox" || true
    fi
    ln -sf /sbin/kain-init "$TARGET_DIR/sbin/init"
fi

if [ -f "$KAIN_ROOT/services/updates/target/$RUST_TARGET/release/kain-update" ]; then
    install -m 0755 "$KAIN_ROOT/services/updates/target/$RUST_TARGET/release/kain-update" \
        "$TARGET_DIR/usr/bin/kain-update"
fi

# Install C daemons, security enforcement binaries, compositor, and multicall Slint kain-apps
SLINT_DIST="$KAIN_ROOT/apps/slint/dist/$KAIN_ARCH"
SHELL_BIN="$KAIN_ROOT/shell/wayland/kain-shell"
SETTINGS_BIN="$KAIN_ROOT/apps/wayland/kain-settings"
FILES_BIN="$KAIN_ROOT/apps/wayland/kain-files"
[ -x "$SLINT_DIST/kain-settings" ] && SETTINGS_BIN="$SLINT_DIST/kain-settings"
[ -x "$SLINT_DIST/kain-files" ] && FILES_BIN="$SLINT_DIST/kain-files"

for bin_path in \
    "$KAIN_ROOT/services/power/kain-power" \
    "$KAIN_ROOT/services/networking/kain-network" \
    "$KAIN_ROOT/services/notifications/kain-notifications" \
    "$KAIN_ROOT/security/sandbox/kain-sandbox" \
    "$KAIN_ROOT/security/firewall/kain-firewall" \
    "$KAIN_ROOT/security/boot/kain-bootcheck" \
    "$KAIN_ROOT/boot/splash/kain-splash" \
    "$KAIN_ROOT/compositor/kain-compositor" \
    "$SHELL_BIN" \
    "$SETTINGS_BIN" \
    "$FILES_BIN" \
    "$KAIN_ROOT/apps/web/kain-web" \
    "$KAIN_ROOT/tools/hwreport/kain-hwreport"
do
    if [ -f "$bin_path" ]; then
        install -m 0755 "$bin_path" "$TARGET_DIR/usr/bin/$(basename "$bin_path")"
    fi
done
sed -i 's/\r$//' "$TARGET_DIR/usr/bin/kain-hwreport" 2>/dev/null || true

if [ -f "$KAIN_ROOT/apps/web/test_page.html" ]; then
    install -d "$TARGET_DIR/usr/share/kain/web"
    install -m 0644 "$KAIN_ROOT/apps/web/test_page.html" "$TARGET_DIR/usr/share/kain/web/index.html"
fi

if [ -x "$SLINT_DIST/kain-apps" ]; then
    install -m 0755 "$SLINT_DIST/kain-apps" "$TARGET_DIR/usr/bin/kain-apps"
    for applet in kain-shell kain-settings kain-files kain-terminal kain-phone kain-messages kain-notes kain-camera kain-clock kain-calculator; do
        ln -sf /usr/bin/kain-apps "$TARGET_DIR/usr/bin/$applet"
    done
fi

# Stage Tamil & Devanagari (Hindi) OpenType fonts for Slint/Parley shaping
if [ -d "${KAIN_FONTS_DIR:-$HOME/kain-build/fonts}" ]; then
    install -d "$TARGET_DIR/usr/share/fonts/kain"
    cp -f "${KAIN_FONTS_DIR:-$HOME/kain-build/fonts}/"*.ttf "$TARGET_DIR/usr/share/fonts/kain/" 2>/dev/null || true
fi

if [ -f "$KAIN_ROOT/security/firewall/firewall.nft" ]; then
    install -m 0644 "$KAIN_ROOT/security/firewall/firewall.nft" "$TARGET_DIR/etc/kain/firewall.nft"
    sed -i 's/\r$//' "$TARGET_DIR/etc/kain/firewall.nft"
fi

# Stage unit TOML files (tty1 runs compositor when installed, otherwise getty-tty1)
rm -f "$TARGET_DIR/etc/kain/services/"*.toml
for unit in kain-power.toml kain-network.toml kain-firewall.toml kain-update.toml kain-notifications.toml kain-hwreport.toml "$SERIAL_UNIT"; do
    if [ -f "$KAIN_ROOT/services/init/units/$unit" ]; then
        install -m 0644 "$KAIN_ROOT/services/init/units/$unit" "$TARGET_DIR/etc/kain/services/$unit"
        sed -i 's/\r$//' "$TARGET_DIR/etc/kain/services/$unit"
    fi
done

# Stage optional hardware daemons only when their binaries exist in TARGET_DIR
for pair in \
    "/usr/bin/dbus-daemon:kain-dbus.toml" \
    "/usr/libexec/iwd:kain-iwd.toml" \
    "/usr/libexec/bluetooth/bluetoothd:kain-bluetooth.toml" \
    "/usr/libexec/upowerd:kain-upower.toml" \
    "/usr/bin/pipewire:kain-pipewire.toml" \
    "/usr/bin/wireplumber:kain-wireplumber.toml"
do
    bin_rel="${pair%%:*}"
    unit_name="${pair#*:}"
    if [ -x "$TARGET_DIR$bin_rel" ] && [ -f "$KAIN_ROOT/services/init/units/$unit_name" ]; then
        install -m 0644 "$KAIN_ROOT/services/init/units/$unit_name" "$TARGET_DIR/etc/kain/services/$unit_name"
        sed -i 's/\r$//' "$TARGET_DIR/etc/kain/services/$unit_name"
    fi
done

if [ -x "$TARGET_DIR/usr/bin/kain-compositor" ] && [ -f "$KAIN_ROOT/services/init/units/kain-compositor.toml" ]; then
    install -m 0644 "$KAIN_ROOT/services/init/units/kain-compositor.toml" "$TARGET_DIR/etc/kain/services/kain-compositor.toml"
    sed -i 's/\r$//' "$TARGET_DIR/etc/kain/services/kain-compositor.toml"
    if [ "$KAIN_VARIANT" = "tablet" ]; then
        sed -i 's/--profile=desktop/--profile=tablet/' "$TARGET_DIR/etc/kain/services/kain-compositor.toml"
        sed -i '/^\[env\]/a KAIN_PROFILE = "tablet"' "$TARGET_DIR/etc/kain/services/kain-compositor.toml"
    elif [ "$KAIN_VARIANT" = "tv" ]; then
        sed -i 's/--profile=desktop/--profile=tv/' "$TARGET_DIR/etc/kain/services/kain-compositor.toml"
        sed -i '/^\[env\]/a KAIN_PROFILE = "tv"' "$TARGET_DIR/etc/kain/services/kain-compositor.toml"
    elif [ "$KAIN_ARCH" = "aarch64" ]; then
        sed -i 's/--profile=desktop/--profile=phone/' "$TARGET_DIR/etc/kain/services/kain-compositor.toml"
    fi
elif [ -f "$KAIN_ROOT/services/init/units/kain-getty-tty1.toml" ]; then
    install -m 0644 "$KAIN_ROOT/services/init/units/kain-getty-tty1.toml" "$TARGET_DIR/etc/kain/services/kain-getty-tty1.toml"
    sed -i 's/\r$//' "$TARGET_DIR/etc/kain/services/kain-getty-tty1.toml"
fi

# Ensure hostname & issue exist
echo "$HOSTNAME_STR" > "$TARGET_DIR/etc/hostname"
cat > "$TARGET_DIR/etc/issue" <<EOF
========================================
  KAIN_OS v0.2 (Linux 6.12 LTS $ISSUE_ARCH)
  Init: kain-init (PID 1)
========================================
EOF
