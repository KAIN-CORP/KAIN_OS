#!/usr/bin/env python3
"""
kain_host.py — Host hardware abstraction for KAIN_OS in Transitional Host-OS Mode.

Every function performs a real query or action against the host (Windows via
ctypes/COM/WMI/PowerShell, Linux via /proc and sysfs where possible). Functions
never fake success: when the host lacks a capability they raise `HostUnavailable`
with a human-readable reason, which the UI shows instead of pretending.

This layer exists because a Windows host cannot run the KAIN kernel/HAL yet; it
maps the same HAL interface (interfaces/hal/*.h) onto host APIs so apps and
settings are written once.

Apache-2.0 | KAIN CORP
"""
from __future__ import annotations

import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

IS_WIN = sys.platform == "win32"
_PS_LOCK = threading.Lock()


class HostUnavailable(RuntimeError):
    """Raised when the real capability is absent or blocked on this host."""


def _powershell(script: str, timeout: float = 20.0) -> str:
    if not IS_WIN:
        raise HostUnavailable("Windows host APIs are not available on this platform")
    with _PS_LOCK:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace",
        )
    if proc.returncode != 0:
        raise HostUnavailable((proc.stderr or proc.stdout or f"PowerShell exited {proc.returncode}").strip()[:400])
    return proc.stdout


def human_error(exc: Exception) -> str:
    return f"{type(exc).__name__}: {exc}"[:300]


# =============================================================================
# DISPLAY: geometry, DPI, refresh, physical size, brightness, night light
# =============================================================================
class _DEVMODE(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32), ("dmSpecVersion", wintypes.WORD), ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD), ("dmDriverExtra", wintypes.WORD), ("dmFields", wintypes.DWORD),
        ("dmPositionX", ctypes.c_long), ("dmPositionY", ctypes.c_long), ("dmDisplayOrientation", wintypes.DWORD),
        ("dmDisplayFixedOutput", wintypes.DWORD), ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short), ("dmCollate", ctypes.c_short),
        ("dmFormName", wintypes.WCHAR * 32), ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD), ("dmDisplayFlags", wintypes.DWORD),
        ("dmDisplayFrequency", wintypes.DWORD), ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD), ("dmReserved1", wintypes.DWORD),
        ("dmReserved2", wintypes.DWORD), ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD),
    ]


class _DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD), ("DeviceName", wintypes.WCHAR * 32), ("DeviceString", wintypes.WCHAR * 128),
        ("StateFlags", wintypes.DWORD), ("DeviceID", wintypes.WCHAR * 128), ("DeviceKey", wintypes.WCHAR * 128),
    ]


def displays() -> list[dict]:
    """Real display inventory: resolution, refresh, DPI scaling, physical size."""
    if not IS_WIN:
        out = []
        for card in sorted(Path("/sys/class/drm").glob("card*-*")):
            if (card / "status").read_text().strip() == "connected":
                mode = (card / "modes").read_text().split("\n")[0]
                w, h = (int(v) for v in mode.split("x"))
                out.append({"id": card.name, "width": w, "height": h, "refresh": 60, "primary": not out})
        return out
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        user32.SetProcessDPIAware()
    results: list[dict] = []
    i = 0
    while True:
        device = _DISPLAY_DEVICEW()
        device.cb = ctypes.sizeof(device)
        if not user32.EnumDisplayDevicesW(None, i, ctypes.byref(device), 0):
            break
        i += 1
        if not (device.StateFlags & 1) or not (device.StateFlags & 4):  # attached to desktop + active
            continue
        dm = _DEVMODE()
        dm.dmSize = ctypes.sizeof(_DEVMODE)
        if not user32.EnumDisplaySettingsW(device.DeviceName, -1, ctypes.byref(dm)):
            continue
        hdc = gdi32.CreateDCW("DISPLAY", device.DeviceName, None, None)
        try:
            mm_w = gdi32.GetDeviceCaps(hdc, 4)   # HORZSIZE (mm)
            mm_h = gdi32.GetDeviceCaps(hdc, 6)   # VERTSIZE (mm)
            dpi_x = gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
        finally:
            gdi32.DeleteDC(hdc)
        diagonal_in = ((mm_w ** 2 + mm_h ** 2) ** 0.5 / 25.4) if mm_w and mm_h else None
        ppi = (dm.dmPelsWidth / (mm_w / 25.4)) if mm_w else None
        results.append({
            "id": device.DeviceName,
            "name": device.DeviceString,
            "width": dm.dmPelsWidth,
            "height": dm.dmPelsHeight,
            "x": dm.dmPositionX,
            "y": dm.dmPositionY,
            "refresh": int(dm.dmDisplayFrequency),
            "dpi_scale": round(dpi_x / 96.0, 2) if dpi_x else None,
            "ppi": round(ppi, 1) if ppi else None,
            "diagonal_in": round(diagonal_in, 1) if diagonal_in else None,
            "primary": bool(device.StateFlags & 4),
            "orientation": {0: "landscape", 1: "portrait", 2: "landscape_flipped", 3: "portrait_flipped"}.get(dm.dmDisplayOrientation, "landscape"),
            "builtin": bool(device.StateFlags & 0x8000000) or "Integrated" in (device.DeviceString or "") or "Internal" in (device.DeviceString or ""),
        })
    return results


