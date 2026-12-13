#!/usr/bin/env python3
"""
test_kain_authd.py — attack and behaviour tests for the KAIN authentication core.

These tests run on the host (Windows/Linux). They do NOT prove hardware
fingerprint support; they prove the software flow, policy and attack handling.
"""

import json
import socket
import sys
import time
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "services" / "auth"))

from kain_authd import (  # noqa: E402
    AuthError,
    BiometricUnavailable,
    KainAuthDaemon,
    LockedOut,
    NotAuthorized,
    PolicyError,
    dispatch,
    serve,
)
from virtual_fprint import (  # noqa: E402
    VIRTUAL_READER_LABEL,
    VirtualFingerprintDevice,
    VirtualFingerprintError,
)


class Clock:
    def __init__(self, start: float = 1_800_000_000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture()
def make_daemon(tmp_path):
    def _make(boot_id="boot-1", store="auth.json", clock=None):
        clock = clock or Clock()
        dev = VirtualFingerprintDevice()
        d = KainAuthDaemon(
            tmp_path / store, virtual_device=dev, clock=clock, boot_id=boot_id
        )
        return d, dev, clock

    return _make


def unlock_with_pin(d, user="kain", pin="730415"):
    return d.authenticate(user, pin)


# ── Credential policy ────────────────────────────────────────────────────────
def test_common_and_sequential_pins_rejected(make_daemon):
    d, _, _ = make_daemon()
    for bad in ("1234", "0000", "111111", "4321", "123456"):
        with pytest.raises(PolicyError):
            d.set_pin("kain", bad)
    with pytest.raises(PolicyError):
        d.set_pin("kain", "12a456")
    assert d.set_pin("kain", "730415")["ok"]


def test_pin_policy_is_six_to_twelve_digits(make_daemon):
    d, _, _ = make_daemon()
    with pytest.raises(PolicyError):
        d.set_pin("kain", "73041")
    with pytest.raises(PolicyError):
        d.set_pin("kain", "7304151234567")
    assert d.set_pin("kain", "730415")["ok"]


def test_passphrase_requires_three_classes(make_daemon):
    d, _, _ = make_daemon()
    with pytest.raises(PolicyError):
        d.set_password("kain", "alllowercase12", kind="passphrase")
    assert d.set_password("kain", "Kain-Obsidian-2026!", kind="passphrase")["ok"]


def test_password_policy_and_strength(make_daemon):
    d, _, _ = make_daemon()
    with pytest.raises(PolicyError):
        d.set_password("kain", "short")
    with pytest.raises(PolicyError):
        d.set_password("kain", "password")
    result = d.set_password("kain", "Kain-Obsidian-2026!", kind="passphrase")
    assert result["strength"]["score"] >= 3


def test_pattern_policy(make_daemon):
    d, _, _ = make_daemon()
    with pytest.raises(PolicyError):
        d.set_pattern("kain", [[0, 0], [0, 1]])
    with pytest.raises(PolicyError):
        d.set_pattern("kain", [[0, 0], [0, 0], [1, 1], [2, 2]])
    assert d.set_pattern("kain", [[0, 0], [0, 1], [0, 2], [1, 2]])["ok"]


# ── PIN flow and throttling ─────────────────────────────────────────────────
def test_pin_success_and_failure(make_daemon):
    d, _, _ = make_daemon()
    d.set_pin("kain", "730415")
    assert d.authenticate("kain", "730415")["ok"]
    assert d.is_unlocked("kain")
    d.lock("kain")
    assert not d.is_unlocked("kain")
    assert d.authenticate("kain", "000000")["ok"] is False


def test_exponential_throttle_enforced_in_service(make_daemon):
    d, _, clock = make_daemon()
    d.set_pin("kain", "730415")
    for _ in range(4):
        assert d.authenticate("kain", "999999")["ok"] is False
    with pytest.raises(LockedOut) as first:
        d.authenticate("kain", "999999")
    assert 25 <= first.value.retry_after <= 35

    # Correct PIN is refused during the delay: the UI cannot bypass this.
    with pytest.raises(LockedOut):
        d.authenticate("kain", "730415")

    clock.advance(31)
    with pytest.raises(LockedOut) as second:
        d.authenticate("kain", "000001")  # strike 2 doubles the delay
    assert second.value.retry_after >= 55

    clock.advance(61)
    assert d.authenticate("kain", "730415")["ok"] is True


# ── Biometrics ──────────────────────────────────────────────────────────────
def test_fingerprint_requires_pin_after_reboot(make_daemon):
    d, dev, _ = make_daemon()
    d.set_pin("kain", "730415")
    unlock_with_pin(d)
    d.enroll_finger("kain", "right_index", "Right index")
    d.lock("kain")
    assert d.verify_finger("kain", "right_index")["ok"] is True

    # New daemon instance with a different boot id = reboot.
    d2 = KainAuthDaemon(
        d.store_path, virtual_device=dev, clock=d.clock, boot_id="boot-2"
    )
    with pytest.raises(BiometricUnavailable) as exc:
        d2.verify_finger("kain", "right_index")
    assert "rebooted" in exc.value.reason
    d2.authenticate("kain", "730415")
    assert d2.biometric_status("kain")["available"] is True


def test_fingerprint_expires_after_24h(make_daemon):
    d, _, clock = make_daemon()
    d.set_pin("kain", "730415")
    unlock_with_pin(d)
    d.enroll_finger("kain", "right_index", "Right index")
    clock.advance(24 * 3600 + 1)
    status = d.biometric_status("kain")
    assert status["available"] is False
    assert "24h" in status["reason"]


def test_five_bad_touches_lock_biometrics_until_pin(make_daemon):
    d, dev, _ = make_daemon()
    d.set_pin("kain", "730415")
    unlock_with_pin(d)
    d.enroll_finger("kain", "right_index", "Right index")
    device_other = dev.add_finger("other_finger")  # noqa: F841
    d.lock("kain")

    # Five touches of a finger that is not enrolled for this user.
    for _ in range(5):
        assert d.verify_finger("kain", "other_finger")["ok"] is False

    with pytest.raises(BiometricUnavailable) as exc:
        d.verify_finger("kain", "right_index")
    assert "locked" in exc.value.reason

    d.authenticate("kain", "730415")
    assert d.verify_finger("kain", "right_index")["ok"] is True


def test_virtual_device_replay_rejected(make_daemon):
    _, dev, _ = make_daemon()
    dev.add_finger("right_index")
    nonce = dev.challenge()
    dev.touch("right_index", nonce)
    with pytest.raises(VirtualFingerprintError):
        dev.touch("right_index", nonce)


def test_enrollment_needs_fresh_primary_session(make_daemon):
    d, _, clock = make_daemon()
    d.set_pin("kain", "730415")
    with pytest.raises(NotAuthorized):
        d.enroll_finger("kain", "right_index", "Right index")
    unlock_with_pin(d)
    clock.advance(61)
    with pytest.raises(NotAuthorized):
        d.enroll_finger("kain", "right_index", "Right index")


def test_guided_enrollment_six_captures_and_vector_unlock(make_daemon):
    d, _, _ = make_daemon()
    d.set_pin("kain", "730415")
    unlock_with_pin(d)
    d.begin_enrollment("kain", "right_index", "Right index")
    sample = b"virtual-finger-sample-right-index"
    for _ in range(5):
        progress = d.enrollment_capture("kain", sample)
    assert progress["captures"] == 5 and progress["complete"] is False
    assert progress["coverage_pct"] == 83.3
    with pytest.raises(PolicyError):
        d.complete_enrollment("kain")
    sixth = d.enrollment_capture("kain", sample)
    assert sixth["complete"] is True
    done = d.complete_enrollment("kain")
    assert done["captures"] == 6
    assert d.list_fingers("kain")["fingers"][0]["name"] == "Right index"

    d.lock("kain")
    assert d.authenticate_fingerprint("kain", sample)["ok"] is True
    d.lock("kain")
    assert d.authenticate_fingerprint("kain", b"different-sample")["ok"] is False
    # The device path still works for the same enrolled finger.
    d.authenticate("kain", "730415")
    d.lock("kain")
    assert d.verify_finger("kain", "right_index")["ok"] is True


def test_guided_enrollment_rename_and_delete(make_daemon):
    d, _, _ = make_daemon()
    d.set_pin("kain", "730415")
    unlock_with_pin(d)
    d.begin_enrollment("kain", "left_thumb", "Left thumb")
    for _ in range(6):
        d.enrollment_capture("kain", b"left-thumb-sample")
    d.complete_enrollment("kain")
    assert d.rename_finger("kain", "left_thumb", "Work thumb")["ok"]
    assert d.list_fingers("kain")["fingers"][0]["name"] == "Work thumb"
    assert d.delete_finger("kain", "left_thumb")["ok"]
    assert d.list_fingers("kain")["fingers"] == []


def test_simulate_reboot_requires_pin(make_daemon):
    d, _, _ = make_daemon()
    d.set_pin("kain", "730415")
    unlock_with_pin(d)
    d.begin_enrollment("kain", "right_index", "Right index")
    for _ in range(6):
        d.enrollment_capture("kain", b"reboot-sample")
    d.complete_enrollment("kain")
    d.simulate_reboot()
    assert d.biometric_status("kain")["available"] is False
    with pytest.raises(BiometricUnavailable):
        d.authenticate_fingerprint("kain", b"reboot-sample")


# ── Duress / decoy ──────────────────────────────────────────────────────────
def test_duress_pin_opens_decoy_and_panic_lock(make_daemon):
    d, _, _ = make_daemon()
    d.set_pin("kain", "730415", duress_pin="981204")
    result = d.authenticate("kain", "981204")
    assert result["ok"] and result["duress"] and result["profile"] == "decoy"
    assert d.lockdown["active"] is True
    assert d.lockdown["trigger"] == "duress_pin"
    assert d.lockdown["wipe_scheduled"] is False
    with pytest.raises(BiometricUnavailable):
        d.verify_finger("kain", "right_index")


# ── Private Space / app lock ────────────────────────────────────────────────
def test_duplicate_duress_pin_rejected(make_daemon):
    d, _, _ = make_daemon()
    with pytest.raises(PolicyError):
        d.set_pin("kain", "730415", duress_pin="730415")


def test_private_space_hidden_until_unlock(make_daemon):
    d, _, clock = make_daemon()
    d.set_pin("kain", "730415")
    unlock_with_pin(d)
    d.add_private_item("kain", "Passport scan", "secret")
    assert d.private_space("kain")["count"] == 1
    d.lock("kain")
    hidden = d.private_space("kain")
    assert hidden["unlocked"] is False and hidden["count"] == 0 and hidden["items"] == []
    unlock_with_pin(d)
    assert d.private_space("kain")["count"] == 1


def test_unlock_private_space_and_app_aliases(make_daemon):
    d, _, _ = make_daemon()
    d.set_pin("kain", "730415")
    d.lock_app("kain", "org.kainos.vault")
    d.add_private_item("kain", "Passport scan")
    res = d.unlock_private_space("kain", "credential", "730415")
    assert res["ok"] and res["private_space"]["count"] == 1
    assert d.unlock_app("kain", "org.kainos.vault", "730415")["ok"] is True


def test_provider_status_is_honest(make_daemon):
    d, _, _ = make_daemon()
    status = d.provider_status("kain")
    assert status["hardware"] is False
    assert "VIRTUAL" in status["reader"]


def test_app_lock_gate(make_daemon):
    d, _, clock = make_daemon()
    d.set_pin("kain", "730415")
    d.lock_app("kain", "org.kainos.vault")
    assert d.app_allowed("kain", "org.kainos.vault")["allowed"] is False
    unlock_with_pin(d)
    assert d.app_allowed("kain", "org.kainos.vault")["allowed"] is True
    clock.advance(61)
    assert d.app_allowed("kain", "org.kainos.vault")["allowed"] is False


# ── Lockdown ────────────────────────────────────────────────────────────────
def test_lockdown_requires_pin_and_sets_flags(make_daemon):
    d, _, _ = make_daemon()
    d.set_pin("kain", "730415")
    unlock_with_pin(d)
    d.enter_lockdown("power_button_5x")
    assert d.is_unlocked("kain") is False
    with pytest.raises(AuthError):
        d.exit_lockdown("kain", "111111")
    assert d.lockdown["active"] is True
    assert d.exit_lockdown("kain", "730415")["ok"]
    assert d.lockdown["active"] is False


# ── Audit and permission timeline ───────────────────────────────────────────
def test_audit_chain_detects_tamper(make_daemon):
    d, _, _ = make_daemon()
    d.set_pin("kain", "730415")
    d.authenticate("kain", "730415")
    assert d.verify_chain("audit") is True
    d._data["audit"][1]["detail"]["user"] = "attacker"
    assert d.verify_chain("audit") is False


def test_permission_timeline_is_hash_chained(make_daemon):
    d, _, _ = make_daemon()
    d.record_permission("org.kainos.camera", "camera", "while_using")
    d.record_permission("org.kainos.maps", "location", "allow_once")
    timeline = d.permission_timeline()
    assert [e["detail"]["capability"] for e in timeline] == ["camera", "location"]
    assert d.verify_chain("permissions") is True
    d._data["permissions"][0]["detail"]["decision"] = "deny"
    assert d.verify_chain("permissions") is False


# ── Transport ───────────────────────────────────────────────────────────────
def test_local_socket_round_trip_and_token(make_daemon):
    d, _, _ = make_daemon()
    token = "test-token"
    srv = serve(d, socket_path=None, port=0, token=token)
    try:
        port = srv.getsockname()[1]
        with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
            conn.sendall(json.dumps({"cmd": "status", "token": token}).encode() + b"\n")
            resp = json.loads(conn.makefile().readline())
        assert resp["ok"] is True
        assert resp["result"]["reader"] == VIRTUAL_READER_LABEL
        assert resp["result"]["reader_is_hardware"] is False

        with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
            conn.sendall(json.dumps({"cmd": "status", "token": "wrong"}).encode() + b"\n")
            resp = json.loads(conn.makefile().readline())
        assert resp["ok"] is False and resp["error"] == "unauthorized"
    finally:
        srv.close()


def test_dispatch_reports_lockout(make_daemon):
    d, _, _ = make_daemon()
    d.set_pin("kain", "730415")
    for _ in range(5):
        try:
            dispatch(d, {"cmd": "authenticate", "args": {"user": "kain", "secret": "999999"}})
        except LockedOut:
            pass
    resp = dispatch(d, {"cmd": "authenticate", "args": {"user": "kain", "secret": "730415"}})
    assert resp["ok"] is False and resp["error"] == "locked_out"
    assert resp["retry_after"] > 0
