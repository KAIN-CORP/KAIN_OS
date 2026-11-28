#!/usr/bin/env python3
"""
kain_hardware_probe.py — KAIN_OS Real Hardware Recognition Engine
Apache-2.0 | KAIN CORP

Probes genuine host hardware without third-party dependencies:
 - CPU (model, physical cores, logical threads, clock MHz, live load %)
 - Memory (total GB, available GB, live usage %)
 - GPU & Display (adapter names, resolution, refresh rate Hz, touch digitizer)
 - Storage & USB Drives (NVMe/SATA/USB physical disks, free/total space, removable mounts)
 - Network Adapters (Wi-Fi/Ethernet names, MAC addresses, enabled status)
 - Audio Devices (speakers/codecs/controllers)
 - Power & Battery (AC line status, live battery %, battery presence)
 - System & Firmware (manufacturer, model, chassis type, BIOS/UEFI version)
"""

from __future__ import annotations

import ctypes
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


class _SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_byte),
        ("BatteryFlag", ctypes.c_byte),
        ("BatteryLifePercent", ctypes.c_byte),
        ("SystemStatusFlag", ctypes.c_byte),
        ("BatteryLifeTime", ctypes.c_ulong),
        ("BatteryFullLifeTime", ctypes.c_ulong),
    ]


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", ctypes.c_ulong), ("dwHighDateTime", ctypes.c_ulong)]


def _ft_to_int(ft: _FILETIME) -> int:
    return (ft.dwHighDateTime << 32) | ft.dwLowDateTime