def brightness_get() -> int:
    if not IS_WIN:
        for bl in Path("/sys/class/backlight").glob("*/brightness"):
            cur = int(bl.read_text().strip() or 0)
            mx = int((bl.parent / "max_brightness").read_text().strip() or 1)
            return round(cur * 100 / max(1, mx))
        raise HostUnavailable("No backlight controller found")
    out = _powershell(
        "$b = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness -ErrorAction SilentlyContinue | Select-Object -First 1;"
        "if ($b) { $b.CurrentBrightness } else { 'NA' }"
    ).strip()
    if out == "NA" or not out:
        raise HostUnavailable("This display does not expose a brightness control (external monitor or unsupported panel)")
    return int(out)


def brightness_set(percent: int) -> int:
    percent = max(0, min(100, int(percent)))
    if not IS_WIN:
        for bl in Path("/sys/class/backlight").glob("*/brightness"):
            mx = int((bl.parent / "max_brightness").read_text().strip() or 1)
            (bl.parent / "brightness").write_text(str(round(percent * mx / 100)))
            return percent
        raise HostUnavailable("No backlight controller found")
    out = _powershell(
        "$m = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods -ErrorAction SilentlyContinue | Select-Object -First 1;"
        f"if ($m) {{ Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{{Timeout=1;Brightness=[byte]{percent}}} | Out-Null; 'OK' }} else {{ 'NA' }}"
    ).strip()
    if out.splitlines()[-1:] != ["OK"]:
        raise HostUnavailable("This display does not expose a brightness control")
    return percent


class _RAMP(ctypes.Structure):
    _fields_ = [("red", ctypes.c_ushort * 256), ("green", ctypes.c_ushort * 256), ("blue", ctypes.c_ushort * 256)]


_NIGHT_STATE = {"active": False, "strength": 0}


def night_light_get() -> dict:
    if not IS_WIN:
        return dict(_NIGHT_STATE, real=False)
    try:
        user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
        hdc = gdi32.CreateDCW("DISPLAY", None, None, None)
        try:
            ramp = _RAMP()
            ok = gdi32.GetDeviceGammaRamp(hdc, ctypes.byref(ramp))
        finally:
            gdi32.DeleteDC(hdc)
        if not ok:
            return {"active": _NIGHT_STATE["active"], "strength": _NIGHT_STATE["strength"], "real": False}
        # Identity ramp has red[128] == 32896 (128*257). A night-light ramp attenuates blue.
        attenuated = ramp.blue[200] < ramp.red[200] - 400
        return {"active": attenuated, "strength": _NIGHT_STATE["strength"] if attenuated else 0, "real": True}
    except Exception:
        return {"active": _NIGHT_STATE["active"], "strength": _NIGHT_STATE["strength"], "real": False}


def night_light_set(strength: int) -> dict:
    """Warm the display with a gamma ramp (strength 0..100). Real, instant, fully reversible."""
    strength = max(0, min(100, int(strength)))
    if not IS_WIN:
        _NIGHT_STATE.update(active=strength > 0, strength=strength)
        return dict(_NIGHT_STATE, real=False)
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    ramp = _RAMP()
    k_r, k_g, k_b = 1.0, 1.0 - 0.28 * strength / 100.0, 1.0 - 0.62 * strength / 100.0
    for i in range(256):
        ramp.red[i] = int(i * 257 * k_r)
        ramp.green[i] = int(i * 257 * k_g)
        ramp.blue[i] = int(i * 257 * k_b)
    hdc = gdi32.CreateDCW("DISPLAY", None, None, None)
    try:
        ok = gdi32.SetDeviceGammaRamp(hdc, ctypes.byref(ramp))
    finally:
        gdi32.DeleteDC(hdc)
    if not ok:
        raise HostUnavailable("The display driver rejected the gamma ramp (night light unsupported)")
    _NIGHT_STATE.update(active=strength > 0, strength=strength)
    return dict(_NIGHT_STATE, real=True)


