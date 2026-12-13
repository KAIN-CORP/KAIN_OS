#!/usr/bin/env python3
"""KAIN_OS package and static repository manager.

Packages are verified against an already trusted Ed25519 public key before any
installation state is changed. Repository metadata and package archives are
treated as untrusted input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import tomllib
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "security" / "crypto"))
from kaip_signer import KaipPackageSigner

_HOST_DATA = Path.home() / "AppData" / "Local" / "KAIN_OS" if os.name == "nt" else Path("/var/lib/kain")
DEFAULT_APPS_DIR = Path(os.environ.get("KAIN_APPS_DIR", str(_HOST_DATA / "apps" if os.name == "nt" else "/data/apps")))
DEFAULT_REPO_DIR = Path(os.environ.get("KAIN_REPO_DIR", str(_HOST_DATA / "repository")))
DEFAULT_TRUSTED_KEY = Path(os.environ.get("KAIN_REPO_KEY", "/etc/kain/keys/developer_ed25519_pub.pem"))
APP_ID_RE = re.compile(r"^[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+$")
MAX_PACKAGE_BYTES = 1024 * 1024 * 1024
MAX_FILES = 20_000


def _safe_app_id(value: str) -> str:
    if not isinstance(value, str) or not APP_ID_RE.fullmatch(value):
        raise ValueError(f"Invalid app ID: {value!r}")
    return value


def _read_manifest(data: bytes | str) -> dict:
    parsed = tomllib.loads(data.decode("utf-8") if isinstance(data, bytes) else data)
    app = parsed.get("app", parsed)
    if not isinstance(app, dict):
        raise ValueError("Package manifest must contain an [app] table")
    return app


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_member(info: zipfile.ZipInfo) -> PurePosixPath:
    name = info.filename
    path = PurePosixPath(name)
    mode = info.external_attr >> 16
    if (not name or "\\" in name or path.is_absolute()
            or any(part in ("", ".", "..") for part in path.parts)
            or (len(name) >= 2 and name[1] == ":")
            or stat.S_ISLNK(mode)):
        raise ValueError(f"Unsafe package entry: {name!r}")
    return path


def _extract_verified(package: Path, target: Path) -> None:
    """Extract regular files only, with archive and expansion limits."""
    with zipfile.ZipFile(package) as archive:
        infos = archive.infolist()
        if len(infos) > MAX_FILES:
            raise ValueError("Package contains too many files")
        total = 0
        seen: set[str] = set()
        for info in infos:
            path = _safe_member(info)
            if info.filename in seen:
                raise ValueError(f"Duplicate package entry: {info.filename}")
            seen.add(info.filename)
            total += info.file_size
            if total > MAX_PACKAGE_BYTES:
                raise ValueError("Package expands beyond the supported size limit")
            if info.flag_bits & 0x1:
                raise ValueError("Encrypted package entries are not supported")

        if "manifest.toml" not in seen:
            raise ValueError("Package is missing manifest.toml")

        target.mkdir(parents=True, exist_ok=False)
        for info in infos:
            relative = _safe_member(info)
            out = target.joinpath(*relative.parts)
            if info.is_dir():
                out.mkdir(parents=True, exist_ok=True)
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, out.open("xb") as destination:
                shutil.copyfileobj(source, destination)
            mode = info.external_attr >> 16
            if mode & 0o111:
                out.chmod(0o755)
            else:
                out.chmod(0o644)


class KainPackageManager:
    def __init__(self, apps_dir=DEFAULT_APPS_DIR, repo_dir=DEFAULT_REPO_DIR,
                 trusted_key=None, signer=None, repo_url=None):
        self.apps_dir = Path(apps_dir)
        self.repo_dir = Path(repo_dir)
        # Verification must never mint a new identity/key as a side effect.
        self.signer = signer or KaipPackageSigner(create_keys=False)
        self.trusted_key = Path(trusted_key) if trusted_key else self.signer.public_key_file
        self.repo_url = repo_url.rstrip("/") + "/" if repo_url else None
        self.apps_dir.mkdir(parents=True, exist_ok=True)

    @property
    def index_path(self) -> Path:
        return self.repo_dir / "repository.json"

    def _load_index(self) -> dict:
        if self.repo_url:
            if urllib.parse.urlparse(self.repo_url).scheme != "https":
                raise ValueError("External repositories must use HTTPS")
            index_url = urllib.parse.urljoin(self.repo_url, "repository.json")
            with urllib.request.urlopen(index_url, timeout=20) as response:
                if urllib.parse.urlparse(response.geturl()).scheme != "https":
                    raise ValueError("Repository redirected to a non-HTTPS URL")
                raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise ValueError("Repository index exceeds 8 MiB")
            data = json.loads(raw.decode("utf-8"))
        elif not self.index_path.is_file():
            raise FileNotFoundError(f"Repository index not found: {self.index_path}")
        else:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("packages"), dict):
            raise ValueError("Malformed repository index")
        return data

    def init_repo(self):
        self.repo_dir.mkdir(parents=True, exist_ok=True)
        (self.repo_dir / "packages").mkdir(exist_ok=True)
        if not self.index_path.exists():
            self.index_path.write_text(json.dumps({
                "name": "KAIN_OS Package Repository", "version": "1.0.0",
                "packages": {}
            }, indent=2) + "\n", encoding="utf-8")

    def publish_package(self, kaip_path: Path):
        kaip_path = Path(kaip_path)
        if not kaip_path.is_file():
            raise FileNotFoundError(f"Package not found: {kaip_path}")
        if not self.signer.verify_bundle(kaip_path, self.trusted_key):
            raise ValueError(f"Cannot publish package not signed by the trusted key: {kaip_path}")
        with zipfile.ZipFile(kaip_path) as archive:
            manifest = _read_manifest(archive.read("manifest.toml"))
        app_id = _safe_app_id(manifest.get("id"))
        version = manifest.get("version")
        name = manifest.get("name")
        if not isinstance(version, str) or not version or not isinstance(name, str) or not name:
            raise ValueError("Package manifest requires a name and version")

        self.init_repo()
        filename = f"{app_id}-{version}.kaip"
        destination = self.repo_dir / "packages" / filename
        if destination.resolve().parent != (self.repo_dir / "packages").resolve():
            raise ValueError("Invalid package filename")
        temp = destination.with_name(destination.name + ".tmp")
        shutil.copyfile(kaip_path, temp)
        os.replace(temp, destination)
        info = {
            "name": name, "version": version, "filename": filename,
            "sha256": _sha256_file(destination),
            "size_bytes": destination.stat().st_size,
        }
        index = self._load_index()
        index["packages"][app_id] = info
        index_temp = self.index_path.with_suffix(".json.tmp")
        index_temp.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
        os.replace(index_temp, self.index_path)
        return app_id

    def search(self, query: str = ""):
        index = self._load_index()
        q = query.casefold()
        return [(app_id, info) for app_id, info in index["packages"].items()
                if isinstance(info, dict) and (q in app_id.casefold()
                or q in str(info.get("name", "")).casefold())]

    def _obtain_package(self, app_id: str, info: dict) -> Path:
        filename = info.get("filename")
        if (not isinstance(filename, str) or Path(filename).name != filename
                or "/" in filename or "\\" in filename or filename in (".", "..")):
            raise ValueError("Invalid repository package filename")
        local = self.repo_dir / "packages" / filename
        if local.is_file():
            package = local
        else:
            base = info.get("url") or self.repo_url or self._load_index().get("url")
            if not isinstance(base, str) or urllib.parse.urlparse(base).scheme != "https":
                raise ValueError("External package URL must use HTTPS")
            url = urllib.parse.urljoin(base.rstrip("/") + "/", "packages/" + urllib.parse.quote(filename))
            fd, temp_name = tempfile.mkstemp(prefix="kain-download-", suffix=".kaip")
            os.close(fd)
            package = Path(temp_name)
            try:
                with urllib.request.urlopen(url, timeout=30) as response, package.open("wb") as out:
                    if urllib.parse.urlparse(response.geturl()).scheme != "https":
                        raise ValueError("Package download redirected to a non-HTTPS URL")
                    length = response.headers.get("Content-Length")
                    if length and int(length) > MAX_PACKAGE_BYTES:
                        raise ValueError("Package exceeds the supported download size")
                    copied = 0
                    while chunk := response.read(1024 * 1024):
                        copied += len(chunk)
                        if copied > MAX_PACKAGE_BYTES:
                            raise ValueError("Package exceeds the supported download size")
                        out.write(chunk)
            except Exception:
                package.unlink(missing_ok=True)
                raise
        if package.stat().st_size > MAX_PACKAGE_BYTES:
            if package != local:
                package.unlink(missing_ok=True)
            raise ValueError("Package exceeds the supported download size")
        expected = info.get("sha256")
        actual = _sha256_file(package)
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected) or actual.lower() != expected.lower():
            if package != local:
                package.unlink(missing_ok=True)
            raise ValueError("Repository package hash mismatch")
        return package

    def install(self, app_id: str):
        app_id = _safe_app_id(app_id)
        index = self._load_index()
        info = index["packages"].get(app_id)
        if not isinstance(info, dict):
            raise KeyError(f"Package {app_id!r} not found in repository")
        package = self._obtain_package(app_id, info)
        temporary_download = package.parent == Path(tempfile.gettempdir()) and package.name.startswith("kain-download-")
        try:
            return self.install_file(package, app_id, str(info.get("version")))
        finally:
            if temporary_download:
                package.unlink(missing_ok=True)

    def install_file(self, package: Path, expected_app_id=None, expected_version=None):
        package = Path(package)
        if not self.signer.verify_bundle(package, self.trusted_key):
            raise PermissionError(f"Package signature is not trusted: {package}")
        with zipfile.ZipFile(package) as archive:
            manifest = _read_manifest(archive.read("manifest.toml"))
        app_id = _safe_app_id(manifest.get("id"))
        version = manifest.get("version")
        if expected_app_id and app_id != expected_app_id:
            raise ValueError("Manifest app ID does not match repository entry")
        if expected_version is not None and str(version) != str(expected_version):
            raise ValueError("Manifest version does not match repository entry")

        target = self.apps_dir / app_id
        if target.is_symlink():
            raise ValueError("Refusing to replace an app directory symlink")
        stage = self.apps_dir / f".{app_id}.installing-{os.getpid()}"
        backup = self.apps_dir / f".{app_id}.backup-{os.getpid()}"
        for stale in (stage, backup):
            if stale.exists():
                shutil.rmtree(stale)
        try:
            _extract_verified(package, stage)
            staged_manifest = _read_manifest((stage / "manifest.toml").read_text(encoding="utf-8"))
            if _safe_app_id(staged_manifest.get("id")) != app_id:
                raise ValueError("Extracted manifest app ID mismatch")
            moved_old = False
            try:
                if target.exists():
                    os.replace(target, backup)
                    moved_old = True
                os.replace(stage, target)
            except Exception:
                if moved_old and backup.exists() and not target.exists():
                    os.replace(backup, target)
                raise
            if backup.exists():
                shutil.rmtree(backup)
            return target
        finally:
            if stage.exists():
                shutil.rmtree(stage, ignore_errors=True)

    def uninstall(self, app_id: str):
        app_id = _safe_app_id(app_id)
        target = self.apps_dir / app_id
        if target.exists():
            resolved = target.resolve()
            if resolved.parent != self.apps_dir.resolve():
                raise ValueError("Refusing to remove a path outside the app directory")
            shutil.rmtree(target)
        return True

    def list_installed(self):
        installed = []
        for folder in sorted(self.apps_dir.iterdir()):
            manifest_path = folder / "manifest.toml"
            if folder.is_dir() and manifest_path.is_file():
                installed.append(folder.name)
        return installed


def main():
    parser = argparse.ArgumentParser(description="KAIN_OS trusted .kaip package manager")
    parser.add_argument("--apps-dir", type=Path, default=DEFAULT_APPS_DIR)
    parser.add_argument("--repo-dir", type=Path, default=DEFAULT_REPO_DIR)
    parser.add_argument("--trusted-key", type=Path, default=DEFAULT_TRUSTED_KEY)
    parser.add_argument("--repo-url", help="HTTPS repository root URL (contains repository.json and packages/)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-repo")
    publish = sub.add_parser("publish")
    publish.add_argument("package", type=Path)
    search = sub.add_parser("search")
    search.add_argument("query", nargs="?", default="")
    install = sub.add_parser("install")
    install.add_argument("app_id")
    uninstall = sub.add_parser("uninstall")
    uninstall.add_argument("app_id")
    sub.add_parser("list")
    args = parser.parse_args()
    manager = KainPackageManager(args.apps_dir, args.repo_dir, args.trusted_key, repo_url=args.repo_url)
    if args.cmd == "init-repo":
        manager.init_repo()
    elif args.cmd == "publish":
        manager.publish_package(args.package)
    elif args.cmd == "search":
        for app_id, info in manager.search(args.query):
            print(f"{info.get('name', app_id)} ({app_id}) {info.get('version', '?')}")
    elif args.cmd == "install":
        print(manager.install(args.app_id))
    elif args.cmd == "uninstall":
        manager.uninstall(args.app_id)
    elif args.cmd == "list":
        for app_id in manager.list_installed():
            print(app_id)


if __name__ == "__main__":
    main()
