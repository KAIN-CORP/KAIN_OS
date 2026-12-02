#!/usr/bin/env python3
"""
kain_omniviewer.py — KAIN OmniViewer (Fusion of WPS Office + VLC + VS Code)
Apache-2.0 | KAIN CORP

Universal File Viewer, Editor, Office Suite, Media Player & Binary Inspector:
  - Code / Text (VS Code mode): Line numbers, syntax highlighting, Find, Save, Run
  - Office (WPS mode): .docx / .xlsx / .csv / .pdf / .md
  - Media (VLC mode): .wav (winsound), .mp3/.mp4/.webm (Edge HTML5 / MCI), Images (.png/.jpg/.webp)
  - Archive / Hex: .zip/.apk/.kaip file listing + 16-byte Hex/ASCII inspector
"""

from __future__ import annotations

import argparse
import csv
import io
import os
import re
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox
import wave
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from PIL import Image, ImageTk

try:
    import winsound
except ImportError:
    winsound = None

CODE_EXTS = {
    ".py", ".c", ".cpp", ".h", ".rs", ".java", ".kt", ".js", ".ts",
    ".html", ".css", ".json", ".toml", ".yaml", ".yml", ".md", ".txt",
    ".sh", ".bat", ".ps1", ".sql", ".xml", ".ini", ".log", ".cfg",
}
IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".ico"}
AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".flac", ".m4a"}
VIDEO_EXTS = {".mp4", ".webm", ".mkv", ".avi", ".mov"}
ARCHIVE_EXTS = {".zip", ".apk", ".kaip", ".kmod", ".jar"}