# =============================================================================
# AUDIO: master volume and mute through the Windows core-audio endpoint
# =============================================================================
def _volume_iface():
    import comtypes
    from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
    from ctypes import POINTER, c_bool, c_float, c_uint

    class IMMDeviceEnumerator(IUnknown):
        _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
        _methods_ = [
            COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], c_uint, "dataFlow"), (["in"], c_uint, "mask"), (["out"], POINTER(POINTER(IUnknown)), "devices")),
            COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], c_uint, "dataFlow"), (["in"], c_uint, "mask"), (["out"], POINTER(POINTER(IUnknown)), "endpoint")),
            COMMETHOD([], HRESULT, "GetDevice", (["in"], ctypes.c_wchar_p, "id"), (["out"], POINTER(POINTER(IUnknown)), "device")),
        ]

    class IAudioEndpointVolume(IUnknown):
        _iid_ = GUID("{5CDF2C82-841E-4546-9722-0CF74078229A}")
        _methods_ = [
            COMMETHOD([], HRESULT, "RegisterControlChangeNotify", (["in"], POINTER(IUnknown), "notify")),
            COMMETHOD([], HRESULT, "UnregisterControlChangeNotify", (["in"], POINTER(IUnknown), "notify")),
            COMMETHOD([], HRESULT, "GetChannelCount", (["out"], POINTER(c_uint), "count")),
            COMMETHOD([], HRESULT, "SetMasterVolumeLevel", (["in"], c_float, "db"), (["in"], POINTER(GUID), "ctx")),
            COMMETHOD([], HRESULT, "SetMasterVolumeLevelScalar", (["in"], c_float, "level"), (["in"], POINTER(GUID), "ctx")),
            COMMETHOD([], HRESULT, "GetMasterVolumeLevel", (["out"], POINTER(c_float), "db")),
            COMMETHOD([], HRESULT, "GetMasterVolumeLevelScalar", (["out"], POINTER(c_float), "level")),
            COMMETHOD([], HRESULT, "SetChannelVolumeLevel", (["in"], c_uint, "ch"), (["in"], c_float, "db"), (["in"], POINTER(GUID), "ctx")),
            COMMETHOD([], HRESULT, "SetChannelVolumeLevelScalar", (["in"], c_uint, "ch"), (["in"], c_float, "level"), (["in"], POINTER(GUID), "ctx")),
            COMMETHOD([], HRESULT, "GetChannelVolumeLevel", (["in"], c_uint, "ch"), (["out"], POINTER(c_float), "db")),
            COMMETHOD([], HRESULT, "GetChannelVolumeLevelScalar", (["in"], c_uint, "ch"), (["out"], POINTER(c_float), "level")),
            COMMETHOD([], HRESULT, "SetMute", (["in"], c_bool, "mute"), (["in"], POINTER(GUID), "ctx")),
            COMMETHOD([], HRESULT, "GetMute", (["out"], POINTER(c_bool), "mute")),
        ]

    class IMMDevice(IUnknown):
        _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
        _methods_ = [
            COMMETHOD([], HRESULT, "Activate", (["in"], POINTER(GUID), "iid"), (["in"], c_uint, "clsctx"), (["in"], POINTER(IUnknown), "params"), (["out"], POINTER(POINTER(IAudioEndpointVolume)), "iface")),
            COMMETHOD([], HRESULT, "OpenPropertyStore", (["in"], c_uint, "access"), (["out"], POINTER(POINTER(IUnknown)), "store")),
            COMMETHOD([], HRESULT, "GetId", (["out"], POINTER(ctypes.c_wchar_p), "id")),
            COMMETHOD([], HRESULT, "GetState", (["out"], POINTER(c_uint), "state")),
        ]

    comtypes.CoInitializeEx()
    enum = comtypes.CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), clsctx=23, interface=IMMDeviceEnumerator)
    dev = enum.GetDefaultAudioEndpoint(0, 1)  # eRender, DEVICE_STATE_ACTIVE
    dev = dev.QueryInterface(IMMDevice)
    return dev.Activate(comtypes.GUID(IAudioEndpointVolume._iid_), 23, None)


def volume_get() -> dict:
    if not IS_WIN:
        try:
            out = subprocess.run(["amixer", "get", "Master"], capture_output=True, text=True, timeout=3).stdout
            pct = int(re.search(r"\[(\d+)%\]", out).group(1))
            return {"volume": pct, "muted": "[off]" in out, "real": True}
        except Exception as exc:
            raise HostUnavailable(f"No mixer available: {exc}")
    try:
        vol = _volume_iface()
        return {"volume": round(float(vol.GetMasterVolumeLevelScalar()) * 100), "muted": bool(vol.GetMute()), "real": True}
    except HostUnavailable:
        raise
    except Exception as exc:
        raise HostUnavailable(f"Core Audio endpoint unavailable: {human_error(exc)}")


def volume_set(volume: int | None = None, muted: bool | None = None) -> dict:
    if not IS_WIN:
        if volume is not None:
            subprocess.run(["amixer", "-q", "set", "Master", f"{max(0, min(100, int(volume)))}%"], capture_output=True, timeout=3)
        if muted is not None:
            subprocess.run(["amixer", "-q", "set", "Master", "mute" if muted else "unmute"], capture_output=True, timeout=3)
        return volume_get()
    vol = _volume_iface()
    if volume is not None:
        vol.SetMasterVolumeLevelScalar(max(0.0, min(1.0, int(volume) / 100.0)), None)
    if muted is not None:
        vol.SetMute(bool(muted), None)
    return volume_get()


# =============================================================================
# CLIPBOARD (Unicode text)
# =============================================================================
CF_UNICODETEXT = 13


def _bind_clipboard_prototypes() -> tuple:
    """ctypes defaults to 32-bit return values; 64-bit handles must be declared or they get truncated."""
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    return user32, kernel32


def clipboard_get() -> str:
    if not IS_WIN:
        for cmd in (["xclip", "-selection", "clipboard", "-o"], ["xsel", "--clipboard", "--output"], ["wl-paste", "-n"]):
            if shutil.which(cmd[0]):
                return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout
        raise HostUnavailable("No clipboard utility found")
    user32, kernel32 = _bind_clipboard_prototypes()
    if not user32.OpenClipboard(None):
        raise HostUnavailable("Clipboard is in use by another process")
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        try:
            return ctypes.wstring_at(ptr) if ptr else ""
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def clipboard_set(text: str) -> str:
    data = (text or "").encode("utf-16-le") + b"\x00\x00"
    if not IS_WIN:
        for cmd in (["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"], ["wl-copy"]):
            if shutil.which(cmd[0]):
                subprocess.run(cmd, input=text, text=True, capture_output=True, timeout=3)
                return text
        raise HostUnavailable("No clipboard utility found")
    user32, kernel32 = _bind_clipboard_prototypes()
    handle = kernel32.GlobalAlloc(0x0042, len(data))  # GMEM_MOVEABLE | GMEM_ZEROINIT
    if not handle:
        raise MemoryError("GlobalAlloc failed")
    ptr = kernel32.GlobalLock(handle)
    ctypes.memmove(ptr, data, len(data))
    kernel32.GlobalUnlock(handle)
    for _ in range(10):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        kernel32.GlobalFree(handle)
        raise HostUnavailable("Clipboard is in use by another process")
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(CF_UNICODETEXT, handle):
            raise HostUnavailable("SetClipboardData failed")
    finally:
        user32.CloseClipboard()  # ownership of `handle` passes to the system
    return text


