#!/usr/bin/env python3
"""Deterministic, self-contained test fixture corpus generator & verifier.

Generates the KAIN_OS Reality Reset file corpus under tests/fixtures/files/:
  - >= 2 valid files per format:
      png, jpg, webp, svg, mp4, webm, mp3, wav, flac,
      pdf, docx, xlsx, pptx, epub, txt, md, json, xml, csv, zip, ttf
  - Real Tamil (தமிழ்) and Hindi (हिन्दी) content across text/docs/SVG/EPUB/archives
  - photos/: JPEG & PNG images with real EXIF (Make, Model, DateTimeOriginal, GPSInfo)
  - notes/: Sample Markdown notes for KAIN Files Notes folder
  - weird_names/: Tamil, Hindi, emoji, spaces/quotes, and >=200 char nested path
  - corrupted/: Truncated PDF, corrupt ZIP, zero-byte PNG, malformed DOCX, bad-magic JPG
  - large/: > 50 MB valid deterministic CSV dataset (gitignored, regenerable)
  - MANIFEST.json: Deterministic SHA-256 inventory and format summary

Usage:
  python tests/fixtures/files/generate_corpus.py            # generate + verify
  python tests/fixtures/files/generate_corpus.py --verify   # verify existing files
  python tests/fixtures/files/generate_corpus.py --skip-large
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import wave
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as xml_escape
import zipfile
from pathlib import Path
from typing import Any

from docx import Document
import openpyxl
from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo
from PIL.TiffImagePlugin import IFDRational
from pptx import Presentation
from pptx.util import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

CORPUS_DIR = Path(__file__).resolve().parent
REPO_ROOT = CORPUS_DIR.parents[2]
MANIFEST_PATH = CORPUS_DIR / "MANIFEST.json"

FIXED_DT = dt.datetime(2026, 12, 17, 0, 0, 0, tzinfo=dt.timezone.utc)
FIXED_ZIP_TIME = (2026, 12, 17, 0, 0, 0)

REQUIRED_FORMATS = [
    "png",
    "jpg",
    "webp",
    "svg",
    "mp4",
    "webm",
    "mp3",
    "wav",
    "flac",
    "pdf",
    "docx",
    "xlsx",
    "pptx",
    "epub",
    "txt",
    "md",
    "json",
    "xml",
    "csv",
    "zip",
    "ttf",
]

TAMIL_SAMPLE = "தமிழ் மொழி — கெய்ன் இயங்குதளம் (KAIN_OS) கோப்பு சோதனை"
HINDI_SAMPLE = "हिन्दी भाषा — केन ऑपरेटिंग सिस्टम (KAIN_OS) फ़ाइल परीक्षण"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def write_bytes(path: Path, data: bytes) -> None:
    ensure_parent(path)
    path.write_bytes(data)


def write_text(path: Path, text: str) -> None:
    ensure_parent(path)
    path.write_bytes(text.encode("utf-8"))


def normalize_zip_timestamps(path: Path) -> None:
    """Rewrite zip entries with deterministic timestamps & pinned OOXML core.xml dates."""
    raw = path.read_bytes()
    out_buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw), "r") as zin, zipfile.ZipFile(
        out_buf, "w"
    ) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "docProps/core.xml":
                text = data.decode("utf-8")
                text = re.sub(
                    r"(<dcterms:(?:created|modified)[^>]*>)[^<]+(</dcterms:(?:created|modified)>)",
                    r"\g<1>2026-12-17T00:00:00Z\g<2>",
                    text,
                )
                data = text.encode("utf-8")
            new_info = zipfile.ZipInfo(filename=info.filename, date_time=FIXED_ZIP_TIME)
            new_info.compress_type = info.compress_type
            new_info.external_attr = info.external_attr
            new_info.create_system = 3  # Unix for cross-platform determinism
            zout.writestr(new_info, data, compress_type=info.compress_type)
    path.write_bytes(out_buf.getvalue())


def find_repo_fonts() -> tuple[Path, Path]:
    regular = REPO_ROOT / "boot" / "themes" / "heartbeat" / "fonts" / "DejaVuSans.ttf"
    bold = REPO_ROOT / "boot" / "themes" / "heartbeat" / "fonts" / "DejaVuSans-Bold.ttf"
    if not regular.exists() or not bold.exists():
        raise FileNotFoundError(
            f"Expected repo fonts at {regular} and {bold}"
        )
    return regular, bold


def require_tool(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    raise RuntimeError(f"Required external tool '{name}' not found on PATH")


def generate_images_and_photos(entries: list[dict[str, Any]]) -> None:
    # 1. Standard images (PNG, JPG, WebP, SVG)
    # PNG #1: Obsidian Neon gradient with RGBA alpha
    img1 = Image.new("RGBA", (640, 480), (7, 10, 18, 255))
    draw1 = ImageDraw.Draw(img1)
    for y in range(480):
        c = int(12 + (y / 479) * 36)
        draw1.line([(0, y), (639, y)], fill=(7, c, 40, 255))
    draw1.rounded_rectangle([40, 40, 600, 440], radius=24, outline=(0, 240, 255, 255), width=4)
    draw1.ellipse([220, 140, 420, 340], fill=(168, 85, 247, 180), outline=(236, 72, 153, 255), width=3)
    p = CORPUS_DIR / "images" / "gradient_obsidian.png"
    ensure_parent(p)
    img1.save(p, format="PNG", optimize=True)
    entries.append(_entry(p, "png", "image", True, "RGBA Obsidian Neon PNG graphic"))

    # PNG #2: Nordic Slate light grid
    img2 = Image.new("RGB", (400, 300), (244, 246, 251))
    draw2 = ImageDraw.Draw(img2)
    for x in range(0, 400, 40):
        draw2.line([(x, 0), (x, 299)], fill=(203, 213, 225), width=1)
    for y in range(0, 300, 40):
        draw2.line([(0, y), (399, y)], fill=(203, 213, 225), width=1)
    draw2.rectangle([80, 60, 320, 240], fill=(2, 132, 199), outline=(15, 23, 42), width=3)
    p = CORPUS_DIR / "images" / "grid_nordic_slate.png"
    ensure_parent(p)
    img2.save(p, format="PNG", optimize=True)
    entries.append(_entry(p, "png", "image", True, "Nordic Slate RGB PNG graphic"))

    # JPG #1 & #2
    jpg1 = Image.new("RGB", (640, 480), (14, 20, 36))
    d_j1 = ImageDraw.Draw(jpg1)
    for i in range(0, 640, 32):
        d_j1.rectangle([i, 240 - (i % 160), i + 28, 440], fill=(0, (80 + i // 3) % 255, 220))
    p = CORPUS_DIR / "images" / "landscape_neon.jpg"
    ensure_parent(p)
    jpg1.save(p, format="JPEG", quality=90, optimize=True)
    entries.append(_entry(p, "jpg", "image", True, "Landscape JPEG image"))

    jpg2 = Image.new("RGB", (390, 520), (24, 32, 54))
    d_j2 = ImageDraw.Draw(jpg2)
    d_j2.ellipse([45, 90, 345, 390], fill=(52, 211, 153), outline=(251, 191, 36), width=6)
    p = CORPUS_DIR / "images" / "portrait_card.jpg"
    ensure_parent(p)
    jpg2.save(p, format="JPEG", quality=88, optimize=True)
    entries.append(_entry(p, "jpg", "image", True, "Portrait JPEG image"))

    # WebP #1 & #2
    webp1 = Image.new("RGB", (512, 256), (19, 27, 46))
    d_w1 = ImageDraw.Draw(webp1)
    d_w1.polygon([(40, 216), (256, 36), (472, 216)], fill=(0, 240, 255), outline=(245, 243, 255))
    p = CORPUS_DIR / "images" / "banner_kain.webp"
    ensure_parent(p)
    webp1.save(p, format="WEBP", quality=90, method=6)
    entries.append(_entry(p, "webp", "image", True, "WebP geometric banner"))

    webp2 = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d_w2 = ImageDraw.Draw(webp2)
    for row in range(8):
        for col in range(8):
            if (row + col) % 2 == 0:
                d_w2.rectangle([col * 32, row * 32, (col + 1) * 32 - 1, (row + 1) * 32 - 1], fill=(168, 85, 247, 220))
    p = CORPUS_DIR / "images" / "tile_pattern.webp"
    ensure_parent(p)
    webp2.save(p, format="WEBP", lossless=True)
    entries.append(_entry(p, "webp", "image", True, "Lossless RGBA WebP tile pattern"))

    # SVG #1 & #2
    svg1 = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="320" height="160" viewBox="0 0 320 160">
  <rect width="320" height="160" rx="14" fill="#070A12"/>
  <polygon points="56,32 84,80 56,128 28,80" fill="none" stroke="#00F0FF" stroke-width="4"/>
  <text x="108" y="88" fill="#F5F3FF" font-family="DejaVu Sans, sans-serif" font-size="24" font-weight="bold">KAIN_OS</text>
  <text x="108" y="114" fill="#9AA5BE" font-family="DejaVu Sans, sans-serif" font-size="13">OBSIDIAN NEON VECTOR</text>
</svg>
"""
    p = CORPUS_DIR / "images" / "kain_logo_vector.svg"
    write_text(p, svg1)
    entries.append(_entry(p, "svg", "image", True, "Obsidian Neon vector SVG"))

    svg2 = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="480" height="200" viewBox="0 0 480 200">
  <rect width="480" height="200" rx="12" fill="#0E1424" stroke="#243356" stroke-width="2"/>
  <text x="24" y="56" fill="#00F0FF" font-family="sans-serif" font-size="18">Multilingual Vector Graphic</text>
  <text x="24" y="102" fill="#F5F3FF" font-family="sans-serif" font-size="16">{TAMIL_SAMPLE}</text>
  <text x="24" y="148" fill="#C4C9DB" font-family="sans-serif" font-size="16">{HINDI_SAMPLE}</text>
