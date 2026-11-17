"""
kain_emergency_sos.py – KAIN_OS Section 32
Emergency SOS, Medical ID, Crash & Fall Detection, Duress PIN

iOS 18 / Android 15 / Apple Watch class safety system.
"""

from __future__ import annotations

import json
import logging
import sys
import threading
import time
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class EmergencyContact:
    name: str
    phone: str
    is_primary: bool = False


@dataclass
class MedicalID:
    name: str = ""
    blood_type: str = ""
    allergies: List[str] = field(default_factory=list)
    conditions: List[str] = field(default_factory=list)
    medications: List[str] = field(default_factory=list)
    emergency_contacts: List[EmergencyContact] = field(default_factory=list)
    donor_status: bool = False
    weight_kg: float = 0.0
    height_cm: float = 0.0


# ---------------------------------------------------------------------------
# Crash & Fall Detectors (simulated sensor processing)
# ---------------------------------------------------------------------------

class CrashDetector:
    """Simulates vehicle crash detection (like iOS 16+ crash detection)."""

    CRASH_THRESHOLD_G = 2.5  # g-force threshold for crash detection

    @classmethod
    def check_impact(cls, accel_g: float) -> bool:
        """Return True if the g-force reading indicates a crash.

        Args:
            accel_g: Peak acceleration in units of g (9.81 m/s²).

        Returns:
            True when accel_g exceeds the crash threshold.
        """
        detected = accel_g >= cls.CRASH_THRESHOLD_G
        if detected:
            logger.warning("CrashDetector: crash impact detected at %.2fg", accel_g)
        return detected


class FallDetector:
    """Simulates fall detection (Apple Watch fall detection algorithm)."""

    # Heuristic: free-fall phase (<0.5 g) followed by hard impact (>1.5 g)
    FREE_FALL_THRESHOLD_G = 0.5
    IMPACT_THRESHOLD_G = 1.5

    @classmethod
    def check_fall(cls, accel_data: List[float]) -> bool:
        """Return True if accel_data contains a fall signature.

        Args:
            accel_data: Time-series list of acceleration magnitudes in g.

        Returns:
            True when a free-fall → impact pattern is detected.
        """
        if len(accel_data) < 2:
            return False
        free_fall_seen = False
        for g in accel_data:
            if g < cls.FREE_FALL_THRESHOLD_G:
                free_fall_seen = True
            elif free_fall_seen and g >= cls.IMPACT_THRESHOLD_G:
                logger.warning("FallDetector: fall event detected")
                return True
        return False


# ---------------------------------------------------------------------------
# Emergency SOS Engine
# ---------------------------------------------------------------------------

SOS_METHODS = {"BUTTON_PRESS_5X", "SIDE_BUTTON_HOLD", "AUTO_CRASH_DETECT", "AUTO_FALL_DETECT"}


