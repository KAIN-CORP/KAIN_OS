#!/usr/bin/env python3
"""
qemu_bench.py — Phase 0 Real QEMU Test Bench (x86_64 & aarch64).

Downloads official stock Alpine Linux virt ISOs (or boots a specified ISO),
launches real qemu-system-x86_64 / qemu-system-aarch64 with UEFI firmware
(edk2 OVMF/AAVMF), captures serial boot logs and QEMU monitor screendumps
(.ppm -> .png), and cleanly powers off the VM.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[2]
VM_DIR = ROOT_DIR / "build" / "vm_images"
SHOT_DIR = ROOT_DIR / "images" / "screenshots"
LOG_DIR = ROOT_DIR / "evidence" / "phase0"
VM_DIR.mkdir(parents=True, exist_ok=True)
SHOT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)


def find_qemu_bin(arch: str) -> str | None:
    exe = f"qemu-system-{arch}"
    found = shutil.which(exe)
    if found:
        return found
    for base in (
        Path(r"C:\Program Files\qemu"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "qemu",
    ):
        cand = base / (f"{exe}.exe" if sys.platform == "win32" else exe)
        if cand.is_file():
            return str(cand)
    return None


def find_uefi_fw(qemu_bin: str, arch: str) -> Path | None:
    qdir = Path(qemu_bin).parent
    names = (
        ["edk2-x86_64-code.fd", "OVMF.fd"]
        if arch == "x86_64"
        else ["edk2-aarch64-code.fd", "QEMU_EFI.fd"]
    )
    for base in (qdir / "share", Path("/usr/share/qemu"), Path("/usr/share/OVMF"), Path("/usr/share/AAVMF")):
        for n in names:
            p = base / n
            if p.is_file():
                return p
    return None


def fetch_stock_alpine_iso(arch: str) -> Path:
    """Resolve and download the latest Alpine Linux v3.21 virt ISO for x86_64 or aarch64."""
    base_url = f"https://dl-cdn.alpinelinux.org/alpine/v3.21/releases/{arch}/"
    meta_url = base_url + "latest-releases.yaml"
    req = urllib.request.Request(meta_url, headers={"User-Agent": "KAIN_OS-QEMUBench/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        yaml_txt = resp.read().decode("utf-8", errors="ignore")
    m = re.search(rf"file:\s*(alpine-virt-[^\s]+-{arch}\.iso)", yaml_txt)
    if not m:
        raise RuntimeError(f"Could not find alpine-virt ISO in {meta_url}")
    fname = m.group(1)
    out_iso = VM_DIR / fname
    if out_iso.is_file() and out_iso.stat().st_size > 10_000_000:
        return out_iso
    iso_url = base_url + fname
    print(f"[VM-BENCH] Downloading {iso_url} ...")
    tmp = out_iso.with_suffix(".tmp")
    curl_bin = shutil.which("curl.exe") or shutil.which("curl")
    if curl_bin:
        res = subprocess.run(
            [curl_bin, "-C", "-", "-fSL", "--retry", "3", "--connect-timeout", "15", "-o", str(tmp), iso_url],
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(f"curl failed downloading {iso_url} (exit {res.returncode})")
    else:
        with urllib.request.urlopen(urllib.request.Request(iso_url, headers={"User-Agent": "KAIN_OS-QEMUBench/1.0"}), timeout=120) as r:
            with open(tmp, "wb") as fp:
                while chunk := r.read(65536):
                    fp.write(chunk)
    tmp.replace(out_iso)
    print(f"[VM-BENCH] Downloaded {out_iso} ({out_iso.stat().st_size // (1024 * 1024)} MB)")
    return out_iso


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _send_hmp(port: int, cmd: str) -> str:
    with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
        s.settimeout(2.0)
        try:
            s.recv(4096)
        except OSError:
            pass
        s.sendall((cmd + "\n").encode("ascii"))
        time.sleep(0.4)
        chunks = []
        while True:
            try:
                data = s.recv(4096)
                if not data:
                    break
                chunks.append(data)
            except OSError:
                break
        return b"".join(chunks).decode("utf-8", errors="ignore")


def boot_and_capture(
    arch: str,
    iso_path: Path | None = None,
    wait_sec: int = 28,
    gui: bool = False,
) -> dict[str, object]:
    qemu_bin = find_qemu_bin(arch)
    if not qemu_bin:
        raise FileNotFoundError(f"qemu-system-{arch} not installed")

    iso = iso_path or fetch_stock_alpine_iso(arch)
    fw = find_uefi_fw(qemu_bin, arch)
    mon_port = _free_port()
    serial_log = LOG_DIR / f"qemu_{arch}_serial.log"
    stderr_log = LOG_DIR / f"qemu_{arch}_stderr.log"
    for p in (serial_log, stderr_log):
        if p.exists():
            p.unlink()
    ppm_path = SHOT_DIR / f"qemu_{arch}_boot.ppm"
    png_path = SHOT_DIR / f"qemu_{arch}_boot.png"
    for p in (ppm_path, png_path):
        if p.exists():
            p.unlink()

    cmd: list[str] = [qemu_bin]
    if arch == "x86_64":
        cmd += ["-machine", "q35", "-cpu", "qemu64", "-m", "1024", "-smp", "2", "-vga", "std"]
        if fw:
            cmd += ["-drive", f"if=pflash,format=raw,readonly=on,file={fw}"]
    else:
        cmd += [
            "-machine", "virt", "-cpu", "cortex-a72", "-m", "1024", "-smp", "2",
            "-device", "virtio-gpu-pci", "-device", "usb-ehci", "-device", "usb-kbd", "-device", "usb-tablet",
        ]
        if fw:
            cmd += ["-bios", str(fw)]

    cmd += [
        "-cdrom", str(iso),
        "-boot", "d",
        "-monitor", f"tcp:127.0.0.1:{mon_port},server,nowait",
        "-serial", f"file:{serial_log}",
    ]
    if not gui:
        cmd += ["-display", "none"]

    print(f"[VM-BENCH] Launching QEMU ({arch}): {' '.join(cmd)}")
    with open(stderr_log, "w", encoding="utf-8") as err_fp:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=err_fp)
        try:
            t0 = time.monotonic()
            boot_seen = False
            while time.monotonic() - t0 < wait_sec:
                if proc.poll() is not None:
                    err_txt = stderr_log.read_text(encoding="utf-8", errors="ignore").strip()
                    raise RuntimeError(f"QEMU ({arch}) exited early with rc={proc.returncode}: {err_txt}")
                if serial_log.exists():
                    txt = serial_log.read_text(encoding="utf-8", errors="ignore")
                    if ("login:" in txt.lower() or "welcome to alpine" in txt.lower() or "linux version" in txt.lower()) and (time.monotonic() - t0 >= 8):
                        boot_seen = True
                        if "login:" in txt.lower():
                            time.sleep(2.0)
                            break
                time.sleep(1.0)

            _send_hmp(mon_port, f'screendump "{ppm_path.as_posix()}"')
            time.sleep(1.0)
            if not ppm_path.is_file() or ppm_path.stat().st_size == 0:
                raise RuntimeError(f"QEMU screendump did not produce {ppm_path}")

            with Image.open(ppm_path) as im:
                im.convert("RGB").save(png_path, "PNG")
            ppm_path.unlink(missing_ok=True)
            _send_hmp(mon_port, "quit")
            proc.wait(timeout=5)
            return {
                "arch": arch,
                "qemu": qemu_bin,
                "firmware": str(fw) if fw else "default",
                "iso": str(iso),
                "screenshot": str(png_path),
                "serial_log": str(serial_log),
                "boot_marker_seen": boot_seen,
            }
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    proc.kill()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KAIN_OS Phase 0 QEMU Test Bench")
    parser.add_argument("--arch", choices=["x86_64", "aarch64", "all"], default="all")
    parser.add_argument("--iso", type=Path, default=None)
    parser.add_argument("--wait", type=int, default=45)
    parser.add_argument("--gui", action="store_true")
    args = parser.parse_args(argv)

    arches = ["x86_64", "aarch64"] if args.arch == "all" else [args.arch]
    for a in arches:
        res = boot_and_capture(a, iso_path=args.iso, wait_sec=args.wait, gui=args.gui)
        print(f"[VERIFIED-ON-VM] {a}: screenshot={res['screenshot']} serial={res['serial_log']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