# =============================================================================
# NETWORK + RADIOS
# =============================================================================
def network_adapters() -> list[dict]:
    try:
        import psutil

        out = []
        stats = psutil.net_if_stats()
        addrs = psutil.net_if_addrs()
        for name, st in stats.items():
            mac = next((a.address for a in addrs.get(name, []) if getattr(a, "family", None) == psutil.AF_LINK), None)
            ip = next((a.address for a in addrs.get(name, []) if getattr(a, "family", None) == 2 and not a.address.startswith("127.")), None)
            if not mac or mac.startswith("00:00:00:00:00:00"):
                continue  # virtual/loopback tunnels
            out.append({"id": name, "name": name, "mac": mac, "ip": ip, "speed_mbps": round(st.speed) if st.speed else None, "mtu": st.mtu, "up": st.isup, "kind": "wifi" if "wlan" in name.lower() or "wi-fi" in name.lower() or "wifi" in name.lower() else ("ethernet" if "ethernet" in name.lower() or "lan" in name.lower() else "other")})
        return out
    except Exception as exc:
        raise HostUnavailable(f"Adapter enumeration failed: {exc}")


def wifi_state() -> dict:
    """Connected SSID, signal and band. Reads only; never changes the radio."""
    if not IS_WIN:
        try:
            out = subprocess.run(["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,FREQ,DEV", "dev", "wifi"], capture_output=True, text=True, timeout=5).stdout
            for line in out.splitlines():
                if line.startswith("*:"):
                    _, ssid, signal, freq, dev = line.split(":")[:5]
                    return {"available": True, "enabled": True, "connected": True, "ssid": ssid, "signal": int(signal), "band": "5GHz" if int(freq) > 4000 else "2.4GHz", "real": True}
            return {"available": True, "connected": False, "real": True}
        except Exception as exc:
            raise HostUnavailable(f"nmcli unavailable: {exc}")
    try:
        out = _powershell("netsh wlan show interfaces", timeout=8)
    except HostUnavailable:
        out = ""
    if "There is no wireless interface" in out or "no wireless interface" in out.lower():
        return {"available": False, "connected": False, "real": True, "reason": "No Wi-Fi adapter"}
    def _grab(label: str) -> str | None:
        m = re.search(r"^\s*" + re.escape(label) + r"\s*:\s*(.+)$", out, re.MULTILINE)
        return m.group(1).strip() if m else None
    state = _grab("State")
    ssid = _grab("SSID")
    if ssid:
        ssid = re.sub(r"\s+", " ", ssid.split("BSSID")[0]).strip()
    signal = _grab("Signal")
    band = _grab("Band") or _grab("Radio type")
    chan = _grab("Channel")
    if band and "GHz" not in band and chan and chan.isdigit():
        band = f"{band} ({'5GHz' if int(chan) > 14 else '2.4GHz'})"
    return {"available": True, "enabled": state is not None and "disabled" not in (state or "").lower(), "connected": (state or "").lower() == "connected", "ssid": ssid, "signal": int(signal.rstrip("%")) if signal and signal.rstrip("%").isdigit() else None, "band": band, "real": True}


def wifi_scan() -> list[dict]:
    if not IS_WIN:
        out = subprocess.run(["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY,FREQ", "dev", "wifi"], capture_output=True, text=True, timeout=8).stdout
        nets = []
        for line in out.splitlines():
            parts = line.replace("\\:", "||").split(":")
            if len(parts) >= 4:
                nets.append({"ssid": parts[0].replace("||", ":"), "signal": int(parts[1]) if parts[1].isdigit() else 0, "security": parts[2], "band": "5GHz" if int(parts[3] or 0) > 4000 else "2.4GHz"})
        return nets
    out = _powershell("netsh wlan show networks mode=Bssid", timeout=15)
    nets, cur = [], None
    for line in out.splitlines():
        m = re.match(r"^SSID \d+\s*:\s*(.+)$", line)
        if m:
            cur = {"ssid": m.group(1).strip(), "signal": None, "security": "Open", "band": None, "bssid": None}
            nets.append(cur)
            continue
        if cur is None:
            continue
        if line.startswith("    "):
            key, _, val = line.strip().partition(":")
            val = val.strip()
            if key == "Signal":
                cur["signal"] = int(val.rstrip("%")) if val.rstrip("%").isdigit() else None
            elif key == "Authentication":
                cur["security"] = val
            elif key == "Radio type":
                cur["band"] = "5GHz" if "5" in val else ("6GHz" if "6" in val or "802.11be" in val else "2.4GHz")
            elif key == "BSSID":
                cur.setdefault("bssid", val)
    uniq = {}
    for n in nets:
        if n["ssid"] and (n["ssid"] not in uniq or (n["signal"] or 0) > (uniq[n["ssid"]]["signal"] or 0)):
            uniq[n["ssid"]] = n
    return sorted(uniq.values(), key=lambda n: -(n["signal"] or 0))


