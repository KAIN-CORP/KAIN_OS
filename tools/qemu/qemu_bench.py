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

            _send_hmp(mon_port, f'screendump "{png_path.as_posix()}" -f png')
            time.sleep(1.0)
            if not png_path.is_file() or png_path.stat().st_size == 0:
                raise RuntimeError(f"QEMU screendump did not produce {png_path}")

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


def _send_serial_lines(ser_sock: socket.socket, cmd_str: str) -> None:
    """Pace serial writes across 16-byte 16550A UART FIFOs so long commands never drop characters."""
    for line in cmd_str.splitlines():
        if not line:
            continue
        raw = (line + "\n").encode("ascii")
        for i in range(0, len(raw), 48):
            ser_sock.sendall(raw[i:i + 48])
            time.sleep(0.04)
        time.sleep(0.08)


def _parse_and_check_layout(serial_buf: str, exp_w: int, exp_h: int, png_path: Path) -> dict[str, object]:
    """Fail immediately on any horizontal/vertical clipping, peer overlap, or resolution mismatch."""
    m = re.search(
        r"KAIN_SHELL_LAYOUT\s+profile=(\S+)\s+size=(\d+)x(\d+)\s+rects=(\d+)\s+clips=(\d+)\s+overlaps=(\d+)",
        serial_buf,
    )
    if not m:
        raise RuntimeError(f"Missing KAIN_SHELL_LAYOUT report in serial log for {exp_w}x{exp_h}")
    profile, rw, rh, rects, clips, overlaps = (
        m.group(1),
        int(m.group(2)),
        int(m.group(3)),
        int(m.group(4)),
        int(m.group(5)),
        int(m.group(6)),
    )
    with Image.open(png_path) as im:
        img_w, img_h = im.size
    if (rw, rh) != (exp_w, exp_h):
        raise RuntimeError(f"Shell did not configure to display size: got {rw}x{rh}, expected {exp_w}x{exp_h}")
    if (img_w, img_h) != (exp_w, exp_h):
        raise RuntimeError(f"Screenshot size mismatch: got {img_w}x{img_h}, expected {exp_w}x{exp_h}")
    if clips != 0 or overlaps != 0:
        raise RuntimeError(f"Layout failure on {exp_w}x{exp_h} ({profile}): clips={clips}, overlaps={overlaps}")
    return {"profile": profile, "width": rw, "height": rh, "rects": rects, "clips": clips, "overlaps": overlaps}