</svg>
"""
    p = CORPUS_DIR / "images" / "multilingual_poster.svg"
    write_text(p, svg2)
    entries.append(_entry(p, "svg", "image", True, "Tamil & Hindi multilingual SVG"))

    # 2. Photos with real EXIF metadata (JPEG & PNG)
    photo_specs = [
        (
            "chennai_marina_2026.jpg",
            "JPEG",
            (800, 600),
            (18, 36, 68),
            (251, 146, 60),
            {
                "make": "KAIN Optics",
                "model": "KAIN Phone Pro",
                "software": "KAIN Camera 2.0",
                "dt": "2026:10:14 17:45:12",
                "artist": "Kavin QA",
                "desc": "Chennai Marina Sunset - தமிழ்நாடு",
                "lat": ("N", (13, 3, 0)),
                "lon": ("E", (80, 16, 56)),
                "alt": 12,
            },
        ),
        (
            "bengaluru_tech_park_2026.jpg",
            "JPEG",
            (800, 600),
            (15, 23, 42),
            (52, 211, 153),
            {
                "make": "Nordic Lens",
                "model": "KAIN Tablet 11",
                "software": "KAIN Camera 2.1",
                "dt": "2026:11:02 09:30:00",
                "artist": "QA Automation",
                "desc": "Bengaluru Campus Morning",
                "lat": ("N", (12, 58, 17)),
                "lon": ("E", (77, 35, 40)),
                "alt": 920,
            },
        ),
        (
            "tamil_garden_exif.png",
            "PNG",
            (640, 480),
            (16, 48, 32),
            (168, 85, 247),
            {
                "make": "KAIN Optics",
                "model": "KAIN Phone Mini",
                "software": "KAIN Camera 2.0",
                "dt": "2026:12:01 11:20:05",
                "artist": "Kavin QA",
                "desc": "Coimbatore Botanical Garden - தமிழ்",
                "lat": ("N", (11, 1, 0)),
                "lon": ("E", (76, 57, 20)),
                "alt": 411,
            },
        ),
        (
            "delhi_monument_exif.png",
            "PNG",
            (640, 480),
            (40, 24, 52),
            (0, 240, 255),
            {
                "make": "KAIN Optics",
                "model": "KAIN Phone Pro",
                "software": "KAIN Camera 2.2",
                "dt": "2026:12:10 16:05:44",
                "artist": "QA Automation",
                "desc": "New Delhi Monument - हिन्दी",
                "lat": ("N", (28, 36, 50)),
                "lon": ("E", (77, 12, 32)),
                "alt": 216,
            },
        ),
    ]

    for fname, fmt, size, bg, accent, meta in photo_specs:
        im = Image.new("RGB", size, bg)
        dr = ImageDraw.Draw(im)
        w, h = size
        for step in range(8):
            r = 28 + step * 18
            dr.ellipse([w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r], outline=accent, width=2)
        dr.rectangle([24, h - 72, w - 24, h - 24], fill=(7, 10, 18), outline=accent, width=2)

        exif = Image.Exif()
        exif[0x010F] = meta["make"]
        exif[0x0110] = meta["model"]
        exif[0x0131] = meta["software"]
        exif[0x0132] = meta["dt"]
        exif[0x013B] = meta["artist"]
        exif[0x010E] = meta["desc"]
        exif[0x8298] = "Copyright 2026 KAIN_OS QA Corpus"
        exif[0x8769] = {
            0x9003: meta["dt"],  # DateTimeOriginal
            0x9004: meta["dt"],  # DateTimeDigitized
            0x829A: IFDRational(1, 125),  # ExposureTime
            0x829D: IFDRational(18, 10),  # FNumber f/1.8
            0x8827: 100,  # ISOSpeedRatings
        }
        lat_ref, (ld, lm, ls) = meta["lat"]
        lon_ref, (od, om, os_) = meta["lon"]
        exif[0x8825] = {
            1: lat_ref,
            2: (IFDRational(ld, 1), IFDRational(lm, 1), IFDRational(ls, 1)),
            3: lon_ref,
            4: (IFDRational(od, 1), IFDRational(om, 1), IFDRational(os_, 1)),
            5: 0,
            6: IFDRational(meta["alt"], 1),
        }

        out_path = CORPUS_DIR / "photos" / fname
        ensure_parent(out_path)
        if fmt == "JPEG":
            im.save(out_path, format="JPEG", quality=92, exif=exif.tobytes())
        else:
            png_info = PngInfo()
            png_info.add_itxt("Description", meta["desc"])
            png_info.add_itxt("CameraMake", meta["make"])
            png_info.add_itxt("CameraModel", meta["model"])
            im.save(out_path, format="PNG", exif=exif.tobytes(), pnginfo=png_info, optimize=True)
        entries.append(
            _entry(
                out_path,
                "jpg" if fmt == "JPEG" else "png",
                "photo",
                True,
                f"Photo with EXIF Make={meta['make']}, Model={meta['model']}, GPS",
            )
        )


def _write_pcm_wav(path: Path, freq_hz: float, freq2_hz: float | None, duration_s: float) -> None:
    sample_rate = 44100
    n_frames = int(sample_rate * duration_s)
    ensure_parent(path)
    frames = bytearray()
    for i in range(n_frames):
        t = i / sample_rate
        env = min(1.0, i / 441.0, (n_frames - i) / 441.0)
        val = math.sin(2.0 * math.pi * freq_hz * t)
        if freq2_hz is not None:
            val = 0.5 * (val + math.sin(2.0 * math.pi * freq2_hz * t))
        sample = int(max(-1.0, min(1.0, val * 0.6 * env)) * 32767)
        frames.extend(struct.pack("<hh", sample, sample))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))


def _run_ffmpeg(args: list[str], out_path: Path) -> None:
    ffmpeg = require_tool("ffmpeg")
    ensure_parent(out_path)
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"] + args + [str(out_path)]
    subprocess.run(cmd, check=True)


def generate_media(entries: list[dict[str, Any]]) -> None:
    # WAV #1 & #2 (stdlib deterministic)
    p = CORPUS_DIR / "media" / "sine_880hz.wav"
    _write_pcm_wav(p, 880.0, None, 1.0)
    entries.append(_entry(p, "wav", "audio", True, "1.0s 44.1kHz stereo 880Hz WAV"))

    p = CORPUS_DIR / "media" / "dual_tone_dtmf.wav"
    _write_pcm_wav(p, 697.0, 1209.0, 1.5)
    entries.append(_entry(p, "wav", "audio", True, "1.5s 44.1kHz stereo DTMF WAV"))

    # MP4 #1 & #2
    p = CORPUS_DIR / "media" / "tone_440hz_bar.mp4"
    _run_ffmpeg(
        [
            "-f", "lavfi", "-i", "testsrc=size=320x240:rate=15:duration=1.5",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=1.5",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
            "-flags", "+bitexact", "-fflags", "+bitexact", "-movflags", "+faststart",
            "-metadata", "creation_time=2026-12-17T00:00:00Z",
        ],
        p,
    )
    entries.append(_entry(p, "mp4", "video", True, "1.5s H.264/AAC MP4"))

    p = CORPUS_DIR / "media" / "countdown_pulse.mp4"
    _run_ffmpeg(
        [
            "-f", "lavfi", "-i", "smptebars=size=320x240:rate=15:duration=2.0",
            "-f", "lavfi", "-i", "sine=frequency=523.25:sample_rate=44100:duration=2.0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
            "-flags", "+bitexact", "-fflags", "+bitexact", "-movflags", "+faststart",
            "-metadata", "creation_time=2026-12-17T00:00:00Z",
        ],
        p,
    )
    entries.append(_entry(p, "mp4", "video", True, "2.0s SMPTE H.264/AAC MP4"))

    # WebM #1 & #2
    p = CORPUS_DIR / "media" / "color_bars_vp9.webm"
    _run_ffmpeg(
        [
            "-f", "lavfi", "-i", "testsrc=size=320x240:rate=15:duration=1.5",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.5",
            "-c:v", "libvpx", "-b:v", "120k", "-c:a", "libopus", "-b:a", "64k",
            "-flags", "+bitexact", "-fflags", "+bitexact", "-map_metadata", "-1",
        ],
        p,
    )
    entries.append(_entry(p, "webm", "video", True, "1.5s VP8/Opus WebM"))

    p = CORPUS_DIR / "media" / "smpte_motion.webm"
    _run_ffmpeg(
        [
            "-f", "lavfi", "-i", "smptebars=size=320x240:rate=15:duration=2.0",
            "-f", "lavfi", "-i", "sine=frequency=660:sample_rate=48000:duration=2.0",
            "-c:v", "libvpx", "-b:v", "120k", "-c:a", "libopus", "-b:a", "64k",
            "-flags", "+bitexact", "-fflags", "+bitexact", "-map_metadata", "-1",
        ],
        p,
    )
    entries.append(_entry(p, "webm", "video", True, "2.0s SMPTE WebM"))

    # MP3 #1 & #2
    p = CORPUS_DIR / "media" / "chime_440hz.mp3"
    _run_ffmpeg(
        [
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=1.5",
            "-c:a", "libmp3lame", "-b:a", "128k",
            "-flags", "+bitexact", "-fflags", "+bitexact", "-id3v2_version", "0",
        ],
        p,
    )
    entries.append(_entry(p, "mp3", "audio", True, "1.5s 128kbps MP3"))

    p = CORPUS_DIR / "media" / "chord_c_major.mp3"
    _run_ffmpeg(
        [
            "-f", "lavfi", "-i", "sine=frequency=523.25:sample_rate=44100:duration=2.0",
            "-c:a", "libmp3lame", "-b:a", "128k",
            "-flags", "+bitexact", "-fflags", "+bitexact", "-id3v2_version", "0",
        ],
        p,
    )
    entries.append(_entry(p, "mp3", "audio", True, "2.0s 128kbps MP3"))

    # FLAC #1 & #2
    p = CORPUS_DIR / "media" / "lossless_arpeggio.flac"
    _run_ffmpeg(
        [
            "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=44100:duration=1.5",
            "-c:a", "flac", "-flags", "+bitexact", "-fflags", "+bitexact", "-map_metadata", "-1",
        ],
        p,
    )
    entries.append(_entry(p, "flac", "audio", True, "1.5s lossless FLAC"))

    p = CORPUS_DIR / "media" / "lossless_bass_pulse.flac"
    _run_ffmpeg(
        [
            "-f", "lavfi", "-i", "sine=frequency=110:sample_rate=44100:duration=2.0",
            "-c:a", "flac", "-flags", "+bitexact", "-fflags", "+bitexact", "-map_metadata", "-1",
        ],
        p,
    )
    entries.append(_entry(p, "flac", "audio", True, "2.0s lossless FLAC"))


def _build_epub(path: Path, title: str, identifier: str, chapters: list[tuple[str, str, str]]) -> None:
    ensure_parent(path)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        # 1. mimetype MUST be first & uncompressed per EPUB spec
        mt_info = zipfile.ZipInfo("mimetype", date_time=FIXED_ZIP_TIME)
        mt_info.compress_type = zipfile.ZIP_STORED
        mt_info.create_system = 3
        zf.writestr(mt_info, b"application/epub+zip")

        def add_str(arcname: str, text: str) -> None:
            zi = zipfile.ZipInfo(arcname, date_time=FIXED_ZIP_TIME)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.create_system = 3
            zf.writestr(zi, text.encode("utf-8"))

        add_str(
            "META-INF/container.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>
""",
        )

        manifest_items = ['    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>']
        spine_items = []
        nav_links = []
        for idx, (cid, ch_title, body_html) in enumerate(chapters, start=1):
            fname = f"chapter_{idx}.xhtml"
            esc_ch_title = xml_escape(ch_title)
            manifest_items.append(f'    <item id="{cid}" href="{fname}" media-type="application/xhtml+xml"/>')
            spine_items.append(f'    <itemref idref="{cid}"/>')
            nav_links.append(f'      <li><a href="{fname}">{esc_ch_title}</a></li>')
            xhtml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" lang="en">
