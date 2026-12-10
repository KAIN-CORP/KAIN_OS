#!/usr/bin/env python3
"""
kaip_signer.py — KAIN_OS Cryptographic App Package (.kaip) Signer & Validator

Implements:
 1. ed25519 keypair generation (Developer / Store keys)
 2. Manifest and archive content SHA-256 tree computation
 3. Cryptographic ed25519 signature generation
 4. Mandatory pre-install signature verification
"""

import sys
import os
import json
import zipfile
import hashlib
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization

_REPO_KEY_DIR = Path(__file__).resolve().parent / "keys"
if os.name == "nt":
    KEY_DIR = _REPO_KEY_DIR
elif os.geteuid() == 0:
    KEY_DIR = Path("/etc/kain/keys")
else:
    KEY_DIR = _REPO_KEY_DIR
try:
    KEY_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    KEY_DIR = Path.home() / ".kain" / "keys"
    KEY_DIR.mkdir(parents=True, exist_ok=True)
DEV_PRIV_KEY_FILE = KEY_DIR / "developer_ed25519.pem"
DEV_PUB_KEY_FILE = KEY_DIR / "developer_ed25519_pub.pem"

class KaipPackageSigner:
    def __init__(self, key_dir=KEY_DIR):
        self.key_dir = Path(key_dir)
        self.key_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_keys()

    def _ensure_keys(self):
        if not DEV_PRIV_KEY_FILE.exists():
            private_key = ed25519.Ed25519PrivateKey.generate()
            public_key = private_key.public_key()
            
            with open(DEV_PRIV_KEY_FILE, "wb") as f:
                f.write(private_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))
            with open(DEV_PUB_KEY_FILE, "wb") as f:
                f.write(public_key.public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo
                ))
            print(f"[KAIP_SIGNER] Generated new Ed25519 keypair in {self.key_dir}")

    def sign_bundle(self, bundle_zip_path: Path, output_signed_path: Path = None):
        if not output_signed_path:
            output_signed_path = bundle_zip_path
            
        with open(DEV_PRIV_KEY_FILE, "rb") as f:
            private_key = serialization.load_pem_private_key(f.read(), password=None)

        # Hash all archive items except SIGNATURE
        hasher = hashlib.sha256()
        with zipfile.ZipFile(bundle_zip_path, "r") as zin:
            for item in sorted(zin.namelist()):
                if item in ["SIGNATURE.ed25519", "META-INF/SIGNATURE.ed25519"]:
                    continue
                hasher.update(item.encode("utf-8"))
                hasher.update(zin.read(item))

        digest = hasher.digest()
        sig = private_key.sign(digest)

        # Write signature to new bundle
        temp_out = bundle_zip_path.with_suffix(".tmp.zip")
        with zipfile.ZipFile(bundle_zip_path, "r") as zin, zipfile.ZipFile(temp_out, "w") as zout:
            for item in zin.infolist():
                if item.filename not in ["SIGNATURE.ed25519", "META-INF/SIGNATURE.ed25519"]:
                    zout.writestr(item, zin.read(item.filename))
            zout.writestr("SIGNATURE.ed25519", sig)

        if temp_out.exists():
            if output_signed_path.exists():
                output_signed_path.unlink()
            temp_out.rename(output_signed_path)

        print(f"[KAIP_SIGNER] ✓ Signed package: {output_signed_path.name} (Ed25519: {sig.hex()[:16]}...)")
        return sig.hex()

    def verify_bundle(self, bundle_zip_path: Path) -> bool:
        if not bundle_zip_path.exists():
            print(f"[KAIP_SIGNER] Error: Bundle {bundle_zip_path} does not exist.")
            return False

        with open(DEV_PUB_KEY_FILE, "rb") as f:
            public_key = serialization.load_pem_public_key(f.read())

        with zipfile.ZipFile(bundle_zip_path, "r") as zin:
            if "SIGNATURE.ed25519" not in zin.namelist():
                print(f"[KAIP_SIGNER] ✗ Verification FAILED: No SIGNATURE.ed25519 found in {bundle_zip_path.name}")
                return False
            sig = zin.read("SIGNATURE.ed25519")

            hasher = hashlib.sha256()
            for item in sorted(zin.namelist()):
                if item == "SIGNATURE.ed25519":
                    continue
                hasher.update(item.encode("utf-8"))
                hasher.update(zin.read(item))
            digest = hasher.digest()

        try:
            public_key.verify(sig, digest)
            print(f"[KAIP_SIGNER] ✓ Verification SUCCESS: Valid Ed25519 signature for {bundle_zip_path.name}")
            return True
        except Exception as e:
            print(f"[KAIP_SIGNER] ✗ Verification FAILED: Invalid signature for {bundle_zip_path.name}: {e}")
            return False

def main():
    signer = KaipPackageSigner()
    if len(sys.argv) < 3:
        print("Usage: kaip_signer.py <sign|verify> <bundle.kaip>")
        sys.exit(1)
        
    cmd = sys.argv[1]
    pkg = Path(sys.argv[2])
    if cmd == "sign":
        signer.sign_bundle(pkg)
    elif cmd == "verify":
        ok = signer.verify_bundle(pkg)
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