def boot_kain_desktop(
    wait_sec: int = 35,
    gui: bool = False,
    verify_login: bool = True,
    xres: int = 1280,
    yres: int = 720,
    kernel_extra: str = "",
    shot_stem: str = "kain_x86_64_qemu_boot",
    log_stem: str = "kain_x86_64_serial",
    quick_shell_only: bool = False,
    kernel_path: Path | None = None,
    rootfs_path: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, object]:
    """Boot the compiled KAIN_OS Linux bzImage + Buildroot rootfs.ext4 in QEMU x86_64."""
    qemu_bin = find_qemu_bin("x86_64")
    if not qemu_bin:
        raise FileNotFoundError("qemu-system-x86_64 not installed")

    kernel = kernel_path or (ROOT_DIR / "images" / "kain-desktop" / "bzImage")
    rootfs = rootfs_path or (ROOT_DIR / "images" / "kain-desktop" / "rootfs.ext4")
    if not kernel.is_file() or not rootfs.is_file():
        raise FileNotFoundError(f"Missing KAIN_OS images: {kernel} / {rootfs}")

    phase1_log_dir = output_dir or (ROOT_DIR / "evidence" / "phase1")
    phase1_log_dir.mkdir(parents=True, exist_ok=True)
    serial_log = phase1_log_dir / f"{log_stem}.log"
    stderr_log = phase1_log_dir / f"{log_stem}_stderr.log"
    for p in (serial_log, stderr_log):
        if p.exists():
            p.unlink()

    shot_dir = output_dir or SHOT_DIR
    shot_dir.mkdir(parents=True, exist_ok=True)
    ppm_path = shot_dir / f"{shot_stem}.ppm"
    png_path = shot_dir / f"{shot_stem}.png"
    for p in (ppm_path, png_path):
        if p.exists():
            p.unlink()

    append_line = "root=/dev/vda rw console=ttyS0,115200 console=tty0"
    if kernel_extra:
        append_line = f"{append_line} {kernel_extra}"

    mon_port = _free_port()
    ser_port = _free_port()
    cmd = [
        qemu_bin,
        "-machine", "q35",
        "-cpu", "qemu64",
        "-m", "1024",
        "-smp", "2",
        "-vga", "none",
        "-device", f"virtio-gpu-pci,xres={xres},yres={yres}",
        "-device", "qemu-xhci",
        "-device", "usb-kbd",
        "-device", "usb-tablet",
        "-netdev", "user,id=net0",
        "-device", "virtio-net-pci,netdev=net0",
        "-kernel", str(kernel),
        "-drive", f"file={rootfs},format=raw,if=virtio,snapshot=on",
        "-append", append_line,
        "-monitor", f"tcp:127.0.0.1:{mon_port},server,nowait",
        "-chardev", f"socket,id=ser0,host=127.0.0.1,port={ser_port},server=on,wait=off,logfile={serial_log.as_posix()},logappend=off",
        "-serial", "chardev:ser0",
    ]
    if not gui:
        cmd += ["-display", "none"]

    print(f"[VM-BENCH] Launching KAIN_OS x86_64: {' '.join(cmd)}")
    ser_sock: socket.socket | None = None
    with open(stderr_log, "w", encoding="utf-8") as err_fp:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=err_fp)
        try:
            # Connect to QEMU serial chardev socket
            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f"QEMU exited early rc={proc.returncode}: {stderr_log.read_text(errors='ignore')}")
                try:
                    ser_sock = socket.create_connection(("127.0.0.1", ser_port), timeout=1.0)
                    ser_sock.settimeout(0.5)
                    break
                except OSError:
                    time.sleep(0.2)

            buf = ""
            login_seen = False
            t0 = time.monotonic()
            while time.monotonic() - t0 < wait_sec:
                if proc.poll() is not None:
                    raise RuntimeError(f"QEMU exited early rc={proc.returncode}: {stderr_log.read_text(errors='ignore')}")
                if ser_sock:
                    try:
                        chunk = ser_sock.recv(4096)
                        if chunk:
                            buf += chunk.decode("utf-8", errors="ignore")
                    except OSError:
                        pass
                if "login:" in buf.lower():
                    login_seen = True
                    break
                time.sleep(0.3)

            if verify_login and login_seen and ser_sock:
                ser_sock.sendall(b"root\n")
                time.sleep(1.5)
                if quick_shell_only:
                    step5_cmds = (
                        "uname -a; "
                        "i=0; while [ $i -lt 20 ]; do test -s /tmp/kain-shell-layout.report && break; sleep 0.5; i=$((i+1)); done; "
                        "cat /tmp/kain-shell-layout.report; "
                        "echo '===STEP5_'DONE'==='\n"
                    ).encode("ascii")
                else:
                    step5_cmds = (
                        "uname -a\nps\n"
                        "i=0; while [ $i -lt 20 ]; do test -s /tmp/kain-shell-layout.report && break; sleep 0.5; i=$((i+1)); done\n"
                        "cat /tmp/kain-shell-layout.report\n"
                        "/usr/bin/kain-bootcheck\n"
                        "/usr/bin/kain-network --once\n"
                        "/usr/bin/kain-update status\n"
                        "/usr/sbin/nft list ruleset\n"
                        "echo '===SANDBOX_STATUS==='\n"
                        "/usr/bin/kain-sandbox --app-id verify.seccomp --no-network -- /bin/sh -c \"grep -E 'Seccomp|NoNewPrivs|CapEff' /proc/self/status\"\n"
                        "echo '===SANDBOX_LANDLOCK_DENY==='\n"
                        "/usr/bin/kain-sandbox --app-id verify.fs --no-network -- /bin/sh -c 'cat /etc/shadow 2>&1; echo LANDLOCK_DENY_RC=$?'\n"
                        "echo '===SANDBOX_LANDLOCK_ALLOW==='\n"
                        "/usr/bin/kain-sandbox --app-id verify.fs --no-network -- /bin/sh -c 'echo SANDBOX_TMP_OK > /tmp/sbx_ok && cat /tmp/sbx_ok'\n"
                        "echo '===SANDBOX_SECCOMP_DENY==='\n"
                        "/usr/bin/kain-sandbox --app-id verify.sys --no-network -- /bin/sh -c 'chroot /tmp /bin/true 2>&1; echo SECCOMP_CHROOT_RC=$?'\n"
                        "echo '===SANDBOX_NETNS==='\n"
                        "/usr/bin/kain-sandbox --app-id verify.net --no-network -- /bin/sh -c 'cat /proc/net/dev'\n"
                        "echo '===FIREWALL_DNS_LOCK==='\n"
                        "/usr/bin/kain-firewall lock-dns && /usr/sbin/nft list chain inet kain_shield output\n"
                        "echo '===STEP5_'DONE'==='\n"
                    )
                if quick_shell_only:
                    _send_serial_lines(ser_sock, step5_cmds.decode("ascii"))
                else:
                    _send_serial_lines(ser_sock, step5_cmds)
                deadline = time.time() + 18.0
                while time.time() < deadline:
                    try:
                        chunk = ser_sock.recv(4096)
                        if chunk:
                            buf += chunk.decode("utf-8", errors="ignore")
                            if "===STEP5_DONE===" in buf:
                                time.sleep(0.4)
                                break
                        else:
                            time.sleep(0.1)
                    except OSError:
                        time.sleep(0.1)

            _send_hmp(mon_port, f'screendump "{png_path.as_posix()}" -f png')
            time.sleep(1.0)
            if not png_path.is_file() or png_path.stat().st_size == 0:
                raise RuntimeError(f"QEMU screendump did not produce {png_path}")

            _send_hmp(mon_port, "quit")
            proc.wait(timeout=5)
            layout_info = _parse_and_check_layout(buf, xres, yres, png_path) if verify_login else {}
            return {
                "arch": "x86_64-kain",
                "kernel": str(kernel),
                "rootfs": str(rootfs),
                "screenshot": str(png_path),
                "serial_log": str(serial_log),
                "login_seen": login_seen,
                "layout": layout_info,
            }
        finally:
            if ser_sock:
                try:
                    ser_sock.close()
                except Exception:
                    pass
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    proc.kill()


