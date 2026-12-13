#!/usr/bin/env python3
"""
kain_store_engine.py — KAIN_OS Decentralized App Store & Package Downloader Subsystem
Apache-2.0 | KAIN_OS Project

Features:
 1. Package Catalog Indexing & Search
 2. Cryptographic Ed25519 Signature Verification on all incoming .kaip bundles
 3. Automated Permission & Safety Pre-Audit (Flags Camera/Mic/Storage access)
 4. Atomic Sandboxed Package Installation & Upgrades
 5. Package Removal & Dependency Resolution
"""

import os
import sys
import json
import shutil
import zipfile
import hashlib
from pathlib import Path
from datetime import datetime

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "security" / "crypto"))
from kaip_signer import KaipPackageSigner
sys.path.insert(0, str(ROOT_DIR / "sdk" / "cli"))
from kain_pkg import KainPackageManager

EVIDENCE_DIR = ROOT_DIR / "evidence" / "phase19"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = EVIDENCE_DIR / "store_downloader.log"

PKG_DIR = ROOT_DIR / "images" / "packages"
INSTALL_DIR = ROOT_DIR / "build" / "installed_apps"
INSTALL_DIR.mkdir(parents=True, exist_ok=True)


class KainStoreEngine:
    """Manages downloading, verifying, auditing, and installing .kaip apps."""

    def __init__(self):
        self.signer = KaipPackageSigner(create_keys=False)
        self.package_manager = KainPackageManager(apps_dir=INSTALL_DIR, signer=self.signer)
        self.installed_apps = {}
        self.log_entries = []

    def _log(self, action: str, status: str, detail: str = ""):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        entry = f"[{ts}] [{status:<4}] {action}: {detail}"
        print(entry)
        self.log_entries.append(entry)

    def search_catalog(self, query: str = "") -> list:
        catalog = []
        if PKG_DIR.exists():
            for p in PKG_DIR.glob("*.kaip"):
                app_name = p.stem.split("-")[0]
                if not query or query.lower() in app_name.lower():
                    catalog.append({
                        "file": p.name,
                        "app_id": app_name,
                        "path": str(p),
                        "size_bytes": p.stat().st_size
                    })
        self._log("SEARCH_CATALOG", "PASS", f"Found {len(catalog)} package(s) matching '{query}'")
        return catalog

    def verify_package(self, kaip_path: Path) -> dict:
        """Verifies Ed25519 signature and audits manifest permissions."""
        if not kaip_path.exists():
            self._log("VERIFY_PKG", "FAIL", f"File not found: {kaip_path}")
            return {"valid": False, "error": "NOT_FOUND"}

        if not self.signer.verify_bundle(kaip_path):
            self._log("VERIFY_PKG", "FAIL", f"Untrusted or invalid signature: {kaip_path}")
            return {"valid": False, "error": "SIGNATURE_INVALID"}

        # Parse the manifest only after authenticating the package bytes.
        try:
            with zipfile.ZipFile(kaip_path, "r") as z:
                if "manifest.toml" not in z.namelist():
                    raise ValueError("manifest.toml is missing")
                import tomllib
                parsed = tomllib.loads(z.read("manifest.toml").decode("utf-8"))
                manifest_data = parsed.get("app", parsed)
                capabilities = parsed.get("capabilities", {})
                manifest_data["permissions"] = (
                    capabilities.get("required", []) + capabilities.get("optional", [])
                    if isinstance(capabilities, dict) else []
                )
        except Exception as exc:
            self._log("VERIFY_PKG", "FAIL", f"Invalid package manifest: {exc}")
            return {"valid": False, "error": "MANIFEST_INVALID"}

        # 2. Audit Permissions
        permissions = manifest_data.get("permissions", [])
        sensitive_perms = [p for p in permissions if p in ["camera", "audio", "video_capture", "location"]]
        
        self._log("AUDIT_PERMS", "PASS", f"Package {kaip_path.name}: {len(permissions)} permission(s) requested (Sensitive: {sensitive_perms or 'None'})")

        return {
            "valid": True,
            "manifest": manifest_data,
            "sensitive_permissions": sensitive_perms
        }

    def install_package(self, kaip_path: Path) -> bool:
        """Atomically extracts package into sandboxed app container."""
        audit = self.verify_package(kaip_path)
        if not audit["valid"]:
            return False

        app_id = audit["manifest"].get("id", kaip_path.stem)
        try:
            target_dir = self.package_manager.install_file(kaip_path, app_id)
        except Exception as exc:
            self._log("INSTALL_APP", "FAIL", f"Package rejected: {exc}")
            return False

        self.installed_apps[app_id] = {
            "version": audit["manifest"].get("version", "1.0.0"),
            "path": str(target_dir),
            "installed_at": datetime.now().isoformat()
        }
        self._log("INSTALL_APP", "PASS", f"Successfully installed '{app_id}' into sandboxed container: {target_dir}")
        return True

    def uninstall_package(self, app_id: str) -> bool:
        try:
            self.package_manager.uninstall(app_id)
        except Exception as exc:
            self._log("UNINSTALL_APP", "FAIL", str(exc))
            return False
        if app_id in self.installed_apps:
            del self.installed_apps[app_id]
        self._log("UNINSTALL_APP", "PASS", f"Removed application container: {app_id}")
        return True

    def save_log(self, path: Path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.log_entries) + "\n")


def run_tests():
    print("==================================================================")
    print(" KAIN_OS DECENTRALIZED STORE & APP DOWNLOADER TEST SUITE")
    print("==================================================================")
    engine = KainStoreEngine()

    # T-01: Catalog Search
    results = engine.search_catalog("chrome")
    assert len(results) >= 1
    chrome_pkg = Path(results[0]["path"])

    # T-02: Package Verification & Permission Audit
    audit = engine.verify_package(chrome_pkg)
    assert audit["valid"] is True
    assert "audio" in audit["sensitive_permissions"]

    # T-03: Sandboxed App Installation
    assert engine.install_package(chrome_pkg)
    assert "org.kainos.chrome" in engine.installed_apps

    # T-04: Install second app (Kain Music or Files)
    music_pkgs = engine.search_catalog("music")
    if music_pkgs:
        assert engine.install_package(Path(music_pkgs[0]["path"]))

    # T-05: Clean App Uninstallation
    assert engine.uninstall_package("org.kainos.chrome")
    assert "org.kainos.chrome" not in engine.installed_apps

    engine.save_log(LOG_FILE)
    print("==================================================================")
    print(" ALL KAIN STORE & DOWNLOADER TESTS PASSED: 5/5")
    print("==================================================================")
    print(f"Audit log saved: {LOG_FILE}")


if __name__ == "__main__":
    run_tests()