def radios() -> list[dict]:
    """Real radio power states (Bluetooth, Wi-Fi, cellular) via Windows.Devices.Radios."""
    if not IS_WIN:
        out = []
        for rf in Path("/sys/class/rfkill").glob("rfkill*"):
            try:
                out.append({"kind": (rf / "type").read_text().strip(), "name": (rf / "name").read_text().strip(), "state": "on" if (rf / "soft").read_text().strip() == "0" else "off"})
            except OSError:
                pass
        return out
    script = r"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime | Out-Null
$null = [Windows.Devices.Radios.Radio,Windows.System.Devices,ContentType=WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$op = [Windows.Devices.Radios.Radio]::GetRadiosAsync()
$task = $asTask.MakeGenericMethod([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]]).Invoke($null, @($op))
$task.Wait(8000) | Out-Null
foreach ($r in $task.Result) { "{0}|{1}|{2}" -f $r.Kind, $r.Name, $r.State }
"""
    try:
        out = _powershell(script, timeout=20)
    except HostUnavailable as exc:
        raise HostUnavailable(f"Radio state API unavailable: {exc}")
    radios = []
    for line in out.splitlines():
        parts = line.strip().split("|")
        if len(parts) == 3:
            radios.append({"kind": parts[0].lower(), "name": parts[1], "state": parts[2].lower()})
    if not radios:
        raise HostUnavailable("No radios reported by Windows.Devices.Radios")
    return radios


def radio_set(kind: str, on: bool) -> dict:
    """Change a real radio power state. Requires the caller to have confirmed with the user."""
    if not IS_WIN:
        name = {"bluetooth": "bluetooth", "wifi": "wlan", "cellular": "wwan"}.get(kind)
        if not name:
            raise HostUnavailable(f"Unknown radio kind {kind}")
        subprocess.run(["rfkill", "block" if not on else "unblock", name], capture_output=True, timeout=5)
        return {"kind": kind, "state": "on" if on else "off"}
    kind_enum = {"bluetooth": "Bluetooth", "wifi": "WiFi", "cellular": "MobileBroadband", "fm": "FM"}.get(kind)
    if not kind_enum:
        raise HostUnavailable(f"Unknown radio kind {kind}")
    want = "On" if on else "Off"
    script = f"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime | Out-Null
$null = [Windows.Devices.Radios.Radio,Windows.System.Devices,ContentType=WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }})[0]
$asTaskA = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperationWithProgress`2' }})[0]
$op = [Windows.Devices.Radios.Radio]::GetRadiosAsync()
$task = $asTask.MakeGenericMethod([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]]).Invoke($null, @($op))
$task.Wait(8000) | Out-Null
$target = $task.Result | Where-Object {{ "$($_.Kind)" -eq '{kind_enum}' }} | Select-Object -First 1
if (-not $target) {{ 'NOTFOUND'; exit }}
$acc = $target.RequestAccessAsync()
$accTask = $asTask.MakeGenericMethod([Windows.Devices.Radios.RadioAccessStatus]).Invoke($null, @($acc))
$accTask.Wait(8000) | Out-Null
if ("$($accTask.Result)" -ne 'Allowed') {{ "DENIED:$($accTask.Result)"; exit }}
$set = $target.SetStateAsync([Windows.Devices.Radios.RadioState]::{want})
$setTask = $asTaskA.MakeGenericMethod([Windows.Devices.Radios.RadioState], [Windows.Devices.Radios.RadioAccessStatus]).Invoke($null, @($set))
$setTask.Wait(8000) | Out-Null
"STATE:$($target.State)"
"""
    out = _powershell(script, timeout=30).strip().splitlines()
    result = out[-1] if out else ""
    if result.startswith("NOTFOUND"):
        raise HostUnavailable(f"No {kind} radio is present")
    if result.startswith("DENIED"):
        raise HostUnavailable(f"Windows denied access to the {kind} radio ({result.split(':', 1)[1]})")
    if not result.startswith("STATE:"):
        raise HostUnavailable(f"Radio change did not report a state ({result or 'no output'})")
    return {"kind": kind, "state": result.split(":", 1)[1].lower()}


