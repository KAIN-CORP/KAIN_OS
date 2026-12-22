"""Exercise the SD partition layout under virt. This skips SPL and the board DTB."""
import argparse
import hashlib
from pathlib import Path

import qemu_bench as q


def verify(folder, board):
    phone = board == "pinephone-1.2"
    profile = "phone" if phone else "tablet"
    width, height = (720, 1440) if phone else (800, 1280)
    img = folder / (board + ".img")
    with img.open("rb") as stream:
        mbr = stream.read(512)
        disk_id = int.from_bytes(mbr[440:444], "little")
        if mbr[510:] != b"\x55\xaa" or int.from_bytes(mbr[470:474], "little") != 147456:
            raise ValueError("Expected root partition at sector 147456")
        stream.seek(8196)
        if stream.read(8) != b"eGON.BT0":
            raise ValueError("Missing Allwinner SPL")
        stream.seek(8388608)
        boot = stream.read(67108864)
        root = f"root=PARTUUID={disk_id:08x}-02"
        if root.encode() not in boot or b"init=/sbin/kain-pine" not in boot:
            raise ValueError("Boot configuration disagrees with MBR")
        kernel = q.ROOT_DIR / "images/kain-phone/Image"
        expected = (folder / "SHA256SUMS").read_text().splitlines()
        stream.seek(0)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if f"{digest}  {img.name}" not in expected:
            raise ValueError("Disk checksum mismatch")
        print(board, digest, flush=True)
    result = q.boot_kain_phone(
        rootfs_path=img, kernel_path=kernel, wait_sec=120,
        xres=width, yres=height, verify_login=False, require_password_prompt=True,
        root_device=root.removeprefix("root="),
        kernel_extra=f"rootwait init=/sbin/kain-pine KAIN_PROFILE={profile}",
        output_dir=q.ROOT_DIR / "evidence/home" / board,
    )
    log = Path(result["serial_log"]).read_text(errors="replace")
    if ("vda1 vda2" not in log or "Run /sbin/kain-pine" not in log
            or "Mounted root (ext4 filesystem) on device 254:2" not in log
            or not result["login_seen"]):
        raise RuntimeError("Guest did not confirm partition discovery, mobile init and login")
    print("Serial login requests a password. Inspect", result["screenshot"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("board", choices=["pinephone-1.2", "pinetab", "pinetab-early-adopter"])
    args = parser.parse_args()
    verify(args.folder.resolve(), args.board)

