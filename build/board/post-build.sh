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
    "$KAIN_ROOT/services/accessibility/kain-access" \
    "$KAIN_ROOT/security/permissions/kain-portal" \
    "$KAIN_ROOT/tools/continuum/kain-continuumd" \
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

if [ -d "$KAIN_ROOT/apps/web/ui" ] || [ -f "$KAIN_ROOT/apps/web/test_page.html" ] || [ -f "$KAIN_ROOT/apps/web/content_filter.json" ]; then
    install -d "$TARGET_DIR/usr/share/kain/web"
    if [ -d "$KAIN_ROOT/apps/web/ui" ]; then
        cp -af "$KAIN_ROOT/apps/web/ui/." "$TARGET_DIR/usr/share/kain/web/"
    fi
    if [ -f "$KAIN_ROOT/apps/web/test_page.html" ]; then
        install -m 0644 "$KAIN_ROOT/apps/web/test_page.html" "$TARGET_DIR/usr/share/kain/web/index.html"
    fi
    if [ -f "$KAIN_ROOT/apps/web/content_filter.json" ]; then
        install -m 0644 "$KAIN_ROOT/apps/web/content_filter.json" "$TARGET_DIR/usr/share/kain/web/content_filter.json"
    fi
fi

# Stage Hunspell dictionaries (en_US, ta_IN, hi_IN) for Enchant / WebKitGTK spellcheck
HUNSPELL_SRC="${KAIN_HUNSPELL_DIR:-$HOME/kain-build/hunspell-dicts}"
if [ -d "$HUNSPELL_SRC" ]; then
    install -d "$TARGET_DIR/usr/share/hunspell"
    for lang in en_US ta_IN hi_IN; do
        for ext in dic aff; do
            if [ -f "$HUNSPELL_SRC/${lang}.${ext}" ]; then
                install -m 0644 "$HUNSPELL_SRC/${lang}.${ext}" "$TARGET_DIR/usr/share/hunspell/${lang}.${ext}"
            fi
        done
    done
fi

if [ -x "$SLINT_DIST/kain-apps" ]; then
    install -m 0755 "$SLINT_DIST/kain-apps" "$TARGET_DIR/usr/bin/kain-apps"
    for applet in kain-shell kain-saveit kain-settings kain-terminal kain-phone kain-messages kain-camera kain-clock kain-calculator kain-shield kain-store kain-continuum kain-installer; do
        ln -sf /usr/bin/kain-apps "$TARGET_DIR/usr/bin/$applet"
    done
    if [ -x "$TARGET_DIR/usr/bin/kain-files" ]; then
        ln -sf /usr/bin/kain-files "$TARGET_DIR/usr/bin/kain-notes"
    else
        ln -sf /usr/bin/kain-apps "$TARGET_DIR/usr/bin/kain-files"
        ln -sf /usr/bin/kain-apps "$TARGET_DIR/usr/bin/kain-notes"
    fi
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
for unit in kain-power.toml kain-network.toml kain-firewall.toml kain-update.toml kain-notifications.toml kain-portal.toml kain-access.toml kain-continuumd.toml kain-hwreport.toml "$SERIAL_UNIT"; do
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

# ── kain-authd: Python core, init unit, PAM bridge, D-Bus front end ──
install -d "$TARGET_DIR/usr/lib/kain/auth" "$TARGET_DIR/var/lib/kain" \
    "$TARGET_DIR/etc/dbus-1/system.d" "$TARGET_DIR/usr/share/polkit-1/actions" \
    "$TARGET_DIR/etc/pam.d"
chmod 0700 "$TARGET_DIR/var/lib/kain"

