#!/usr/bin/env python3
"""
kain_time_machine.py — KAIN Time Machine for settings/apps (local snapshots).

Snapshots files/directories with SHA-256 manifests before updates; rollback
restores the snapshot after first backing up the current state. Local files
only in this implementation; encrypted/cloud snapshot backends are NOT wired
(see docs/INCOMPLETE.md). VERIFIED-ON-VM for logic/tests.

Apache-2.0 | KAIN CORP (original code)
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path
from typing import Optional


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class TimeMachine:
    def __init__(self, store: Optional[Path] = None):
        self.store = Path(store or (Path(__file__).resolve().parents[2] / "services" / "backup" / "kain_snapshots"))
        self.store.mkdir(parents=True, exist_ok=True)

    def _manifest(self, snap_dir: Path, files: list[Path]) -> dict:
        entries = []
        for f in files:
            rel = str(f.relative_to(snap_dir)) if f.is_relative_to(snap_dir) else f.name  # type: ignore[attr-defined]
            entries.append({"rel": rel, "sha256": _sha256(f), "bytes": f.stat().st_size})
        return {"created_at": time.time(), "files": entries}

    def snapshot(self, source: Path, label: str = "snapshot") -> dict:
        source = Path(source)
        if not source.exists():
            raise FileNotFoundError(str(source))
        stamp = time.strftime("%Y%m%d_%H%M%S")
        snap_id = f"{label}_{stamp}"
        snap_dir = self.store / snap_id
        snap_dir.mkdir(parents=True, exist_ok=True)
        collected: list[Path] = []
        if source.is_dir():
            shutil.copytree(source, snap_dir / source.name)
            collected = [p for p in (snap_dir / source.name).rglob("*") if p.is_file()]
            manifest = self._manifest(snap_dir / source.name, collected)
            manifest["source_kind"] = "dir"; manifest["source_name"] = source.name
        else:
            shutil.copy2(source, snap_dir / source.name)
            manifest = self._manifest(snap_dir, [snap_dir / source.name])
            manifest["source_kind"] = "file"; manifest["source_name"] = source.name
        manifest["id"] = snap_id; manifest["label"] = label
        (snap_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest

    def list_snapshots(self) -> list[dict]:
        out = []
        for d in sorted(self.store.iterdir()):
            mfile = d / "manifest.json"
            if mfile.exists():
                try:
                    out.append(json.loads(mfile.read_text(encoding="utf-8")))
                except Exception:
                    pass
        return out

    def verify(self, snap_id: str) -> bool:
        snap_dir = self.store / snap_id
        mfile = snap_dir / "manifest.json"
        if not mfile.exists():
            return False
        manifest = json.loads(mfile.read_text(encoding="utf-8"))
        base = snap_dir / manifest["source_name"] if manifest.get("source_kind") == "dir" else snap_dir
        for entry in manifest["files"]:
            p = base / entry["rel"] if manifest.get("source_kind") == "dir" else snap_dir / entry["rel"]
            if not p.exists() or _sha256(p) != entry["sha256"]:
                return False
        return True

    def rollback(self, snap_id: str, dest: Path) -> Path:
        if not self.verify(snap_id):
            raise ValueError(f"snapshot {snap_id} failed verification")
        snap_dir = self.store / snap_id
        manifest = json.loads((snap_dir / "manifest.json").read_text(encoding="utf-8"))
        dest = Path(dest)
        # safety backup of current state first
        if dest.exists():
            self.snapshot(dest, label=f"pre_rollback_{snap_id}")
        if manifest.get("source_kind") == "dir":
            src = snap_dir / manifest["source_name"]
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(src, dest)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(snap_dir / manifest["source_name"], dest)
        return dest
