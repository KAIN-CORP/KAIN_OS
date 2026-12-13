#!/bin/sh
# Runs INSIDE the VM. Only starts when the kernel command line has
# kain.selftest=1. Results go to the serial console and /run/kain-authtest.log.
grep -q 'kain.selftest=1' /proc/cmdline 2>/dev/null || exit 0

SOCK=${KAIN_AUTH_SOCKET:-/run/kain/auth.sock}
STORE=${KAIN_AUTH_STORE:-/var/lib/kain/auth-store.json}
CTL=/usr/bin/kain-authctl
PIN=730415
LOG=/run/kain-authtest.log
PASS=0
FAIL=0

say() { echo "$*" | tee -a "$LOG" >/dev/console; }
check() {
    name=$1; shift
    if "$@" >>"$LOG" 2>&1; then
        say "KAIN-AUTHTEST PASS $name"; PASS=$((PASS+1))
    else
        say "KAIN-AUTHTEST FAIL $name"; FAIL=$((FAIL+1))
    fi
}

i=0
while [ ! -S "$SOCK" ] && [ $i -lt 100 ]; do sleep 0.2; i=$((i+1)); done
say "KAIN-AUTHTEST start socket=$SOCK"
$CTL --socket "$SOCK" status >>"$LOG" 2>&1

$CTL --socket "$SOCK" --pin "$PIN" set_pin >>"$LOG" 2>&1 || true

# 1. PIN unlock, then a wrong PIN.
check pin_unlock $CTL --socket "$SOCK" --pin "$PIN" unlock
check wrong_pin_refused sh -c "! $CTL --socket '$SOCK' --pin 000000 unlock"

# 2. PAM bridge (pam_exec -> kain-pam-helper -> kain-authd).
if command -v kain-pamtest >/dev/null 2>&1; then
    check pam_accept kain-pamtest kain-auth kain "$PIN"
    check pam_refuse sh -c "! kain-pamtest kain-auth kain 000000"
else
    say "KAIN-AUTHTEST SKIP pam (kain-pamtest not built)"
fi

# 3. D-Bus front end (must return boolean true, not just any reply).
if command -v dbus-send >/dev/null 2>&1; then
    if dbus-send --system --print-reply --dest=dev.kain.Auth1 /dev/kain/Auth1 \
        dev.kain.Auth1.Unlock string:"$PIN" 2>>"$LOG" | grep -q 'boolean true'; then
        say "KAIN-AUTHTEST PASS dbus_unlock"; PASS=$((PASS+1))
    else
        say "KAIN-AUTHTEST FAIL dbus_unlock"; FAIL=$((FAIL+1))
    fi
else
    say "KAIN-AUTHTEST SKIP dbus (dbus-send missing)"
fi

# 4. Biometrics must be refused after a reboot until the PIN is used.
$CTL --socket "$SOCK" reboot >>"$LOG" 2>&1
if $CTL --socket "$SOCK" --finger right_index verify >>"$LOG" 2>&1; then
    say "KAIN-AUTHTEST FAIL biometric_after_reboot (accepted)"; FAIL=$((FAIL+1))
else
    say "KAIN-AUTHTEST PASS biometric_after_reboot"; PASS=$((PASS+1))
fi
$CTL --socket "$SOCK" --pin "$PIN" unlock >>"$LOG" 2>&1

# 5. Five wrong PINs must throttle even with the UI bypassed.
for n in 1 2 3 4 5; do
    $CTL --socket "$SOCK" --pin "11111$n" unlock >>"$LOG" 2>&1
done
if $CTL --socket "$SOCK" --pin "$PIN" unlock > /tmp/lockout.json 2>&1; then
    say "KAIN-AUTHTEST FAIL throttle_after_5 (correct PIN still accepted)"; FAIL=$((FAIL+1))
else
    if grep -q 'locked_out' /tmp/lockout.json; then
        say "KAIN-AUTHTEST PASS throttle_after_5"; PASS=$((PASS+1))
    else
        say "KAIN-AUTHTEST FAIL throttle_after_5 (no locked_out)"; FAIL=$((FAIL+1))
    fi
fi

# 6. Audit tamper must be detected after a service reload.
$CTL --socket "$SOCK" audit > /tmp/audit1.json 2>&1
if grep -q '"audit": true' /tmp/audit1.json; then
    say "KAIN-AUTHTEST PASS audit_chain_before_tamper"; PASS=$((PASS+1))
else
    say "KAIN-AUTHTEST FAIL audit_chain_before_tamper"; FAIL=$((FAIL+1))
fi
if [ -f "$STORE" ]; then
    cp "$STORE" /tmp/store.bak
    python3 - "$STORE" <<'PY' >>"$LOG" 2>&1
import json, sys
p = sys.argv[1]
d = json.load(open(p))
log = d.get("audit") or []
if log:
    log[0]["hash"] = "0" * 64
json.dump(d, open(p, "w"))
PY
    if grep -q '"hash": "0000000000' "$STORE"; then
        say "KAIN-AUTHTEST INFO store_tampered"
    else
        say "KAIN-AUTHTEST WARN store_tamper_not_applied"
    fi
    for p in /proc/[0-9]*; do
        tr '\0' ' ' < "$p/cmdline" 2>/dev/null | grep -q kain_authd.py && kill -9 "${p##*/}" 2>/dev/null
    done
    sleep 3
    i=0
    while [ ! -S "$SOCK" ] && [ $i -lt 100 ]; do sleep 0.2; i=$((i+1)); done
    if $CTL --socket "$SOCK" audit > /tmp/audit2.json 2>&1 && grep -q '"audit": true' /tmp/audit2.json; then
        say "KAIN-AUTHTEST FAIL audit_tamper_detected (chain still valid)"; FAIL=$((FAIL+1))
        head -c 400 /tmp/audit2.json | tee -a "$LOG" >/dev/console
    else
        say "KAIN-AUTHTEST PASS audit_tamper_detected"; PASS=$((PASS+1))
    fi
    cp /tmp/store.bak "$STORE"
fi

# 7. A non-root uid must not read the credential vault.
if python3 -c "import os; os.setgid(1000); os.setuid(1000); open('$STORE','rb').read()" >>"$LOG" 2>&1; then
    say "KAIN-AUTHTEST FAIL vault_read_as_uid1000 (read succeeded)"; FAIL=$((FAIL+1))
else
    say "KAIN-AUTHTEST PASS vault_read_as_uid1000"; PASS=$((PASS+1))
fi


say "KAIN-AUTHTEST done pass=$PASS fail=$FAIL"
sync
sleep 1
poweroff -f 2>/dev/null || reboot -f
