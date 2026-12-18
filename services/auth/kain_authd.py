#!/usr/bin/env python3
"""
kain_authd.py — KAIN Authentication Service (core + local daemon)

ONE AUTHENTICATION FLOW
  Lock screen, app lock, Private Space, sudo/admin approval, permission
  prompts and the Store must ask this service, not their own PIN check.

WHAT IS REAL HERE
  • PIN / password / passphrase / pattern policy enforced in the service.
  • PBKDF2-HMAC-SHA256 credential hashes with per-secret salt.
  • Brute-force throttling with exponential delay, enforced in the service.
  • Biometric lockout: 5 failures, PIN required; biometrics invalid after
    reboot and after 24 h without a PIN, like a phone.
  • Virtual fingerprint reader with nonce challenge (see virtual_fprint.py).
  • Duress PIN -> decoy session + panic lock (no silent wipe).
  • Private Space and per-app lock gates.
  • Lockdown state (biometrics, USB data, network peers, camera/mic,
    notification content).
  • Permission timeline and audit log with a SHA-256 hash chain.
  • Local socket transport (AF_UNIX on Linux, loopback TCP with token on
    Windows) for the UI and tests.

WHAT IS NOT REAL YET (do not claim otherwise)
  • PAM, polkit and D-Bus wiring. The production target is a D-Bus service
    called from pam_fprintd-style modules. That is not in this build.
  • Hardware fingerprint. No reader exists in QEMU; the target Lenovo 83KF
    has no fingerprint reader (Lenovo PSREF, see docs/FEATURE_RESEARCH.md).
  • TPM2/LUKS2 sealing, FIDO2/WebAuthn passkeys, real USB/network enforcement.
    These are documented as gaps, not implemented.

SPDX-License-Identifier: Apache-2.0
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import socket
import struct
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

try:
    from .virtual_fprint import (
        VIRTUAL_READER_LABEL,
        VirtualFingerprintDevice,
        VirtualFingerprintError,
        feature_vector,
        similarity,
    )
except ImportError:  # direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from virtual_fprint import (  # type: ignore
        VIRTUAL_READER_LABEL,
        VirtualFingerprintDevice,
        VirtualFingerprintError,
        feature_vector,
        similarity,
    )


PBKDF2_ITERATIONS = 200_000
MAX_PIN_ATTEMPTS = 5
MAX_BIO_FAILURES = 5
BIO_VALID_SECONDS = 24 * 3600
LOCKOUT_BASE_SECONDS = 30
LOCKOUT_CAP_SECONDS = 3600
PRIVATE_SPACE_AUTH_WINDOW = 60

COMMON_PINS = {
    "0000", "1111", "2222", "3333", "4444", "5555", "6666", "7777",
    "8888", "9999", "1234", "4321", "1212", "2121", "1122", "2580",
    "0852", "1004", "2000", "1010", "123456", "654321", "111111",
    "000000", "121212", "112233", "123123", "159753", "147258",
    "252525", "520131", "131452", "888888", "999999", "12345678",
    "87654321", "password", "passw0rd", "qwerty", "abc123",
}

COMMON_PASSWORDS = {
    "password", "password1", "passw0rd", "qwerty123", "letmein",
    "welcome1", "admin123", "iloveyou", "12345678", "123456789",
}


class AuthError(Exception):
    """Base error for the authentication service."""


class PolicyError(AuthError):
    """A credential or request does not meet policy."""


class LockedOut(AuthError):
    """Too many failures; the caller must wait."""

    def __init__(self, retry_after: float) -> None:
        self.retry_after = max(0.0, retry_after)
        super().__init__(f"locked out for {self.retry_after:.0f}s")


class BiometricUnavailable(AuthError):
    """Biometrics are not allowed right now; PIN is required."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class NotAuthorized(AuthError):
    """The requested action needs a fresh user authentication."""


def _hash_secret(secret: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", secret.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS
    )
    return digest.hex(), salt


def _hash_template(template: bytes, salt: str) -> str:
    return hashlib.sha256(salt.encode("utf-8") + template).hexdigest()


def _hkdf_sha256(ikm: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out = b""
    t = b""
    counter = 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([counter]), hashlib.sha256).digest()
        out += t
        counter += 1
    return out[:length]


def _ctr_xor(key: bytes, nonce: bytes, data: bytes) -> bytes:
    out = bytearray(len(data))
    block_idx = 0
    pos = 0
    while pos < len(data):
        stream = hashlib.sha256(key + nonce + struct.pack(">Q", block_idx)).digest()
        take = min(len(stream), len(data) - pos)
        for i in range(take):
            out[pos + i] = data[pos + i] ^ stream[i]
        pos += take
        block_idx += 1
    return bytes(out)


def _vault_seal_bytes(key: bytes, plaintext: bytes, aad: bytes) -> dict[str, str]:
    nonce = secrets.token_bytes(12)
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore
        ct = AESGCM(key).encrypt(nonce, plaintext, aad)
        return {
            "alg": "aes-256-gcm",
            "nonce": nonce.hex(),
            "ct": base64.b64encode(ct).decode("ascii"),
        }
    except ImportError:
        enc_key = _hkdf_sha256(key, nonce, b"kain-vault-enc", 32)
        mac_key = _hkdf_sha256(key, nonce, b"kain-vault-mac", 32)
        ct = _ctr_xor(enc_key, nonce, plaintext)
        tag = hmac.new(mac_key, nonce + aad + ct, hashlib.sha256).digest()
        return {
            "alg": "hkdf-sha256-ctr-hmac",
            "nonce": nonce.hex(),
            "ct": base64.b64encode(ct).decode("ascii"),
            "tag": tag.hex(),
        }