<head><title>{esc_ch_title}</title></head>
<body>
  <h1>{esc_ch_title}</h1>
  {body_html}
</body>
</html>
"""
            add_str(f"OEBPS/{fname}", xhtml)

        esc_title = xml_escape(title)
        nav_xhtml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head><title>{esc_title}</title></head>
<body>
  <nav epub:type="toc" id="toc">
    <h1>Table of Contents</h1>
    <ol>
{chr(10).join(nav_links)}
    </ol>
  </nav>
</body>
</html>
"""
        add_str("OEBPS/nav.xhtml", nav_xhtml)

        opf = f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="bookid">{xml_escape(identifier)}</dc:identifier>
    <dc:title>{esc_title}</dc:title>
    <dc:language>en</dc:language>
    <meta property="dcterms:modified">2026-12-17T00:00:00Z</meta>
  </metadata>
  <manifest>
{chr(10).join(manifest_items)}
  </manifest>
  <spine>
{chr(10).join(spine_items)}
  </spine>
</package>
"""
        add_str("OEBPS/content.opf", opf)

    path.write_bytes(buf.getvalue())


def generate_documents(entries: list[dict[str, Any]]) -> None:
    reg_font, bold_font = find_repo_fonts()
    pdfmetrics.registerFont(TTFont("DejaVuSans", str(reg_font)))
    pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(bold_font)))

    styles = getSampleStyleSheet()
    h1_style = styles["Heading1"].clone("KainH1")
    h1_style.fontName = "DejaVuSans-Bold"
    body_style = styles["Normal"].clone("KainBody")
    body_style.fontName = "DejaVuSans"

    # PDF #1
    pdf1_path = CORPUS_DIR / "documents" / "kain_architecture_overview.pdf"
    ensure_parent(pdf1_path)
    doc1 = SimpleDocTemplate(
        str(pdf1_path),
        pagesize=A4,
        title="KAIN_OS Architecture Overview",
        author="KAIN_OS QA",
        invariant=1,
    )
    story1 = [
        Paragraph("KAIN_OS Filesystem &amp; Viewer Overview", h1_style),
        Spacer(1, 12),
        Paragraph("This deterministic multi-page PDF verifies PDF.js, qpdf, and poppler rendering pipelines.", body_style),
        Spacer(1, 12),
        Table(
            [
                ["Subsystem", "Engine", "Status"],
                ["PDF Tools", "PDF.js + qpdf + poppler", "Fixture"],
                ["Spreadsheet", "calamine + CSV grid", "Fixture"],
                ["Search Index", "SQLite FTS5 + Tantivy", "Fixture"],
            ],
            style=TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "DejaVuSans-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "DejaVuSans"),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0E1424")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            ),
        ),
        Spacer(1, 560),
        Paragraph("Page 2: Extended Verification Section", h1_style),
        Paragraph("Deterministic page break check for multi-page PDF navigation and split/merge.", body_style),
    ]
    doc1.build(story1)
    entries.append(_entry(pdf1_path, "pdf", "document", True, "2-page PDF with embedded DejaVuSans & table"))

    # PDF #2
    pdf2_path = CORPUS_DIR / "documents" / "release_checklist_v1.pdf"
    ensure_parent(pdf2_path)
    doc2 = SimpleDocTemplate(
        str(pdf2_path),
        pagesize=A4,
        title="KAIN_OS Release Checklist",
        author="KAIN_OS QA",
        invariant=1,
    )
    story2 = [Paragraph("KAIN_OS Release Verification Checklist", h1_style), Spacer(1, 10)]
    for page_idx in range(1, 4):
        story2.append(Paragraph(f"Section {page_idx}: Gate Verification Items", h1_style))
        for item_idx in range(1, 12):
            story2.append(
                Paragraph(
                    f"{page_idx}.{item_idx} Verify atomic write, checksum integrity, and layout bounds.",
                    body_style,
                )
            )
        story2.append(Spacer(1, 360))
    doc2.build(story2)
    entries.append(_entry(pdf2_path, "pdf", "document", True, "Multi-page checklist PDF"))

    # DOCX #1 & #2
    d1_path = CORPUS_DIR / "documents" / "project_specification.docx"
    ensure_parent(d1_path)
    d1 = Document()
    d1.core_properties.author = "KAIN_OS QA"
    d1.core_properties.title = "Project Specification Fixture"
    d1.core_properties.created = FIXED_DT.replace(tzinfo=None)
    d1.core_properties.modified = FIXED_DT.replace(tzinfo=None)
    d1.add_heading("KAIN Files Specification Fixture", level=1)
    d1.add_paragraph("Atomic crash-safe operations write to a temporary file, fsync, and rename.")
    d1.add_paragraph(TAMIL_SAMPLE)
    d1.add_paragraph(HINDI_SAMPLE)
    tbl = d1.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Component"
    tbl.cell(0, 1).text = "Language"
    tbl.cell(1, 0).text = "kain-files-core"
    tbl.cell(1, 1).text = "Rust"
    d1.save(str(d1_path))
    normalize_zip_timestamps(d1_path)
    entries.append(_entry(d1_path, "docx", "document", True, "DOCX with heading, table, Tamil & Hindi"))

    d2_path = CORPUS_DIR / "documents" / "multilingual_memo.docx"
    ensure_parent(d2_path)
    d2 = Document()
    d2.core_properties.author = "KAIN_OS QA"
    d2.core_properties.title = "Multilingual Memo"
    d2.core_properties.created = FIXED_DT.replace(tzinfo=None)
    d2.core_properties.modified = FIXED_DT.replace(tzinfo=None)
    d2.add_heading("பன்மொழி குறிப்பு / बहुभाषी ज्ञापन", level=1)
    d2.add_paragraph("தமிழ்: வணக்கம்! இது ஒரு சோதனை ஆவணம்.")
    d2.add_paragraph("हिन्दी: नमस्ते! यह एक परीक्षण दस्तावेज़ है।")
    d2.add_paragraph("English: Hello! This is a deterministic DOCX fixture.")
    d2.save(str(d2_path))
    normalize_zip_timestamps(d2_path)
    entries.append(_entry(d2_path, "docx", "document", True, "Multilingual Tamil/Hindi/English DOCX"))

    # XLSX #1 & #2
    x1_path = CORPUS_DIR / "documents" / "budget_metrics_2026.xlsx"
    ensure_parent(x1_path)
    wb1 = openpyxl.Workbook()
    wb1.properties.creator = "KAIN_OS QA"
    wb1.properties.created = FIXED_DT.replace(tzinfo=None)
    wb1.properties.modified = FIXED_DT.replace(tzinfo=None)
    ws1 = wb1.active
    ws1.title = "Summary"
    ws1.append(["Item", "Q1", "Q2", "Total"])
    ws1.append(["Storage Engine", 120, 145, "=SUM(B2:C2)"])
    ws1.append(["Media Pipeline", 80, 95, "=SUM(B3:C3)"])
    ws1.append(["Total", "=SUM(B2:B3)", "=SUM(C2:C3)", "=SUM(D2:D3)"])
    ws2 = wb1.create_sheet("Localized")
    ws2.append(["Locale", "Greeting", "Status"])
    ws2.append(["ta-IN", "வணக்கம் — தமிழ்", "Ready"])
    ws2.append(["hi-IN", "नमस्ते — हिन्दी", "Ready"])
    wb1.save(str(x1_path))
    normalize_zip_timestamps(x1_path)
    entries.append(_entry(x1_path, "xlsx", "document", True, "XLSX workbook with formulas and Tamil/Hindi sheet"))

    x2_path = CORPUS_DIR / "documents" / "device_inventory.xlsx"
    ensure_parent(x2_path)
    wb2 = openpyxl.Workbook()
    wb2.properties.creator = "KAIN_OS QA"
    wb2.properties.created = FIXED_DT.replace(tzinfo=None)
    wb2.properties.modified = FIXED_DT.replace(tzinfo=None)
    ws = wb2.active
    ws.title = "Profiles"
    ws.append(["Profile", "Width", "Height", "Scale"])
    for prof, w, h, sc in [
        ("Phone", 390, 844, "200%"),
        ("Tablet", 820, 1180, "100%"),
        ("Laptop", 1366, 768, "100%"),
        ("Desktop", 1920, 1080, "100%"),
    ]:
        ws.append([prof, w, h, sc])
    wb2.save(str(x2_path))
    normalize_zip_timestamps(x2_path)
    entries.append(_entry(x2_path, "xlsx", "document", True, "XLSX hardware profile matrix"))

    # PPTX #1 & #2
    p1_path = CORPUS_DIR / "documents" / "kain_os_briefing.pptx"
    ensure_parent(p1_path)
    prs1 = Presentation()
    prs1.core_properties.author = "KAIN_OS QA"
    prs1.core_properties.title = "KAIN_OS Briefing"
    prs1.core_properties.created = FIXED_DT.replace(tzinfo=None)
    prs1.core_properties.modified = FIXED_DT.replace(tzinfo=None)
    s1 = prs1.slides.add_slide(prs1.slide_layouts[0])
    s1.shapes.title.text = "KAIN_OS Reality Reset"
    s1.placeholders[1].text = "All-in-One KAIN Files & Viewer Architecture"
    s2 = prs1.slides.add_slide(prs1.slide_layouts[1])
    s2.shapes.title.text = "Core Capabilities"
    tf = s2.placeholders[1].text_frame
    tf.text = "Atomic crash-safe writes"
    tf.add_paragraph().text = "SQLite FTS5 + Tantivy instant search"
    tf.add_paragraph().text = "Photos EXIF search & metadata scrubber"
    s2.notes_slide.notes_text_frame.text = "Speaker note: Verify slide notes render cleanly."
    prs1.save(str(p1_path))
    normalize_zip_timestamps(p1_path)
    entries.append(_entry(p1_path, "pptx", "document", True, "2-slide PPTX deck with speaker notes"))

    p2_path = CORPUS_DIR / "documents" / "multilingual_showcase.pptx"
    ensure_parent(p2_path)
    prs2 = Presentation()
    prs2.core_properties.author = "KAIN_OS QA"
    prs2.core_properties.title = "Multilingual Showcase"
    prs2.core_properties.created = FIXED_DT.replace(tzinfo=None)
    prs2.core_properties.modified = FIXED_DT.replace(tzinfo=None)
    ms1 = prs2.slides.add_slide(prs2.slide_layouts[1])
    ms1.shapes.title.text = "English · தமிழ் · हिन्दी"
    mtf = ms1.placeholders[1].text_frame
    mtf.text = TAMIL_SAMPLE
    mtf.add_paragraph().text = HINDI_SAMPLE
    ms2 = prs2.slides.add_slide(prs2.slide_layouts[5])
    ms2.shapes.title.text = "Font Metrics Slide"
    tx = ms2.shapes.add_textbox(Inches(1), Inches(2), Inches(8), Inches(2))
    p_run = tx.text_frame.paragraphs[0]
    p_run.text = "Obsidian Neon typography scale >= 12px"
    p_run.font.size = Pt(18)
    prs2.save(str(p2_path))
    normalize_zip_timestamps(p2_path)
    entries.append(_entry(p2_path, "pptx", "document", True, "Multilingual Tamil/Hindi PPTX"))

    # EPUB #1 & #2
    e1_path = CORPUS_DIR / "documents" / "kain_handbook.epub"
    _build_epub(
        e1_path,
        "KAIN Files Handbook",
        "urn:uuid:kain-files-handbook-2026",
        [
            ("ch1", "Chapter 1: Getting Started", "<p>Welcome to KAIN Files unified document reader.</p>"),
            ("ch2", "Chapter 2: Safe Storage", "<p>All file operations are atomic and checksum-verified.</p>"),
        ],
    )
    entries.append(_entry(e1_path, "epub", "document", True, "Valid EPUB 3.0 handbook"))

    e2_path = CORPUS_DIR / "documents" / "multilingual_anthology.epub"
    _build_epub(
        e2_path,
        "Multilingual Anthology (தமிழ் & हिन्दी)",
        "urn:uuid:kain-multilingual-anthology-2026",
        [
            ("ta", "தமிழ் அத்தியாயம்", f"<p>{TAMIL_SAMPLE}</p><p>கவிதை மற்றும் உரைநடை மாதிரி.</p>"),
            ("hi", "हिन्दी अध्याय", f"<p>{HINDI_SAMPLE}</p><p>साहित्य और तकनीकी परीक्षण पाठ।</p>"),
        ],
    )
    entries.append(_entry(e2_path, "epub", "document", True, "Multilingual Tamil & Hindi EPUB 3.0"))


def generate_text_and_notes(entries: list[dict[str, Any]]) -> None:
    # TXT #1 & #2
    p = CORPUS_DIR / "text" / "readme_sample.txt"
    write_text(
        p,
        "KAIN_OS Fixture Corpus\n"
        "======================\n"
        "Line 1: Plain UTF-8 text document.\n"
        "Line 2: Used for text viewer, editor, search indexing, and checksum tests.\n",
    )
    entries.append(_entry(p, "txt", "text", True, "UTF-8 plain text sample"))

    p = CORPUS_DIR / "text" / "tamil_hindi_phrases.txt"
    write_text(
        p,
        f"Tamil: {TAMIL_SAMPLE}\n"
        f"Hindi: {HINDI_SAMPLE}\n"
        "Numbers: 0123456789\n",
    )
    entries.append(_entry(p, "txt", "text", True, "UTF-8 Tamil & Hindi text fixture"))

    # MD #1 & #2
    p = CORPUS_DIR / "text" / "changelog_sample.md"
    write_text(
        p,
        "# KAIN Files v1 Changelog\n\n"
        "- Atomic file operations (`write -> fsync -> rename`)\n"
        "- SQLite FTS5 & Tantivy full-text search\n\n"
        "```rust\npub fn verify_sha256(bytes: &[u8]) -> [u8; 32] { todo!() }\n```\n",
    )
    entries.append(_entry(p, "md", "text", True, "Markdown fixture with code block"))

    p = CORPUS_DIR / "text" / "localization_guide.md"
    write_text(
        p,
        "# Localization Verification Guide\n\n"
        f"## தமிழ் (Tamil)\n\n{TAMIL_SAMPLE}\n\n"
        f"## हिन्दी (Hindi)\n\n{HINDI_SAMPLE}\n",
    )
    entries.append(_entry(p, "md", "text", True, "Multilingual Markdown guide"))

    # JSON #1 & #2
    p = CORPUS_DIR / "text" / "system_config.json"
    write_text(
        p,
        json.dumps(
            {
                "schema": "kain.files.config.v1",
                "atomic_writes": True,
                "thumbnail_cache_mb": 256,
                "supported_profiles": ["phone", "tablet", "laptop", "desktop"],
            },
            indent=2,
        )
        + "\n",
    )
    entries.append(_entry(p, "json", "text", True, "Structured JSON config fixture"))

    p = CORPUS_DIR / "text" / "i18n_strings.json"
    write_text(
        p,
        json.dumps(
            {
                "en": {"app_name": "KAIN Files", "search": "Search files"},
                "ta": {"app_name": "கெய்ன் கோப்புகள்", "search": "கோப்புகளைத் தேடு", "sample": TAMIL_SAMPLE},
                "hi": {"app_name": "केन फ़ाइलें", "search": "फ़ाइलें खोजें", "sample": HINDI_SAMPLE},
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
    )
    entries.append(_entry(p, "json", "text", True, "Multilingual UTF-8 JSON fixture"))

    # XML #1 & #2
    p = CORPUS_DIR / "text" / "manifest_sample.xml"
    write_text(
        p,
        """<?xml version="1.0" encoding="UTF-8"?>
