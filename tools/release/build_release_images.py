#!/usr/bin/env python3
"""Package only boot images that exist and have been built for real targets.

The release directory previously received one-megabyte text markers named as
bootable Pi and PinePhone images. Never synthesize disk images: copy verified
build outputs, fail closed when a requested target is unavailable, then sign
the exact checksum manifest.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
RELEASE_DIR = ROOT_DIR / "images" / "release"
RELEASE_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT_DIR / "security" / "crypto"))
from kaip_signer import KaipPackageSigner  # noqa: E402

RELEASE_TARGETS = (
    (ROOT_DIR / "images" / "kain-desktop" / "kain-os-x86_64-live.iso", "kain_os_v0.1.0_x86_64_live.iso"),
    (ROOT_DIR / "images" / "kain-desktop" / "kain-os-x86_64-live.img", "kain_os_v0.1.0_x86_64_live.img"),
)

# These legacy names were generated as 1 MiB text markers by the old builder.
# Remove only the known marker payloads; preserve anything that is not one.
LEGACY_MARKERS = {
    "kain_os_v0.1.0_rpi4.img": b"KAIN_OS_RPI4_BCM2711_AARCH64_FLASHABLE_IMG_V0.1.0\x00",
    "kain_os_v0.1.0_rpi5.img": b"KAIN_OS_RPI5_BCM2712_AARCH64_FLASHABLE_IMG_V0.1.0\x00",
    "kain_os_v0.1.0_pinephone.img": b"KAIN_OS_PINEPHONE_A64_AARCH64_MOBILE_IMG_V0.1.0\x00",
}


def _copy_real_images() -> list[Path]:
    outputs = []
    for source, filename in RELEASE_TARGETS:
        if not source.is_file() or source.stat().st_size < 50_000_000:
            raise FileNotFoundError(
                f"Refusing to package a missing or implausibly small OS image: {source}. "
                "Build and boot-test the target image first."
            )
        destination = RELEASE_DIR / filename
        shutil.copyfile(source, destination)
        outputs.append(destination)

    for filename, known_header in LEGACY_MARKERS.items():
        stale = RELEASE_DIR / filename
        if stale.exists():
            with stale.open("rb") as fp:
                header = fp.read(len(known_header))
            if header != known_header:
                raise RuntimeError(
                    f"Refusing to replace unrecognized release artifact {stale}; inspect it manually."
                )
            stale.unlink()
    return outputs


def _write_manifest(images: list[Path]) -> bytes:
    lines = []
    for image in images:
        hasher = hashlib.sha256()
        with image.open("rb") as fp:
            while chunk := fp.read(1024 * 1024):
                hasher.update(chunk)
        digest = hasher.hexdigest()
        lines.append(f"{digest}  {image.name}")
        print(f"[RELEASE] {image.name}: {image.stat().st_size:,} bytes sha256={digest}")
    manifest = ("\n".join(lines) + "\n").encode("utf-8")
    (RELEASE_DIR / "SHA256SUMS").write_bytes(manifest)
    return manifest


def build_release_images() -> None:
    print("=== KAIN_OS Release Image Packager ===")
    print("Only built x86_64 artifacts are included; unbuilt ARM targets are omitted.")
    images = _copy_real_images()
    manifest = _write_manifest(images)

    signer = KaipPackageSigner()
    private_key_path = signer.key_dir / "developer_ed25519.pem"
    public_key_path = signer.key_dir / "developer_ed25519_pub.pem"
    if not private_key_path.is_file() or not public_key_path.is_file():
        raise FileNotFoundError("Release signing keypair is incomplete; generate/provision the keypair first.")

    from cryptography.hazmat.primitives import serialization

    private_key = serialization.load_pem_private_key(private_key_path.read_bytes(), password=None)
    (RELEASE_DIR / "SHA256SUMS.sig").write_bytes(private_key.sign(manifest))
    shutil.copyfile(public_key_path, RELEASE_DIR / "developer_ed25519_pub.pem")
    verify_guide = """# Verify KAIN_OS Images

These files are built x86_64 images. ARM device images are not part of this release.

## Check file hashes

```bash
sha256sum -c SHA256SUMS
```

## Verify the manifest signature

The Ed25519 public key is included as `developer_ed25519_pub.pem`. For authenticity, compare its fingerprint through a separately trusted channel.

```python
from cryptography.hazmat.primitives import serialization
pub = serialization.load_pem_public_key(open('developer_ed25519_pub.pem', 'rb').read())
pub.verify(open('SHA256SUMS.sig', 'rb').read(), open('SHA256SUMS', 'rb').read())
print('Manifest signature valid')
```
"""
    (RELEASE_DIR / "VERIFY.md").write_text(verify_guide, encoding="utf-8")
    print("[RELEASE] Checksum manifest signed; public key copied beside it.")


if __name__ == "__main__":
    build_release_images()