def boot_kain_phone(
    wait_sec: int = 45,
    gui: bool = False,
    verify_login: bool = True,
    xres: int = 768,
    yres: int = 1280,
    kernel_extra: str = "",
    shot_stem: str = "kain_aarch64_phone_qemu",
    log_stem: str = "kain_aarch64_serial",
    quick_shell_only: bool = False,
    kernel_path: Path | None = None,
    rootfs_path: Path | None = None,
    output_dir: Path | None = None,
) -> dict:
    """Boot the KAIN_OS ARM64 (aarch64) kernel + Buildroot phone rootfs, verify login & capture virtio-gpu screenshot."""
    kernel = kernel_path or (ROOT_DIR / "images" / "kain-phone" / "Image")
    rootfs = rootfs_path or (ROOT_DIR / "images" / "kain-phone" / "rootfs.ext4")
    if not kernel.is_file() or not rootfs.is_file():
        raise FileNotFoundError(
            f"Missing KAIN ARM64 phone images ({kernel}, {rootfs}). Run tools/release/build_arm64_phone_qemu.sh inside WSL2 first."
        )

    qemu_bin = find_qemu_bin("aarch64")
    if not qemu_bin:
        raise FileNotFoundError("qemu-system-aarch64 not found on PATH or standard install dirs.")

    shot_dir = output_dir or SHOT_DIR
    shot_dir.mkdir(parents=True, exist_ok=True)
    ev1_dir = output_dir or (ROOT_DIR / "evidence" / "phase1")
    ev1_dir.mkdir(parents=True, exist_ok=True)
    mon_port = _free_port()
    ser_port = _free_port()
    ppm_path = shot_dir / f"{shot_stem}.ppm"
    png_path = shot_dir / f"{shot_stem}.png"
    serial_log = ev1_dir / f"{log_stem}.log"
    stderr_log = ev1_dir / f"{log_stem}_stderr.log"

    append_line = "root=/dev/vda rw console=ttyAMA0,115200 console=tty0"
    if kernel_extra:
        append_line = f"{append_line} {kernel_extra}"

    cmd = [
        qemu_bin,
        "-machine", "virt,gic-version=3",
        "-cpu", "cortex-a72",
        "-m", "1024",
        "-smp", "2",
        "-device", f"virtio-gpu-pci,xres={xres},yres={yres}",
        "-device", "qemu-xhci",
        "-device", "usb-kbd",
        "-device", "usb-tablet",
        "-netdev", "user,id=net0",
        "-device", "virtio-net-pci,netdev=net0",
        "-kernel", str(kernel),
        "-drive", f"file={rootfs},format=raw,if=virtio,snapshot=on",
        "-append", append_line,
        "-monitor", f"tcp:127.0.0.1:{mon_port},server,nowait",
        "-chardev", f"socket,id=ser0,host=127.0.0.1,port={ser_port},server=on,wait=off,logfile={serial_log.as_posix()},logappend=off",
        "-serial", "chardev:ser0",
    ]
    if not gui:
        cmd.extend(["-display", "none"])

    print(f"[VM-BENCH] Launching KAIN_OS ARM64 Phone: {' '.join(cmd)}")
    with open(stderr_log, "w", encoding="utf-8") as err_f:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=err_f)
        ser_sock = None
        try:
            deadline = time.time() + wait_sec
            login_seen = False
            buf = ""
            for _ in range(40):
                try:
                    ser_sock = socket.create_connection(("127.0.0.1", ser_port), timeout=1.0)
                    ser_sock.settimeout(0.5)
                    break
                except OSError:
                    if proc.poll() is not None:
                        raise RuntimeError(f"QEMU ARM64 exited early with code {proc.returncode}")
                    time.sleep(0.25)

            while time.time() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f"QEMU ARM64 exited early with code {proc.returncode}")
                if ser_sock:
                    try:
                        chunk = ser_sock.recv(4096)
                        if chunk:
                            buf += chunk.decode("utf-8", errors="ignore")
                            if "login:" in buf:
                                login_seen = True
                                time.sleep(2.5)
                                break
                    except OSError:
                        pass
                time.sleep(0.25)

            if verify_login and login_seen and ser_sock:
                ser_sock.sendall(b"root\n")
                time.sleep(1.5)
                if quick_shell_only:
                    step6_cmds = (
                        "uname -a; "
                        "i=0; while [ $i -lt 20 ]; do test -s /tmp/kain-shell-layout.report && break; sleep 0.5; i=$((i+1)); done; "
                        "cat /tmp/kain-shell-layout.report; "
                        "echo '===STEP6_'DONE'==='\n"
                    ).encode("ascii")
                else:
                    step6_cmds = (
                        "uname -a; ps; "
                        "i=0; while [ $i -lt 20 ]; do test -s /tmp/kain-shell-layout.report && break; sleep 0.5; i=$((i+1)); done; "
                        "cat /tmp/kain-shell-layout.report; "
                        "/usr/bin/kain-bootcheck; "
                        "/usr/bin/kain-network --once; "
                        "/usr/bin/kain-sandbox --app-id verify.arm64 --no-network -- /bin/sh -c 'cat /etc/shadow 2>&1; echo ARM64_LANDLOCK_RC=$?'; "
                        "echo '===STEP6_'DONE'==='\n"
                    ).encode("ascii")
                ser_sock.sendall(step6_cmds)
                deadline2 = time.time() + 18.0
                while time.time() < deadline2:
                    try:
                        chunk = ser_sock.recv(4096)
                        if chunk:
                            buf += chunk.decode("utf-8", errors="ignore")
                            if "===STEP6_DONE===" in buf:
                                time.sleep(0.4)
                                break
                        else:
                            time.sleep(0.1)
                    except OSError:
                        time.sleep(0.1)

            _send_hmp(mon_port, f'screendump "{png_path.as_posix()}" -f png')
            time.sleep(1.0)
            if not png_path.is_file() or png_path.stat().st_size == 0:
                raise RuntimeError(f"QEMU ARM64 screendump did not produce {png_path}")

            _send_hmp(mon_port, "quit")
            proc.wait(timeout=5)
            layout_info = _parse_and_check_layout(buf, xres, yres, png_path) if verify_login else {}
            return {
                "arch": "aarch64-kain",
                "kernel": str(kernel),
                "rootfs": str(rootfs),
                "screenshot": str(png_path),
                "serial_log": str(serial_log),
                "login_seen": login_seen,
                "layout": layout_info,
            }
        finally:
            if ser_sock:
                try:
                    ser_sock.close()
                except Exception:
                    pass
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    proc.kill()


