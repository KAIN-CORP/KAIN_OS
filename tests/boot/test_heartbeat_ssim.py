#!/usr/bin/env python3
"""
test_heartbeat_ssim.py — Milestone M4 Heartbeat Boot Verification Suite.

Verifies:
  1. All 30 golden frames exist in boot/golden/ (10 timestamps x 3 sizes).
  2. Native C kain-splash achieves Wang et al. (2004) SSIM >= 0.95 on all 30 frames.
  3. Zero text bounding-box overlap, OBSIDIAN NEON >= 14 px below wordmark, buttons hidden in ?t= mode.
  4. Native startup + frame render overhead < 300 ms.
  5. Variants (--reduced-motion, --shutdown, --restart, --theme=simple) & Windows preview launcher work cleanly.
  6. Generates boot/golden/heartbeat_frame_strip.png for visual read_file inspection.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
GOLDEN_DIR = ROOT / "boot" / "golden"
SPLASH_BIN = ROOT / "boot" / "splash" / "kain-splash"
INDEX_HTML = ROOT / "boot" / "themes" / "heartbeat" / "index.html"
FRAME_STRIP_PATH = GOLDEN_DIR / "heartbeat_frame_strip.png"

TIMESTAMPS = ["0.2", "0.7", "1.5", "2.5", "3.5", "4.6", "5.0", "5.4", "6.0", "8.0"]
SIZES = [(390, 844), (820, 1180), (1366, 768)]


def _to_wsl_path(p: Path) -> str:
    s = str(p.resolve())
    if len(s) >= 2 and s[1] == ":":
        drive = s[0].lower()
        rest = s[2:].replace("\\", "/")
        return f"/mnt/{drive}{rest}"
    return s


def _run_splash(args: list[str]) -> float:
    """Run kain-splash (via WSL2 /tmp staging on Windows or directly on Linux) and return wall ms."""
    if os.name == "nt":
        wsl_bin = _to_wsl_path(SPLASH_BIN)
        # Stage binary and output PNG inside Linux /tmp so we measure real ELF startup +
        # render + PNG-write on Linux ext4/tmpfs without Windows<->WSL2 9p translation delay,
        # then copy the resulting PNG back to the Windows path for SSIM verification.
        arg_specs: list[tuple[str, str | None]] = []
        for a in args:
            if len(a) >= 2 and a[1] == ":":
                arg_specs.append(("out", _to_wsl_path(Path(a))))
            else:
                arg_specs.append(("lit", a))
        py_cmd = "\n".join([
            "import os, shutil, subprocess, tempfile, time",
            f"src = {wsl_bin!r}",
            "staged = '/tmp/kain_splash_test_bin'",
            "st_src = os.stat(src)",
            "need_copy = (not os.path.exists(staged)) or (os.stat(staged).st_size != st_src.st_size) or (os.stat(staged).st_mtime_ns != st_src.st_mtime_ns)",
            "if need_copy:",
            "    shutil.copy2(src, staged)",
            "    os.chmod(staged, 0o755)",
            "copies = []",
            "cmd = [staged]",
            f"specs = {arg_specs!r}",
            "tmp_dir = tempfile.mkdtemp(prefix='kain_splash_out_', dir='/tmp')",
            "try:",
            "    for idx, (kind, val) in enumerate(specs):",
            "        if kind == 'out':",
            "            tmp_out = os.path.join(tmp_dir, f'frame_{idx}.png')",
            "            cmd.append(tmp_out)",
            "            copies.append((tmp_out, val))",
            "        else:",
            "            cmd.append(val)",
            "    t0 = time.perf_counter()",
            "    subprocess.run(cmd, check=True)",
            "    ms = (time.perf_counter() - t0) * 1000.0",
            "    for tmp_out, win_dest in copies:",
            "        shutil.copyfile(tmp_out, win_dest)",
            "    print(f'MS={ms:.2f}')",
            "finally:",
            "    shutil.rmtree(tmp_dir, ignore_errors=True)",
        ])
        res = subprocess.run(["wsl", "python3", "-c", py_cmd], capture_output=True, text=True, check=True)
        for line in res.stdout.splitlines():
            if line.startswith("MS="):
                return float(line[3:])
        return 0.0
    t0 = time.perf_counter()
    subprocess.run([str(SPLASH_BIN), *args], check=True)
    return (time.perf_counter() - t0) * 1000.0


def _gaussian_kernel_1d(size: int = 11, sigma: float = 1.5) -> np.ndarray:
    coords = np.arange(size, dtype=np.float64) - (size - 1) / 2.0
    k = np.exp(-(coords ** 2) / (2.0 * sigma ** 2))
    return k / k.sum()


def _separable_blur(arr: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Vectorized valid-mode 2D separable convolution matching Wang et al. (2004)."""
    n = len(k)
    # Convolve along rows (axis=1)
    h, w = arr.shape
    out_w = w - n + 1
    acc = np.zeros((h, out_w), dtype=np.float64)
    for i in range(n):
        acc += k[i] * arr[:, i : i + out_w]
    # Convolve along cols (axis=0)
    out_h = h - n + 1
    res = np.zeros((out_h, out_w), dtype=np.float64)
    for i in range(n):
        res += k[i] * acc[i : i + out_h, :]
    return res