<kainPackage id="org.kainos.files" version="1.0.0">
  <capabilities>
    <capability name="file-chooser"/>
    <capability name="trash-restore" retentionDays="30"/>
  </capabilities>
</kainPackage>
""",
    )
    entries.append(_entry(p, "xml", "text", True, "Structured XML fixture"))

    p = CORPUS_DIR / "text" / "catalog_multilingual.xml"
    write_text(
        p,
        f"""<?xml version="1.0" encoding="UTF-8"?>
<catalog>
  <entry lang="ta">{TAMIL_SAMPLE}</entry>
  <entry lang="hi">{HINDI_SAMPLE}</entry>
  <entry lang="en">English reference entry</entry>
</catalog>
""",
    )
    entries.append(_entry(p, "xml", "text", True, "Multilingual XML fixture"))

    # CSV #1 & #2
    p = CORPUS_DIR / "text" / "telemetry_rows.csv"
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "module", "status", "notes"])
    for idx in range(1, 21):
        w.writerow([idx, f"mod_{idx:02d}", "ok", f"Row {idx}, quoted field test"])
    write_text(p, buf.getvalue())
    entries.append(_entry(p, "csv", "text", True, "20-row RFC 4180 CSV fixture"))

    p = CORPUS_DIR / "text" / "locale_directory.csv"
    buf2 = io.StringIO()
    w2 = csv.writer(buf2, lineterminator="\n")
    w2.writerow(["code", "language", "sample"])
    w2.writerow(["en", "English", "KAIN_OS File Verification"])
    w2.writerow(["ta", "தமிழ்", TAMIL_SAMPLE])
    w2.writerow(["hi", "हिन्दी", HINDI_SAMPLE])
    write_text(p, buf2.getvalue())
    entries.append(_entry(p, "csv", "text", True, "Multilingual Tamil/Hindi CSV fixture"))

    # Notes folder (for KAIN Files Notes feature)
    notes_data = [
        (
            "welcome_note.md",
            "# Welcome to KAIN Notes\n\n"
            "Notes live as plain Markdown files inside `~/Notes` and open directly in KAIN Files.\n\n"
            "- [x] Local-first Markdown storage\n"
            "- [ ] Searchable via FTS5\n",
        ),
        (
            "grocery_and_tasks.md",
            "# Weekly Checklist\n\n"
            "- [ ] Verify atomic rename recovery\n"
            "- [ ] Scrub EXIF metadata before sharing\n"
            "- [x] Test 30-day Trash restore\n",
        ),
        (
            "tamil_hindi_study_notes.md",
            "# பன்மொழி குறிப்புகள் / बहुभाषी नोट्स\n\n"
            f"- **தமிழ்:** {TAMIL_SAMPLE}\n"
            f"- **हिन्दी:** {HINDI_SAMPLE}\n",
        ),
    ]
    for fname, content in notes_data:
        np = CORPUS_DIR / "notes" / fname
        write_text(np, content)
        entries.append(_entry(np, "md", "notes", True, f"KAIN Notes sample: {fname}"))


def generate_archives_and_fonts(entries: list[dict[str, Any]]) -> None:
    # ZIP #1 & #2
    z1_path = CORPUS_DIR / "archives" / "sample_bundle.zip"
    ensure_parent(z1_path)
    buf1 = io.BytesIO()
    with zipfile.ZipFile(buf1, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in [
            ("hello.txt", "Hello from KAIN archive!\n"),
            ("nested/data.json", '{"archived": true, "count": 42}\n'),
            ("nested/deep/readme.md", "# Nested Archive README\n"),
        ]:
            zi = zipfile.ZipInfo(name, date_time=FIXED_ZIP_TIME)
            zi.create_system = 3
            zf.writestr(zi, content.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
    z1_path.write_bytes(buf1.getvalue())
    entries.append(_entry(z1_path, "zip", "archive", True, "Multi-file nested ZIP archive"))

    z2_path = CORPUS_DIR / "archives" / "multilingual_pack.zip"
    ensure_parent(z2_path)
    buf2 = io.BytesIO()
    with zipfile.ZipFile(buf2, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in [
            ("docs/தமிழ்.txt", TAMIL_SAMPLE + "\n"),
            ("docs/हिन्दी.txt", HINDI_SAMPLE + "\n"),
            ("docs/index.txt", "UTF-8 ZIP member names test\n"),
        ]:
            zi = zipfile.ZipInfo(name, date_time=FIXED_ZIP_TIME)
            zi.flag_bits |= 0x800  # UTF-8 filename flag
            zi.create_system = 3
            zf.writestr(zi, content.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
    z2_path.write_bytes(buf2.getvalue())
    entries.append(_entry(z2_path, "zip", "archive", True, "UTF-8 Tamil/Hindi ZIP archive"))

    # TTF #1 & #2 (copied deterministically from repo heartbeat theme fonts)
    reg_font, bold_font = find_repo_fonts()
    for src, dst_name, desc in [
        (reg_font, "DejaVuSans.ttf", "DejaVu Sans Regular TrueType font"),
        (bold_font, "DejaVuSans-Bold.ttf", "DejaVu Sans Bold TrueType font"),
    ]:
        dst = CORPUS_DIR / "fonts" / dst_name
        ensure_parent(dst)
        dst.write_bytes(src.read_bytes())
        entries.append(_entry(dst, "ttf", "font", True, desc))


def generate_corrupted(entries: list[dict[str, Any]]) -> None:
    # 1. Truncated PDF
    p = CORPUS_DIR / "corrupted" / "truncated.pdf"
    write_bytes(
        p,
        b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages ",
    )
    entries.append(_entry(p, "pdf", "corrupted", False, "Truncated PDF missing xref and %%EOF"))

    # 2. Corrupt ZIP
    p = CORPUS_DIR / "corrupted" / "corrupt_archive.zip"
    write_bytes(p, b"PK\x03\x04\x14\x00\x00\x00\x08\x00\x00\x00!\x00CORRUPT_ZIP_PAYLOAD")
    entries.append(_entry(p, "zip", "corrupted", False, "Corrupt ZIP without central directory"))

    # 3. Zero-byte PNG
    p = CORPUS_DIR / "corrupted" / "zero_byte.png"
    write_bytes(p, b"")
    entries.append(_entry(p, "png", "corrupted", False, "0-byte empty PNG file"))

    # 4. Malformed DOCX (valid zip container missing [Content_Types].xml & broken XML)
    p = CORPUS_DIR / "corrupted" / "malformed.docx"
    ensure_parent(p)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zi = zipfile.ZipInfo("word/document.xml", date_time=FIXED_ZIP_TIME)
        zi.create_system = 3
        zf.writestr(zi, b"<w:document><w:body><unclosed_tag></w:document>")
    p.write_bytes(buf.getvalue())
    entries.append(_entry(p, "docx", "corrupted", False, "Malformed DOCX missing [Content_Types].xml and invalid XML"))

    # 5. Bad-magic JPG
    p = CORPUS_DIR / "corrupted" / "bad_magic.jpg"
    write_bytes(p, b"NOT_A_REAL_JPEG_IMAGE_MAGIC_BYTES_0000111122223333")
    entries.append(_entry(p, "jpg", "corrupted", False, "Bad-magic invalid JPEG file"))


def generate_weird_names(entries: list[dict[str, Any]]) -> None:
    cases = [
        ("தமிழ்_ஆவணம்.txt", "txt", f"{TAMIL_SAMPLE}\nதமிழ் கோப்புப் பெயர் சோதனை.\n"),
        ("हिन्दी_फ़ाइल.md", "md", f"# हिन्दी शीर्षक\n\n{HINDI_SAMPLE}\n"),
        ("🚀_notes_📄.txt", "txt", "Emoji filename fixture: 🚀 📄 ✅ 🔍\n"),
        (
            "report 'final' (v2) [draft].txt",
            "txt",
            "Spaces, single quotes, parentheses, and brackets in filename.\n",
        ),
    ]
    for fname, fmt, content in cases:
        p = CORPUS_DIR / "weird_names" / fname
        write_text(p, content)
        entries.append(_entry(p, fmt, "weird_names", True, f"Weird filename test: {fname}"))

    # Deep nested path >= 200 chars (relative & absolute) while < 260 on Windows
    deep_path = (
        CORPUS_DIR
        / "weird_names"
        / "nested_level_01_alpha_kain_os"
        / "nested_level_02_beta_filesystem"
        / "nested_level_03_gamma_traversal"
        / "nested_level_04_delta_boundary_check"
        / "nested_level_05_epsilon_verification"
        / "deep_long_path_document_fixture.txt"
    )
    rel_len = len(deep_path.relative_to(REPO_ROOT).as_posix())
    assert rel_len >= 200, f"Expected >=200 char relative path, got {rel_len}"
    write_text(
        deep_path,
        f"Deep nested path fixture (repo-relative length={rel_len} chars).\n{TAMIL_SAMPLE}\n",
    )
    entries.append(
        _entry(
            deep_path,
            "txt",
            "weird_names",
            True,
            f"Deep nested long-path file ({rel_len} chars relative to repo root)",
        )
    )


def generate_large(entries: list[dict[str, Any]], skip_large: bool = False) -> None:
    p = CORPUS_DIR / "large" / "large_dataset_52mb.csv"
    if skip_large and p.exists():
        entries.append(_entry(p, "csv", "large", True, "Large >50 MB deterministic CSV dataset"))
        return
    if not skip_large:
        ensure_parent(p)
        target_bytes = 52 * 1024 * 1024  # 52 MiB > 50 MB
        header = b"seq_id,bucket,checksum_tag,payload_text\n"
        # Build a deterministic 4096-line chunk (~220 KB) and write repeatedly with incrementing seq prefix
        chunk_rows = []
        for i in range(1000):
            chunk_rows.append(
                f"{i:04d},bucket_{i % 16:02d},kain_sha_tag_{i % 97:02d},deterministic_large_csv_stream_verification_row_data\n"
            )
        block = "".join(chunk_rows).encode("utf-8")
        written = 0
        with p.open("wb") as f:
            f.write(header)
            written += len(header)
            while written < target_bytes:
                f.write(block)
                written += len(block)
        entries.append(_entry(p, "csv", "large", True, f"Large >50 MB valid CSV dataset ({written} bytes)"))


def _entry(path: Path, fmt: str, category: str, valid: bool, description: str) -> dict[str, Any]:
    rel = path.relative_to(CORPUS_DIR).as_posix()
    return {
        "path": rel,
        "format": fmt,
        "category": category,
        "valid": valid,
        "size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "description": description,
    }


def verify_pdf_structure(path: Path) -> None:
    data = path.read_bytes()
    if not data.startswith(b"%PDF-1."):
        raise ValueError("Missing %PDF-1. header")
    if b"%%EOF" not in data[-1024:]:
        raise ValueError("Missing %%EOF trailer")
    if b"xref" not in data or b"startxref" not in data:
        raise ValueError("Missing xref/startxref")
    if b"endobj" not in data:
        raise ValueError("Missing PDF objects")


def verify_ttf(path: Path) -> None:
    data = path.read_bytes()
    if len(data) < 12 or data[:4] != b"\x00\x01\x00\x00":
        raise ValueError("Invalid TTF sfnt header")
    num_tables = struct.unpack(">H", data[4:6])[0]
    tags = {data[12 + i * 16 : 16 + i * 16].decode("ascii", "replace") for i in range(num_tables)}
    for req in ("head", "cmap", "name", "glyf"):
        if req not in tags:
            raise ValueError(f"Missing TTF table {req}")
    font = ImageFont.truetype(str(path), 16)
    _ = font.getbbox("KAIN_OS")


def verify_ffprobe(path: Path, expected_fmt: str) -> None:
    ffprobe = require_tool("ffprobe")
    res = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=format_name,duration", "-show_streams", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(res.stdout)
    streams = info.get("streams", [])
    if not streams:
        raise ValueError(f"No media streams in {path}")
    dur = float(info.get("format", {}).get("duration", 0))
    if dur <= 0.0:
        raise ValueError(f"Non-positive duration ({dur}) in {path}")


def verify_corpus(manifest: dict[str, Any] | None = None) -> dict[str, Any]:
    if manifest is None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    valid_counts: dict[str, int] = {}
    verified = 0
    corrupted_checked = 0
    tamil_seen = False
    hindi_seen = False

    for item in manifest["files"]:
        rel = item["path"]
        fpath = CORPUS_DIR / rel
        if not fpath.exists():
            raise FileNotFoundError(f"Missing fixture: {fpath}")
        actual_size = fpath.stat().st_size
        if actual_size != item["size_bytes"]:
            raise AssertionError(f"Size mismatch for {rel}: {actual_size} != {item['size_bytes']}")
        actual_sha = sha256_file(fpath)
        if actual_sha != item["sha256"]:
            raise AssertionError(f"SHA-256 mismatch for {rel}: {actual_sha} != {item['sha256']}")

        fmt = item["format"]
        cat = item["category"]
        is_valid = item["valid"]

        if is_valid:
            valid_counts[fmt] = valid_counts.get(fmt, 0) + 1
            if fmt in ("png", "jpg", "webp"):
                with Image.open(fpath) as im:
                    im.verify()
                with Image.open(fpath) as im:
                    im.load()
                    if cat == "photo":
                        ex = im.getexif()
                        assert ex.get(0x010F), f"Missing EXIF Make in {rel}"
                        assert ex.get(0x0110), f"Missing EXIF Model in {rel}"
                        exif_ifd = ex.get_ifd(0x8769)
                        assert exif_ifd.get(0x9003), f"Missing DateTimeOriginal in {rel}"
                        gps_ifd = ex.get_ifd(0x8825)
                        assert 2 in gps_ifd and 4 in gps_ifd, f"Missing GPS coordinates in {rel}"
            elif fmt in ("svg", "xml"):
                raw_text = fpath.read_text(encoding="utf-8")
                ET.fromstring(raw_text)
                if "தமிழ்" in raw_text:
                    tamil_seen = True
                if "हिन्दी" in raw_text:
                    hindi_seen = True
            elif fmt == "json":
                raw_text = fpath.read_text(encoding="utf-8")
                json.loads(raw_text)
                if "தமிழ்" in raw_text:
                    tamil_seen = True
                if "हिन्दी" in raw_text:
                    hindi_seen = True
            elif fmt == "csv":
                row_count = 0
                with fpath.open("r", encoding="utf-8", newline="") as cf:
                    reader = csv.reader(cf)
                    header = next(reader)
                    assert len(header) >= 3
                    for row in reader:
                        row_count += 1
                        if row_count <= 20:
                            joined = ",".join(row)
                            if "தமிழ்" in joined:
                                tamil_seen = True
                            if "हिन्दी" in joined:
                                hindi_seen = True
                assert row_count >= 1, f"Empty CSV: {rel}"
                if cat == "large":
                    assert actual_size > 50 * 1024 * 1024, f"Large file <= 50MB: {actual_size}"
            elif fmt in ("txt", "md"):
                raw_text = fpath.read_text(encoding="utf-8")
                assert len(raw_text.strip()) > 0
                if "தமிழ்" in raw_text:
                    tamil_seen = True
                if "हिन्दी" in raw_text:
                    hindi_seen = True
            elif fmt == "zip":
                with zipfile.ZipFile(fpath, "r") as zf:
                    bad = zf.testzip()
                    assert bad is None, f"Bad CRC in {rel}: {bad}"
                    assert len(zf.namelist()) >= 1
            elif fmt == "epub":
                with zipfile.ZipFile(fpath, "r") as zf:
                    bad = zf.testzip()
                    assert bad is None, f"Bad CRC in {rel}: {bad}"
                    names = zf.namelist()
                    assert names[0] == "mimetype"
                    assert zf.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
                    assert zf.read("mimetype") == b"application/epub+zip"
                    ET.fromstring(zf.read("META-INF/container.xml"))
                    ET.fromstring(zf.read("OEBPS/content.opf"))
                    ET.fromstring(zf.read("OEBPS/nav.xhtml"))
                    for name in names:
                        if name.endswith(".xhtml"):
                            ET.fromstring(zf.read(name))
            elif fmt == "docx":
                d = Document(str(fpath))
                assert len(d.paragraphs) >= 1
            elif fmt == "xlsx":
                wb = openpyxl.load_workbook(str(fpath), data_only=False)
                assert len(wb.sheetnames) >= 1
            elif fmt == "pptx":
                prs = Presentation(str(fpath))
                assert len(prs.slides) >= 1
            elif fmt == "pdf":
                verify_pdf_structure(fpath)
            elif fmt == "wav":
                with wave.open(str(fpath), "rb") as wf:
                    assert wf.getnframes() > 0 and wf.getframerate() > 0
            elif fmt in ("mp4", "webm", "mp3", "flac"):
                verify_ffprobe(fpath, fmt)
            elif fmt == "ttf":
                verify_ttf(fpath)
            else:
                raise ValueError(f"Unhandled valid format: {fmt}")
            verified += 1
        else:
            # Corrupted files MUST fail their strict parser cleanly without crashing
            failed_as_expected = False
            try:
                if fmt == "pdf":
                    verify_pdf_structure(fpath)
                elif fmt == "zip":
                    with zipfile.ZipFile(fpath, "r") as zf:
                        if zf.testzip() is not None:
                            raise ValueError("Corrupt CRC")
                elif fmt in ("png", "jpg"):
                    with Image.open(fpath) as im:
                        im.verify()
                elif fmt == "docx":
                    d = Document(str(fpath))
                    _ = [p.text for p in d.paragraphs]
            except Exception:
                failed_as_expected = True
            assert failed_as_expected, f"Corrupted fixture unexpectedly parsed cleanly: {rel}"
            corrupted_checked += 1

    # Check minimum >= 2 valid files per required format
    for req_fmt in REQUIRED_FORMATS:
        cnt = valid_counts.get(req_fmt, 0)
        assert cnt >= 2, f"Format '{req_fmt}' has only {cnt} valid files (need >= 2)"

    assert tamil_seen, "No Tamil (தமிழ்) fixture content verified"
    assert hindi_seen, "No Hindi (हिन्दी) fixture content verified"

    return {
        "total_files": len(manifest["files"]),
        "valid_verified": verified,
        "corrupted_verified_rejected": corrupted_checked,
        "valid_counts_by_format": dict(sorted(valid_counts.items())),
        "tamil_verified": tamil_seen,
        "hindi_verified": hindi_seen,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate and verify KAIN_OS file fixtures.")
    parser.add_argument("--verify", action="store_true", help="Only verify existing MANIFEST.json and files.")
    parser.add_argument("--skip-large", action="store_true", help="Skip regenerating >50 MB large file if present.")
    args = parser.parse_args()

    if args.verify:
        summary = verify_corpus()
        print("VERIFICATION PASSED:")
        print(json.dumps(summary, indent=2))
        return 0

    entries: list[dict[str, Any]] = []
    generate_images_and_photos(entries)
    generate_media(entries)
    generate_documents(entries)
    generate_text_and_notes(entries)
    generate_archives_and_fonts(entries)
    generate_corrupted(entries)
    generate_weird_names(entries)
    generate_large(entries, skip_large=args.skip_large)

    entries.sort(key=lambda e: e["path"])

    by_format: dict[str, int] = {}
    by_category: dict[str, int] = {}
    for e in entries:
        if e["valid"]:
            by_format[e["format"]] = by_format.get(e["format"], 0) + 1
        by_category[e["category"]] = by_category.get(e["category"], 0) + 1

    manifest = {
        "schema_version": 1,
        "corpus": "tests/fixtures/files",
        "generator": "tests/fixtures/files/generate_corpus.py",
        "total_files": len(entries),
        "valid_files": sum(1 for e in entries if e["valid"]),
        "corrupted_files": sum(1 for e in entries if not e["valid"]),
        "valid_counts_by_format": dict(sorted(by_format.items())),
        "counts_by_category": dict(sorted(by_category.items())),
        "files": entries,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    summary = verify_corpus(manifest)
    print(f"Generated {manifest['total_files']} fixtures and wrote {MANIFEST_PATH}")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
