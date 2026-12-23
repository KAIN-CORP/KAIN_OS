"""Boot a checked laptop IMG and ISO read-only with OVMF. No password is sent."""
import argparse
import hashlib
from pathlib import Path

import qemu_bench


def verify(directory: Path, evidence: Path) -> None:
    manifest = (directory / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    for extension in ("img", "iso"):
        media = directory / f"kain-os-x86_64-live.{extension}"
        if media.is_symlink() or not media.is_file():
            raise ValueError(f"Expected regular file {media.name}")
        with media.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if f"{checksum}  {media.name}" not in manifest:
            raise ValueError(f"Checksum mismatch for {media.name}")
        print(media.name, checksum, flush=True)
        result = qemu_bench.boot_kain_live_uefi(
            iso_path=media, wait_sec=180, output_dir=evidence,
            require_password_prompt=True,
        )
        if not Path(result["screenshot"]).is_file():
            raise RuntimeError("Missing screen capture")
        print("Overlay mounted and password requested. Inspect", result["screenshot"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    verify(args.directory.resolve(), args.evidence.resolve())