def wang_ssim(img1: np.ndarray, img2: np.ndarray) -> float:
    """Exact Wang et al. (2004) IEEE TIP SSIM (11x11 Gaussian sigma=1.5, L=255)."""
    assert img1.shape == img2.shape
    k = _gaussian_kernel_1d(11, 1.5)
    c1 = (0.01 * 255.0) ** 2
    c2 = (0.03 * 255.0) ** 2
    x = img1.astype(np.float64)
    y = img2.astype(np.float64)
    ch_scores: list[float] = []
    for ch in range(3):
        xc = x[..., ch]
        yc = y[..., ch]
        mux = _separable_blur(xc, k)
        muy = _separable_blur(yc, k)
        mux2 = mux * mux
        muy2 = muy * muy
        muxy = mux * muy
        sx2 = _separable_blur(xc * xc, k) - mux2
        sy2 = _separable_blur(yc * yc, k) - muy2
        sxy = _separable_blur(xc * yc, k) - muxy
        num = (2.0 * muxy + c1) * (2.0 * sxy + c2)
        den = (mux2 + muy2 + c1) * (sx2 + sy2 + c2)
        ch_scores.append(float((num / den).mean()))
    return float(np.mean(ch_scores))


def _boxes_overlap(a: dict, b: dict) -> bool:
    return not (a["right"] <= b["left"] + 0.5 or b["right"] <= a["left"] + 0.5 or
                a["bottom"] <= b["top"] + 0.5 or b["bottom"] <= a["top"] + 0.5)


def test_single_ignition_ring_and_pure_black_contract():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert "rr*.82" not in html and "rr * 0.82" not in html, "Secondary concentric ring must be removed"
    assert "--bg:#000" in html or "--bg: #000" in html
    assert "hasFixedT" in html and "window.__KAIN_READY" in html


def test_golden_manifest_zero_text_overlap():
    manifest_path = GOLDEN_DIR / "manifest.json"
    assert manifest_path.is_file(), f"Missing {manifest_path}"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(manifest) == 30, f"Expected 30 manifest entries, got {len(manifest)}"

    for name, info in manifest.items():
        assert info["btns_display"] == "none", f"Overlay buttons not hidden in {name}"
        assert info["lead_bottom"] <= info["num_top"] + 0.5, f"HUD lead overlaps bpm in {name}"
        gap = info["small_top"] - info["wm_bottom"]
        assert gap >= 13.5, f"OBSIDIAN NEON spacing < 14px in {name}: {gap}"
        boxes = info["boxes"]
        visible = [(k, v) for k, v in boxes.items() if v["opacity"] > 0.05]
        for i in range(len(visible)):
            for j in range(i + 1, len(visible)):
                k1, b1 = visible[i]
                k2, b2 = visible[j]
                assert not _boxes_overlap(b1, b2), f"DOM boxes {k1} & {k2} overlap in {name}: {b1} vs {b2}"


