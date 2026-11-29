#!/usr/bin/env python3
"""
build_apk.py — Builds & Signs KAIN_OS_Launcher.apk using Android SDK Build-Tools + JDK 17
Apache-2.0 | KAIN CORP
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJ_DIR = Path(__file__).resolve().parent
ROOT_DIR = PROJ_DIR.parents[1]
APP_MAIN = PROJ_DIR / "app" / "src" / "main"
BUILD_DIR = PROJ_DIR / "build_out"
DIST_APK = ROOT_DIR / "dist" / "KAIN_OS_Launcher.apk"
REL_APK = PROJ_DIR / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"


def find_jdk() -> Path:
    for base in [Path("C:/Program Files/Eclipse Adoptium"), Path("C:/Program Files/Java")]:
        if base.exists():
            dirs = sorted(base.iterdir(), reverse=True)
            for d in dirs:
                if (d / "bin" / "javac.exe").exists():
                    return d
    raise RuntimeError("JDK 17 not found")


def find_sdk() -> Path:
    sdk = Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk"
    if (sdk / "platforms" / "android-34" / "android.jar").exists():
        return sdk
    raise RuntimeError(f"Android SDK android-34 not found at {sdk}")


def main():
    jdk = find_jdk()
    os.environ["JAVA_HOME"] = str(jdk)
    os.environ["PATH"] = f"{jdk / 'bin'};" + os.environ.get("PATH", "")
    sdk = find_sdk()
    bt = sdk / "build-tools" / "34.0.0"
    android_jar = sdk / "platforms" / "android-34" / "android.jar"

    javac = jdk / "bin" / "javac.exe"
    keytool = jdk / "bin" / "keytool.exe"
    aapt2 = bt / "aapt2.exe"
    d8 = bt / "d8.bat"
    zipalign = bt / "zipalign.exe"
    apksigner = bt / "apksigner.bat"

    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    (BUILD_DIR / "classes").mkdir(parents=True)
    (BUILD_DIR / "dex").mkdir(parents=True)

    # 1. Compile res/ (icon) & link manifest + assets into base APK
    res_zip = BUILD_DIR / "res.zip"
    subprocess.run(
        [str(aapt2), "compile", "--dir", str(APP_MAIN / "res"), "-o", str(res_zip)],
        check=True,
    )

    unaligned = BUILD_DIR / "unaligned.apk"
    subprocess.run(
        [
            str(aapt2), "link",
            "-I", str(android_jar),
            "--manifest", str(APP_MAIN / "AndroidManifest.xml"),
            "-A", str(APP_MAIN / "assets"),
            "-R", str(res_zip),
            "-o", str(unaligned),
        ],
        check=True,
    )

    # 2. Compile Java source
    java_src = APP_MAIN / "java" / "com" / "kaincorp" / "launcher" / "MainActivity.java"
    subprocess.run(
        [
            str(javac),
            "--release", "11",
            "-classpath", str(android_jar),
            "-d", str(BUILD_DIR / "classes"),
            str(java_src),
        ],
        check=True,
    )

    # 3. Dex classes with d8
    class_files = [str(p) for p in (BUILD_DIR / "classes").rglob("*.class")]
    subprocess.run(
        [
            str(d8),
            "--min-api", "26",
            "--lib", str(android_jar),
            "--output", str(BUILD_DIR / "dex"),
            *class_files,
        ],
        check=True,
    )

    # 4. Add classes.dex into APK zip
    import zipfile
    with zipfile.ZipFile(unaligned, "a", zipfile.ZIP_DEFLATED) as zf:
        zf.write(BUILD_DIR / "dex" / "classes.dex", "classes.dex")

    # 5. Zipalign
    aligned = BUILD_DIR / "aligned.apk"
    subprocess.run([str(zipalign), "-f", "4", str(unaligned), str(aligned)], check=True)

    # 6. Generate keystore if missing & Sign APK
    keystore = PROJ_DIR / "kain_release.jks"
    if not keystore.exists():
        subprocess.run(
            [
                str(keytool), "-genkeypair", "-v",
                "-keystore", str(keystore),
                "-alias", "kainos",
                "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
                "-storepass", "kainos123", "-keypass", "kainos123",
                "-dname", "CN=KAIN CORP, OU=KAIN_OS, O=KAIN, L=Global, C=US",
            ],
            check=True,
        )

    REL_APK.parent.mkdir(parents=True, exist_ok=True)
    DIST_APK.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            str(apksigner), "sign",
            "--ks", str(keystore),
            "--ks-key-alias", "kainos",
            "--ks-pass", "pass:kainos123",
            "--key-pass", "pass:kainos123",
            "--out", str(REL_APK),
            str(aligned),
        ],
        check=True,
    )
    shutil.copy2(REL_APK, DIST_APK)
    print(f"[APK_OK] Built and signed: {DIST_APK} ({DIST_APK.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