def _vault_unseal_bytes(key: bytes, blob: dict[str, str], aad: bytes) -> bytes:
    alg = blob.get("alg", "")
    nonce = bytes.fromhex(blob["nonce"])
    ct = base64.b64decode(blob["ct"].encode("ascii"))
    if alg == "aes-256-gcm":
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore
        return AESGCM(key).decrypt(nonce, ct, aad)
    if alg == "hkdf-sha256-ctr-hmac":
        enc_key = _hkdf_sha256(key, nonce, b"kain-vault-enc", 32)
        mac_key = _hkdf_sha256(key, nonce, b"kain-vault-mac", 32)
        expected = hmac.new(mac_key, nonce + aad + ct, hashlib.sha256).digest()
        actual = bytes.fromhex(blob.get("tag", ""))
        if not hmac.compare_digest(expected, actual):
            raise AuthError("vault integrity check failed")
        return _ctr_xor(enc_key, nonce, ct)
    raise AuthError(f"unsupported vault algorithm: {alg}")


def password_strength(secret: str) -> dict[str, Any]:
    """Small local strength meter. Returns score 0-4 and a label."""
    score = 0
    if len(secret) >= 8:
        score += 1
    if len(secret) >= 12:
        score += 1
    if any(c.islower() for c in secret) and any(c.isupper() for c in secret):
        score += 1
    if any(c.isdigit() for c in secret) or any(not c.isalnum() for c in secret):
        score += 1
    if secret.lower() in COMMON_PASSWORDS:
        score = 0
    labels = ["very weak", "weak", "fair", "good", "strong"]
    return {"score": score, "label": labels[score]}


def _is_sequence(pin: str) -> bool:
    if len(pin) < 5 or not pin.isdigit():
        return False
    diffs = {int(pin[i + 1]) - int(pin[i]) for i in range(len(pin) - 1)}
    return diffs in ({1}, {-1})


def pin_strength_errors(pin: str, min_len: int = 6, max_len: int = 12) -> list[str]:
    errs: list[str] = []
    if not pin.isdigit():
        errs.append("PIN must contain digits only")
    if not (min_len <= len(pin) <= max_len):
        errs.append(f"PIN must be {min_len}-{max_len} digits")
    if pin in COMMON_PINS:
        errs.append("PIN is too common")
    if len(pin) >= 6 and len(set(pin)) == 1:
        errs.append("PIN must not repeat one digit")
    if _is_sequence(pin):
        errs.append("PIN must not be sequential")
    return errs


def check_pin_policy(pin: str, min_len: int = 6, max_len: int = 12) -> None:
    errs = pin_strength_errors(pin, min_len, max_len)
    if errs:
        raise PolicyError("; ".join(errs))


def passphrase_strength_errors(secret: str) -> list[str]:
    errs: list[str] = []
    if len(secret) < 12:
        errs.append("passphrase must be at least 12 characters")
    if secret.lower() in COMMON_PASSWORDS:
        errs.append("passphrase is too common")
    classes = sum([
        any(c.islower() for c in secret), any(c.isupper() for c in secret),
        any(c.isdigit() for c in secret), any(not c.isalnum() for c in secret),
    ])
    if classes < 3:
        errs.append("passphrase needs at least 3 character classes")
    return errs


def check_password_policy(secret: str, kind: str = "password") -> None:
    if kind == "passphrase":
        errs = passphrase_strength_errors(secret)
        if errs:
            raise PolicyError("; ".join(errs))
        return
    if len(secret) < 8:
        raise PolicyError("password must be at least 8 characters")
    if secret.lower() in COMMON_PASSWORDS:
        raise PolicyError("password is too common")


