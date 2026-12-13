#!/usr/bin/env python3
"""
kain_authd.py — KAIN Authentication Service core (VM-verifiable logic).

One consistent broker for PIN/passphrase, fingerprint (virtual fixture here;
libfprint/fprintd on Linux hardware), app lock, Private Space, lockdown and
duress-decoy policy. Production wiring (PAM / polkit / D-Bus / fprintd) happens
on the Linux image; this module is the testable policy core and is explicitly
labelled VERIFIED-ON-VM only for the virtual fixture. Hardware fingerprint is
UNVERIFIED-ON-HARDWARE until a supported reader is probed (see
services/hardware/kain_fingerprint_report.py).

Security rules enforced here (not in UI):
  * biometric use requires a recent credential success: same boot session,
    < 24 h old, and < 5 consecutive biometric failures (else PIN required);
  * exponential throttling on credential and biometric failures;
  * PIN/passphrase strength policy, common-PIN rejection;
  * tamper-evident hash-chained audit log;
  * lockdown disables biometrics and locks Private Space/apps;
  * duress PIN opens a *decoy* (no irreversible wipe by default).

Fingerprint templates: the VIRTUAL provider stores only an averaged synthetic
feature vector (test fixture). The libfprint provider stores nothing — it
delegates matching to fprintd and keeps only finger names/ids.

Apache-2.0 | KAIN CORP (original KAIN_OS code; no third-party code copied)
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import secrets
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]

PBKDF2_ITERATIONS_DEFAULT = 600_000
MAX_BIOMETRIC_FAILURES = 5
BIOMETRIC_CREDENTIAL_TTL_SEC = 24 * 3600
ENROLL_CAPTURES_REQUIRED = 6
VIRTUAL_MATCH_THRESHOLD = 0.80

COMMON_PINS = {
    "000000", "111111", "123456", "1234567", "12345678", "654321", "11111111",
    "00000000", "123123", "112233", "121212", "666666", "888888", "999999",
    "12345", "54321", "00000", "11111", "1234", "4321", "1111", "0000",
}


def _is_sequence(pin: str) -> bool:
    if len(pin) < 5 or not pin.isdigit():
        return False
    diffs = {int(pin[i + 1]) - int(pin[i]) for i in range(len(pin) - 1)}
    return diffs in ({1}, {-1})


def pin_strength_errors(pin: str) -> list[str]:
    errs = []
    if not (6 <= len(pin) <= 12):
        errs.append("PIN must be 6-12 digits")
    if not pin.isdigit():
        errs.append("PIN must be digits only")
    if pin in COMMON_PINS:
        errs.append("PIN is too common")
    if _is_sequence(pin):
        errs.append("PIN must not be a simple sequence")
    if len(set(pin)) == 1 and len(pin) >= 6:
        errs.append("PIN must not repeat one digit")
    return errs


def passphrase_strength_errors(pw: str) -> list[str]:
    errs = []
    if len(pw) < 12:
        errs.append("passphrase must be at least 12 characters")
    if pw.lower() in {"password1234", "kainosdefault", "changeme1234", "123456789012"}:
        errs.append("passphrase is too common")
    classes = sum([
        any(c.islower() for c in pw), any(c.isupper() for c in pw),
        any(c.isdigit() for c in pw), any(not c.isalnum() for c in pw),
    ])
    if classes < 3:
        errs.append("passphrase needs at least 3 character classes")
    return errs


@dataclass
class AuthResult:
    status: str  # SUCCESS | FAIL | DURESS | CREDENTIAL_REQUIRED | LOCKED_OUT | UNAVAILABLE | LOCKDOWN
    reason: str = ""
    retry_after_sec: float = 0.0
    finger_name: str = ""


# --------------------------------------------------------------------------
# Virtual fingerprint fixture (QEMU/VM testing only; clearly labelled)
# --------------------------------------------------------------------------
class VirtualFingerprintProvider:
    """Deterministic synthetic matcher for VM tests. NOT a real biometric."""

    name = "virtual"
    is_virtual = True

    @staticmethod
    def feature_vector(sample: bytes, dims: int = 128) -> list[float]:
        vec = [0.0] * dims
        if not sample:
            return vec
        data = bytes(sample)
        for i in range(len(data) - 3):
            h = hashlib.sha256(data[i:i + 4]).digest()
            idx = int.from_bytes(h[:2], "big") % dims
            vec[idx] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    @staticmethod
    def similarity(a: list[float], b: list[float]) -> float:
        return sum(x * y for x, y in zip(a, b))


class LibfprintProvider:
    """Real-hardware provider stub: delegates to fprintd on Linux.

    On this Windows host (and any host without fprintd/D-Bus) every operation
    honestly reports UNAVAILABLE. Matching/enrolment over D-Bus is wired on
    the Linux image; templates never enter this process.
    """

    name = "libfprint"
    is_virtual = False

    def available(self) -> bool:
        return shutil.which("fprintd") is not None or Path("/run/dbus/system_bus_socket").exists()

    def status(self) -> dict:
        return {
            "provider": self.name,
            "available": self.available(),
            "detail": "fprintd present; D-Bus enrol/verify wired on Linux image"
            if self.available() else "fprintd/D-Bus not present on this host (Windows/QEMU without reader)",
        }


# --------------------------------------------------------------------------
# KAIN Authentication Service
# --------------------------------------------------------------------------
class KainAuthService:
    def __init__(self, store_path: Optional[Path] = None, audit_path: Optional[Path] = None,
                 *, provider: str = "virtual", clock: Callable[[], float] = time.time,
                 pbkdf2_iterations: int = PBKDF2_ITERATIONS_DEFAULT,
                 on_duress: Optional[Callable[[], None]] = None):
        self.store_path = Path(store_path or (ROOT_DIR / "security" / "auth" / "kain_auth_store.json"))
        self.audit_path = Path(audit_path or (ROOT_DIR / "security" / "auth" / "kain_auth_audit.jsonl"))
        self.clock = clock
        self.iterations = int(pbkdf2_iterations)
        self.on_duress = on_duress
        self.provider_name = provider
        self.virtual = VirtualFingerprintProvider()
        self.libfprint = LibfprintProvider()
        # A fresh service instance == a fresh boot session (biometric gating).
        self.boot_session_id = secrets.token_hex(8)
        self._enroll_session: dict = {}
        self.state: dict = {
            "pin_hash": None, "pin_salt": None,
            "passphrase_hash": None, "passphrase_salt": None,
            "duress_pin_hash": None, "duress_salt": None,
            "fingers": [],  # {id,name,provider,vector? (virtual only)}
            "credential_failures": 0, "biometric_failures": 0,
            "credential_next_at": 0.0, "biometric_next_at": 0.0,
            "last_credential_auth_ts": 0.0, "last_credential_boot": "",
            "lockdown": False,
            "private_space_unlocked": False,
            "app_locks": {},  # app_id -> required: credential|biometric
            "duress_triggered": False,
        }
        self._load()

    # -- storage / audit ----------------------------------------------------
    def _load(self) -> None:
        try:
            if self.store_path.exists():
                data = json.loads(self.store_path.read_text(encoding="utf-8"))
                self.state.update(data)
        except Exception:
            pass

    def _save(self) -> None:
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self.state["private_space_unlocked"] = bool(self.state.get("private_space_unlocked"))
        self.store_path.write_text(json.dumps(self.state, indent=2), encoding="utf-8")

    def _audit(self, event: str, result: str, detail: str = "") -> None:
        prev = "0" * 64
        try:
            if self.audit_path.exists():
                lines = [l for l in self.audit_path.read_text(encoding="utf-8").splitlines() if l.strip()]
                if lines:
                    prev = json.loads(lines[-1]).get("hash", prev)
        except Exception:
            prev = "0" * 64
        rec = {"ts": round(self.clock(), 3), "event": event, "result": result,
               "detail": detail, "boot": self.boot_session_id, "prev": prev}
        rec["hash"] = hashlib.sha256((prev + json.dumps(rec, sort_keys=True)).encode()).hexdigest()
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.audit_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    def verify_audit_chain(self) -> bool:
        if not self.audit_path.exists():
            return True
        prev = "0" * 64
        for line in self.audit_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("prev") != prev:
                return False
            body = {k: v for k, v in rec.items() if k != "hash"}
            expect = hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()
            if not hmac.compare_digest(expect, rec.get("hash", "")):
                return False
            prev = rec["hash"]
        return True

    def audit_events(self) -> list[dict]:
        if not self.audit_path.exists():
            return []
        return [json.loads(l) for l in self.audit_path.read_text(encoding="utf-8").splitlines() if l.strip()]

    # -- credential helpers -------------------------------------------------
    def _derive(self, secret: str, salt: str) -> str:
        return hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt.encode("utf-8"), self.iterations).hex()

    def _throttle(self, kind: str) -> float:
        now = self.clock()
        nxt = float(self.state.get(f"{kind}_next_at", 0.0) or 0.0)
        return max(0.0, nxt - now)

    def _record_credential_failure(self) -> None:
        n = int(self.state.get("credential_failures", 0)) + 1
        self.state["credential_failures"] = n
        delay = min(300.0, float(2 ** min(n - 1, 8)))
        self.state["credential_next_at"] = self.clock() + delay
        self._save()

    def _record_biometric_failure(self) -> None:
        n = int(self.state.get("biometric_failures", 0)) + 1
        self.state["biometric_failures"] = n
        delay = min(60.0, float(2 ** min(n - 1, 6)))
        self.state["biometric_next_at"] = self.clock() + delay
        self._save()

    def _credential_success(self) -> None:
        self.state["credential_failures"] = 0
        self.state["credential_next_at"] = 0.0
        self.state["biometric_failures"] = 0
        self.state["biometric_next_at"] = 0.0
        self.state["last_credential_auth_ts"] = self.clock()
        self.state["last_credential_boot"] = self.boot_session_id
        self._save()

    def set_pin(self, pin: str, duress_pin: Optional[str] = None) -> AuthResult:
        errs = pin_strength_errors(pin)
        if errs:
            self._audit("SET_PIN", "FAIL", "; ".join(errs))
            return AuthResult("FAIL", "; ".join(errs))
        salt = secrets.token_hex(16)
        self.state["pin_salt"] = salt
        self.state["pin_hash"] = self._derive(pin, salt)
        if duress_pin:
            derrs = pin_strength_errors(duress_pin) + (["duress PIN must differ from PIN"] if duress_pin == pin else [])
            if derrs:
                self._audit("SET_DURESS", "FAIL", "; ".join(derrs))
                return AuthResult("FAIL", "; ".join(derrs))
            dsalt = secrets.token_hex(16)
            self.state["duress_salt"] = dsalt
            self.state["duress_pin_hash"] = self._derive(duress_pin, dsalt)
        self._save()
        self._audit("SET_PIN", "PASS", "PIN enrolled")
        return AuthResult("SUCCESS")

    def set_passphrase(self, pw: str) -> AuthResult:
        errs = passphrase_strength_errors(pw)
        if errs:
            self._audit("SET_PASSPHRASE", "FAIL", "; ".join(errs))
            return AuthResult("FAIL", "; ".join(errs))
        salt = secrets.token_hex(16)
        self.state["passphrase_salt"] = salt
        self.state["passphrase_hash"] = self._derive(pw, salt)
        self._save()
        self._audit("SET_PASSPHRASE", "PASS", "passphrase enrolled")
        return AuthResult("SUCCESS")

    def authenticate_credential(self, kind: str, secret: str) -> AuthResult:
        """kind: 'pin' | 'passphrase'. Duress PIN returns DURESS (decoy)."""
        wait = self._throttle("credential")
        if wait > 0:
            self._audit("AUTH_CREDENTIAL", "FAIL", f"throttled {wait:.1f}s")
            return AuthResult("FAIL", "throttled; wait before retrying", wait)
        if kind == "pin":
            if self.state.get("duress_pin_hash") and self.state.get("duress_salt"):
                dh = self._derive(secret, self.state["duress_salt"])
                if hmac.compare_digest(dh, self.state["duress_pin_hash"]):
                    self.state["duress_triggered"] = True
                    self.state["private_space_unlocked"] = False
                    self._save()
                    self._audit("AUTH_CREDENTIAL", "DURESS", "duress PIN: decoy profile, real space stays locked")
                    if self.on_duress:
                        self.on_duress()
                    return AuthResult("DURESS", "decoy profile opened; real data remains locked")
            if not self.state.get("pin_hash"):
                return AuthResult("FAIL", "no PIN enrolled")
            ok = hmac.compare_digest(self._derive(secret, self.state["pin_salt"]), self.state["pin_hash"])
        elif kind == "passphrase":
            if not self.state.get("passphrase_hash"):
                return AuthResult("FAIL", "no passphrase enrolled")
            ok = hmac.compare_digest(self._derive(secret, self.state["passphrase_salt"]), self.state["passphrase_hash"])
        else:
            return AuthResult("FAIL", "unknown credential kind")
        if ok:
            self._credential_success()
            self._audit("AUTH_CREDENTIAL", "SUCCESS", kind)
            return AuthResult("SUCCESS")
        self._record_credential_failure()
        self._audit("AUTH_CREDENTIAL", "FAIL", kind)
        return AuthResult("FAIL", "invalid credential", self._throttle("credential"))

    # -- biometric gating ---------------------------------------------------
    def biometric_block_reason(self) -> str:
        if self.state.get("lockdown"):
            return "LOCKDOWN"
        if not self.state.get("last_credential_boot"):
            return "CREDENTIAL_REQUIRED"
        if self.state.get("last_credential_boot") != self.boot_session_id:
            return "CREDENTIAL_REQUIRED_AFTER_REBOOT"
        if self.clock() - float(self.state.get("last_credential_auth_ts", 0.0)) > BIOMETRIC_CREDENTIAL_TTL_SEC:
            return "CREDENTIAL_REQUIRED_AFTER_24H"
        if int(self.state.get("biometric_failures", 0)) >= MAX_BIOMETRIC_FAILURES:
            return "CREDENTIAL_REQUIRED_AFTER_5_FAILURES"
        if self._throttle("biometric") > 0:
            return "THROTTLED"
        return ""

    def biometric_allowed(self) -> bool:
        return self.biometric_block_reason() == ""

    # -- fingerprint enrolment (virtual fixture / libfprint names only) -----
    def begin_enrollment(self, finger_name: str) -> AuthResult:
        if self.provider_name != "virtual" and not self.libfprint.available():
            self._audit("ENROLL_BEGIN", "UNAVAILABLE", "libfprint/fprintd not present")
            return AuthResult("UNAVAILABLE", "fprintd not present on this host; virtual fixture available instead")
        if self.biometric_block_reason() and self.state.get("last_credential_boot") != self.boot_session_id:
            self._audit("ENROLL_BEGIN", "FAIL", "credential auth required before enrolment")
            return AuthResult("CREDENTIAL_REQUIRED", "authenticate with PIN/passphrase before enrolment")
        self._enroll_session = {"name": finger_name or "Finger", "vectors": [], "captures": 0}
        self._audit("ENROLL_BEGIN", "PASS", finger_name)
        return AuthResult("SUCCESS")

    def enrollment_capture(self, sample: bytes) -> dict:
        if not self._enroll_session:
            return {"status": "FAIL", "reason": "no enrolment in progress"}
        if self.provider_name == "virtual":
            self._enroll_session["vectors"].append(self.virtual.feature_vector(bytes(sample)))
        self._enroll_session["captures"] += 1
        n = self._enroll_session["captures"]
        return {"status": "SUCCESS", "captures": n, "required": ENROLL_CAPTURES_REQUIRED,
                "coverage_pct": round(100.0 * n / ENROLL_CAPTURES_REQUIRED, 1),
                "complete": n >= ENROLL_CAPTURES_REQUIRED}

    def complete_enrollment(self) -> AuthResult:
        s = self._enroll_session
        if not s or s.get("captures", 0) < ENROLL_CAPTURES_REQUIRED:
            return AuthResult("FAIL", f"need {ENROLL_CAPTURES_REQUIRED} captures")
        finger = {"id": f"fp_{secrets.token_hex(4)}", "name": s["name"],
                  "provider": self.provider_name, "enrolled_at": self.clock()}
        if self.provider_name == "virtual" and s.get("vectors"):
            dims = len(s["vectors"][0])
            avg = [sum(v[i] for v in s["vectors"]) / len(s["vectors"]) for i in range(dims)]
            finger["vector"] = [round(x, 6) for x in avg]
        self.state.setdefault("fingers", []).append(finger)
        self._enroll_session = {}
        self._save()
        self._audit("ENROLL_COMPLETE", "PASS", finger["name"])
        return AuthResult("SUCCESS", finger_name=finger["name"])

    def rename_finger(self, finger_id: str, new_name: str) -> bool:
        for f in self.state.get("fingers", []):
            if f.get("id") == finger_id:
                f["name"] = new_name; self._save(); self._audit("FINGER_RENAME", "PASS", new_name); return True
        return False

    def delete_finger(self, finger_id: str) -> bool:
        before = len(self.state.get("fingers", []))
        self.state["fingers"] = [f for f in self.state.get("fingers", []) if f.get("id") != finger_id]
        changed = len(self.state["fingers"]) != before
        if changed:
            self._save(); self._audit("FINGER_DELETE", "PASS", finger_id)
        return changed

    def list_fingers(self) -> list[dict]:
        return [{"id": f.get("id"), "name": f.get("name"), "provider": f.get("provider"),
                 "virtual": f.get("provider") == "virtual"} for f in self.state.get("fingers", [])]

    def authenticate_fingerprint(self, sample: Optional[bytes] = None) -> AuthResult:
        """Virtual path matches `sample`. Libfprint path: presence is delegated
        to fprintd on Linux; here it honestly reports UNAVAILABLE."""
        if self.state.get("lockdown"):
            self._audit("AUTH_FINGERPRINT", "LOCKDOWN", "lockdown: biometrics disabled")
            return AuthResult("LOCKDOWN", "lockdown mode: PIN/passphrase required")
        reason = self.biometric_block_reason()
        if reason:
            self._audit("AUTH_FINGERPRINT", "FAIL", reason)
            return AuthResult("CREDENTIAL_REQUIRED", reason)
        if self.provider_name != "virtual":
            if not self.libfprint.available():
                self._audit("AUTH_FINGERPRINT", "UNAVAILABLE", "fprintd not present")
                return AuthResult("UNAVAILABLE", "no fprintd reader on this host; use virtual fixture in VM")
            self._audit("AUTH_FINGERPRINT", "UNAVAILABLE", "libfprint D-Bus verify wired on Linux image")
            return AuthResult("UNAVAILABLE", "libfprint verify requires Linux fprintd (UNVERIFIED-ON-HARDWARE here)")
        if sample is None:
            return AuthResult("FAIL", "virtual sample required")
        vec = self.virtual.feature_vector(bytes(sample))
        best, best_name = 0.0, ""
        for f in self.state.get("fingers", []):
            if f.get("provider") != "virtual" or not f.get("vector"):
                continue
            score = self.virtual.similarity(vec, [float(x) for x in f["vector"]])
            if score > best:
                best, best_name = score, f.get("name", "")
        if best >= VIRTUAL_MATCH_THRESHOLD:
            self.state["biometric_failures"] = 0
            self.state["biometric_next_at"] = 0.0
            self._save()
            self._audit("AUTH_FINGERPRINT", "SUCCESS", f"{best_name} score={best:.3f}")
            return AuthResult("SUCCESS", finger_name=best_name)
        self._record_biometric_failure()
        self._audit("AUTH_FINGERPRINT", "FAIL", f"best={best:.3f}")
        if int(self.state.get("biometric_failures", 0)) >= MAX_BIOMETRIC_FAILURES:
            return AuthResult("CREDENTIAL_REQUIRED", "CREDENTIAL_REQUIRED_AFTER_5_FAILURES")
        return AuthResult("FAIL", "fingerprint did not match", self._throttle("biometric"))

    # -- lockdown / private space / app lock --------------------------------
    def set_lockdown(self, enabled: bool) -> AuthResult:
        self.state["lockdown"] = bool(enabled)
        if enabled:
            self.state["private_space_unlocked"] = False
        self._save()
        self._audit("LOCKDOWN", "PASS" if enabled else "PASS", "on" if enabled else "off")
        return AuthResult("SUCCESS")

    def unlock_private_space(self, method: str, secret: str = "", sample: Optional[bytes] = None) -> AuthResult:
        if method == "credential":
            r = self.authenticate_credential("pin" if len(secret) <= 12 and secret.isdigit() else "passphrase", secret)
            if r.status != "SUCCESS":
                return r
        elif method == "biometric":
            r = self.authenticate_fingerprint(sample)
            if r.status != "SUCCESS":
                return r
        else:
            return AuthResult("FAIL", "unknown unlock method")
        self.state["private_space_unlocked"] = True
        self._save()
        self._audit("PRIVATE_SPACE_UNLOCK", "SUCCESS", method)
        return AuthResult("SUCCESS")

    def lock_private_space(self) -> None:
        self.state["private_space_unlocked"] = False
        self._save()
        self._audit("PRIVATE_SPACE_LOCK", "PASS")

    def private_space_visible(self) -> bool:
        return bool(self.state.get("private_space_unlocked")) and not self.state.get("lockdown")

    def set_app_lock(self, app_id: str, required: str = "biometric") -> None:
        self.state.setdefault("app_locks", {})[app_id] = required
        self._save()
        self._audit("APP_LOCK_SET", "PASS", app_id)

    def unlock_app(self, app_id: str, method: str, secret: str = "", sample: Optional[bytes] = None) -> AuthResult:
        required = self.state.get("app_locks", {}).get(app_id)
        if not required:
            return AuthResult("SUCCESS", "no lock configured")
        if self.state.get("lockdown") or required == "credential":
            return self.authenticate_credential("pin" if secret.isdigit() else "passphrase", secret)
        if method == "biometric":
            return self.authenticate_fingerprint(sample)
        return self.authenticate_credential("pin" if secret.isdigit() else "passphrase", secret)

    def simulate_reboot(self) -> None:
        """New boot session: biometrics require credential again."""
        self.boot_session_id = secrets.token_hex(8)
        self.state["private_space_unlocked"] = False
        self._save()
        self._audit("REBOOT", "PASS", "new boot session; credential required for biometrics")

    def provider_status(self) -> dict:
        return {"selected": self.provider_name, "virtual_fixture": self.provider_name == "virtual",
                "libfprint": self.libfprint.status(),
                "biometric_block_reason": self.biometric_block_reason(),
                "fingers": self.list_fingers()}
