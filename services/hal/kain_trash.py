#!/usr/bin/env python3
"""
kain_trash.py — Real trash (Recycle Bin) with restore.

Windows: files go to the real Recycle Bin through the Shell/VisualBasic APIs,
so they show up in Explorer's Recycle Bin, survive a reboot, and can be
restored to their original location. Linux: FreeDesktop.org trash spec.

Apache-2.0 | KAIN CORP
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

IS_WIN = sys.platform == "win32"


class TrashError(RuntimeError):
    pass


def _ps_quote(path: str) -> str:
    return "'" + str(path).replace("'", "''") + "'"


def send_to_trash(path: str) -> dict:
    src = Path(path)
    if not src.exists():
        raise TrashError(f"Not found: {path}")
    if not IS_WIN:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "Trash"
        (root / "info").mkdir(parents=True, exist_ok=True)
        (root / "files").mkdir(parents=True, exist_ok=True)
        dest = root / "files" / src.name
        n = 1
        while dest.exists():
            dest = root / "files" / f"{src.name}.{n}"
            n += 1
        shutil.move(str(src), str(dest))
        (root / "info" / f"{dest.name}.trashinfo").write_text(
            f"[Trash Info]\nPath={src.resolve()}\nDeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n", encoding="utf-8"
        )
        return {"trashed": str(src), "restore_path": str(src.resolve())}
    script = (
        "Add-Type -AssemblyName Microsoft.VisualBasic; "
        f"$p = {_ps_quote(src)}; "
        "if (Test-Path -LiteralPath $p -PathType Container) { "
        f"[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($p, 'OnlyErrorDialogs', 'SendToRecycleBin') }} else {{ "
        f"[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($p, 'OnlyErrorDialogs', 'SendToRecycleBin') }}; 'OK'"
    )
    proc = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True, timeout=30, encoding="utf-8", errors="replace")
    if "OK" not in proc.stdout:
        raise TrashError((proc.stderr or proc.stdout or "Recycle Bin refused the file").strip()[:300])
    return {"trashed": str(src), "restore_path": str(src.resolve())}


def _shell_items():
    import win32com.client

    shell = win32com.client.Dispatch("Shell.Application")
    bin_ns = shell.Namespace(10)
    if bin_ns is None:
        raise TrashError("Recycle Bin is unavailable")
    return shell, bin_ns


def _original_path(item) -> str:
    """The bin item's own `.Path` is its physical $Recycle.Bin location; the real
    original location is the DeletedFrom folder joined with the original file name."""
    from_folder = str(item.ExtendedProperty("System.Recycle.DeletedFrom") or "")
    file_name = str(item.ExtendedProperty("System.FileName") or item.Name)
    return os.path.join(from_folder, file_name) if from_folder else file_name


def _same(a: str, b: str) -> bool:
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def list_trash() -> list[dict]:
    if not IS_WIN:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "Trash"
        out = []
        for info in (root / "info").glob("*.trashinfo"):
            meta = dict(line.split("=", 1) for line in info.read_text(encoding="utf-8").splitlines() if "=" in line)
            target = root / "files" / info.name[:-10]
            out.append({"name": target.name, "original_path": meta.get("Path"), "deleted": meta.get("DeletionDate"),
                        "size": target.stat().st_size if target.exists() else 0, "is_dir": target.is_dir() if target.exists() else False})
        return out
    _, bin_ns = _shell_items()
    items = []
    for item in bin_ns.Items():
        try:
            deleted_when = item.ExtendedProperty("System.Recycle.DateDeleted")
            try:
                size = int(item.ExtendedProperty("System.Size") or 0)
            except Exception:
                size = 0
            original = _original_path(item)
            items.append({
                "name": str(item.Name), "original_path": original, "folder": os.path.dirname(original),
                "deleted": deleted_when.isoformat() if hasattr(deleted_when, "isoformat") else str(deleted_when or ""),
                "size": size, "is_dir": bool(item.IsFolder),
                "restore_path": original,
            })
        except Exception:
            continue
    return items


def _find(bin_ns, original_path: str):
    for item in bin_ns.Items():
        if _same(_original_path(item), original_path):
            return item
    return None


def restore(original_path: str) -> dict:
    if not IS_WIN:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "Trash"
        for info in (root / "info").glob("*.trashinfo"):
            meta = dict(line.split("=", 1) for line in info.read_text(encoding="utf-8").splitlines() if "=" in line)
            if meta.get("Path") == original_path:
                target = root / "files" / info.name[:-10]
                dest = Path(original_path)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(target), str(dest))
                info.unlink()
                return {"restored": original_path}
        raise TrashError(f"No trashed item matches {original_path}")
    _, bin_ns = _shell_items()
    item = _find(bin_ns, original_path)
    if item is None:
        raise TrashError(f"No trashed item matches {original_path}")
    item.InvokeVerb("estore")
    for _ in range(100):
        if Path(original_path).exists():
            return {"restored": original_path}
        time.sleep(0.05)
    raise TrashError("Windows did not restore the item (the original folder may be gone)")


def delete_permanently(original_path: str) -> dict:
    if not IS_WIN:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "Trash"
        for info in (root / "info").glob("*.trashinfo"):
            meta = dict(line.split("=", 1) for line in info.read_text(encoding="utf-8").splitlines() if "=" in line)
            if meta.get("Path") == original_path:
                target = root / "files" / info.name[:-10]
                shutil.rmtree(target) if target.is_dir() else target.unlink()
                info.unlink()
                return {"deleted": original_path}
        raise TrashError(f"No trashed item matches {original_path}")
    _, bin_ns = _shell_items()
    item = _find(bin_ns, original_path)
    if item is None:
        raise TrashError(f"No trashed item matches {original_path}")
    item.InvokeVerb("edelete")
    return {"deleted": original_path}


def empty() -> dict:
    if not IS_WIN:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "Trash"
        for sub in ("files", "info"):
            for p in (root / sub).glob("*"):
                shutil.rmtree(p) if p.is_dir() else p.unlink()
        return {"emptied": True}
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"], capture_output=True, timeout=60)
    return {"emptied": True}