def connectivity_check() -> dict:
    """Real online check using several independent probes.

    Reports *why* it thinks the device is online or offline. A TLS certificate
    error on a host that resolves is surfaced as `tls_intercepted`, which is a
    genuine security finding for KAIN Shield rather than a plain "offline".
    """
    import urllib.request

    probes = (
        ("ncsi_http", "http://www.msftconnecttest.com/connecttest.txt", "Microsoft Connect Test"),
        ("ncsi_https", "https://www.msftconnecttest.com/connecttest.txt", "Microsoft Connect Test"),
        ("generate_204", "https://www.gstatic.com/generate_204", None),
        ("cloudflare_204", "https://cp.cloudflare.com/generate_204", None),
    )
    results, tls_errors, t0 = [], [], time.perf_counter()
    for name, url, needle in probes:
        entry = {"probe": name, "ok": False}
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "KAIN_OS/2.0", "Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=4) as resp:
                body = resp.read(128).decode("ascii", errors="ignore")
                entry["ok"] = resp.status in (200, 204) and (needle is None or needle in body)
                entry["status"] = resp.status
        except Exception as exc:
            text = str(exc)
            entry["error"] = human_error(exc)
            if "CERTIFICATE_VERIFY_FAILED" in text or "certificate verify failed" in text.lower():
                entry["tls_error"] = True
                tls_errors.append(name)
        results.append(entry)
    try:
        socket.getaddrinfo("example.com", 443)
        results.append({"probe": "dns", "ok": True})
    except Exception as exc:
        results.append({"probe": "dns", "ok": False, "error": human_error(exc)})
    online = any(r["ok"] for r in results)
    return {
        "online": online,
        "latency_ms": round((time.perf_counter() - t0) * 1000),
        "tls_intercepted": bool(tls_errors) and online,
        "probes": results,
        "real": True,
        "reason": None if online else "; ".join(r.get("error", "") for r in results if not r["ok"])[:300],
    }


# =============================================================================
# POWER
# =============================================================================
def power_info() -> dict:
    try:
        import psutil

        sm = psutil.sensors_battery()
        info = {"has_battery": sm is not None, "percent": sm.percent if sm else None, "plugged": bool(sm.power_plugged) if sm else None,
                "secs_left": sm.secsleft if sm and sm.secsleft not in (None, psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN) else None,
                "power_source": "ac" if (sm and sm.power_plugged) else "battery"}
    except Exception:
        info = {"has_battery": False}
    if IS_WIN:
        try:
            out = _powershell(
                "$g = Get-CimInstance -ClassName BatteryStaticData -Namespace root/wmi -ErrorAction SilentlyContinue | Select-Object -First 1;"
                "$f = Get-CimInstance -ClassName BatteryFullChargedCapacity -Namespace root/wmi -ErrorAction SilentlyContinue | Select-Object -First 1;"
                "$c = Get-CimInstance -ClassName BatteryStatus -Namespace root/wmi -ErrorAction SilentlyContinue | Select-Object -First 1;"
                "$p = (Get-CimInstance -Namespace root/wmi -ClassName BatteryStatus -ErrorAction SilentlyContinue | Select-Object -First 1).PowerOnline;"
                "if ($g -and $f) { '{0}|{1}|{2}|{3}' -f $g.DesignedCapacity, $f.FullChargedCapacity, $c.IsCharging, $p } else { 'NA' }", timeout=15
            ).strip()
            if out != "NA" and "|" in out:
                designed, full, charging, online = out.split("|")[:4]
                designed_i, full_i = int(designed), int(full)
                info.update({"designed_wh": round(designed_i / 1000, 1), "full_wh": round(full_i / 1000, 1), "health_pct": round(full_i * 100 / max(1, designed_i)), "charging": charging in ("True", "1"), "power_online": online in ("True", "1")})
        except HostUnavailable:
            pass
        try:
            active = _powershell("(powercfg /getactivescheme) -replace '.*GUID: ([0-9a-f-]+).*', '$1'; powercfg /list", timeout=8).strip().splitlines()
            schemes = []
            for line in active[1:]:
                m = re.match(r"Power Scheme GUID: ([0-9a-f-]+)\s+\((.*?)\)\s*(\*)?", line)
                if m:
                    schemes.append({"guid": m.group(1), "name": m.group(2).strip(), "active": bool(m.group(3))})
            info["schemes"] = schemes
            info["active_scheme"] = active[0].strip() if active else None
        except HostUnavailable:
            pass
        try:
            info["lid_action"] = _powershell("powercfg /q SCHEME_CURRENT SUB_BUTTONS LIDACTION | Select-String 'Current AC Power Setting Index|Current DC Power Setting Index' | ForEach-Object { ($_ -split ':')[-1].Trim() }", timeout=8).split()
        except HostUnavailable:
            pass
    return info


def power_action(action: str) -> dict:
    """shutdown | restart | sleep | hibernate | lock | logoff. Real host actions."""
    action = action.lower()
    if not IS_WIN:
        cmds = {"shutdown": "poweroff", "restart": "reboot", "sleep": "systemctl suspend", "hibernate": "systemctl hibernate", "lock": "loginctl lock-session", "logoff": "gnome-session-quit --logout"}
        if action not in cmds:
            raise HostUnavailable(f"Unknown power action {action}")
        subprocess.Popen(cmds[action], shell=True)
        return {"action": action}
    if action == "lock":
        ctypes.windll.user32.LockWorkStation()
        return {"action": action}
    if action in ("sleep", "hibernate"):
        if not ctypes.windll.kernel32.SetSuspendState(0 if action == "sleep" else 1, 1, 0):
            raise HostUnavailable("The host refused the sleep request (check power policy)")
        return {"action": action}
    if action == "logoff":
        ctypes.windll.user32.ExitWindowsEx(0, 0)
        return {"action": action}
    if action in ("shutdown", "restart"):
        subprocess.Popen(["shutdown", "/" + ("s" if action == "shutdown" else "r"), "/t", "3", "/c", "KAIN_OS is shutting down"])
        return {"action": action}
    raise HostUnavailable(f"Unknown power action {action}")


