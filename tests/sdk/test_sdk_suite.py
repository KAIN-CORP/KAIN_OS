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
import os
import shutil
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "sdk" / "cli"))
sys.path.insert(0, str(ROOT_DIR / "security" / "crypto"))

import kain_sdk
from kain_pkg import KainPackageManager
from kaip_signer import KaipPackageSigner

TEST_SCRATCH = ROOT_DIR / "build" / "test_sdk_scratch"
TEST_REPO = ROOT_DIR / "build" / "test_repo"
TEST_INSTALLS = ROOT_DIR / "build" / "test_installed_apps"

def test_sdk_workflow():
    print("[TEST 1/6] Testing SDK Scaffolding & Packaging...")
    if TEST_SCRATCH.exists():
        shutil.rmtree(TEST_SCRATCH)
    TEST_SCRATCH.mkdir(parents=True, exist_ok=True)

    app_project = TEST_SCRATCH / "DemoApp"
    kain_sdk.cmd_new(str(app_project), "org.kainos.demoapp")
    assert (app_project / "manifest.toml").exists()
    assert (app_project / "qml" / "main.qml").exists()
    print("  ✓ Scaffold created")

    # Build package
    dist_dir = TEST_SCRATCH / "dist"
    kaip_pkg = kain_sdk.cmd_build(app_project, dist_dir)
    assert kaip_pkg.exists()
    assert kaip_pkg.name == "org.kainos.demoapp-1.0.0.kaip"
    print(f"  ✓ Built bundle: {kaip_pkg.name}")

    # Verify signature
    signer = KaipPackageSigner()
    assert signer.verify_bundle(kaip_pkg) == True
    print("  ✓ Cryptographic signature valid")
    return kaip_pkg

def test_repo_workflow(kaip_pkg: Path):
    print("[TEST 2/6] Testing Package Manager & Static Repository...")
    if TEST_REPO.exists():
        shutil.rmtree(TEST_REPO)
    if TEST_INSTALLS.exists():
        shutil.rmtree(TEST_INSTALLS)

    pkg_mgr = KainPackageManager(apps_dir=TEST_INSTALLS, repo_dir=TEST_REPO)
    pkg_mgr.init_repo()
    assert (TEST_REPO / "repository.json").exists()

    # Publish
    pkg_mgr.publish_package(kaip_pkg)
    assert (TEST_REPO / "packages" / kaip_pkg.name).exists()
    print("  ✓ Published to static repository")

    # Search
    results = pkg_mgr.search("demo")
    assert len(results) >= 1
    assert results[0][0] == "org.kainos.demoapp"
    print("  ✓ Search found package")

    # Install
    pkg_mgr.install("org.kainos.demoapp")
    installed_dir = TEST_INSTALLS / "org.kainos.demoapp"
    assert installed_dir.exists()
    assert (installed_dir / "manifest.toml").exists()
    print("  ✓ Verified signature and installed into sandbox")
    return True

def test_build_sample_apps():
    print("[TEST 3/6 - 6/6] Building Core Sample Apps (Clock, Notes, Calculator, Settings)...")
    sample_apps = ["clock", "notes", "calculator", "settings"]
    pkg_mgr = KainPackageManager(apps_dir=TEST_INSTALLS, repo_dir=TEST_REPO)

    for app in sample_apps:
        app_dir = ROOT_DIR / "ui" / "apps" / app
        assert app_dir.exists(), f"App dir {app_dir} does not exist"
        kaip_path = kain_sdk.cmd_build(app_dir, ROOT_DIR / "images" / "packages")
        assert kaip_path.exists()
        pkg_mgr.publish_package(kaip_path)
        print(f"  ✓ Built & Indexed sample app: {kaip_path.name}")
    return True

def main():
    print("====================================================")
    print("  KAIN_OS Phase 5 App SDK & Package Ecosystem Tests")
    print("====================================================")
    kaip = test_sdk_workflow()
    test_repo_workflow(kaip)
    test_build_sample_apps()
    print("====================================================")
    print("  ALL SDK & PACKAGE MANAGER TESTS PASSED — 100%")
    print("====================================================")

if __name__ == "__main__":
    main()