def test_native_splash_ssim_30_frames_and_timing():
    assert SPLASH_BIN.is_file(), f"Missing compiled binary {SPLASH_BIN}"

    scores: list[tuple[str, float, float]] = []
    strip_pairs: list[tuple[str, Image.Image, Image.Image]] = []
    strip_targets = {
        (390, 844, "2.5"),
        (390, 844, "5.4"),
        (1366, 768, "0.7"),
        (1366, 768, "2.5"),
        (1366, 768, "5.0"),
        (1366, 768, "8.0"),
    }

    with tempfile.TemporaryDirectory(prefix="kain_ssim_") as td:
        td_path = Path(td)
        for w, h in SIZES:
            for t in TIMESTAMPS:
                golden_p = GOLDEN_DIR / f"heartbeat_{w}x{h}_t{t}.png"
                assert golden_p.is_file(), f"Missing golden frame {golden_p}"
                native_p = td_path / f"native_{w}x{h}_t{t}.png"

                ms = _run_splash(["--render-png", str(w), str(h), t, str(native_p)])
                assert native_p.is_file(), f"kain-splash failed to emit {native_p}"
                assert ms < 300.0, f"Startup+render overhead {ms:.1f} ms >= 300 ms for {w}x{h} t={t}"

                g_pil = Image.open(golden_p).convert("RGB")
                n_pil = Image.open(native_p).convert("RGB")
                g_arr = np.asarray(g_pil)
                n_arr = np.asarray(n_pil)

                # Verify pure black #000000 background pixels dominate outside ECG/grid lines
                pure_black_frac = float((n_arr == 0).all(axis=2).mean())
                assert pure_black_frac > 0.35, f"Insufficient pure black #000000 background ({pure_black_frac:.2f}) in {w}x{h} t={t}"

                score = wang_ssim(g_arr, n_arr)
                scores.append((f"{w}x{h}_t{t}", score, ms))
                assert score >= 0.95, f"SSIM {score:.4f} < 0.95 on {w}x{h} t={t}"

                if (w, h, t) in strip_targets:
                    strip_pairs.append((f"{w}x{h} t={t}s SSIM={score:.4f}", g_pil, n_pil))

    # Build visual frame-strip PNG for read_file inspection
    thumb_w, thumb_h = 340, 210
    pad = 14
    header_h = 26
    cols = 2  # Golden vs Native
    rows = len(strip_pairs)
    canvas = Image.new("RGB", (cols * thumb_w + (cols + 1) * pad, rows * (thumb_h + header_h) + pad), (12, 12, 18))
    draw = ImageDraw.Draw(canvas)
    for row_idx, (label, g_img, n_img) in enumerate(strip_pairs):
        y0 = pad + row_idx * (thumb_h + header_h)
        draw.text((pad, y0 + 4), f"GOLDEN | {label}", fill=(167, 139, 250))
        draw.text((pad * 2 + thumb_w, y0 + 4), f"NATIVE kain-splash | {label}", fill=(236, 72, 153))
        g_thumb = g_img.copy()
        g_thumb.thumbnail((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        n_thumb = n_img.copy()
        n_thumb.thumbnail((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        gx = pad + (thumb_w - g_thumb.width) // 2
        nx = pad * 2 + thumb_w + (thumb_w - n_thumb.width) // 2
        gy = y0 + header_h + (thumb_h - g_thumb.height) // 2
        canvas.paste(g_thumb, (gx, gy))
        canvas.paste(n_thumb, (nx, gy))
    canvas.save(FRAME_STRIP_PATH)

    ssim_vals = [s[1] for s in scores]
    ms_vals = [s[2] for s in scores]
    print(
        f"\nSSIM summary (n={len(scores)}): min={min(ssim_vals):.4f}, "
        f"mean={np.mean(ssim_vals):.4f}, max={max(ssim_vals):.4f}; "
        f"latency min={min(ms_vals):.1f}ms max={max(ms_vals):.1f}ms"
    )


def test_splash_variants_and_preview_launcher():
    with tempfile.TemporaryDirectory(prefix="kain_var_") as td:
        td_path = Path(td)
        rm_p = td_path / "reduced.png"
        sd_p = td_path / "shutdown.png"
        rs_p = td_path / "restart.png"
        sm_p = td_path / "simple.png"

        _run_splash(["--reduced-motion", "--render-png", "800", "480", "1.0", str(rm_p)])
        _run_splash(["--shutdown", "--render-png", "800", "480", "0.0", str(sd_p)])
        _run_splash(["--restart", "--render-png", "800", "480", "0.0", str(rs_p)])
        _run_splash(["--theme=simple", "--render-png", "800", "480", "2.0", str(sm_p)])

        for p in (rm_p, sd_p, rs_p, sm_p):
            assert p.is_file() and p.stat().st_size > 1000
        # Verify shutdown and restart differ in rendered status text
        assert not np.array_equal(np.asarray(Image.open(sd_p)), np.asarray(Image.open(rs_p)))

    if os.name == "nt":
        res = subprocess.run([sys.executable, str(ROOT / "boot" / "preview_win.py"), "--check"],
                             capture_output=True, text=True, check=True)
        assert "PREVIEW_OK" in res.stdout