def detect_file_mode(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in IMG_EXTS:
        return "IMAGE"
    if ext in AUDIO_EXTS or ext in VIDEO_EXTS:
        return "MEDIA"
    if ext in (".docx", ".xlsx", ".csv", ".pdf"):
        return "OFFICE"
    if ext in ARCHIVE_EXTS:
        return "ARCHIVE"
    if ext in CODE_EXTS:
        return "CODE"
    # Fallback: check if UTF-8 text or binary
    try:
        chunk = path.read_bytes()[:1024]
        if b"\x00" not in chunk:
            chunk.decode("utf-8")
            return "CODE"
    except Exception:
        pass
    return "HEX"


def extract_docx_text(path: Path) -> str:
    with zipfile.ZipFile(path, "r") as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paras = []
    for p in root.iter():
        if p.tag.endswith("}p"):
            texts = [t.text for t in p.iter() if t.tag.endswith("}t") and t.text]
            if texts:
                paras.append("".join(texts))
    return "\n\n".join(paras)


def extract_xlsx_preview(path: Path) -> str:
    with zipfile.ZipFile(path, "r") as zf:
        shared = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sroot.iter():
                if si.tag.endswith("}t") and si.text:
                    shared.append(si.text)
        sheet_names = sorted(n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
        if not sheet_names:
            return "(Empty XLSX workbook)"
        s_xml = ET.fromstring(zf.read(sheet_names[0]))
        rows_out = []
        for row in s_xml.iter():
            if row.tag.endswith("}row"):
                cells = []
                for c in row:
                    if c.tag.endswith("}c"):
                        t = c.attrib.get("t", "")
                        v_el = next((ch for ch in c if ch.tag.endswith("}v")), None)
                        val = v_el.text if v_el is not None and v_el.text else ""
                        if t == "s" and val.isdigit() and int(val) < len(shared):
                            val = shared[int(val)]
                        cells.append(val)
                if cells:
                    rows_out.append(" | ".join(cells))
        return "\n".join(rows_out)


def format_hex_dump(data: bytes, limit: int = 4096) -> str:
    lines = []
    chunk = data[:limit]
    for off in range(0, len(chunk), 16):
        row = chunk[off:off + 16]
        hex_part = " ".join(f"{b:02X}" for b in row)
        asc_part = "".join(chr(b) if 32 <= b < 127 else "." for b in row)
        lines.append(f"{off:08X}  {hex_part:<47}  |{asc_part}|")
    if len(data) > limit:
        lines.append(f"... ({len(data) - limit} more bytes)")
    return "\n".join(lines)


class KainOmniViewerApp:
    """Standalone or child-window OmniViewer (WPS + VLC + VS Code fusion)."""

    def __init__(self, root: tk.Tk, file_path: str | None = None, test_mode: bool = False):
        self.root = root
        self.test_mode = test_mode
        self.root.title("KAIN OmniViewer — WPS · VLC · VS Code")
        self.root.geometry("1120x740")
        self.root.configure(bg="#0B0D17")

        self.current_file: Path | None = Path(file_path) if file_path else None
        self.current_mode = "CODE"
        self._photo_ref = None

        self._build_ui()
        if self.current_file and self.current_file.exists():
            self.open_file(self.current_file)
        else:
            readme = Path(__file__).resolve().parents[2] / "README.md"
            if readme.exists():
                self.open_file(readme)

        if self.test_mode:
            self.root.after(150, self.root.destroy)

    def _build_ui(self):
        # Top Toolbar (VS Code + WPS + VLC unified bar)
        bar = tk.Frame(self.root, bg="#121526", height=42)
        bar.pack(fill="x", side="top")

        def mk_btn(txt, bg, cmd):
            b = tk.Button(bar, text=txt, bg=bg, fg="#FFFFFF", font=("Segoe UI", 9, "bold"), bd=0, padx=12, pady=5, command=cmd)
            b.pack(side="left", padx=5, pady=6)
            return b

        mk_btn("📂 Open Any File", "#2563EB", self._pick_file)
        mk_btn("💾 Save", "#10B981", self._save_file)
        mk_btn("▶ Run / Play", "#7C5CFF", self._run_or_play)
        mk_btn("⏹ Stop Media", "#F43F5E", self._stop_media)
        mk_btn("🌐 Edge Media/PDF", "#0EA5E9", self._open_in_edge)

        self.mode_lbl = tk.Label(bar, text="MODE: CODE", bg="#121526", fg="#00D2FF", font=("Consolas", 10, "bold"))
        self.mode_lbl.pack(side="right", padx=14)

        # Find Bar
        fbar = tk.Frame(self.root, bg="#0F1220", height=32)
        fbar.pack(fill="x", side="top")
        tk.Label(fbar, text="Find:", bg="#0F1220", fg="#9499B8", font=("Segoe UI", 9)).pack(side="left", padx=(10, 4))
        self.find_var = tk.StringVar()
        f_ent = tk.Entry(fbar, textvariable=self.find_var, bg="#181C30", fg="#FFFFFF", insertbackground="#FFFFFF", bd=0, width=28)
        f_ent.pack(side="left", pady=4)
        f_ent.bind("<Return>", lambda e: self._find_next())
        tk.Button(fbar, text="Next", bg="#334155", fg="#FFFFFF", font=("Segoe UI", 8, "bold"), bd=0, padx=8, command=self._find_next).pack(side="left", padx=6)

        self.path_lbl = tk.Label(fbar, text="", bg="#0F1220", fg="#9499B8", font=("Consolas", 8))
        self.path_lbl.pack(side="right", padx=10)

        # Main Body Area
        self.body = tk.Frame(self.root, bg="#0B0D17")
        self.body.pack(fill="both", expand=True)

        # Code/Text/Office Editor with Line Numbers
        self.editor_frame = tk.Frame(self.body, bg="#0B0D17")
        self.gutter = tk.Text(self.editor_frame, width=5, bg="#0E111E", fg="#64748B", font=("Consolas", 10), bd=0, state="disabled", takefocus=0)
        self.gutter.pack(side="left", fill="y")
        self.editor = tk.Text(self.editor_frame, bg="#0B0D17", fg="#E5E7EB", insertbackground="#FFFFFF", font=("Consolas", 10), bd=0, wrap="none", undo=True)
        self.editor.pack(side="left", fill="both", expand=True)
        self.editor.bind("<KeyRelease>", lambda e: self._update_gutter_and_highlight())

        # Media / Image Canvas
        self.media_label = tk.Label(self.body, bg="#0B0D17", fg="#F4F6FF", font=("Segoe UI", 12, "bold"))

        # Status Bar
        self.status = tk.Label(self.root, text="KAIN OmniViewer Ready", bg="#121526", fg="#9499B8", anchor="w", padx=10, font=("Consolas", 9))
        self.status.pack(fill="x", side="bottom")

    def _pick_file(self):
        p = filedialog.askopenfilename(title="Open Any File in KAIN OmniViewer")
        if p:
            self.open_file(Path(p))

    def open_file(self, path: Path):
        self.current_file = path
        self.current_mode = detect_file_mode(path)
        self.mode_lbl.config(text=f"MODE: {self.current_mode}")
        self.path_lbl.config(text=str(path))
        self.editor_frame.pack_forget()
        self.media_label.pack_forget()

        if self.current_mode == "IMAGE":
            im = Image.open(path)
            w, h = im.size
            disp = im.copy()
            disp.thumbnail((960, 580), Image.Resampling.LANCZOS)
            self._photo_ref = ImageTk.PhotoImage(disp)
            self.media_label.config(image=self._photo_ref, text=f"\n{path.name} ({w}x{h})", compound="top")
            self.media_label.pack(fill="both", expand=True)
            self.status.config(text=f"Image: {path.name} | {w}x{h} | {path.stat().st_size} bytes")
            return

        if self.current_mode == "MEDIA":
            self.media_label.config(image="", text=f"🎬 VLC Media Mode\n\n{path.name}\n({path.stat().st_size} bytes)\n\nClick '▶ Run / Play' or '🌐 Edge Media/PDF' to play.")
            self.media_label.pack(fill="both", expand=True)
            self.status.config(text=f"Media: {path.name} | Ready to play")
            return

        self.editor_frame.pack(fill="both", expand=True)
        self.editor.delete("1.0", "end")
        if self.current_mode == "OFFICE":
            ext = path.suffix.lower()
            if ext == ".docx":
                txt = extract_docx_text(path)
            elif ext == ".xlsx":
                txt = extract_xlsx_preview(path)
            elif ext == ".csv":
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    rows = list(csv.reader(f))
                txt = "\n".join(" | ".join(r) for r in rows[:200])
            else:
                txt = f"PDF Document: {path.name} ({path.stat().st_size} bytes)\nClick '🌐 Edge Media/PDF' in the toolbar to render the full PDF."
            self.editor.insert("1.0", txt)
        elif self.current_mode == "ARCHIVE":
            with zipfile.ZipFile(path, "r") as zf:
                lines = [f"{info.filename:<55} {info.file_size:>10} B" for info in zf.infolist()[:200]]
            self.editor.insert("1.0", "\n".join(lines))
        elif self.current_mode == "HEX":
            self.editor.insert("1.0", format_hex_dump(path.read_bytes()))
        else:
            self.editor.insert("1.0", path.read_text(encoding="utf-8", errors="ignore"))

        self._update_gutter_and_highlight()
        words = len(self.editor.get("1.0", "end-1c").split())
        lines_n = int(self.editor.index("end-1c").split(".")[0])
        self.status.config(text=f"{path.name} | {lines_n} lines | {words} words | {self.current_mode}")

    def _update_gutter_and_highlight(self):
        lines_n = int(self.editor.index("end-1c").split(".")[0])
        self.gutter.config(state="normal")
        self.gutter.delete("1.0", "end")
        self.gutter.insert("1.0", "\n".join(str(i) for i in range(1, lines_n + 1)))
        self.gutter.config(state="disabled")

        for tag in ("kw", "str", "cmt"):
            self.editor.tag_remove(tag, "1.0", "end")
        self.editor.tag_config("kw", foreground="#A78BFA")
        self.editor.tag_config("str", foreground="#34D399")
        self.editor.tag_config("cmt", foreground="#64748B")

        content = self.editor.get("1.0", "end-1c")
        for m in re.finditer(r"\b(def|class|import|from|return|if|elif|else|for|while|try|except|with|as|const|let|var|function)\b", content):
            self.editor.tag_add("kw", f"1.0+{m.start()}c", f"1.0+{m.end()}c")
        for m in re.finditer(r"(#[^\n]*|//[^\n]*)", content):
            self.editor.tag_add("cmt", f"1.0+{m.start()}c", f"1.0+{m.end()}c")

    def _save_file(self):
        if not self.current_file or self.current_mode not in ("CODE", "OFFICE"):
            return
        self.current_file.write_text(self.editor.get("1.0", "end-1c"), encoding="utf-8")
        self.status.config(text=f"Saved {self.current_file.name}")

    def _run_or_play(self):
        if not self.current_file:
            return
        ext = self.current_file.suffix.lower()
        if ext == ".wav" and winsound:
            winsound.PlaySound(str(self.current_file), winsound.SND_FILENAME | winsound.SND_ASYNC)
            self.status.config(text=f"Playing WAV: {self.current_file.name}")
        elif ext in AUDIO_EXTS or ext in VIDEO_EXTS:
            self._open_in_edge()
        elif ext == ".py":
            proc = subprocess.run([sys.executable, str(self.current_file)], capture_output=True, text=True, timeout=6)
            out = (proc.stdout or proc.stderr or f"(exit {proc.returncode})")[:600]
            messagebox.showinfo(f"Run {self.current_file.name}", out)

    def _stop_media(self):
        if winsound:
            winsound.PlaySound(None, winsound.SND_PURGE)
        self.status.config(text="Media stopped")

    def _open_in_edge(self):
        if not self.current_file:
            return
        edge_script = Path(__file__).resolve().parent / "kain_edge_browser.py"
        if edge_script.exists():
            subprocess.Popen([sys.executable, str(edge_script), self.current_file.resolve().as_uri()])

    def _find_next(self):
        q = self.find_var.get()
        if not q:
            return
        self.editor.tag_remove("find_hi", "1.0", "end")
        self.editor.tag_config("find_hi", background="#F59E0B", foreground="#000000")
        idx = self.editor.search(q, "insert", stopindex="end", nocase=True)
        if not idx:
            idx = self.editor.search(q, "1.0", stopindex="end", nocase=True)
        if idx:
            end_idx = f"{idx}+{len(q)}c"
            self.editor.tag_add("find_hi", idx, end_idx)
            self.editor.mark_set("insert", end_idx)
            self.editor.see(idx)


def main():
    parser = argparse.ArgumentParser(description="KAIN OmniViewer (WPS + VLC + VS Code)")
    parser.add_argument("file", nargs="?", default=None)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    root = tk.Tk()
    KainOmniViewerApp(root, file_path=args.file, test_mode=args.test)
    root.mainloop()


if __name__ == "__main__":
    main()