def boot_kain_tablet(arch: str = "aarch64", wait_sec: int = 50, gui: bool = False, xres: int | None = None, yres: int | None = None, output_dir: Path | None = None) -> dict:
    """Boot KAIN_OS Tablet profile in QEMU (aarch64 portrait 820x1180 or x86_64 landscape 1180x820)."""
    tab_dir = ROOT_DIR / "images" / "kain-tablet" / arch
    if arch == "aarch64":
        w, h = (xres or 820), (yres or 1180)
        kpath = tab_dir / "Image" if (tab_dir / "Image").is_file() else (ROOT_DIR / "images" / "kain-phone" / "Image")
        rpath = tab_dir / "rootfs.ext4" if (tab_dir / "rootfs.ext4").is_file() else (ROOT_DIR / "images" / "kain-phone" / "rootfs.ext4")
        return boot_kain_phone(
            wait_sec=wait_sec, gui=gui, xres=w, yres=h, kernel_extra="KAIN_PROFILE=tablet",
            shot_stem=f"kain_tablet_aarch64_{w}x{h}_qemu", log_stem="kain_tablet_aarch64_serial",
            kernel_path=kpath, rootfs_path=rpath,
            output_dir=output_dir,
        )
    w, h = (xres or 1180), (yres or 820)
    kpath = tab_dir / "bzImage" if (tab_dir / "bzImage").is_file() else (ROOT_DIR / "images" / "kain-desktop" / "bzImage")
    rpath = tab_dir / "rootfs.ext4" if (tab_dir / "rootfs.ext4").is_file() else (ROOT_DIR / "images" / "kain-desktop" / "rootfs.ext4")
    return boot_kain_desktop(
        wait_sec=wait_sec, gui=gui, xres=w, yres=h, kernel_extra="KAIN_PROFILE=tablet",
        shot_stem=f"kain_tablet_x86_64_{w}x{h}_qemu", log_stem="kain_tablet_x86_64_serial",
        kernel_path=kpath, rootfs_path=rpath,
        output_dir=output_dir,
    )


def boot_kain_tv(arch: str = "x86_64", wait_sec: int = 45, gui: bool = False, xres: int = 1920, yres: int = 1080, output_dir: Path | None = None) -> dict:
    """Boot KAIN_OS TV 10-foot UI profile in QEMU (x86_64 1920x1080 primary or optional aarch64)."""
    tv_dir = ROOT_DIR / "images" / "kain-tv" / arch
    if arch == "aarch64":
        kpath = tv_dir / "Image"
        rpath = tv_dir / "rootfs.ext4"
        if not kpath.is_file() or not rpath.is_file():
            raise FileNotFoundError(f"Missing KAIN TV ARM64 images ({kpath}, {rpath}). Run tools/release/build_tv_qemu.sh in WSL2 first.")
        res = boot_kain_phone(
            wait_sec=wait_sec, gui=gui, xres=xres, yres=yres, kernel_extra="KAIN_PROFILE=tv",
            shot_stem=f"kain_tv_aarch64_{xres}x{yres}_qemu", log_stem="kain_tv_aarch64_serial",
            kernel_path=kpath, rootfs_path=rpath,
            output_dir=output_dir,
        )
    else:
        kpath = tv_dir / "bzImage"
        rpath = tv_dir / "rootfs.ext4"
        if not kpath.is_file() or not rpath.is_file():
            raise FileNotFoundError(f"Missing KAIN TV x86_64 images ({kpath}, {rpath}). Run tools/release/build_tv_qemu.sh in WSL2 first.")
        res = boot_kain_desktop(
            wait_sec=wait_sec, gui=gui, xres=xres, yres=yres, kernel_extra="KAIN_PROFILE=tv",
            shot_stem=f"kain_tv_x86_64_{xres}x{yres}_qemu", log_stem="kain_tv_x86_64_serial",
            kernel_path=kpath, rootfs_path=rpath,
            output_dir=output_dir,
        )
    if res.get("layout", {}).get("profile") != "TV_10FT":
        raise RuntimeError(f"Expected TV_10FT profile in layout report, got {res.get('layout')}")
    return res


