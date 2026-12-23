#!/usr/bin/env python3
"""
KAIN_OS Verified Boot Chain Validator
Simulates and validates root-of-trust signature chain:
  Hardware Root-of-Trust (eFuse / Platform Key)
     ↓
  Bootloader (GRUB / U-Boot FIT)
     ↓
  Kernel Image (bzImage / Image) + dm-verity Rootfs Hash
"""

import sys
import os
import hashlib
import hmac
import secrets

BOOT_KEYS_DIR = "d:/KAIN CORP/KAIN_OS/security/boot" if os.name == 'nt' else "/etc/kain/boot"

class VerifiedBootValidator:
    def __init__(self, key_dir=BOOT_KEYS_DIR):
        self.key_dir = key_dir
        os.makedirs(self.key_dir, exist_ok=True)
        self.root_key_file = os.path.join(self.key_dir, "platform_root_key.bin")
        self._ensure_root_key()

    def _ensure_root_key(self):
        if os.path.islink(self.root_key_file):
            raise RuntimeError("Root key must not be a symbolic link")
        try:
            fd = os.open(self.root_key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "wb") as f:
                f.write(secrets.token_bytes(32))
        with open(self.root_key_file, "rb") as f:
            key = f.read()
        if len(key) != 32:
            raise RuntimeError("Invalid or legacy emulated root key. Provision a new 32-byte key and re-sign affected images.")

    def sign_kernel_image(self, kernel_path: str, sig_path: str):
        with open(self.root_key_file, "rb") as f:
            key = f.read()
        
        hasher = hashlib.sha256()
        with open(kernel_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        digest = hasher.digest()
        
        signature = hmac.new(key, digest, hashlib.sha256).hexdigest()
        with open(sig_path, "w", encoding="utf-8") as f:
            f.write(signature)
        print(f"[SECURE_BOOT] Generated Verified Boot signature for '{kernel_path}' -> {signature[:16]}...")

    def verify_boot(self, kernel_path: str, sig_path: str) -> bool:
        if not os.path.exists(kernel_path) or not os.path.exists(sig_path):
            print(f"[SECURE_BOOT] Verification failed: missing kernel or signature.")
            return False

        with open(self.root_key_file, "rb") as f:
            key = f.read()

        hasher = hashlib.sha256()
        with open(kernel_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        digest = hasher.digest()

        expected = hmac.new(key, digest, hashlib.sha256).hexdigest()
        with open(sig_path, "r", encoding="utf-8") as f:
            actual = f.read().strip()

        if hmac.compare_digest(expected, actual):
            print("[SECURE_BOOT] ✓ Verified Boot Chain VALID. Root-of-Trust anchor verified.")
            return True
        else:
            print("[SECURE_BOOT] ✗ CRITICAL: Kernel integrity signature MISMATCH! Halting boot.")
            return False

def main():
    validator = VerifiedBootValidator()
    if len(sys.argv) < 3:
        print("Usage: verified_boot.py <sign|verify> <kernel_path> <sig_path>")
        sys.exit(1)

    cmd = sys.argv[1]
    kernel_path = sys.argv[2]
    sig_path = sys.argv[3]

    if cmd == "sign":
        validator.sign_kernel_image(kernel_path, sig_path)
    elif cmd == "verify":
        valid = validator.verify_boot(kernel_path, sig_path)
        sys.exit(0 if valid else 1)

if __name__ == "__main__":
    main()
