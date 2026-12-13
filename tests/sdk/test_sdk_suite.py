#!/usr/bin/env python3
"""
test_sdk_suite.py — KAIN_OS Phase 5 SDK & Package Manager Test Suite

Validates:
 1. Project scaffolding (`kain-sdk new`)
 2. Bundle packaging (`kain-sdk build` -> `.kaip`)
 3. Cryptographic signing & verification (`kain-sdk sign` & `verify`)
 4. Static repository creation & publishing (`kain-pkg publish`)
 5. Package search and installation flow (`kain-pkg search` & `install`)
 6. End-to-end build of all 4 sample apps (Clock, Notes, Calculator, Settings)
"""

import sys
import hashlib
import json
import zipfile
from pathlib import Path
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "sdk" / "cli"))
sys.path.insert(0, str(ROOT_DIR / "security" / "crypto"))

import kain_sdk
from kain_pkg import KainPackageManager
from kaip_signer import KaipPackageSigner

def _build_demo_package(work_dir: Path) -> Path:
    app_project = work_dir / "DemoApp"
    kain_sdk.cmd_new(str(app_project), "org.kainos.demoapp")
    assert (app_project / "manifest.toml").exists()
    assert (app_project / "qml" / "main.qml").exists()
    dist_dir = work_dir / "dist"
    kaip_pkg = kain_sdk.cmd_build(app_project, dist_dir)
    assert kaip_pkg.exists()
    assert kaip_pkg.name == "org.kainos.demoapp-1.0.0.kaip"
    signer = KaipPackageSigner()
    assert signer.verify_bundle(kaip_pkg) == True
    return kaip_pkg

@pytest.fixture
def kaip_pkg(tmp_path: Path) -> Path:
    """Build an isolated signed package for SDK and repository tests."""
    return _build_demo_package(tmp_path / "sdk")

def test_sdk_workflow(kaip_pkg: Path):
    assert kaip_pkg.exists()
    assert KaipPackageSigner().verify_bundle(kaip_pkg)

def _repo_workflow(kaip_pkg: Path, test_repo: Path, test_installs: Path):
    pkg_mgr = KainPackageManager(apps_dir=test_installs, repo_dir=test_repo)
    pkg_mgr.init_repo()
    assert (test_repo / "repository.json").exists()

    # Publish
    pkg_mgr.publish_package(kaip_pkg)
    assert (test_repo / "packages" / kaip_pkg.name).exists()
    print("  ✓ Published to static repository")

    # Search
    results = pkg_mgr.search("demo")
    assert len(results) >= 1
    assert results[0][0] == "org.kainos.demoapp"
    print("  ✓ Search found package")

    # Install
    pkg_mgr.install("org.kainos.demoapp")
    installed_dir = test_installs / "org.kainos.demoapp"
    assert installed_dir.exists()
    assert (installed_dir / "manifest.toml").exists()
    print("  ✓ Verified signature and installed into sandbox")

def test_repo_workflow(kaip_pkg: Path, tmp_path: Path):
    _repo_workflow(kaip_pkg, tmp_path / "repo", tmp_path / "installed")

def test_install_rejects_zip_traversal_without_replacing_existing_app(kaip_pkg: Path, tmp_path: Path):
    repo = tmp_path / "repo"
    installed = tmp_path / "installed"
    manager = KainPackageManager(apps_dir=installed, repo_dir=repo)
    manager.init_repo()
    manager.publish_package(kaip_pkg)
    target = manager.install("org.kainos.demoapp")
    sentinel = target / "keep.txt"
    sentinel.write_text("existing version", encoding="utf-8")

    malicious = tmp_path / "malicious.kaip"
    with zipfile.ZipFile(malicious, "w") as archive:
        archive.writestr("manifest.toml", 'id = "org.kainos.demoapp"\nname = "Demo"\nversion = "1.0.0"')
        archive.writestr("../../outside.txt", "must not escape")
    KaipPackageSigner().sign_bundle(malicious)

    package_dest = repo / "packages" / kaip_pkg.name
    package_dest.write_bytes(malicious.read_bytes())
    index_path = repo / "repository.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["packages"]["org.kainos.demoapp"].update({
        "sha256": hashlib.sha256(package_dest.read_bytes()).hexdigest(),
        "size_bytes": package_dest.stat().st_size,
    })
    index_path.write_text(json.dumps(index), encoding="utf-8")

    with pytest.raises(ValueError, match="Unsafe package entry"):
        manager.install("org.kainos.demoapp")
    assert sentinel.read_text(encoding="utf-8") == "existing version"
    assert not (tmp_path / "outside.txt").exists()

def test_install_rejects_tampered_repository_bytes(kaip_pkg: Path, tmp_path: Path):
    repo = tmp_path / "repo"
    manager = KainPackageManager(apps_dir=tmp_path / "installed", repo_dir=repo)
    manager.init_repo()
    manager.publish_package(kaip_pkg)
    package = repo / "packages" / kaip_pkg.name
    package.write_bytes(package.read_bytes() + b"tampered")
    with pytest.raises(ValueError, match="hash mismatch"):
        manager.install("org.kainos.demoapp")
    assert manager.list_installed() == []

def test_verification_only_manager_does_not_create_a_trust_key(tmp_path: Path):
    missing_keys = tmp_path / "missing-keys"
    signer = KaipPackageSigner(key_dir=missing_keys, create_keys=False)
    manager = KainPackageManager(
        apps_dir=tmp_path / "installed", repo_dir=tmp_path / "repo", signer=signer
    )
    assert not signer.private_key_file.exists()
    assert not signer.public_key_file.exists()
    assert manager.list_installed() == []

def test_external_repository_rejects_plain_http(tmp_path: Path):
    manager = KainPackageManager(
        apps_dir=tmp_path / "installed", repo_dir=tmp_path / "repo",
        repo_url="http://repo.example.invalid/",
    )
    with pytest.raises(ValueError, match="HTTPS"):
        manager._load_index()

def _build_sample_apps(test_repo: Path, test_installs: Path, package_dir: Path):
    print("[TEST 3/6 - 6/6] Building Core Sample Apps (Clock, Notes, Calculator, Settings)...")
    sample_apps = ["clock", "notes", "calculator", "settings"]
    pkg_mgr = KainPackageManager(apps_dir=test_installs, repo_dir=test_repo)
    pkg_mgr.init_repo()

    for app in sample_apps:
        app_dir = ROOT_DIR / "ui" / "apps" / app
        assert app_dir.exists(), f"App dir {app_dir} does not exist"
        kaip_path = kain_sdk.cmd_build(app_dir, package_dir)
        assert kaip_path.exists()
        pkg_mgr.publish_package(kaip_path)
        print(f"  ✓ Built & Indexed sample app: {kaip_path.name}")
def test_build_sample_apps(tmp_path: Path):
    _build_sample_apps(tmp_path / "repo", tmp_path / "installed", tmp_path / "packages")

def main():
    print("====================================================")
    print("  KAIN_OS Phase 5 App SDK & Package Ecosystem Tests")
    print("====================================================")
    import tempfile
    with tempfile.TemporaryDirectory(prefix="kain-sdk-tests-") as td:
        work = Path(td)
        kaip = _build_demo_package(work / "sdk")
        _repo_workflow(kaip, work / "repo", work / "installed")
        _build_sample_apps(work / "sample_repo", work / "sample_installed", work / "packages")
    print("====================================================")
    print("  ALL SDK & PACKAGE MANAGER TESTS PASSED — 100%")
    print("====================================================")

if __name__ == "__main__":
    main()