def verify_shell_matrix(wait_sec: int = 50, output_dir: Path | None = None) -> list[dict]:
    """Boot QEMU across all 7 required profiles/resolutions and FAIL if any layout clips or overlaps."""
    tv_dir = ROOT_DIR / "images" / "kain-tv" / "x86_64"
    tv_kernel = tv_dir / "bzImage" if (tv_dir / "bzImage").is_file() else None
    tv_rootfs = tv_dir / "rootfs.ext4" if (tv_dir / "rootfs.ext4").is_file() else None
    cases = [
        ("aarch64", 390, 844, "KAIN_PROFILE=phone", None, None, "shell_verify_390x844"),
        ("aarch64", 768, 1280, "KAIN_PROFILE=phone", None, None, "shell_verify_768x1280"),
        ("aarch64", 820, 1180, "KAIN_PROFILE=tablet", None, None, "shell_verify_820x1180"),
        ("x86_64", 1180, 820, "KAIN_PROFILE=tablet", None, None, "shell_verify_1180x820"),
        ("x86_64", 1366, 768, "KAIN_PROFILE=desktop", None, None, "shell_verify_1366x768"),
        ("x86_64", 1920, 1080, "KAIN_PROFILE=desktop", None, None, "shell_verify_1920x1080"),
        ("x86_64", 1920, 1080, "KAIN_PROFILE=tv", tv_kernel, tv_rootfs, "shell_verify_tv_1920x1080"),
    ]
    results = []
    for arch, w, h, kextra, kpath, rpath, stem in cases:
        lstem = f"{stem}_serial"
        if arch == "aarch64":
            res = boot_kain_phone(
                wait_sec=wait_sec, xres=w, yres=h, kernel_extra=kextra,
                shot_stem=stem, log_stem=lstem, quick_shell_only=True,
                kernel_path=kpath, rootfs_path=rpath,
                output_dir=output_dir,
            )
        else:
            res = boot_kain_desktop(
                wait_sec=wait_sec, xres=w, yres=h, kernel_extra=kextra,
                shot_stem=stem, log_stem=lstem, quick_shell_only=True,
                kernel_path=kpath, rootfs_path=rpath,
                output_dir=output_dir,
            )
        if kextra == "KAIN_PROFILE=tv" and res.get("layout", {}).get("profile") != "TV_10FT":
            raise RuntimeError(f"Expected TV_10FT profile in matrix check, got {res.get('layout')}")
        print(f"[VERIFIED-ON-VM] matrix {w}x{h} ({arch}, {kextra}): layout={res['layout']} screenshot={res['screenshot']}")
        results.append(res)
    return results


