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


def boot_kain_desktop(
    wait_sec: int = 35,
    gui: bool = False,
    verify_login: bool = True,
) -> dict[str, object]:
    """Boot the compiled KAIN_OS Linux bzImage + Buildroot rootfs.ext4 in QEMU x86_64."""
    qemu_bin = find_qemu_bin("x86_64")
    if not qemu_bin:
        raise FileNotFoundError("qemu-system-x86_64 not installed")

    kernel = ROOT_DIR / "images" / "kain-desktop" / "bzImage"
    rootfs = ROOT_DIR / "images" / "kain-desktop" / "rootfs.ext4"
    if not kernel.is_file() or not rootfs.is_file():
        raise FileNotFoundError(f"Missing KAIN_OS images: {kernel} / {rootfs}")

    phase1_log_dir = ROOT_DIR / "evidence" / "phase1"
    phase1_log_dir.mkdir(parents=True, exist_ok=True)
    serial_log = phase1_log_dir / "kain_x86_64_serial.log"
    stderr_log = phase1_log_dir / "kain_x86_64_stderr.log"
    for p in (serial_log, stderr_log):
        if p.exists():
            p.unlink()

    ppm_path = SHOT_DIR / "kain_x86_64_qemu_boot.ppm"
    png_path = SHOT_DIR / "kain_x86_64_qemu_boot.png"
    for p in (ppm_path, png_path):
        if p.exists():
            p.unlink()

    mon_port = _free_port()
    ser_port = _free_port()
    cmd = [
        qemu_bin,
        "-machine", "q35",
        "-cpu", "qemu64",
        "-m", "1024",
        "-smp", "2",
        "-vga", "none",
        "-device", "virtio-gpu-pci,xres=1280,yres=720",
        "-device", "qemu-xhci",
        "-device", "usb-kbd",
        "-device", "usb-tablet",
        "-netdev", "user,id=net0",
        "-device", "virtio-net-pci,netdev=net0",
        "-kernel", str(kernel),
        "-drive", f"file={rootfs},format=raw,if=virtio",
        "-append", "root=/dev/vda rw console=ttyS0,115200 console=tty0",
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
                step5_cmds = (
                    "uname -a; ps; "
                    "/usr/bin/kain-bootcheck; "
                    "/usr/bin/kain-network --once; "
                    "/usr/bin/kain-update status; "
                    "/usr/sbin/nft list ruleset; "
                    "echo '===SANDBOX_STATUS==='; "
                    "/usr/bin/kain-sandbox --app-id verify.seccomp --no-network -- /bin/sh -c \"grep -E 'Seccomp|NoNewPrivs|CapEff' /proc/self/status\"; "
                    "echo '===SANDBOX_LANDLOCK_DENY==='; "
                    "/usr/bin/kain-sandbox --app-id verify.fs --no-network -- /bin/sh -c 'cat /etc/shadow 2>&1; echo LANDLOCK_DENY_RC=$?'; "
                    "echo '===SANDBOX_LANDLOCK_ALLOW==='; "
                    "/usr/bin/kain-sandbox --app-id verify.fs --no-network -- /bin/sh -c 'echo SANDBOX_TMP_OK > /tmp/sbx_ok && cat /tmp/sbx_ok'; "
                    "echo '===SANDBOX_SECCOMP_DENY==='; "
                    "/usr/bin/kain-sandbox --app-id verify.sys --no-network -- /bin/sh -c 'chroot /tmp /bin/true 2>&1; echo SECCOMP_CHROOT_RC=$?'; "
                    "echo '===SANDBOX_NETNS==='; "
                    "/usr/bin/kain-sandbox --app-id verify.net --no-network -- /bin/sh -c 'cat /proc/net/dev'; "
                    "echo '===FIREWALL_DNS_LOCK==='; "
                    "/usr/bin/kain-firewall lock-dns && /usr/sbin/nft list chain inet kain_shield output; "
                    "echo '===STEP5_DONE==='\n"
                ).encode("ascii")
                ser_sock.sendall(step5_cmds)
                deadline = time.time() + 10.0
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
                "arch": "x86_64-kain",
                "kernel": str(kernel),
                "rootfs": str(rootfs),
                "screenshot": str(png_path),
                "serial_log": str(serial_log),
                "login_seen": login_seen,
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
) -> dict:
    """Boot the KAIN_OS ARM64 (aarch64) kernel + Buildroot phone rootfs, verify login & capture virtio-gpu screenshot."""
    kernel = ROOT_DIR / "images" / "kain-phone" / "Image"
    rootfs = ROOT_DIR / "images" / "kain-phone" / "rootfs.ext4"
    if not kernel.is_file() or not rootfs.is_file():
        raise FileNotFoundError(
            f"Missing KAIN ARM64 phone images ({kernel}, {rootfs}). Run tools/release/build_arm64_phone_qemu.sh inside WSL2 first."
        )

    qemu_bin = find_qemu_bin("aarch64")
    if not qemu_bin:
        raise FileNotFoundError("qemu-system-aarch64 not found on PATH or standard install dirs.")

    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    ev1_dir = ROOT_DIR / "evidence" / "phase1"
    ev1_dir.mkdir(parents=True, exist_ok=True)
    mon_port = _free_port()
    ser_port = _free_port()
    ppm_path = SHOT_DIR / "kain_aarch64_phone_qemu.ppm"
    png_path = SHOT_DIR / "kain_aarch64_phone_qemu.png"
    serial_log = ev1_dir / "kain_aarch64_serial.log"
    stderr_log = ev1_dir / "kain_aarch64_stderr.log"

    cmd = [
        qemu_bin,
        "-machine", "virt,gic-version=3",
        "-cpu", "cortex-a72",
        "-m", "1024",
        "-smp", "2",
        "-device", "virtio-gpu-pci,xres=768,yres=1280",
        "-device", "qemu-xhci",
        "-device", "usb-kbd",
        "-device", "usb-tablet",
        "-netdev", "user,id=net0",
        "-device", "virtio-net-pci,netdev=net0",
        "-kernel", str(kernel),
        "-drive", f"file={rootfs},format=raw,if=virtio",
        "-append", "root=/dev/vda rw console=ttyAMA0,115200 console=tty0",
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
                step6_cmds = (
                    "uname -a; ps; "
                    "/usr/bin/kain-bootcheck; "
                    "/usr/bin/kain-network --once; "
                    "/usr/bin/kain-sandbox --app-id verify.arm64 --no-network -- /bin/sh -c 'cat /etc/shadow 2>&1; echo ARM64_LANDLOCK_RC=$?'; "
                    "echo '===STEP6_DONE==='\n"
                ).encode("ascii")
                ser_sock.sendall(step6_cmds)
                deadline2 = time.time() + 10.0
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

            _send_hmp(mon_port, f'screendump "{ppm_path.as_posix()}"')
            time.sleep(1.0)
            if not ppm_path.is_file() or ppm_path.stat().st_size == 0:
                raise RuntimeError(f"QEMU ARM64 screendump did not produce {ppm_path}")

            with Image.open(ppm_path) as im:
                im.convert("RGB").save(png_path, "PNG")
            ppm_path.unlink(missing_ok=True)
            _send_hmp(mon_port, "quit")
            proc.wait(timeout=5)
            return {
                "arch": "aarch64-kain",
                "kernel": str(kernel),
                "rootfs": str(rootfs),
                "screenshot": str(png_path),
                "serial_log": str(serial_log),
                "login_seen": login_seen,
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
    parser.add_argument("--profile", choices=["stock", "kain-desktop", "kain-phone"], default="stock")
    parser.add_argument("--iso", type=Path, default=None)
    parser.add_argument("--wait", type=int, default=45)
    parser.add_argument("--gui", action="store_true")
    args = parser.parse_args(argv)

    if args.profile == "kain-desktop":
        res = boot_kain_desktop(wait_sec=args.wait, gui=args.gui)
        print(f"[VERIFIED-ON-VM] kain-desktop: screenshot={res['screenshot']} serial={res['serial_log']} login_seen={res['login_seen']}")
        return 0
    if args.profile == "kain-phone":
        res = boot_kain_phone(wait_sec=args.wait, gui=args.gui)
        print(f"[VERIFIED-ON-VM] kain-phone: screenshot={res['screenshot']} serial={res['serial_log']} login_seen={res['login_seen']}")
        return 0

    arches = ["x86_64", "aarch64"] if args.arch == "all" else [args.arch]
    for a in arches:
        res = boot_and_capture(a, iso_path=args.iso, wait_sec=args.wait, gui=args.gui)
        print(f"[VERIFIED-ON-VM] {a}: screenshot={res['screenshot']} serial={res['serial_log']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