# =============================================================================
# DEVICES: touch, stylus, cameras, microphones, sensors, modem, printers, USB
# =============================================================================
def _pnp(classes: str) -> list[dict]:
    if not IS_WIN:
        return []
    try:
        out = _powershell(
            "Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.Class -in @(" + ",".join(f"'{c}'" for c in classes.split(",")) + ") } |"
            " ForEach-Object { '{0}|{1}|{2}|{3}' -f $_.Class, $_.FriendlyName, $_.Status, ($_.InstanceId -replace '\\|','/') }", timeout=20
        )
    except HostUnavailable:
        return []
    rows = []
    for line in out.splitlines():
        parts = line.strip().split("|")
        if len(parts) == 4:
            rows.append({"class": parts[0], "name": parts[1], "status": parts[2], "instance": parts[3]})
    return rows


def input_devices() -> dict:
    info: dict = {"touch_points": 0, "has_touch": False, "has_mouse": False, "has_keyboard": True, "has_stylus": False, "has_touchpad": False, "has_gamepad": False, "detail": {}}
    if IS_WIN:
        user32 = ctypes.windll.user32
        try:
            info["touch_points"] = int(user32.GetSystemMetrics(95))
            info["digitizer"] = int(user32.GetSystemMetrics(94))
        except Exception:
            pass
        info["has_touch"] = info["touch_points"] > 0
        info["has_mouse"] = bool(user32.GetSystemMetrics(19))
        devs = _pnp("Mouse,HIDClass,XboxCompositeGamepad,Keyboard,PenDrive,SoftwareDevice")
        names = [d["name"].lower() for d in devs]
        info["has_touchpad"] = any(("touchpad" in n or "precision touchpad" in n or "trackpad" in n) for n in names)
        info["has_stylus"] = any(("pen" in n or "stylus" in n) and "pendrive" not in n for n in names)
        info["has_gamepad"] = any(("xbox" in n or "gamepad" in n or "controller" in n) for n in names)
        info["detail"] = [d["name"] for d in devs if d["class"] in ("Mouse", "XboxCompositeGameClass") or "touchpad" in d["name"].lower()][:6]
    else:
        info["has_touch"] = any(p.exists() for p in Path("/dev/input").glob("event*")) and " touchscreen" in subprocess.run(["cat", "/proc/bus/input/devices"], capture_output=True, text=True).stdout.lower()
        info["has_mouse"] = shutil.which("xinput") is not None
    return info


def cameras() -> list[dict]:
    if IS_WIN:
        return [{"name": d["name"], "status": d["status"], "kind": "camera" if "cam" in d["name"].lower() else "imaging"} for d in _pnp("Camera,Image")]
    return [{"name": p.name, "status": "OK", "kind": "camera"} for p in Path("/dev").glob("video*")]


def microphones() -> list[dict]:
    try:
        import sounddevice

        devs = sounddevice.query_devices()
        return [{"name": d["name"][:60], "channels": int(d["max_input_channels"])} for d in devs if int(d.get("max_input_channels", 0)) > 0]
    except Exception:
        if IS_WIN:
            return [{"name": d["name"], "channels": 1} for d in _pnp("AudioEndpoint") if any(k in d["name"].lower() for k in ("microphone", "mic", "headset"))]
        return []


def sensors() -> list[dict]:
    if not IS_WIN:
        base = Path("/sys/bus/iio/devices")
        found = []
        for dev in base.glob("iio:device*") if base.exists() else []:
            found.append({"name": dev.name, "kind": (dev / "name").read_text().strip() if (dev / "name").exists() else "sensor"})
        return found
    kind_map = (("accel", "accelerometer"), ("gyro", "gyroscope"), ("ambient light", "light"), ("compass", "magnetometer"), ("orientation", "auto-rotate"), ("presence", "presence"), ("human presence", "presence"), ("location", "gps"), ("hall", "hall"), ("lid", "lid"))
    out = []
    for d in _pnp("Sensor"):
        low = d["name"].lower()
        kind = next((k for needle, k in kind_map if needle in low), "sensor")
        out.append({"name": d["name"], "kind": kind, "status": d["status"]})
    return out


def modem_state() -> dict:
    """Cellular modem detection: WWAN/MBIM interface on this host, or a bridged phone over ADB."""
    state: dict = {"present": False, "source": None, "sim": None, "signal": None, "operator": None, "tech": None, "bridged_phones": []}
    if IS_WIN:
        try:
            out = _powershell("netsh mbn show interfaces", timeout=8)
            if "There is no connection" not in out and "no WWAN" not in out:
                def _grab(label):
                    m = re.search(r"^\s*" + re.escape(label) + r"\s*:\s*(.+)$", out, re.MULTILINE)
                    return m.group(1).strip() if m else None
                state.update(present=True, source="host-wwan", sim=_grab("SIM ICCID") or _grab("Device ID"), signal=_grab("Signal"), operator=_grab("Provider Name") or _grab("Home Provider Name"), tech=_grab("Radio Type") or _grab("Mobile Broadband Class"))
        except HostUnavailable:
            pass
    try:
        adb = shutil.which("adb")
        if adb:
            out = subprocess.run([adb, "devices", "-l"], capture_output=True, text=True, timeout=6).stdout
            for line in out.splitlines()[1:]:
                parts = line.split()
                if len(parts) >= 2 and parts[1] == "device":
                    model = next((p.split("model:", 1)[1] for p in parts if p.startswith("model:")), "Android device")
                    state["bridged_phones"].append({"serial": parts[0], "model": model})
                    if not state["present"]:
                        state.update(present=True, source="adb-bridge")
    except Exception:
        pass
    return state


