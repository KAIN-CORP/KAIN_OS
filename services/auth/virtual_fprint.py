#!/usr/bin/env python3
"""
virtual_fprint.py — KAIN_OS Virtual Fingerprint Reader (software test fixture)

WHAT THIS IS
  A deterministic, clearly labelled software fixture that stands in for a
  libfprint fingerprint device when no physical reader exists (QEMU has none).

WHAT THIS IS NOT
  It is not a fingerprint driver and it does not read real fingers. It exists
  so the complete KAIN authentication flow (enroll, verify, lockout, replay
  rejection) can be exercised and tested. Hardware fingerprint support is
  UNVERIFIED and requires a real reader supported by libfprint/fprintd.

REPLAY PROTECTION
  Each verification needs a fresh nonce from the daemon. The fixture signs
  (finger_id || nonce) with a per-process secret. A recorded touch cannot be
  replayed because the old nonce is no longer outstanding.

SPDX-License-Identifier: Apache-2.0
"""

from __future__ import annotations

import hashlib
import hmac
import math
import os
import secrets
import time
from dataclasses import dataclass


VIRTUAL_READER_LABEL = (
    "KAIN VIRTUAL FINGERPRINT READER (SOFTWARE TEST FIXTURE — NOT HARDWARE)"
)


class VirtualFingerprintError(Exception):
    """Raised when the fixture rejects a request (bad nonce, unknown finger)."""


@dataclass(frozen=True)
class TouchResult:
    finger_id: str
    template: bytes      # stand-in for a libfprint template
    nonce: str
    mac: str             # proves liveness for this nonce


def feature_vector(sample: bytes, dims: int = 128) -> list[float]:
    """Turn a sample into a unit-length vector for the virtual matcher."""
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


def similarity(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


class VirtualFingerprintDevice:
    """
    Software fingerprint fixture.

    The "template" is random data made at enrollment time. It has the same
    role as a libfprint template: a non-reversible biometric reference.
    """

    label = VIRTUAL_READER_LABEL
    is_hardware = False

    def __init__(self, secret: bytes | None = None) -> None:
        self._secret = secret or secrets.token_bytes(32)
        self._templates: dict[str, bytes] = {}
        self._outstanding: dict[str, float] = {}
        self._nonce_ttl_sec = 120.0

    # ── Fixture-local lifecycle ──────────────────────────────────────────────
    def add_finger(self, finger_id: str, template: bytes | None = None) -> bytes:
        """Create a finger. Returns the template bytes to hand to the daemon."""
        tpl = template or secrets.token_bytes(32)
        self._templates[finger_id] = tpl
        return tpl

    def remove_finger(self, finger_id: str) -> None:
        self._templates.pop(finger_id, None)

    def has_finger(self, finger_id: str) -> bool:
        return finger_id in self._templates

    # ── Touch protocol ───────────────────────────────────────────────────────
    def challenge(self) -> str:
        nonce = secrets.token_hex(16)
        self._outstanding[nonce] = time.time()
        self._expire_nonces()
        return nonce

    def touch(self, finger_id: str, nonce: str) -> TouchResult:
        """Simulate one finger touch against an outstanding nonce."""
        self._expire_nonces()
        if nonce not in self._outstanding:
            raise VirtualFingerprintError("unknown or expired nonce (replay rejected)")
        if finger_id not in self._templates:
            raise VirtualFingerprintError(f"unknown finger: {finger_id}")
        del self._outstanding[nonce]
        tpl = self._templates[finger_id]
        mac = hmac.new(
            self._secret, finger_id.encode() + b"|" + nonce.encode(), hashlib.sha256
        ).hexdigest()
        return TouchResult(finger_id=finger_id, template=tpl, nonce=nonce, mac=mac)

    def verify_liveness(self, result: TouchResult) -> bool:
        expected = hmac.new(
            self._secret,
            result.finger_id.encode() + b"|" + result.nonce.encode(),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, result.mac)

    def _expire_nonces(self) -> None:
        now = time.time()
        stale = [n for n, t in self._outstanding.items() if now - t > self._nonce_ttl_sec]
        for n in stale:
            del self._outstanding[n]


if __name__ == "__main__":
    dev = VirtualFingerprintDevice()
    tpl = dev.add_finger("demo_finger")
    n = dev.challenge()
    r = dev.touch("demo_finger", n)
    print(f"{VIRTUAL_READER_LABEL}")
    print(f"enrolled template bytes: {len(tpl)}")
    print(f"touch accepted: {dev.verify_liveness(r)}")
    try:
        dev.touch("demo_finger", n)
    except VirtualFingerprintError as exc:
        print(f"replay rejected: {exc}")