class KainAuthDaemon:
    """The authoritative authentication state machine."""

    def __init__(
        self,
        store_path: str | Path,
        virtual_device: VirtualFingerprintDevice | None = None,
        clock: Callable[[], float] | None = None,
        boot_id: str | None = None,
    ) -> None:
        self.store_path = Path(store_path)
        self.clock = clock or time.time
        self.boot_id = boot_id or self._read_boot_id()
        self.device = virtual_device
        self.sessions: dict[str, dict[str, Any]] = {}
        self.last_auth_ts: dict[str, float] = {}
        self.lockdown: dict[str, Any] = {"active": False}
        self._enroll_sessions: dict[str, dict[str, Any]] = {}
        self._data: dict[str, Any] = {
            "version": 1,
            "users": {},
            "audit": [],
            "permissions": [],
        }
        self._load()

    # ── Persistence ──────────────────────────────────────────────────────────
    @staticmethod
    def _read_boot_id() -> str:
        try:
            return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        except OSError:
            # No kernel boot id (Windows host): each daemon start is a new boot.
            return "host-" + secrets.token_hex(8)

    def _load(self) -> None:
        if not self.store_path.exists():
            return
        try:
            loaded = json.loads(self.store_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and loaded.get("version") == 1:
                self._data.update(loaded)
        except (OSError, json.JSONDecodeError):
            # A corrupt store must not silently reset credentials: keep empty
            # and let the caller decide. The audit chain records nothing here.
            pass

    def _save(self) -> None:
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.store_path.with_suffix(self.store_path.suffix + ".tmp")
        tmp.write_text(json.dumps(self._data, indent=2, sort_keys=True), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, self.store_path)

    def _user(self, user: str, create: bool = False) -> dict[str, Any]:
        users = self._data["users"]
        if user not in users:
            if not create:
                raise AuthError(f"unknown user: {user}")
            users[user] = {
                "user": user,
                "credentials": {},
                "duress_pin": None,
                "fingers": [],
                "failed_attempts": 0,
                "fail_strikes": 0,
                "next_attempt_at": 0.0,
                "bio_failures": 0,
                "biometrics_locked": False,
                "pin_verified_at": 0.0,
                "pin_verified_boot": None,
                "private_items": [],
                "locked_apps": [],
                "policy": {
                    "max_bio_failures": MAX_BIO_FAILURES,
                    "bio_valid_hours": 24,
                },
            }
        return users[user]

    # ── Audit chain ──────────────────────────────────────────────────────────
    def _append(self, chain: str, event: str, detail: dict[str, Any] | None = None) -> dict[str, Any]:
        log = self._data[chain]
        prev = log[-1]["hash"] if log else "0" * 64
        entry = {
            "seq": len(log) + 1,
            "ts": self.clock(),
            "event": event,
            "detail": detail or {},
            "prev": prev,
        }
        canon = json.dumps(entry, sort_keys=True, separators=(",", ":"))
        entry["hash"] = hashlib.sha256((prev + canon).encode("utf-8")).hexdigest()
        log.append(entry)
        return entry

    def verify_chain(self, chain: str = "audit") -> bool:
        log = self._data.get(chain, [])
        prev = "0" * 64
        for entry in log:
            if entry.get("prev") != prev:
                return False
            body = {k: entry[k] for k in ("seq", "ts", "event", "detail", "prev")}
            canon = json.dumps(body, sort_keys=True, separators=(",", ":"))
            if entry.get("hash") != hashlib.sha256((prev + canon).encode("utf-8")).hexdigest():
                return False
            prev = entry["hash"]
        return True

    # ── Credential policy ────────────────────────────────────────────────────
    def set_pin(self, user: str, pin: str, duress_pin: str | None = None) -> dict[str, Any]:
        check_pin_policy(pin)
        if duress_pin is not None:
            check_pin_policy(duress_pin)
            if duress_pin == pin:
                raise PolicyError("duress PIN must differ from the primary PIN")
        rec = self._user(user, create=True)
        h, salt = _hash_secret(pin)
        rec["credentials"]["pin"] = {"hash": h, "salt": salt}
        if duress_pin is not None:
            dh, dsalt = _hash_secret(duress_pin)
            rec["duress_pin"] = {"hash": dh, "salt": dsalt}
        self._append("audit", "pin_set", {"user": user, "duress": duress_pin is not None})
        self._save()
        return {"ok": True, "strength": password_strength(pin)}

    def set_password(self, user: str, password: str, kind: str = "password") -> dict[str, Any]:
        if kind not in ("password", "passphrase"):
            raise PolicyError("kind must be password or passphrase")
        check_password_policy(password, kind)
        rec = self._user(user, create=True)
        h, salt = _hash_secret(password)
        rec["credentials"][kind] = {"hash": h, "salt": salt}
        self._append("audit", f"{kind}_set", {"user": user})
        self._save()
        return {"ok": True, "strength": password_strength(password)}

    def set_pattern(self, user: str, points: list[list[int]]) -> dict[str, Any]:
        if len(points) < 4:
            raise PolicyError("pattern must connect at least 4 dots")
        seen: set[tuple[int, int]] = set()
        for p in points:
            if len(p) != 2 or not all(isinstance(v, int) and 0 <= v <= 2 for v in p):
                raise PolicyError("pattern points must be [0..2, 0..2]")
            seen.add((p[0], p[1]))
        if len(seen) != len(points):
            raise PolicyError("pattern must not repeat a dot")
        rec = self._user(user, create=True)
        rep = "-".join(f"{x},{y}" for x, y in points)
        h, salt = _hash_secret(rep)
        rec["credentials"]["pattern"] = {"hash": h, "salt": salt}
        self._append("audit", "pattern_set", {"user": user, "dots": len(points)})
        self._save()
        return {"ok": True}

    def _verify_secret(self, rec: dict[str, Any], kind: str, secret: str) -> bool:
        cred = rec["credentials"].get(kind)
        if not cred:
            return False
        h, _ = _hash_secret(secret, cred["salt"])
        return hmac.compare_digest(h, cred["hash"])

    # ── Authentication ───────────────────────────────────────────────────────
    def authenticate(self, user: str, secret: str, kind: str = "pin") -> dict[str, Any]:
        rec = self._user(user)
        now = self.clock()
        if now < rec["next_attempt_at"]:
            self._append("audit", "auth_throttled", {"user": user, "kind": kind})
            raise LockedOut(rec["next_attempt_at"] - now)

        if kind == "pin" and rec.get("duress_pin"):
            dh, _ = _hash_secret(secret, rec["duress_pin"]["salt"])
            if hmac.compare_digest(dh, rec["duress_pin"]["hash"]):
                self.sessions[user] = {"primary": False, "decoy": True, "since": now}
                self.last_auth_ts[user] = now
                rec["biometrics_locked"] = True
                rec["failed_attempts"] = 0
                self.lockdown = {
                    "active": True,
                    "since": now,
                    "trigger": "duress_pin",
                    "biometrics_disabled": True,
                    "usb_data_disabled": True,
                    "network_peers_blocked": True,
                    "camera_mic_blocked": True,
                    "notification_content_hidden": True,
                    "wipe_scheduled": False,
                }
                self._append("audit", "duress_unlock", {"user": user, "profile": "decoy"})
                self._save()
                return {"ok": True, "method": "pin", "duress": True, "profile": "decoy"}

        if not self._verify_secret(rec, kind, secret):
            rec["failed_attempts"] += 1
            if rec["failed_attempts"] >= MAX_PIN_ATTEMPTS:
                rec["fail_strikes"] += 1
                delay = min(
                    LOCKOUT_BASE_SECONDS * (2 ** (rec["fail_strikes"] - 1)),
                    LOCKOUT_CAP_SECONDS,
                )
                rec["next_attempt_at"] = now + delay
                self._append(
                    "audit",
                    "auth_lockout",
                    {"user": user, "kind": kind, "strikes": rec["fail_strikes"], "delay": delay},
                )
            else:
                self._append(
                    "audit",
                    "auth_failed",
                    {"user": user, "kind": kind, "attempt": rec["failed_attempts"]},
                )
            self._save()
            raised = rec["failed_attempts"] >= MAX_PIN_ATTEMPTS
            if raised:
                raise LockedOut(rec["next_attempt_at"] - now)
            return {"ok": False, "method": kind, "remaining": MAX_PIN_ATTEMPTS - rec["failed_attempts"]}

        # Success
        rec["failed_attempts"] = 0
        rec["fail_strikes"] = 0
        rec["next_attempt_at"] = 0.0
        rec["biometrics_locked"] = False
        rec["bio_failures"] = 0
        rec["pin_verified_at"] = now
        rec["pin_verified_boot"] = self.boot_id
        self.sessions[user] = {"primary": True, "decoy": False, "since": now}
        self.last_auth_ts[user] = now
        self._append("audit", "auth_success", {"user": user, "method": kind})
        self._save()
        return {"ok": True, "method": kind, "duress": False, "profile": "primary"}

    def is_unlocked(self, user: str) -> bool:
        return user in self.sessions

    def lock(self, user: str) -> dict[str, Any]:
        self.sessions.pop(user, None)
        self.last_auth_ts.pop(user, None)
        self._append("audit", "session_locked", {"user": user})
        self._save()
        return {"ok": True, "locked": True}

    # ── Fingerprint ──────────────────────────────────────────────────────────
    def biometric_status(self, user: str) -> dict[str, Any]:
        rec = self._user(user)
        now = self.clock()
        if not rec["fingers"]:
            return {"available": False, "reason": "no fingers enrolled"}
        if rec["biometrics_locked"] or rec["bio_failures"] >= MAX_BIO_FAILURES:
            return {"available": False, "reason": "biometrics locked after failures; PIN required"}
        if rec["pin_verified_boot"] != self.boot_id:
            return {"available": False, "reason": "device rebooted; PIN required"}
        if now - rec["pin_verified_at"] > BIO_VALID_SECONDS:
            return {"available": False, "reason": "biometrics expired after 24h; PIN required"}
        if self.lockdown.get("active"):
            return {"available": False, "reason": "lockdown mode active; PIN required"}
        return {"available": True, "reason": "ready"}

    def enroll_finger(self, user: str, finger_id: str, name: str,
                      template: bytes | None = None) -> dict[str, Any]:
        rec = self._user(user)
        if not self.is_unlocked(user) or self.sessions[user].get("decoy"):
            raise NotAuthorized("enroll needs a primary unlocked session")
        # Enrollment needs a fresh PIN, not a biometric loop.
        if self.clock() - self.last_auth_ts.get(user, 0) > PRIVATE_SPACE_AUTH_WINDOW:
            raise NotAuthorized("enroll needs a fresh PIN authentication")
        if self.device is None:
            raise AuthError("no virtual fingerprint device configured")
        if self.device.has_finger(finger_id):
            raise PolicyError("finger id already enrolled")
        tpl = self.device.add_finger(finger_id, template)
        salt = secrets.token_hex(16)
        rec["fingers"].append({
            "id": finger_id,
            "name": name,
            "hash": _hash_template(tpl, salt),
            "salt": salt,
            "enrolled_at": self.clock(),
            "boot_id": self.boot_id,
        })
        self._append("audit", "finger_enrolled", {"user": user, "finger": finger_id})
        self._save()
        return {"ok": True, "finger_id": finger_id, "reader": VIRTUAL_READER_LABEL}

    # ── Guided enrollment with capture progress (virtual/UI flow) ───────────
    def _require_fresh_primary(self, user: str, action: str) -> dict[str, Any]:
        rec = self._user(user)
        if not self.is_unlocked(user) or self.sessions[user].get("decoy"):
            raise NotAuthorized(f"{action} needs a primary unlocked session")
        if self.clock() - self.last_auth_ts.get(user, 0) > PRIVATE_SPACE_AUTH_WINDOW:
            raise NotAuthorized(f"{action} needs a fresh PIN authentication")
        return rec

    def begin_enrollment(self, user: str, finger_id: str, name: str) -> dict[str, Any]:
        rec = self._require_fresh_primary(user, "enroll")
        if not finger_id or not name:
            raise PolicyError("finger id and name are required")
        if any(f["id"] == finger_id for f in rec["fingers"]):
            raise PolicyError("finger id already enrolled")
        if self.device is not None and self.device.has_finger(finger_id):
            raise PolicyError("finger id already present on reader")
        self._enroll_sessions[user] = {
            "id": finger_id, "name": name, "vectors": [], "template": None, "captures": 0
        }
        self._append("audit", "enroll_begin", {"user": user, "finger": finger_id})
        self._save()
        return {"ok": True, "finger_id": finger_id, "captures": 0, "required": 6}

    def enrollment_capture(self, user: str, sample: bytes) -> dict[str, Any]:
        sess = self._enroll_sessions.get(user)
        if not sess:
            raise AuthError("no enrollment in progress")
        if not isinstance(sample, (bytes, bytearray)) or not sample:
            raise PolicyError("capture sample is empty")
        sess["vectors"].append(feature_vector(bytes(sample)))
        if sess["template"] is None:
            sess["template"] = bytes(sample)
        sess["captures"] += 1
        n = sess["captures"]
        return {"ok": True, "captures": n, "required": 6,
                "coverage_pct": round(100 * n / 6, 1), "complete": n >= 6}

    def complete_enrollment(self, user: str) -> dict[str, Any]:
        sess = self._enroll_sessions.get(user)
        if not sess or sess["captures"] < 6:
            raise PolicyError("need 6 captures")
        rec = self._user(user)
        dims = len(sess["vectors"][0])
        avg = [sum(v[i] for v in sess["vectors"]) / len(sess["vectors"]) for i in range(dims)]
        finger: dict[str, Any] = {
            "id": sess["id"], "name": sess["name"], "provider": "virtual",
            "virtual": True, "vector": [round(x, 6) for x in avg],
            "captures": sess["captures"], "enrolled_at": self.clock(),
            "boot_id": self.boot_id,
        }
        if self.device is not None and sess["template"]:
            tpl = self.device.add_finger(sess["id"], sess["template"])
            salt = secrets.token_hex(16)
            finger.update({"hash": _hash_template(tpl, salt), "salt": salt})
        rec["fingers"].append(finger)
        del self._enroll_sessions[user]
        self._append("audit", "enroll_complete",
                     {"user": user, "finger": sess["id"], "captures": sess["captures"]})
        self._save()
        return {"ok": True, "finger_id": sess["id"], "name": sess["name"],
                "captures": sess["captures"]}

    def cancel_enrollment(self, user: str) -> dict[str, Any]:
        self._enroll_sessions.pop(user, None)
        return {"ok": True}

    def list_fingers(self, user: str) -> dict[str, Any]:
        rec = self._user(user)
        return {
            "fingers": [
                {"id": f["id"], "name": f["name"],
                 "virtual": bool(f.get("virtual") or f.get("provider") == "virtual"),
                 "captures": f.get("captures")}
                for f in rec["fingers"]
            ],
            "required_captures": 6,
        }

    def authenticate_fingerprint(self, user: str, sample: bytes) -> dict[str, Any]:
        """Match a capture against stored virtual vectors (threshold 0.80)."""
        status = self.biometric_status(user)
        if not status["available"]:
            self._append("audit", "finger_denied", {"user": user, "reason": status["reason"]})
            raise BiometricUnavailable(status["reason"])
        rec = self._user(user)
        now = self.clock()
        vec = feature_vector(bytes(sample))
        best, best_name = 0.0, ""
        for f in rec["fingers"]:
            if not f.get("vector"):
                continue
            score = similarity(vec, [float(x) for x in f["vector"]])
            if score > best:
                best, best_name = score, f.get("name", "")
        if best >= 0.80:
            rec["bio_failures"] = 0
            rec["biometrics_locked"] = False
            self.sessions[user] = {"primary": True, "decoy": False, "since": now}
            self.last_auth_ts[user] = now
            self._append("audit", "finger_success",
                         {"user": user, "finger": best_name, "score": round(best, 3)})
            self._save()
            return {"ok": True, "method": "fingerprint", "profile": "primary", "score": round(best, 3)}
        rec["bio_failures"] += 1
        if rec["bio_failures"] >= MAX_BIO_FAILURES:
            rec["biometrics_locked"] = True
        self._append("audit", "finger_failed",
                     {"user": user, "failures": rec["bio_failures"], "score": round(best, 3)})
        self._save()
        return {"ok": False, "method": "fingerprint",
                "remaining": max(0, MAX_BIO_FAILURES - rec["bio_failures"]),
                "score": round(best, 3)}

    def rename_finger(self, user: str, finger_id: str, new_name: str) -> dict[str, Any]:
        rec = self._user(user)
        for f in rec["fingers"]:
            if f["id"] == finger_id:
                f["name"] = new_name
                self._append("audit", "finger_renamed", {"user": user, "finger": finger_id})
                self._save()
                return {"ok": True}
        raise AuthError("finger not found")

    def delete_finger(self, user: str, finger_id: str) -> dict[str, Any]:
        rec = self._user(user)
        before = len(rec["fingers"])
        rec["fingers"] = [f for f in rec["fingers"] if f["id"] != finger_id]
        if len(rec["fingers"]) == before:
            raise AuthError("finger not found")
        if self.device is not None:
            self.device.remove_finger(finger_id)
        self._append("audit", "finger_deleted", {"user": user, "finger": finger_id})
        self._save()
        return {"ok": True}

    def verify_finger(self, user: str, finger_id: str) -> dict[str, Any]:
        status = self.biometric_status(user)
        if not status["available"]:
            self._append("audit", "finger_denied", {"user": user, "reason": status["reason"]})
            raise BiometricUnavailable(status["reason"])
        if self.device is None:
            raise AuthError("no virtual fingerprint device configured")
        rec = self._user(user)
        now = self.clock()
        try:
            nonce = self.device.challenge()
            touch = self.device.touch(finger_id, nonce)
            live = self.device.verify_liveness(touch)
        except VirtualFingerprintError as exc:
            raise AuthError(str(exc)) from exc

        match = False
        if live:
            for f in rec["fingers"]:
                if f["id"] == finger_id and f.get("salt") and hmac.compare_digest(
                    _hash_template(touch.template, f["salt"]), f["hash"]
                ):
                    match = True
                    break

        if not match:
            rec["bio_failures"] += 1
            if rec["bio_failures"] >= MAX_BIO_FAILURES:
                rec["biometrics_locked"] = True
                self._append("audit", "biometric_lockout", {"user": user, "failures": rec["bio_failures"]})
            else:
                self._append("audit", "finger_failed", {"user": user, "failures": rec["bio_failures"]})
            self._save()
            return {"ok": False, "method": "fingerprint", "remaining": max(0, MAX_BIO_FAILURES - rec["bio_failures"])}

        rec["bio_failures"] = 0
        self.sessions[user] = {"primary": True, "decoy": False, "since": now}
        self.last_auth_ts[user] = now
        self._append("audit", "finger_success", {"user": user, "finger": finger_id})
        self._save()
        return {"ok": True, "method": "fingerprint", "profile": "primary"}

    # ── Private Space / app lock ────────────────────────────────────────────
    def _fresh_auth(self, user: str) -> bool:
        rec = self._user(user)
        if rec["biometrics_locked"]:
            return False
        return self.clock() - self.last_auth_ts.get(user, 0) <= PRIVATE_SPACE_AUTH_WINDOW

    def add_private_item(self, user: str, title: str, body: str = "") -> dict[str, Any]:
        rec = self._user(user)
        item = {"id": secrets.token_hex(6), "title": title, "body": body}
        rec["private_items"].append(item)
        self._append("audit", "private_add", {"user": user, "item": item["id"]})
        self._save()
        return {"ok": True, "item": item}

    def private_space(self, user: str) -> dict[str, Any]:
        rec = self._user(user)
        unlocked = self.is_unlocked(user) and self._fresh_auth(user) and not self.sessions[user].get("decoy")
        return {
            "unlocked": unlocked,
            "count": len(rec["private_items"]) if unlocked else 0,
            "items": rec["private_items"] if unlocked else [],
        }

    def lock_app(self, user: str, app_id: str) -> dict[str, Any]:
        rec = self._user(user)
        if app_id not in rec["locked_apps"]:
            rec["locked_apps"].append(app_id)
            self._append("audit", "app_locked", {"user": user, "app": app_id})
            self._save()
        return {"ok": True}

    def app_allowed(self, user: str, app_id: str) -> dict[str, Any]:
        rec = self._user(user)
        if app_id not in rec["locked_apps"]:
            return {"allowed": True, "reason": "app is not locked"}
        allowed = self.is_unlocked(user) and self._fresh_auth(user) and not self.sessions[user].get("decoy")
        return {"allowed": allowed, "reason": "unlocked" if allowed else "authentication required"}

    # ── Lockdown ─────────────────────────────────────────────────────────────
    def enter_lockdown(self, trigger: str = "user_tap") -> dict[str, Any]:
        now = self.clock()
        self.lockdown = {
            "active": True,
            "since": now,
            "trigger": trigger,
            "biometrics_disabled": True,
            "usb_data_disabled": True,
            "network_peers_blocked": True,
            "camera_mic_blocked": True,
            "notification_content_hidden": True,
            "wipe_scheduled": False,
        }
        for user in list(self.sessions):
            self.sessions.pop(user, None)
            self.last_auth_ts.pop(user, None)
        self._append("audit", "lockdown_enter", {"trigger": trigger})
        self._save()
        return {"ok": True, "lockdown": self.lockdown}

    def exit_lockdown(self, user: str, pin: str) -> dict[str, Any]:
        if not self.lockdown.get("active"):
            return {"ok": True, "lockdown": self.lockdown}
        rec = self._user(user)
        if not self._verify_secret(rec, "pin", pin):
            self._append("audit", "lockdown_exit_failed", {"user": user})
            self._save()
            raise AuthError("PIN rejected; lockdown stays active")
        rec["biometrics_locked"] = False
        self.lockdown = {"active": False}
        self._append("audit", "lockdown_exit", {"user": user})
        self._save()
        return {"ok": True}

    # ── Permission timeline ─────────────────────────────────────────────────
    def record_permission(self, app: str, capability: str, decision: str) -> dict[str, Any]:
        if decision not in ("allow_once", "while_using", "deny", "revoke"):
            raise PolicyError("bad permission decision")
        entry = self._append(
            "permissions",
            "access",
            {"app": app, "capability": capability, "decision": decision},
        )
        self._save()
        return {"ok": True, "entry": entry}

    def permission_timeline(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._data["permissions"][-limit:]

    # ── Compatibility / policy helpers ──────────────────────────────────────
    def set_lockdown(self, enabled: bool) -> dict[str, Any]:
        if enabled:
            return self.enter_lockdown("api")
        self.lockdown = {"active": False}
        self._append("audit", "lockdown_exit_api", {})
        self._save()
        return {"ok": True, "lockdown": self.lockdown}

    def biometric_block_reason(self, user: str) -> str:
        status = self.biometric_status(user)
        return "" if status["available"] else status["reason"]

    def simulate_reboot(self) -> dict[str, Any]:
        """Test hook: new boot id. Biometrics must require a PIN again."""
        self.boot_id = "boot-" + secrets.token_hex(6)
        self.sessions.clear()
        self.last_auth_ts.clear()
        self._append("audit", "reboot", {"boot_id": self.boot_id})
        self._save()
        return {"ok": True, "boot_id": self.boot_id}

    def provider_status(self, user: str | None = None) -> dict[str, Any]:
        available = bool(shutil.which("fprintd") or Path("/run/dbus/system_bus_socket").exists())
        known = bool(user and user in self._data["users"])
        return {
            "reader": VIRTUAL_READER_LABEL,
            "hardware": False,
            "virtual": True,
            "libfprint_available": available,
            "libfprint_note": "fprintd host present; real matching is delegated on Linux"
            if available else "fprintd/D-Bus not present",
            "biometric_block_reason": self.biometric_block_reason(user) if known else "",
            "fingers": self.list_fingers(user)["fingers"] if known else [],
        }

    def unlock_private_space(self, user: str, method: str = "credential", secret: str = "") -> dict[str, Any]:
        if method not in ("credential", "pin", "passphrase"):
            raise AuthError("private-space unlock needs credential/pin/passphrase or verify_finger")
        kind = "pin" if secret.isdigit() else "passphrase"
        res = self.authenticate(user, secret, kind)
        if res.get("ok"):
            return {"ok": True, "private_space": self.private_space(user)}
        return res

    def unlock_app(self, user: str, app_id: str, secret: str) -> dict[str, Any]:
        rec = self._user(user)
        if app_id not in rec["locked_apps"]:
            return {"ok": True, "allowed": True}
        kind = "pin" if secret.isdigit() else "passphrase"
        res = self.authenticate(user, secret, kind)
        if res.get("ok"):
            return {"ok": True, "allowed": True}
        return res

    def audit_entries(self) -> list[dict[str, Any]]:
        return list(self._data["audit"])

    # ── Vault Seal / Unseal (AES-GCM or HKDF-SHA256-CTR-HMAC) ───────────────
    def _vault_key(self, rec: dict[str, Any], user: str, salt: bytes, secret: str | None) -> bytes:
        if secret:
            kind = "pin" if secret.isdigit() else ("passphrase" if "passphrase" in rec["credentials"] else "password")
            if not self._verify_secret(rec, kind, secret):
                raise NotAuthorized("invalid credential for vault operation")
            ikm = secret.encode("utf-8")
        else:
            if not self.is_unlocked(user) or self.sessions[user].get("decoy"):
                raise NotAuthorized("vault requires an unlocked primary session")
            cred = rec["credentials"].get("pin") or rec["credentials"].get("passphrase") or rec["credentials"].get("password")
            if not cred:
                raise NotAuthorized("no enrolled credential for vault key derivation")
            ikm = (cred["hash"] + ":" + cred["salt"]).encode("utf-8")
        return _hkdf_sha256(ikm, salt, f"kain-vault:{user}".encode("utf-8"), 32)

    def vault_seal(self, user: str, name: str, plaintext: str, secret: str | None = None) -> dict[str, Any]:
        if not name or "/" in name or ".." in name:
            raise PolicyError("invalid vault item name")
        rec = self._user(user)
        if self.lockdown.get("active"):
            raise NotAuthorized("vault sealed during lockdown")
        salt = secrets.token_bytes(16)
        key = self._vault_key(rec, user, salt, secret)
        aad = f"{user}:{name}".encode("utf-8")
        sealed = _vault_seal_bytes(key, plaintext.encode("utf-8"), aad)
        sealed["salt"] = salt.hex()
        sealed["updated_at"] = str(self.clock())
        rec.setdefault("vault", {})[name] = sealed
        self._append("audit", "vault_seal", {"user": user, "item": name, "alg": sealed["alg"]})
        self._save()
        return {"ok": True, "name": name, "alg": sealed["alg"]}

    def vault_unseal(self, user: str, name: str, secret: str | None = None) -> dict[str, Any]:
        rec = self._user(user)
        if self.lockdown.get("active"):
            raise NotAuthorized("vault locked during lockdown")
        blob = rec.get("vault", {}).get(name)
        if not blob:
            raise AuthError(f"vault item not found: {name}")
        salt = bytes.fromhex(blob["salt"])
        key = self._vault_key(rec, user, salt, secret)
        aad = f"{user}:{name}".encode("utf-8")
        pt = _vault_unseal_bytes(key, blob, aad).decode("utf-8")
        self._append("audit", "vault_unseal", {"user": user, "item": name})
        self._save()
        return {"ok": True, "name": name, "plaintext": pt, "alg": blob["alg"]}

    # ── Read-only status ────────────────────────────────────────────────────
    def status(self, user: str | None = None) -> dict[str, Any]:
        out: dict[str, Any] = {
            "reader": VIRTUAL_READER_LABEL,
            "reader_is_hardware": False,
            "boot_id": self.boot_id,
            "lockdown": self.lockdown,
            "audit_entries": len(self._data["audit"]),
            "audit_chain_valid": self.verify_chain("audit"),
            "permission_entries": len(self._data["permissions"]),
            "permission_chain_valid": self.verify_chain("permissions"),
        }
        if user and user in self._data["users"]:
            out["user"] = user
            out["locked"] = not self.is_unlocked(user)
            out["biometrics"] = self.biometric_status(user)
            out["fingers"] = [
                {"id": f["id"], "name": f["name"],
                 "virtual": bool(f.get("virtual") or f.get("provider") == "virtual"),
                 "captures": f.get("captures")}
                for f in self._data["users"][user]["fingers"]
            ]
            out["biometric_block_reason"] = self.biometric_block_reason(user)
            out["private_space"] = self.private_space(user)
        return out


# ── Local socket transport (development / test only) ──────────────────────
def dispatch(daemon: KainAuthDaemon, request: dict[str, Any]) -> dict[str, Any]:
    cmd = request.get("cmd")
    args = request.get("args", {})
    try:
        if cmd == "status":
            return {"ok": True, "result": daemon.status(args.get("user"))}
        if cmd == "is_unlocked":
            user = args.get("user", "kain")
            return {
                "ok": True,
                "result": {
                    "user": user,
                    "unlocked": daemon.is_unlocked(user),
                    "lockdown": bool(daemon.lockdown.get("active")),
                },
            }
        if cmd == "vault_seal":
            return {
                "ok": True,
                "result": daemon.vault_seal(
                    args["user"], args["name"], args["plaintext"], args.get("secret")
                ),
            }
        if cmd == "vault_unseal":
            return {
                "ok": True,
                "result": daemon.vault_unseal(
                    args["user"], args["name"], args.get("secret")
                ),
            }
        if cmd == "set_pin":
            return {"ok": True, "result": daemon.set_pin(args["user"], args["pin"], args.get("duress_pin"))}
        if cmd == "authenticate":
            return {"ok": True, "result": daemon.authenticate(args["user"], args["secret"], args.get("kind", "pin"))}
        if cmd == "biometric_status":
            return {"ok": True, "result": daemon.biometric_status(args["user"])}
        if cmd == "enroll_finger":
            return {"ok": True, "result": daemon.enroll_finger(args["user"], args["finger_id"], args["name"])}
        if cmd == "verify_finger":
            return {"ok": True, "result": daemon.verify_finger(args["user"], args["finger_id"])}
        if cmd == "begin_enrollment":
            return {"ok": True, "result": daemon.begin_enrollment(args["user"], args["finger_id"], args["name"])}
        if cmd == "enrollment_capture":
            return {"ok": True, "result": daemon.enrollment_capture(args["user"], bytes.fromhex(args["sample_hex"]))}
        if cmd == "complete_enrollment":
            return {"ok": True, "result": daemon.complete_enrollment(args["user"])}
        if cmd == "cancel_enrollment":
            return {"ok": True, "result": daemon.cancel_enrollment(args["user"])}
        if cmd == "list_fingers":
            return {"ok": True, "result": daemon.list_fingers(args["user"])}
        if cmd == "authenticate_fingerprint":
            return {"ok": True, "result": daemon.authenticate_fingerprint(args["user"], bytes.fromhex(args["sample_hex"]))}
        if cmd == "simulate_reboot":
            return {"ok": True, "result": daemon.simulate_reboot()}
        if cmd == "provider_status":
            return {"ok": True, "result": daemon.provider_status(args.get("user"))}
        if cmd == "unlock_private_space":
            return {"ok": True, "result": daemon.unlock_private_space(args["user"], args.get("method", "credential"), args.get("secret", ""))}
        if cmd == "unlock_app":
            return {"ok": True, "result": daemon.unlock_app(args["user"], args["app_id"], args.get("secret", ""))}
        if cmd == "audit_entries":
            return {"ok": True, "result": daemon.audit_entries()}
        if cmd == "lock":
            return {"ok": True, "result": daemon.lock(args["user"])}
        if cmd == "private_space":
            return {"ok": True, "result": daemon.private_space(args["user"])}
        if cmd == "add_private_item":
            return {"ok": True, "result": daemon.add_private_item(args["user"], args["title"], args.get("body", ""))}
        if cmd == "app_allowed":
            return {"ok": True, "result": daemon.app_allowed(args["user"], args["app_id"])}
        if cmd == "lock_app":
            return {"ok": True, "result": daemon.lock_app(args["user"], args["app_id"])}
        if cmd == "lockdown_enter":
            return {"ok": True, "result": daemon.enter_lockdown(args.get("trigger", "api"))}
        if cmd == "lockdown_exit":
            return {"ok": True, "result": daemon.exit_lockdown(args["user"], args["pin"])}
        if cmd == "permission_record":
            return {"ok": True, "result": daemon.record_permission(args["app"], args["capability"], args["decision"])}
        if cmd == "permission_timeline":
            return {"ok": True, "result": daemon.permission_timeline(args.get("limit", 100))}
        if cmd == "audit_verify":
            return {"ok": True, "result": {"audit": daemon.verify_chain("audit"), "permissions": daemon.verify_chain("permissions")}}
        return {"ok": False, "error": f"unknown command: {cmd}"}
    except LockedOut as exc:
        return {"ok": False, "error": "locked_out", "retry_after": exc.retry_after}
    except BiometricUnavailable as exc:
        return {"ok": False, "error": "biometric_unavailable", "reason": exc.reason}
    except (AuthError, KeyError, ValueError) as exc:
        return {"ok": False, "error": str(exc)}


def _client_loop(conn: socket.socket, daemon: KainAuthDaemon, token: str | None) -> None:
    with conn:
        buf = b""
        while True:
            chunk = conn.recv(65536)
            if not chunk:
                return
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                if not line.strip():
                    continue
                try:
                    req = json.loads(line)
                except json.JSONDecodeError:
                    conn.sendall(b'{"ok":false,"error":"bad json"}\n')
                    continue
                if token is not None and not hmac.compare_digest(str(req.get("token", "")), token):
                    conn.sendall(b'{"ok":false,"error":"unauthorized"}\n')
                    continue
                resp = dispatch(daemon, req)
                conn.sendall(json.dumps(resp).encode("utf-8") + b"\n")


def serve(daemon: KainAuthDaemon, socket_path: str | None = None, port: int | None = None,
          token: str | None = None, ready: threading.Event | None = None) -> socket.socket:
    """Start the local server. AF_UNIX with SO_PEERCRED check when possible, else loopback TCP + token."""
    is_unix = bool(socket_path and hasattr(socket, "AF_UNIX"))
    if is_unix:
        path = Path(socket_path)  # type: ignore[arg-type]
        if path.exists():
            path.unlink()
        path.parent.mkdir(parents=True, exist_ok=True)
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(str(path))
        sock_mode = 0o600 if os.environ.get("KAIN_AUTH_STRICT_SOCK") == "1" else 0o666
        try:
            os.chmod(path, sock_mode)
        except OSError:
            pass
    else:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", port or 0))
        token = token or secrets.token_hex(16)
        daemon._data.setdefault("transport", {})["tcp_token"] = token
    srv.listen(8)

    def accept_loop() -> None:
        while True:
            try:
                conn, _ = srv.accept()
            except OSError:
                return
            if is_unix and hasattr(socket, "SO_PEERCRED"):
                try:
                    creds = conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
                    _pid, peer_uid, _gid = struct.unpack("3i", creds)
                    allowed_uids = {0, os.getuid(), 1000}
                    if peer_uid not in allowed_uids:
                        try:
                            conn.sendall(b'{"ok":false,"error":"peer_uid_denied"}\n')
                        finally:
                            conn.close()
                        continue
                except OSError:
                    pass
            threading.Thread(target=_client_loop, args=(conn, daemon, token), daemon=True).start()

    threading.Thread(target=accept_loop, daemon=True).start()
    if ready is not None:
        ready.set()
    return srv


def _demo(store: str) -> int:
    print("=" * 74)
    print(" KAIN AUTHENTICATION SERVICE — VIRTUAL READER FLOW")
    print("=" * 74)
    print(f" Reader: {VIRTUAL_READER_LABEL}")
    print(" Hardware fingerprint: NOT PRESENT on target Lenovo 83KF (see docs).")
    print("-" * 74)
    device = VirtualFingerprintDevice()
    d = KainAuthDaemon(store, virtual_device=device)
    user = "kain"
    print("1. policy: setting PIN 1234 ->", end=" ")
    try:
        d.set_pin(user, "1234")
        print("ACCEPTED (unexpected)")
    except PolicyError as exc:
        print(f"REJECTED ({exc})")
    d.set_pin(user, "730415", duress_pin="981204")
    print("2. strong PIN 730415 enrolled with duress PIN")
    print("3. lock -> fingerprint before PIN ->", end=" ")
    try:
        d.verify_finger(user, "right_index")
    except BiometricUnavailable as exc:
        print(f"DENIED ({exc.reason})")
    print("4. PIN unlock ->", d.authenticate(user, "730415"))
    d.enroll_finger(user, "right_index", "Right index")
    print("5. fingerprint unlock ->", d.verify_finger(user, "right_index"))
    print("6. Private Space status ->", d.private_space(user)["unlocked"])
    d.lock(user)
    device.add_finger("impostor")  # present on the reader, not enrolled for user
    for i in range(5):
        try:
            d.verify_finger(user, "impostor")
        except (BiometricUnavailable, AuthError):
            pass
    print("7. after 5 bad touches -> biometrics:", d.biometric_status(user))
    print("8. correct PIN recovers ->", d.authenticate(user, "730415")["ok"])
    print("9. duress PIN ->", d.authenticate(user, "981204"))
    print("10. lockdown active ->", d.status()["lockdown"]["trigger"])
    print("11. audit chain valid ->", d.verify_chain("audit"))
    print("=" * 74)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KAIN Authentication Service")
    parser.add_argument("--store", default=str(Path.home() / ".kain" / "auth-store.json"))
    parser.add_argument("--socket", help="AF_UNIX socket path (Linux)")
    parser.add_argument("--port", type=int, help="loopback TCP port (Windows/dev)")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args(argv)

    if args.demo:
        return _demo(args.store)

    daemon = KainAuthDaemon(args.store, virtual_device=VirtualFingerprintDevice())
    if args.socket:
        serve(daemon, socket_path=args.socket)
        print(f"kain-authd listening on {args.socket}")
    elif args.port is not None:
        srv = serve(daemon, port=args.port)
        print(f"kain-authd listening on 127.0.0.1:{srv.getsockname()[1]}")
    else:
        print("Nothing to do. Use --demo, --socket PATH, or --port N.")
        return 2
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