class EmergencySOS:
    """KAIN_OS Emergency SOS – iOS 18 / Android 15 / Apple Watch parity."""

    COUNTDOWN_SECONDS = 5

    def __init__(self, duress_pin: Optional[str] = None):
        self._medical_id: MedicalID = MedicalID()
        self._contacts: List[EmergencyContact] = []
        self._duress_pin: Optional[str] = duress_pin
        self._lockscreen_active: bool = False
        self._sos_active: bool = False
        self._cancelled: bool = False
        self._crash_detector = CrashDetector()
        self._fall_detector = FallDetector()

    # ------------------------------------------------------------------
    # Medical ID management
    # ------------------------------------------------------------------

    def set_medical_id(self, data: Dict[str, Any]) -> None:
        """Populate Medical ID from a dict."""
        contacts_raw = data.get("emergency_contacts", [])
        contacts = []
        for c in contacts_raw:
            if isinstance(c, EmergencyContact):
                contacts.append(c)
            else:
                contacts.append(EmergencyContact(**c))
        self._medical_id = MedicalID(
            name=data.get("name", ""),
            blood_type=data.get("blood_type", ""),
            allergies=data.get("allergies", []),
            conditions=data.get("conditions", []),
            medications=data.get("medications", []),
            emergency_contacts=contacts,
            donor_status=data.get("donor_status", False),
            weight_kg=data.get("weight_kg", 0.0),
            height_cm=data.get("height_cm", 0.0),
        )
        logger.info("Medical ID updated for %s", self._medical_id.name)

    def add_emergency_contact(self, contact: Dict[str, Any] | EmergencyContact) -> None:
        """Add an emergency contact."""
        if isinstance(contact, dict):
            contact = EmergencyContact(**contact)
        self._contacts.append(contact)
        logger.info("Emergency contact added: %s (%s)", contact.name, contact.phone)

    def get_medical_id_lockscreen_view(self) -> Dict[str, Any]:
        """Return a sanitised dict suitable for the lock-screen Medical ID card."""
        mid = self._medical_id
        primary = next((c for c in self._contacts if c.is_primary), None)
        return {
            "name": mid.name,
            "blood_type": mid.blood_type,
            "allergies": mid.allergies,
            "conditions": mid.conditions,
            "medications": mid.medications,
            "donor_status": mid.donor_status,
            "weight_kg": mid.weight_kg,
            "height_cm": mid.height_cm,
            "primary_contact": {"name": primary.name, "phone": primary.phone} if primary else None,
            "bypass_biometrics": True,
        }

    # ------------------------------------------------------------------
    # SOS trigger pipeline
    # ------------------------------------------------------------------

    def trigger_sos(
        self,
        method: str = "BUTTON_PRESS_5X",
        silent: bool = False,
    ) -> Dict[str, Any]:
        """Trigger Emergency SOS.

        Args:
            method:  One of SOS_METHODS.
            silent:  When True the alarm is suppressed (duress mode).

        Returns:
            A result dict describing what happened.
        """
        if method not in SOS_METHODS:
            raise ValueError(f"Unknown SOS method: {method!r}. Valid: {SOS_METHODS}")

        self._sos_active = True
        self._cancelled = False
        result: Dict[str, Any] = {"method": method, "silent": silent}

        logger.info("SOS triggered via %s (silent=%s)", method, silent)

        # Step 1 – Alarm sound
        if not silent:
            self._play_alarm()

        # Step 2 – 5-second cancellable countdown
        countdown_cancelled = self._countdown(self.COUNTDOWN_SECONDS)
        result["countdown_cancelled"] = countdown_cancelled

        if countdown_cancelled:
            self._sos_active = False
            result["outcome"] = "CANCELLED"
            logger.info("SOS cancelled during countdown")
            return result

        # Step 3 – Call primary emergency contact
        primary = next((c for c in self._contacts if c.is_primary), None)
        if primary:
            self._call_contact(primary, silent=silent)
            result["called"] = primary.phone
        else:
            # Fall back to 911 / local emergency number
            self._call_emergency_services()
            result["called"] = "911"

        # Step 4 – Send location SMS to ALL contacts
        location = self._get_location()
        sms_recipients = [c.phone for c in self._contacts]
        self._send_location_sms(sms_recipients, location, silent=silent)
        result["sms_sent_to"] = sms_recipients
        result["location"] = location

        # Step 5 – Show Medical ID on lock screen (bypasses biometrics)
        self._lockscreen_active = True
        result["medical_id_lockscreen"] = self.get_medical_id_lockscreen_view()

        self._sos_active = False
        result["outcome"] = "DISPATCHED"
        logger.info("SOS dispatched. Result: %s", result)
        return result

    def cancel_sos(self) -> None:
        """Cancel an in-progress SOS during the countdown window."""
        self._cancelled = True

    def enter_pin(self, pin: str) -> bool:
        """Check if the entered PIN is a duress PIN; if so, trigger silent SOS.

        Returns True when the duress PIN matched and silent SOS was triggered.
        """
        if self._duress_pin and pin == self._duress_pin:
            logger.warning("Duress PIN entered — triggering SILENT SOS")
            self.trigger_sos(method="BUTTON_PRESS_5X", silent=True)
            return True
        return False

    # ------------------------------------------------------------------
    # Sensor-based detection
    # ------------------------------------------------------------------

    def check_crash(self, accel_g: float) -> bool:
        """Check crash via CrashDetector and trigger SOS automatically."""
        if CrashDetector.check_impact(accel_g):
            self.trigger_sos(method="AUTO_CRASH_DETECT")
            return True
        return False

    def check_fall(self, accel_data: List[float]) -> bool:
        """Check fall via FallDetector and trigger SOS automatically."""
        if FallDetector.check_fall(accel_data):
            self.trigger_sos(method="AUTO_FALL_DETECT")
            return True
        return False

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _play_alarm(self) -> None:
        """Play an audible SOS alarm (Windows winsound, cross-platform fallback)."""
        if sys.platform == "win32":
            try:
                import winsound
                # Beep: 1000 Hz for 500 ms (3 times)
                for _ in range(3):
                    winsound.Beep(1000, 500)
            except RuntimeError:
                logger.warning("winsound.Beep not available in this environment")
        else:
            logger.info("[ALARM] SOS alarm sound (non-Windows: would call system bell)")

    def _countdown(self, seconds: int) -> bool:
        """Block for `seconds`, returning True if cancelled."""
        for remaining in range(seconds, 0, -1):
            if self._cancelled:
                return True
            logger.info("SOS countdown: %d…", remaining)
            time.sleep(1)
        return self._cancelled

    def _call_contact(self, contact: EmergencyContact, silent: bool = False) -> None:
        label = "[SILENT SOS]" if silent else "[SOS]"
        logger.info("%s Calling primary contact %s at %s", label, contact.name, contact.phone)

    def _call_emergency_services(self) -> None:
        logger.info("[SOS] Calling 911 / local emergency services")

    def _get_location(self) -> Dict[str, float]:
        """Return simulated GPS coordinates."""
        return {"lat": 37.7749, "lon": -122.4194, "accuracy_m": 5.0}

    def _send_location_sms(
        self,
        recipients: List[str],
        location: Dict[str, float],
        silent: bool = False,
    ) -> None:
        label = "[SILENT SOS SMS]" if silent else "[SOS SMS]"
        for phone in recipients:
            logger.info(
                "%s → %s: I need help! Location: lat=%.4f lon=%.4f",
                label, phone, location["lat"], location["lon"],
            )
