#!/usr/bin/env python3
"""
kain_sdk.py — KAIN_OS Application SDK CLI (Python/Cross-Platform)

Commands:
  kain-sdk new <name>            Create new app project with manifest.toml & main.qml
  kain-sdk build [<dir>]         Package app directory into signed .kaip bundle
  kain-sdk sign <app.kaip>       Sign package using Ed25519 platform/developer key
  kain-sdk verify <app.kaip>     Verify cryptographic signature & tamper resistance
  kain-sdk info <app.kaip>       Inspect manifest, declared capabilities & metadata
  kain-sdk run <app.kaip>        Execute app in KAIN_OS sandbox/compositor
"""

import sys
import os
import zipfile
import hashlib
import json
import argparse
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "security" / "crypto"))
from kaip_signer import KaipPackageSigner

def cmd_new(name: str, app_id: str = None):
    slug = name.lower().replace(" ", "_").replace("-", "_")
    app_id = app_id or f"org.kainos.{slug}"
    project_dir = Path(name)
    if project_dir.exists():
        print(f"Error: Directory '{name}' already exists.")
        sys.exit(1)

    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "assets").mkdir(exist_ok=True)
    (project_dir / "qml").mkdir(exist_ok=True)

    manifest_content = f"""# KAIN_OS App Manifest
[app]
id = "{app_id}"
name = "{name}"
version = "1.0.0"
entry = "qml/main.qml"
author = "KAIN Developer"
description = "{name} application built for KAIN_OS."
category = "utility"
targets = ["watch", "phone", "tablet", "desktop", "tv"]

[capabilities]
required = ["storage"]
optional = ["network", "notifications"]
"""
    (project_dir / "manifest.toml").write_text(manifest_content, encoding="utf-8")

    qml_content = f"""// {name} — KAIN_OS Application
import QtQuick 2.15
import QtQuick.Controls 2.15
import "../components"

ApplicationWindow {{
    id: root
    visible: true
    title: "{name}"
    width: 480
    height: 720
    color: "#0C1018"

    Rectangle {{
        anchors.centerIn: parent
        width: 320
        height: 200
        radius: 16
        color: "#161C2A"
        border.color: "#2D3750"

        Text {{
            anchors.centerIn: parent
            text: "{name}\\nRunning on KAIN_OS"
            color: "#F5F8FF"
            font.pixelSize: 20
            horizontalAlignment: Text.AlignHCenter
        }}
    }}
}}
"""
    (project_dir / "qml" / "main.qml").write_text(qml_content, encoding="utf-8")
    print(f"✓ Created new KAIN_OS project '{name}' ({app_id})")

def cmd_build(source_dir: Path, output_dir: Path = None):
    source_dir = Path(source_dir)
    manifest_file = source_dir / "manifest.toml"
    if not manifest_file.exists():
        print(f"Error: No manifest.toml found in {source_dir}")
        sys.exit(1)

    # Simple TOML parser for ID and Version
    manifest_text = manifest_file.read_text(encoding="utf-8")
    app_id = "org.kainos.app"
    version = "1.0.0"
    for line in manifest_text.splitlines():
        if line.strip().startswith("id ="):
            app_id = line.split("=")[1].strip().strip('"').strip("'")
        elif line.strip().startswith("version ="):
            version = line.split("=")[1].strip().strip('"').strip("'")

    output_dir = output_dir or (source_dir / "dist")
    output_dir.mkdir(parents=True, exist_ok=True)
    kaip_path = output_dir / f"{app_id}-{version}.kaip"

    with zipfile.ZipFile(kaip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(source_dir):
            if "dist" in root or ".git" in root:
                continue
            for file in files:
                full_path = Path(root) / file
                rel_path = full_path.relative_to(source_dir)
                zf.write(full_path, arcname=str(rel_path).replace("\\", "/"))

    print(f"✓ Built package: {kaip_path.name} ({kaip_path.stat().st_size} bytes)")
    
    # Auto-sign bundle with developer key
    signer = KaipPackageSigner()
    signer.sign_bundle(kaip_path)
    return kaip_path

def cmd_info(kaip_path: Path):
    with zipfile.ZipFile(kaip_path, "r") as zf:
        manifest_data = zf.read("manifest.toml").decode("utf-8")
        has_sig = "SIGNATURE.ed25519" in zf.namelist()
        print("========================================")
        print(f"  KAIN App Package: {kaip_path.name}")
        print("========================================")
        print(f"Signature Present: {'✓ YES (Ed25519)' if has_sig else '✗ NO'}")
        print("\n--- manifest.toml ---")
        print(manifest_data)

def main():
    parser = argparse.ArgumentParser(description="KAIN_OS SDK CLI")
    subparsers = parser.add_subparsers(dest="command")

    # new
    p_new = subparsers.add_parser("new", help="Create new app")
    p_new.add_argument("name", help="App name")
    p_new.add_argument("--id", help="Reverse domain ID (optional)")

    # build
    p_build = subparsers.add_parser("build", help="Build .kaip package")
    p_build.add_argument("dir", nargs="?", default=".", help="Project directory")
    p_build.add_argument("--output", help="Output directory")

    # sign
    p_sign = subparsers.add_parser("sign", help="Sign package")
    p_sign.add_argument("package", help="Path to .kaip")

    # verify
    p_verify = subparsers.add_parser("verify", help="Verify signature")
    p_verify.add_argument("package", help="Path to .kaip")

    # info
    p_info = subparsers.add_parser("info", help="Package metadata")
    p_info.add_argument("package", help="Path to .kaip")

    args = parser.parse_args()
    if args.command == "new":
        cmd_new(args.name, args.id)
    elif args.command == "build":
        cmd_build(Path(args.dir), Path(args.output) if args.output else None)
    elif args.command == "sign":
        KaipPackageSigner().sign_bundle(Path(args.package))
    elif args.command == "verify":
        ok = KaipPackageSigner().verify_bundle(Path(args.package))
        sys.exit(0 if ok else 1)
    elif args.command == "info":
        cmd_info(Path(args.package))
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