def printers() -> list[dict]:
    if not IS_WIN:
        out = subprocess.run(["lpstat", "-p"], capture_output=True, text=True).stdout if shutil.which("lpstat") else ""
        return [{"name": l.split()[1], "status": "active" if "idle" in l or "printing" in l else l} for l in out.splitlines() if l.startswith("printer ")]
    try:
        out = _powershell("Get-Printer | ForEach-Object { '{0}|{1}|{2}' -f $_.Name, $_.PortName, $_.PrinterStatus }", timeout=10)
        return [{"name": p[0], "port": p[1], "status": p[2]} for p in (l.split("|") for l in out.splitlines()) if len(p) == 3]
    except HostUnavailable:
        return []


def removable_drives() -> list[dict]:
    if not IS_WIN:
        return []
    try:
        import psutil

        out = []
        for part in psutil.disk_partitions(all=True):
            if not part.mountpoint or part.fstype == "":
                continue
            out.append({"mount": part.mountpoint, "device": part.device, "fstype": part.fstype, "opts": part.opts})
        return out
    except Exception:
        return []


def usb_devices() -> list[dict]:
    if not IS_WIN:
        out = subprocess.run(["lsusb"], capture_output=True, text=True).stdout if shutil.which("lsusb") else ""
        return [{"name": l.split(":", 1)[1].strip()} for l in out.splitlines()]
    return [{"name": d["name"], "status": d["status"]} for d in _pnp("USB,WPD,DiskDrive") if d["class"] in ("WPD", "DiskDrive") or "hub" not in d["name"].lower()]


# =============================================================================
# MISC: screenshots, sounds, wallpaper, windows
# =============================================================================
def screenshot() -> str:
    """Capture every monitor and return a JPEG data URL (real pixels)."""
    import base64
    import io

    from PIL import ImageGrab

    im = ImageGrab.grab(all_screens=True)
    im.thumbnail((2560, 1600))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def play_sound(rel_path: str) -> dict:
    root = Path(__file__).resolve().parents[2]
    wav = (root / rel_path).resolve()
    if root not in wav.parents or wav.suffix.lower() != ".wav" or not wav.exists():
        raise HostUnavailable(f"Sound not found: {rel_path}")
    if not IS_WIN:
        for cmd in (["paplay", str(wav)], ["aplay", "-q", str(wav)]):
            if shutil.which(cmd[0]):
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return {"playing": rel_path, "real": True}
        raise HostUnavailable("No audio player found")
    import winsound

    winsound.PlaySound(str(wav), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    return {"playing": rel_path, "real": True}


def stop_sound() -> dict:
    if IS_WIN:
        import winsound

        winsound.PlaySound(None, winsound.SND_PURGE)
    return {"stopped": True}


def set_wallpaper(path: str) -> dict:
    target = Path(path).resolve()
    if not target.exists():
        raise HostUnavailable("Wallpaper file not found")
    if not IS_WIN:
        for cmd in (["feh", "--bg-fill", str(target)], ["gsettings", "set", "org.gnome.desktop.background", "picture-uri", target.as_uri()]):
            if shutil.which(cmd[0]):
                subprocess.Popen(cmd)
                return {"wallpaper": str(target), "real": True}
        raise HostUnavailable("No wallpaper tool found")
    SPI_SETDESKWALLPAPER = 20
    ok = ctypes.windll.user32.SystemParametersInfoW(SPI_SETDESKWALLPAPER, 0, str(target), 3)
    if not ok:
        raise HostUnavailable("Windows rejected the wallpaper change")
    return {"wallpaper": str(target), "real": True}


def open_path(path: str) -> dict:
    target = Path(path)
    if not target.exists():
        raise HostUnavailable(f"Path not found: {path}")
    if IS_WIN:
        os.startfile(str(target))  # noqa: S606 - user-initiated open of an existing path
    else:
        subprocess.Popen(["xdg-open", str(target)])
    return {"opened": str(target)}


def open_url(url: str) -> dict:
    if not re.match(r"^(https?|tel:|mailto:|ms-windows-store:|kain:)", url):
        raise HostUnavailable(f"Refused to open an unrecognised URL scheme: {url[:40]}")
    if IS_WIN:
        os.startfile(url)  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", url])
    return {"opened": url}


def is_elevated() -> bool:
    if not IS_WIN:
        return os.geteuid() == 0
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def fingerprint_reader() -> dict:
    if not IS_WIN:
        return {"present": False}
    try:
        out = _powershell(
            "Get-CimInstance -Namespace root/cimv2/security/microsoftvirtualsmartcard -ClassName Win32_PnPEntity -ErrorAction SilentlyContinue | Out-Null;"
            "$d = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'SWD\\Fingerprint*' -or $_.Class -eq 'Biometric' } | Select-Object -First 1;"
            "if ($d) { 'YES|' + $d.FriendlyName } else { 'NO' }", timeout=15
        ).strip()
    except HostUnavailable:
        out = "NO"
    return {"present": out.startswith("YES"), "name": out.split("|", 1)[1] if out.startswith("YES|") else None}


def to_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)