def verify_wayland_apps(wait_sec: int = 45, output_dir: Path | None = None) -> dict:
    """Boot KAIN_OS x86_64 in QEMU, launch native Wayland Settings & Files apps, verify zero clips/overlaps & screenshot both."""
    qemu_bin = find_qemu_bin("x86_64")
    if not qemu_bin:
        raise FileNotFoundError("qemu-system-x86_64 not installed")
    kernel = ROOT_DIR / "images" / "kain-desktop" / "bzImage"
    rootfs = ROOT_DIR / "images" / "kain-desktop" / "rootfs.ext4"
    phase1_log_dir = output_dir or (ROOT_DIR / "evidence" / "phase1")
    phase1_log_dir.mkdir(parents=True, exist_ok=True)
    serial_log = phase1_log_dir / "kain_wayland_apps_serial.log"
    stderr_log = phase1_log_dir / "kain_wayland_apps_stderr.log"
    shot_dir = output_dir or SHOT_DIR
    shot_dir.mkdir(parents=True, exist_ok=True)
    shot_settings = shot_dir / "kain_app_settings_qemu.png"
    shot_files = shot_dir / "kain_app_files_qemu.png"
    for p in (serial_log, stderr_log, shot_settings, shot_files):
        p.unlink(missing_ok=True)

    mon_port, ser_port = _free_port(), _free_port()
    cmd = [
        qemu_bin, "-machine", "q35", "-cpu", "qemu64", "-m", "1024", "-smp", "2",
        "-vga", "none", "-device", "virtio-gpu-pci,xres=1280,yres=720",
        "-device", "qemu-xhci", "-device", "usb-kbd", "-device", "usb-tablet",
        "-netdev", "user,id=net0", "-device", "virtio-net-pci,netdev=net0",
        "-kernel", str(kernel), "-drive", f"file={rootfs},format=raw,if=virtio,snapshot=on",
        "-append", "root=/dev/vda rw console=ttyS0,115200 console=tty0",
        "-monitor", f"tcp:127.0.0.1:{mon_port},server,nowait",
        "-chardev", f"socket,id=ser0,host=127.0.0.1,port={ser_port},server=on,wait=off,logfile={serial_log.as_posix()},logappend=off",
        "-serial", "chardev:ser0", "-display", "none",
    ]
    with open(stderr_log, "w", encoding="utf-8") as err_fp:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=err_fp)
        ser_sock = None
        try:
            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                try:
                    ser_sock = socket.create_connection(("127.0.0.1", ser_port), timeout=1.0)
                    ser_sock.settimeout(0.5)
                    break
                except OSError:
                    time.sleep(0.2)
            buf = ""
            t0 = time.monotonic()
            while time.monotonic() - t0 < wait_sec:
                if ser_sock:
                    try:
                        chunk = ser_sock.recv(4096)
                        if chunk:
                            buf += chunk.decode("utf-8", errors="ignore")
                    except OSError:
                        pass
                if "login:" in buf.lower():
                    break
                time.sleep(0.3)

            ser_sock.sendall(b"root\n")
            time.sleep(1.5)
            # 1. Wait for kain-shell to map first, then launch KAIN Settings
            _send_serial_lines(ser_sock, (
                "export WAYLAND_DISPLAY=wayland-0 XDG_RUNTIME_DIR=/run/user/1000\n"
                "i=0; while [ $i -lt 20 ]; do test -s /tmp/kain-shell-layout.report && break; sleep 0.5; i=$((i+1)); done\n"
                "/usr/bin/kain-settings >/tmp/settings.log 2>&1 &\n"
                "SPID=$!\n"
                "i=0; while [ $i -lt 20 ]; do (test -s /tmp/org.kainos.settings.report || test -s /tmp/kain-settings.report) && break; sleep 0.5; i=$((i+1)); done\n"
                "cat /tmp/org.kainos.settings.report 2>/dev/null || cat /tmp/kain-settings.report 2>/dev/null || cat /tmp/settings.log\n"
                "echo '===SETTINGS_'READY'==='\n"
            ))
            dl = time.time() + 20.0
            while time.time() < dl:
                try:
                    c = ser_sock.recv(4096)
                    if c:
                        buf += c.decode("utf-8", errors="ignore")
                        if "===SETTINGS_READY===" in buf:
                            break
                except OSError:
                    time.sleep(0.1)
            time.sleep(0.6)
            _send_hmp(mon_port, f'screendump "{shot_settings.as_posix()}" -f png')
            time.sleep(0.8)

            # 2. Close Settings, launch KAIN Files on /etc/kain
            _send_serial_lines(ser_sock, (
                "kill $SPID 2>/dev/null; sleep 0.5\n"
                "/usr/bin/kain-files /etc/kain >/tmp/files.log 2>&1 &\n"
                "FPID=$!\n"
                "i=0; while [ $i -lt 20 ]; do (test -s /tmp/org.kainos.files.report || test -s /tmp/kain-files.report) && break; sleep 0.5; i=$((i+1)); done\n"
                "cat /tmp/org.kainos.files.report 2>/dev/null || cat /tmp/kain-files.report 2>/dev/null || cat /tmp/files.log\n"
                "echo '===FILES_'READY'==='\n"
            ))
            dl2 = time.time() + 20.0
            while time.time() < dl2:
                try:
                    c = ser_sock.recv(4096)
                    if c:
                        buf += c.decode("utf-8", errors="ignore")
                        if "===FILES_READY===" in buf:
                            break
                except OSError:
                    time.sleep(0.1)
            time.sleep(0.6)
            _send_hmp(mon_port, f'screendump "{shot_files.as_posix()}" -f png')
            time.sleep(0.8)
            _send_hmp(mon_port, "quit")
            proc.wait(timeout=5)

            ms = re.search(r"KAIN_APP app=org\.kainos\.settings size=(\d+)x(\d+)(?:\s+rects=\d+)?\s+clips=(\d+)\s+overlaps=(\d+)", buf)
            mf = re.search(r"KAIN_APP app=org\.kainos\.files size=(\d+)x(\d+)(?:\s+rects=\d+)?\s+clips=(\d+)\s+overlaps=(\d+)\s+path=(\S+)\s+entries=(\d+)", buf)
            if not ms or int(ms.group(3)) != 0 or int(ms.group(4)) != 0:
                raise RuntimeError(f"kain-settings verification failed: {buf[-800:]}")
            if not mf or int(mf.group(3)) != 0 or int(mf.group(4)) != 0 or int(mf.group(6)) < 1:
                raise RuntimeError(f"kain-files verification failed: {buf[-800:]}")
            return {
                "settings": {"shot": str(shot_settings), "size": f"{ms.group(1)}x{ms.group(2)}"},
                "files": {"shot": str(shot_files), "size": f"{mf.group(1)}x{mf.group(2)}", "entries": int(mf.group(6))},
                "serial_log": str(serial_log),
            }
        finally:
            if ser_sock:
                try:
                    ser_sock.close()
                except Exception:
                    pass
            if proc.poll() is None:
                proc.terminate()


