#!/usr/bin/env python3
"""
kain_fingerprint_report.py — does this machine expose a libfprint-usable
fingerprint reader? Cross-platform detector used by `kain-hwreport` and tests.

Verdicts:
  SUPPORTED_USB       known libfprint USB VID:PID present
  SUPPORTED_SPI       known libfprint SPI ACPI ID (ELAN7001/ELAN70A1) present
  READER_NOT_IN_LIBFPRINT_LIST  a biometric USB device exists but its ID is not
                                on the current libfprint supported list
  NO_READER_DETECTED  no fingerprint-class / known-ID device enumerated
  FACE_IR_ONLY        IR camera + Windows Hello face present, no fingerprint

Sources: libfprint supported-devices list (https://fprint.freedesktop.org/
supported-devices.html, accessed 2026-12-13). This module never enrols or
reads templates. Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

# Curated representative libfprint-supported IDs (development list, 2026-12-13).
# Full authoritative list: https://fprint.freedesktop.org/supported-devices.html
SUPPORTED_USB_VENDORS = {
    "04f3": "ELAN", "06cb": "Synaptics", "27c6": "Goodix MOC", "2808": "FocalTech MOC",
    "1c7a": "Egis MOC", "10a5": "FPC MOC", "0bda": "Realtek MOC", "045e": "DigitalPersona",
    "0483": "UPEK", "05ba": "DigitalPersona", "061a": "Veridicom", "1162": "SecuGen",
    "138a": "Validity", "147e": "UPEK", "08ff": "AuthenTec", "2541": "Realtek MOC",
    "298d": "NextBiometrics", "3274": "MAFP/Realtek MOC",
}
SUPPORTED_SPI_ACPI = {"ELAN7001", "ELAN70A1"}
FINGERPRINT_HINTS = ("fingerprint", "biometric", "goodix", "synaptics", "elan", "focal",
                     "egis", "fpc", "validity", "authentec", "upek", "secugen", "nextbiometrics")


def _norm_id(raw: str) -> str:
    return raw.strip().lower().replace("\\", ":").replace("/", ":")


def classify(usb_devices=None, acpi_ids=None, biometric_names=None) -> dict:
    usb_devices = usb_devices or []
    acpi_ids = {a.upper() for a in (acpi_ids or [])}
    biometric_names = biometric_names or []
    found = []
    unknown_bio = []
    for dev in usb_devices:
        dev_id = _norm_id(str(dev.get("id", "")))
        name = str(dev.get("name", ""))
        m = re.match(r"([0-9a-f]{4})[:\-]([0-9a-f]{4})", dev_id)
        vendor = m.group(1) if m else ""
        is_bio = any(h in name.lower() for h in FINGERPRINT_HINTS) or vendor in SUPPORTED_USB_VENDORS
        if vendor in SUPPORTED_USB_VENDORS and is_bio:
            found.append({"id": dev_id, "vendor_family": SUPPORTED_USB_VENDORS[vendor], "name": name, "bus": "usb"})
        elif any(h in name.lower() for h in FINGERPRINT_HINTS):
            unknown_bio.append({"id": dev_id, "name": name, "bus": "usb"})
    for acpi in sorted(acpi_ids & SUPPORTED_SPI_ACPI):
        found.append({"id": acpi, "vendor_family": "ELAN SPI", "name": "SPI fingerprint sensor", "bus": "spi"})
    face_only = any("facial" in n.lower() or "windows hello" in n.lower() for n in biometric_names)
    if found:
        verdict = "SUPPORTED_SPI" if found[0]["bus"] == "spi" and len(found) == 1 else "SUPPORTED_USB"
        if any(f["bus"] == "spi" for f in found):
            verdict = "SUPPORTED_SPI"
    elif unknown_bio:
        verdict = "READER_NOT_IN_LIBFPRINT_LIST"
    elif face_only:
        verdict = "FACE_IR_ONLY"
    else:
        verdict = "NO_READER_DETECTED"
    return {"verdict": verdict, "supported_devices": found, "unknown_biometric_devices": unknown_bio,
            "biometric_names": biometric_names,
            "libfprint_list_url": "https://fprint.freedesktop.org/supported-devices.html",
            "note": "Presence != enrolment works; verify with fprintd on Linux. Templates stay in fprintd."}


def _windows_enumeration() -> dict:
    usb, acpi, names = [], [], []
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-WmiObject Win32_PnPEntity | ForEach-Object { \"$($_.PNPDeviceID)|$($_.PNPClass)|$($_.Name)\" }"],
            capture_output=True, text=True, timeout=30).stdout
        for line in out.splitlines():
            parts = line.split("|")
            if len(parts) < 3:
                continue
            dev_id, cls, name = parts[0], parts[1], parts[2]
            if cls.strip().lower() == "biometric":
                names.append(name.strip())
            m = re.search(r"VID_([0-9A-Fa-f]{4})&PID_([0-9A-Fa-f]{4})", dev_id)
            if m:
                usb.append({"id": f"{m.group(1).lower()}:{m.group(2).lower()}", "name": name.strip()})
            m2 = re.match(r"ACPI\\([A-Za-z0-9]+)", dev_id)
            if m2:
                acpi.append(m2.group(1))
            if "ELAN7001" in dev_id.upper() or "ELAN70A1" in dev_id.upper():
                acpi.append(dev_id.split("\\")[1].split("&")[0])
    except Exception:
        pass
    return {"usb_devices": usb, "acpi_ids": acpi, "biometric_names": names}


def _linux_enumeration() -> dict:
    usb, acpi = [], []
    try:
        out = subprocess.run(["lsusb"], capture_output=True, text=True, timeout=15).stdout
        for line in out.splitlines():
            m = re.search(r"ID\s+([0-9a-f]{4}:[0-9a-f]{4})\s*(.*)", line)
            if m:
                usb.append({"id": m.group(1), "name": m.group(2).strip()})
    except Exception:
        pass
    for base in ("/sys/bus/spi/devices", "/sys/bus/i2c/devices"):
        p = Path(base)
        if p.exists():
            for child in p.iterdir():
                acpi.append(child.name)
                try:
                    modalias = (child / "modalias").read_text(encoding="utf-8", errors="ignore").strip()
                    if modalias:
                        acpi.append(modalias)
                except Exception:
                    pass
    fprintd = shutil.which("fprintd") is not None
    return {"usb_devices": usb, "acpi_ids": acpi, "biometric_names": [],
            "fprintd_present": fprintd}


def detect_current() -> dict:
    system = platform.system().lower()
    if system == "windows":
        enum = _windows_enumeration()
    elif system == "linux":
        enum = _linux_enumeration()
    else:
        enum = {"usb_devices": [], "acpi_ids": [], "biometric_names": []}
    report = classify(enum.get("usb_devices"), enum.get("acpi_ids"), enum.get("biometric_names"))
    report["host_system"] = platform.system()
    report["host_machine"] = platform.machine()
    if system == "linux":
        report["fprintd_present"] = bool(enum.get("fprintd_present"))
    report["enumeration_usb_count"] = len(enum.get("usb_devices", []))
    return report


if __name__ == "__main__":
    print(json.dumps(detect_current(), indent=2))