if [ -d "$KAIN_ROOT/services/auth" ]; then
    for py in "$KAIN_ROOT/services/auth"/*.py; do
        [ -f "$py" ] || continue
        install -m 0644 "$py" "$TARGET_DIR/usr/lib/kain/auth/$(basename "$py")"
        sed -i 's/\r$//' "$TARGET_DIR/usr/lib/kain/auth/$(basename "$py")"
    done
fi

cat > "$TARGET_DIR/usr/bin/kain-authd" <<'EOF'
#!/bin/sh
# kain-init entry point. The policy lives in /usr/lib/kain/auth/kain_authd.py.
export PYTHONPATH=/usr/lib/kain/auth
mkdir -p /run/kain
chmod 0755 /run/kain
exec /usr/bin/python3 -u /usr/lib/kain/auth/kain_authd.py \
    --store "${KAIN_AUTH_STORE:-/var/lib/kain/auth-store.json}" \
    --socket "${KAIN_AUTH_SOCKET:-/run/kain/auth.sock}"
EOF
chmod 0755 "$TARGET_DIR/usr/bin/kain-authd"

cat > "$TARGET_DIR/usr/bin/kain-authctl" <<'EOF'
#!/bin/sh
export PYTHONPATH=/usr/lib/kain/auth
exec /usr/bin/python3 /usr/lib/kain/auth/kain-authctl.py "$@"
EOF
chmod 0755 "$TARGET_DIR/usr/bin/kain-authctl"

cat > "$TARGET_DIR/usr/bin/kain-pam-helper" <<'EOF'
#!/bin/sh
export PYTHONPATH=/usr/lib/kain/auth
exec /usr/bin/python3 /usr/lib/kain/auth/kain_pam_helper.py
EOF
chmod 0755 "$TARGET_DIR/usr/bin/kain-pam-helper"

if [ -f "$KAIN_ROOT/services/auth/kain-auth-selftest.sh" ]; then
    install -m 0755 "$KAIN_ROOT/services/auth/kain-auth-selftest.sh" "$TARGET_DIR/usr/bin/kain-auth-selftest"
    sed -i 's/\r$//' "$TARGET_DIR/usr/bin/kain-auth-selftest"
fi

for unit in kain-authd.toml kain-auth-selftest.toml; do
    if [ -f "$KAIN_ROOT/services/init/units/$unit" ]; then
        install -m 0644 "$KAIN_ROOT/services/init/units/$unit" "$TARGET_DIR/etc/kain/services/$unit"
        sed -i 's/\r$//' "$TARGET_DIR/etc/kain/services/$unit"
    fi
done

# Console authentication is independent of the graphical PIN service.
cat > "$TARGET_DIR/etc/pam.d/kain-auth" <<'EOF'
auth     required   pam_exec.so expose_authtok quiet /usr/bin/kain-pam-helper
account  required   pam_permit.so
session  required   pam_permit.so
EOF
install -m 0644 "$KAIN_ROOT/build/board/login.pam" "$TARGET_DIR/etc/pam.d/login"
for svc in sudo polkit-1; do
    cat > "$TARGET_DIR/etc/pam.d/$svc" <<'EOF'
auth     sufficient pam_exec.so expose_authtok quiet /usr/bin/kain-pam-helper
auth     required   pam_unix.so try_first_pass
account  required   pam_permit.so
session  required   pam_permit.so
EOF
done

cat > "$TARGET_DIR/etc/dbus-1/system.d/dev.kain.Auth1.conf" <<'EOF'
<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig>
  <policy user="root">
    <allow own="dev.kain.Auth1"/>
  </policy>
  <policy context="default">
    <allow send_destination="dev.kain.Auth1"/>
  </policy>
</busconfig>
EOF
sed -i 's/\r$//' "$TARGET_DIR/etc/dbus-1/system.d/dev.kain.Auth1.conf"

cat > "$TARGET_DIR/usr/share/polkit-1/actions/dev.kain.auth.policy" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <action id="dev.kain.auth.unlock">
    <description>Unlock the KAIN OS session</description>
    <message>Authentication is required to unlock KAIN OS</message>
    <defaults><allow_any>no</allow_any><allow_inactive>no</allow_inactive><allow_active>auth_self</allow_active></defaults>
    <annotate key="org.freedesktop.policykit.exec.path">/usr/bin/kain-authctl</annotate>
  </action>
</policyconfig>
EOF
sed -i 's/\r$//' "$TARGET_DIR/usr/share/polkit-1/actions/dev.kain.auth.policy"

# Ensure the unprivileged UI/test user exists.
if ! grep -q '^kain:' "$TARGET_DIR/etc/passwd" 2>/dev/null; then
    echo 'kain:x:1000:1000:KAIN User:/home/kain:/bin/sh' >> "$TARGET_DIR/etc/passwd"
    echo 'kain:x:1000:' >> "$TARGET_DIR/etc/group"
    install -d -m 0750 "$TARGET_DIR/home/kain"
    chown 1000:1000 "$TARGET_DIR/home/kain" 2>/dev/null || true
    chown -R 1000:1000 "$TARGET_DIR/run/user/1000" 2>/dev/null || true
fi

# Build the two tiny C bridges with the target toolchain. A failure here stops
# the build: the image must never ship without PAM or D-Bus support.
AUTH_SRC="$KAIN_ROOT/services/auth"
HOST_DIR="${HOST_DIR:-$(dirname "$TARGET_DIR")/host}"
STAGING_DIR="${STAGING_DIR:-$(find "$HOST_DIR" -maxdepth 2 \( -type d -o -type l \) -name sysroot | head -n1)}"
CROSS_CC="$(find "$HOST_DIR/bin" -maxdepth 1 \( -type f -o -type l \) -name '*-gcc' | head -n1)"
if [ -z "$CROSS_CC" ] || [ -z "$STAGING_DIR" ]; then
    echo "[KAIN POST-BUILD] ERROR: target toolchain or sysroot not found under $HOST_DIR" >&2
    exit 1
fi
echo "[KAIN POST-BUILD] Cross compiler: $CROSS_CC"

if [ -f "$STAGING_DIR/usr/include/security/pam_appl.h" ]; then
    "$CROSS_CC" -O2 -Wall -o "$TARGET_DIR/usr/bin/kain-pamtest" "$AUTH_SRC/kain-pamtest.c" \
        -I"$STAGING_DIR/usr/include" -L"$STAGING_DIR/usr/lib" -lpam
    chmod 0755 "$TARGET_DIR/usr/bin/kain-pamtest"
    echo "[KAIN POST-BUILD] kain-pamtest built"
elif [ "$KAIN_ARCH" = "x86_64" ]; then
    echo "[KAIN POST-BUILD] ERROR: libpam headers missing in x86_64 staging" >&2
    exit 1
fi
if [ -f "$STAGING_DIR/usr/include/dbus-1.0/dbus/dbus.h" ]; then
    "$CROSS_CC" -O2 -Wall -o "$TARGET_DIR/usr/bin/kain-authd-dbus" "$AUTH_SRC/kain-authd-dbus.c" \
        -I"$STAGING_DIR/usr/include/dbus-1.0" -I"$STAGING_DIR/usr/lib/dbus-1.0/include" \
        -L"$STAGING_DIR/usr/lib" -ldbus-1
    chmod 0755 "$TARGET_DIR/usr/bin/kain-authd-dbus"
    cat > "$TARGET_DIR/etc/kain/services/kain-authd-dbus.toml" <<'EOF'
name = "kain-authd-dbus"
description = "KAIN_OS Authentication D-Bus front end"
exec = "/usr/bin/kain-authd-dbus"
restart = "always"
after = ["kain-authd", "kain-dbus"]
EOF
    echo "[KAIN POST-BUILD] kain-authd-dbus built"
fi
if [ ! -x "$TARGET_DIR/usr/bin/python3" ]; then
    rm -f "$TARGET_DIR/etc/kain/services/kain-authd.toml" "$TARGET_DIR/etc/kain/services/kain-auth-selftest.toml"
fi

# Ensure hostname & issue exist
echo "$HOSTNAME_STR" > "$TARGET_DIR/etc/hostname"
cat > "$TARGET_DIR/etc/issue" <<EOF
========================================
  KAIN_OS v0.2 (Linux 6.12 LTS $ISSUE_ARCH)
  Init: kain-init (PID 1)
========================================
EOF