def boot_kain_live_uefi(
    wait_sec: int = 75,
    gui: bool = False,
    xres: int = 1366,
    yres: int = 768,
    iso_path: Path | None = None,
    output_dir: Path | None = None,
) -> dict:
    """Boot KAIN_OS UEFI Live USB .img (or .iso) in QEMU with OVMF edk2-x86_64-code.fd."""
    qemu_bin = find_qemu_bin("x86_64")
    if not qemu_bin:
        raise FileNotFoundError("qemu-system-x86_64 not installed")
    uefi_fw = find_uefi_fw(qemu_bin, "x86_64")
    if not uefi_fw:
        raise FileNotFoundError("OVMF UEFI firmware (edk2-x86_64-code.fd / OVMF.fd) not found")

    media_path = iso_path or (ROOT_DIR / "images" / "kain-desktop" / "kain-os-x86_64-live.img")
    if not media_path.is_file():
        raise FileNotFoundError(f"Live UEFI media not found: {media_path}")

    phase1_log_dir = output_dir or (ROOT_DIR / "evidence" / "phase1")
    phase1_log_dir.mkdir(parents=True, exist_ok=True)
    is_iso = media_path.suffix.lower() == ".iso"
    serial_log = phase1_log_dir / ("kain_live_uefi_iso_serial.log" if is_iso else "kain_live_uefi_serial.log")
    stderr_log = phase1_log_dir / ("kain_live_uefi_iso_stderr.log" if is_iso else "kain_live_uefi_stderr.log")
    png_path = (output_dir or SHOT_DIR) / ("kain_live_uefi_iso_ovmf.png" if is_iso else "kain_live_uefi_ovmf.png")
    for p in (serial_log, stderr_log, png_path):
        p.unlink(missing_ok=True)

    mon_port, ser_port = _free_port(), _free_port()
    cmd = [
        qemu_bin,
        "-machine", "q35",
        "-cpu", "qemu64",
        "-m", "2048",
        "-smp", "2",
        "-drive", f"if=pflash,format=raw,readonly=on,file={uefi_fw}",
        "-vga", "none",
        "-device", f"virtio-gpu-pci,xres={xres},yres={yres}",
        "-device", "qemu-xhci",
        "-device", "usb-kbd",
        "-device", "usb-tablet",
        "-netdev", "user,id=net0",
        "-device", "virtio-net-pci,netdev=net0",
    ]
    if is_iso:
        cmd += ["-cdrom", str(media_path)]
    else:
        cmd += [
            "-drive", f"if=none,id=usb0,file={media_path},format=raw,readonly=on",
            "-device", "usb-storage,drive=usb0",
        ]
    cmd += [
        "-monitor", f"tcp:127.0.0.1:{mon_port},server,nowait",
        "-chardev", f"socket,id=ser0,host=127.0.0.1,port={ser_port},server=on,wait=off,logfile={serial_log.as_posix()},logappend=off",
        "-serial", "chardev:ser0",
    ]
    if not gui:
        cmd += ["-display", "none"]

    print(f"[VM-BENCH] Launching KAIN_OS Live UEFI (OVMF={uefi_fw.name}, media={media_path.name}): {' '.join(cmd)}")
    ser_sock: socket.socket | None = None
    with open(stderr_log, "w", encoding="utf-8") as err_fp:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=err_fp)
        try:
            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f"QEMU exited early rc={proc.returncode}: {stderr_log.read_text(errors='ignore')}")
                try:
                    ser_sock = socket.create_connection(("127.0.0.1", ser_port), timeout=1.0)
                    ser_sock.settimeout(0.5)
                    break
                except OSError:
                    time.sleep(0.2)

            buf = ""
            login_seen = False
            t0 = time.monotonic()
            while time.monotonic() - t0 < wait_sec:
                if proc.poll() is not None:
                    raise RuntimeError(f"QEMU exited early rc={proc.returncode}: {stderr_log.read_text(errors='ignore')}")
                if ser_sock:
                    try:
                        chunk = ser_sock.recv(4096)
                        if chunk:
                            buf += chunk.decode("utf-8", errors="ignore")
                    except OSError:
                        pass
                if "login:" in buf.lower():
                    login_seen = True
                    break
                time.sleep(0.3)

            if not login_seen or not ser_sock:
                raise RuntimeError(f"UEFI live boot did not reach login prompt within {wait_sec}s")

            ser_sock.sendall(b"root\n")
            time.sleep(1.5)
            checks = (
                "uname -a\n"
                "grep -E 'overlay|KAIN_LIVE_ROOT' /proc/mounts /proc/cmdline\n"
                "for i in 1 2 3 4 5 6; do test -s /tmp/kain-shell-layout.report && break; sleep 0.5; done\n"
                "cat /tmp/kain-shell-layout.report\n"
                "ps\n"
                "/usr/bin/kain-power --once\n"
                "echo '===LIVE_UEFI_'DONE'==='\n"
            )
            _send_serial_lines(ser_sock, checks)
            deadline = time.time() + 15.0
            done_seen_at = None
            while time.time() < deadline:
                try:
                    chunk = ser_sock.recv(4096)
                    if chunk:
                        buf += chunk.decode("utf-8", errors="ignore")
                        if "===LIVE_UEFI_DONE===" in buf and done_seen_at is None:
                            done_seen_at = time.time()
                        if done_seen_at is not None and "KAIN_SHELL_LAYOUT" in buf:
                            time.sleep(0.5)
                            break
                        if done_seen_at is not None and (time.time() - done_seen_at) > 15.0:
                            break
                    else:
                        time.sleep(0.1)
                except OSError:
                    if done_seen_at is not None and (time.time() - done_seen_at) > 15.0:
                        break
                    time.sleep(0.1)

            _send_hmp(mon_port, f'screendump "{png_path.as_posix()}" -f png')
            time.sleep(1.0)
            _send_hmp(mon_port, "quit")
            proc.wait(timeout=5)

            full_log = serial_log.read_text(errors="ignore") if serial_log.exists() else buf
            if len(buf) > len(full_log):
                full_log = buf
            if "overlay" not in full_log:
                raise RuntimeError("Live UEFI boot did not mount overlayfs RAM root")
            layout_info = _parse_and_check_layout(full_log, xres, yres, png_path)
            return {
                "arch": "x86_64-uefi-live",
                "uefi_fw": str(uefi_fw),
                "media": str(media_path),
                "screenshot": str(png_path),
                "serial_log": str(serial_log),
                "login_seen": login_seen,
                "layout": layout_info,
            }
        finally:
            if ser_sock:
                try:
                    ser_sock.close()
                except Exception:
                    pass
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    proc.kill()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KAIN_OS Phase 0/1 QEMU Test Bench")
    parser.add_argument("--arch", choices=["x86_64", "aarch64", "all"], default="all")
    parser.add_argument("--profile", choices=["stock", "kain-desktop", "kain-phone", "kain-tablet", "kain-tv", "kain-live-uefi"], default="stock")
    parser.add_argument("--iso", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None, help="Write QEMU screenshots and logs to this directory")
    parser.add_argument("--wait", type=int, default=45)
    parser.add_argument("--gui", action="store_true")
    parser.add_argument("--res", type=str, default=None, help="Display resolution WxH (e.g. 1920x1080)")
    parser.add_argument("--verify-matrix", action="store_true", help="Run all 7 QEMU resolution checks and fail on clip/overlap")
    parser.add_argument("--verify-apps", action="store_true", help="Launch native Wayland Settings & Files apps in QEMU and capture screenshots")
    args = parser.parse_args(argv)
    output_dir = args.output_dir.resolve() if args.output_dir else None

    if args.verify_matrix:
        verify_shell_matrix(wait_sec=max(args.wait, 50), output_dir=output_dir)
        return 0
    if args.verify_apps:
        res = verify_wayland_apps(wait_sec=max(args.wait, 45), output_dir=output_dir)
        print(f"[VERIFIED-ON-VM] Wayland Apps: {res}")
        return 0

    xr, yr = None, None
    if args.res:
        parts = args.res.lower().split("x")
        xr, yr = int(parts[0]), int(parts[1])

    if args.profile == "kain-desktop":
        res = boot_kain_desktop(wait_sec=args.wait, gui=args.gui, xres=xr or 1280, yres=yr or 720, output_dir=output_dir)
        print(f"[VERIFIED-ON-VM] kain-desktop: screenshot={res['screenshot']} serial={res['serial_log']} layout={res['layout']}")
        return 0
    if args.profile == "kain-phone":
        res = boot_kain_phone(wait_sec=args.wait, gui=args.gui, xres=xr or 768, yres=yr or 1280, output_dir=output_dir)
        print(f"[VERIFIED-ON-VM] kain-phone: screenshot={res['screenshot']} serial={res['serial_log']} layout={res['layout']}")
        return 0
    if args.profile == "kain-tablet":
        arch = "x86_64" if args.arch == "x86_64" else "aarch64"
        res = boot_kain_tablet(arch=arch, wait_sec=args.wait, gui=args.gui, xres=xr, yres=yr, output_dir=output_dir)
        print(f"[VERIFIED-ON-VM] kain-tablet ({arch}): screenshot={res['screenshot']} serial={res['serial_log']} layout={res['layout']}")
        return 0
    if args.profile == "kain-tv":
        arch = "aarch64" if args.arch == "aarch64" else "x86_64"
        res = boot_kain_tv(arch=arch, wait_sec=args.wait, gui=args.gui, xres=xr or 1920, yres=yr or 1080, output_dir=output_dir)
        print(f"[VERIFIED-ON-VM] kain-tv ({arch}): screenshot={res['screenshot']} serial={res['serial_log']} layout={res['layout']}")
        return 0
    if args.profile == "kain-live-uefi":
        res = boot_kain_live_uefi(wait_sec=max(args.wait, 75), gui=args.gui, xres=xr or 1366, yres=yr or 768, iso_path=args.iso, output_dir=output_dir)
        print(f"[VERIFIED-ON-VM] kain-live-uefi: screenshot={res['screenshot']} serial={res['serial_log']} layout={res['layout']}")
        return 0

    arches = ["x86_64", "aarch64"] if args.arch == "all" else [args.arch]
    for a in arches:
        res = boot_and_capture(a, iso_path=args.iso, wait_sec=args.wait, gui=args.gui)
        print(f"[VERIFIED-ON-VM] {a}: screenshot={res['screenshot']} serial={res['serial_log']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