class HardwareProbe:
    """Real cross-platform hardware detector for KAIN_OS."""

    _cached_full: Optional[Dict[str, Any]] = None
    _last_cpu_times: Optional[tuple] = None
    _last_cpu_pct: float = 0.0

    @classmethod
    def get_live_metrics(cls) -> Dict[str, Any]:
        """Fast (<2ms) live telemetry: CPU%, RAM, Battery, Disk, Touch."""
        metrics: Dict[str, Any] = {
            "cpu_pct": cls._last_cpu_pct,
            "ram_total_gb": 0.0,
            "ram_avail_gb": 0.0,
            "ram_used_pct": 0,
            "has_battery": False,
            "battery_pct": 100,
            "ac_connected": True,
            "disk_total_gb": 0.0,
            "disk_free_gb": 0.0,
            "disk_used_pct": 0.0,
            "touch_points": 0,
        }

        # Disk usage
        try:
            anchor = "C:\\" if sys.platform == "win32" else "/"
            du = shutil.disk_usage(anchor)
            metrics["disk_total_gb"] = round(du.total / (1024 ** 3), 1)
            metrics["disk_free_gb"] = round(du.free / (1024 ** 3), 1)
            metrics["disk_used_pct"] = round((du.used / max(1, du.total)) * 100.0, 1)
        except Exception:
            pass

        if sys.platform == "win32":
            # Memory
            try:
                m = _MEMORYSTATUSEX(dwLength=ctypes.sizeof(_MEMORYSTATUSEX))
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                    metrics["ram_total_gb"] = round(m.ullTotalPhys / (1024 ** 3), 2)
                    metrics["ram_avail_gb"] = round(m.ullAvailPhys / (1024 ** 3), 2)
                    metrics["ram_used_pct"] = int(m.dwMemoryLoad)
            except Exception:
                pass

            # Power & Battery
            try:
                p = _SYSTEM_POWER_STATUS()
                if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p)):
                    no_sys_bat = (p.BatteryFlag & 128) != 0 or p.BatteryLifePercent == 255
                    metrics["has_battery"] = not no_sys_bat
                    metrics["battery_pct"] = 100 if no_sys_bat else int(p.BatteryLifePercent)
                    metrics["ac_connected"] = (p.ACLineStatus == 1)
            except Exception:
                pass

            # Touch digitizer
            try:
                metrics["touch_points"] = int(ctypes.windll.user32.GetSystemMetrics(95))
            except Exception:
                pass

            # Live CPU load via GetSystemTimes delta
            try:
                idle, kernel, user = _FILETIME(), _FILETIME(), _FILETIME()
                if ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
                    cur = (_ft_to_int(idle), _ft_to_int(kernel), _ft_to_int(user))
                    if cls._last_cpu_times is not None:
                        d_idle = cur[0] - cls._last_cpu_times[0]
                        d_tot = (cur[1] - cls._last_cpu_times[1]) + (cur[2] - cls._last_cpu_times[2])
                        if d_tot > 0:
                            cls._last_cpu_pct = round(max(0.0, min(100.0, (1.0 - d_idle / d_tot) * 100.0)), 1)
                    cls._last_cpu_times = cur
                    metrics["cpu_pct"] = cls._last_cpu_pct
            except Exception:
                pass
        else:
            # Linux /proc fallbacks
            try:
                with open("/proc/meminfo", "r", encoding="utf-8") as f:
                    info = {}
                    for ln in f:
                        parts = ln.split(":")
                        if len(parts) == 2:
                            info[parts[0].strip()] = int(parts[1].strip().split()[0])
                    tot = info.get("MemTotal", 0) / (1024 ** 2)
                    avail = info.get("MemAvailable", info.get("MemFree", 0)) / (1024 ** 2)
                    metrics["ram_total_gb"] = round(tot, 2)
                    metrics["ram_avail_gb"] = round(avail, 2)
                    if tot > 0:
                        metrics["ram_used_pct"] = int(((tot - avail) / tot) * 100)
            except Exception:
                pass

        return metrics

    @classmethod
    def probe_all_hardware(cls, force_refresh: bool = False) -> Dict[str, Any]:
        """Full hardware inventory across CPU, GPU, Disks, USB, Network, Audio, BIOS."""
        if cls._cached_full is not None and not force_refresh:
            # Refresh live metrics on top of cached static inventory
            res = dict(cls._cached_full)
            res["live"] = cls.get_live_metrics()
            return res

        live = cls.get_live_metrics()
        inventory: Dict[str, Any] = {
            "os": f"{platform.system()} {platform.release()}",
            "arch": platform.machine() or "x86_64",
            "hostname": platform.node(),
            "cpu": {"name": platform.processor() or "Unknown CPU", "cores": os.cpu_count() or 1, "threads": os.cpu_count() or 1, "max_mhz": 0},
            "gpus": [],
            "system": {"manufacturer": "Generic", "model": "Host System", "chassis_type": 0, "bios": "UEFI"},
            "disks": [],
            "removable_usb": [],
            "network": [],
            "audio": [],
            "live": live,
            "detected_form_factor": "LAPTOP" if live["has_battery"] else "DESKTOP",
        }

        if sys.platform == "win32":
            ps_script = (
                "$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1 Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed;"
                "$gpu = @(Get-CimInstance Win32_VideoController | Select-Object Name, CurrentHorizontalResolution, CurrentVerticalResolution, CurrentRefreshRate);"
                "$sys = Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, PCSystemType;"
                "$bios = Get-CimInstance Win32_BIOS | Select-Object SMBIOSBIOSVersion;"
                "$net = @(Get-CimInstance Win32_NetworkAdapter | Where-Object { $_.MACAddress -ne $null } | Select-Object Name, MACAddress, NetEnabled);"
                "$snd = @(Get-CimInstance Win32_SoundDevice | Select-Object Name);"
                "$dsk = @(Get-CimInstance Win32_DiskDrive | Select-Object Model, InterfaceType, Size);"
                "$usb = @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=2' | Select-Object DeviceID, VolumeName, Size);"
                "@{cpu=$cpu;gpu=$gpu;sys=$sys;bios=$bios;net=$net;audio=$snd;disks=$dsk;usb=$usb} | ConvertTo-Json -Depth 3 -Compress"
            )
            try:
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", ps_script],
                    capture_output=True, text=True, timeout=6,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    data = json.loads(proc.stdout.strip())
                    c = data.get("cpu") or {}
                    if c:
                        inventory["cpu"] = {
                            "name": (c.get("Name") or "Unknown CPU").strip(),
                            "cores": int(c.get("NumberOfCores") or os.cpu_count() or 1),
                            "threads": int(c.get("NumberOfLogicalProcessors") or os.cpu_count() or 1),
                            "max_mhz": int(c.get("MaxClockSpeed") or 0),
                        }
                    s = data.get("sys") or {}
                    b = data.get("bios") or {}
                    chassis = int(s.get("PCSystemType") or 0)
                    inventory["system"] = {
                        "manufacturer": (s.get("Manufacturer") or "Unknown").strip(),
                        "model": (s.get("Model") or "Unknown").strip(),
                        "chassis_type": chassis,
                        "bios": (b.get("SMBIOSBIOSVersion") or "UEFI").strip(),
                    }
                    for g in (data.get("gpu") or []):
                        inventory["gpus"].append({
                            "name": (g.get("Name") or "Display Adapter").strip(),
                            "width": g.get("CurrentHorizontalResolution") or 0,
                            "height": g.get("CurrentVerticalResolution") or 0,
                            "hz": g.get("CurrentRefreshRate") or 60,
                        })
                    for d in (data.get("disks") or []):
                        sz_gb = round(int(d.get("Size") or 0) / (1024 ** 3), 1)
                        inventory["disks"].append({
                            "model": (d.get("Model") or "Drive").strip(),
                            "interface": (d.get("InterfaceType") or "DISK").strip(),
                            "size_gb": sz_gb,
                        })
                    for u in (data.get("usb") or []):
                        sz_gb = round(int(u.get("Size") or 0) / (1024 ** 3), 1)
                        inventory["removable_usb"].append({
                            "drive": u.get("DeviceID") or "",
                            "label": (u.get("VolumeName") or "USB Drive").strip(),
                            "size_gb": sz_gb,
                        })
                    for n in (data.get("net") or []):
                        inventory["network"].append({
                            "name": (n.get("Name") or "Adapter").strip(),
                            "mac": n.get("MACAddress") or "",
                            "enabled": bool(n.get("NetEnabled")),
                        })
                    for a in (data.get("audio") or []):
                        inventory["audio"].append((a.get("Name") or "Audio Device").strip())

                    # PCSystemType: 2=Mobile/Laptop, 8=Slate/Tablet, 1/3=Desktop
                    if chassis == 8:
                        inventory["detected_form_factor"] = "TABLET"
                    elif chassis == 2 or live["has_battery"]:
                        inventory["detected_form_factor"] = "LAPTOP"
                    elif live["touch_points"] > 0:
                        inventory["detected_form_factor"] = "TABLET"
                    else:
                        inventory["detected_form_factor"] = "LAPTOP"
            except Exception:
                pass

        cls._cached_full = inventory
        return inventory


if __name__ == "__main__":
    print(json.dumps(HardwareProbe.probe_all_hardware(), indent=2))
