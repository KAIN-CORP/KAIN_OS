"""Playwright E2E + Layout Audit + Review Screenshots for KAIN Files."""

from __future__ import annotations

import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "files"
REVIEW_ASSETS_DIR = REPO_ROOT / "docs" / "review" / "assets" / "files"
SLINT_MANIFEST = REPO_ROOT / "apps" / "slint" / "Cargo.toml"

IS_WINDOWS = sys.platform.startswith("win")


def _to_wsl_path(p: Path) -> str:
    s = str(p.resolve())
    if len(s) >= 2 and s[1] == ":":
        drive = s[0].lower()
        rest = s[2:].replace("\\", "/")
        return f"/mnt/{drive}{rest}"
    return s.replace("\\", "/")


def _ensure_host_binary() -> str:
    """Build native Linux kain-files binary in WSL2 (or native Linux) and return path."""
    if IS_WINDOWS:
        wsl_manifest = _to_wsl_path(SLINT_MANIFEST)
        target_dir = "/tmp/kain-files-host-target"
        bin_wsl = f"{target_dir}/release/kain-files"
        build_cmd = (
            f'export PATH="$HOME/.cargo/bin:$PATH"; '
            f'CARGO_TARGET_DIR="{target_dir}" '
            f'cargo build --release -p kain-files --manifest-path "{wsl_manifest}"'
        )
        res = subprocess.run(
            ["wsl", "-d", "Ubuntu-24.04", "--", "bash", "-c", build_cmd],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if res.returncode != 0:
            raise RuntimeError(f"WSL cargo build failed:\n{res.stderr}\n{res.stdout}")
        return bin_wsl
    else:
        target_dir = REPO_ROOT / "target" / "kain-files-host"
        res = subprocess.run(
            [
                "cargo",
                "build",
                "--release",
                "-p",
                "kain-files",
                "--manifest-path",
                str(SLINT_MANIFEST),
                "--target-dir",
                str(target_dir),
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if res.returncode != 0:
            raise RuntimeError(f"cargo build failed:\n{res.stderr}")
        return str(target_dir / "release" / "kain-files")


class KainFilesServer:
    def __init__(self, bin_path: str, root_dir: Path, extra_env: dict[str, str] | None = None):
        self.bin_path = bin_path
        self.root_dir = root_dir
        self.extra_env = extra_env or {}
        self.proc: subprocess.Popen | None = None
        self.url: str = ""
        self.port: int = 0
        self.token: str = ""

    def __enter__(self) -> "KainFilesServer":
        if IS_WINDOWS:
            wsl_root = _to_wsl_path(self.root_dir)
            env_prefix = " ".join(f'{k}="{v}"' for k, v in self.extra_env.items())
            cmd_str = f'{env_prefix} "{self.bin_path}" --server-only --root="{wsl_root}"'
            self.proc = subprocess.Popen(
                ["wsl", "-d", "Ubuntu-24.04", "--", "bash", "-c", cmd_str],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
        else:
            env = os.environ.copy()
            env.update(self.extra_env)
            self.proc = subprocess.Popen(
                [self.bin_path, "--server-only", f"--root={self.root_dir}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                env=env,
            )

        assert self.proc.stdout is not None
        deadline = time.monotonic() + 20.0
        line = ""
        while time.monotonic() < deadline:
            line = self.proc.stdout.readline().strip()
            if line:
                break
            if self.proc.poll() is not None:
                err = self.proc.stderr.read() if self.proc.stderr else ""
                raise RuntimeError(f"kain-files exited early ({self.proc.returncode}): {err}")
            time.sleep(0.05)

        info = json.loads(line)
        self.url = info["url"]
        self.port = int(info["port"])
        self.token = info["token"]

        # Wait until Windows->WSL2 localhost forwarder accepts TCP connections
        ready_deadline = time.monotonic() + 8.0
        while time.monotonic() < ready_deadline:
            if self.proc.poll() is not None:
                err = self.proc.stderr.read() if self.proc.stderr else ""
                raise RuntimeError(f"kain-files exited ({self.proc.returncode}): {err}")
            try:
                code, _, _ = _http_get(
                    f"http://127.0.0.1:{self.port}/api/v1/health",
                    {"X-Kain-Token": self.token},
                )
                if code == 200:
                    return self
            except Exception:
                pass
            time.sleep(0.1)
        raise RuntimeError(f"kain-files port {self.port} did not become reachable")

    def __exit__(self, *args) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()


@pytest.fixture(scope="module")
def kain_files_bin() -> str:
    return _ensure_host_binary()


def _http_get(url: str, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()


def _launch_browser(p):
    for channel in ("msedge", "chrome", None):
        try:
            if channel:
                return p.chromium.launch(channel=channel, headless=True)
            return p.chromium.launch(headless=True)
        except Exception:
            continue
    raise RuntimeError("No Chromium/Edge browser available for Playwright")


def _audit_dom_geometry(page, viewport_w: int) -> dict:
    return page.evaluate(
        """(vw) => {
          const docOverflow = document.documentElement.scrollWidth > window.innerWidth + 1;
          const issues = [];
          const checkVisible = (el) => {
            const st = getComputedStyle(el);
            if (st.display === 'none' || st.visibility === 'hidden' || st.opacity === '0') return false;
            const r = el.getBoundingClientRect();
            return r.width > 0 && r.height > 0;
          };

          // Check buttons / controls for text clipping and touch targets
          const controls = Array.from(document.querySelectorAll('.topbar .btn, .topbar .icon-btn, .topbar .select-ctrl, .chooser-banner .btn'));
          const rects = [];
          let minTouch = 999;
          for (const c of controls) {
            if (!checkVisible(c)) continue;
            const r = c.getBoundingClientRect();
            if (r.right > window.innerWidth + 2 || r.left < -2) {
              issues.push('oob:' + (c.id || c.textContent.trim()));
            }
            if (vw < 1200 && r.height < 43.5) {
              issues.push(`small_touch:${c.id || c.textContent.trim()}=${Math.round(r.height)}`);
            }
            minTouch = Math.min(minTouch, r.height);
            rects.push({ id: c.id || c.textContent.trim(), r });
          }

          let overlaps = 0;
          for (let i = 0; i < rects.length; i++) {
            for (let j = i + 1; j < rects.length; j++) {
              const a = rects[i].r;
              const b = rects[j].r;
              const ix = Math.min(a.right, b.right) - Math.max(a.left, b.left);
              const iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
              if (ix > 2 && iy > 2) {
                overlaps++;
                issues.push(`overlap:${rects[i].id}+${rects[j].id}`);
              }
            }
          }
          return {
            docOverflow,
            overlaps,
            minTouch: minTouch === 999 ? 0 : Math.round(minTouch),
            issues,
          };
        }""",
        viewport_w,
    )


def _save_compact_shot(page, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw = out_path.with_suffix(".raw.png")
    page.screenshot(path=str(raw), full_page=False)
    with Image.open(raw) as im:
        im = im.convert("RGB")
        im.thumbnail((960, 960))
        im.save(out_path, format="PNG", optimize=True)
    raw.unlink(missing_ok=True)


def test_security_token_and_range_streaming(kain_files_bin: str) -> None:
    with tempfile.TemporaryDirectory(prefix="kf_sec_") as td:
        root = Path(td) / "fixtures"
        shutil.copytree(FIXTURES_DIR, root)
        with KainFilesServer(
            kain_files_bin, root, {"KAIN_FILES_TOKEN": "testtoken_deterministic_123456"}
        ) as srv:
            base = f"http://127.0.0.1:{srv.port}"
            # Unauthenticated -> 401
            code, _, _ = _http_get(f"{base}/api/v1/list")
            assert code == 401
            code_root, _, _ = _http_get(f"{base}/")
            assert code_root == 401

            # Authenticated -> 200
            hdr = {"X-Kain-Token": srv.token}
            code_ok, _, body = _http_get(f"{base}/api/v1/health", hdr)
            assert code_ok == 200
            assert json.loads(body)["ok"] is True

            # Traversal -> 403
            code_trav, _, _ = _http_get(f"{base}/api/v1/stat?path=../../etc/passwd", hdr)
            assert code_trav == 403

            # Range request 206 Partial Content on WAV/MP4
            code_rng, rng_hdrs, rng_body = _http_get(
                f"{base}/api/v1/stream?path=media/sine_880hz.wav",
                {**hdr, "Range": "bytes=0-1023"},
            )
            assert code_rng == 206
            assert len(rng_body) == 1024
            assert "bytes 0-1023/" in rng_hdrs.get("content-range", "")


def test_10k_files_load_and_search_perf(kain_files_bin: str) -> None:
    if IS_WINDOWS:
        # Generate 10k files inside WSL native tmpfs/ext4 so we measure real Linux indexing (<1s)
        # rather than Windows->WSL2 9p filesystem translation overhead.
        wsl_root = f"/tmp/kf_10k_{os.getpid()}"
        prep_py = (
            f"import os, pathlib; r=pathlib.Path({wsl_root!r}); r.mkdir(parents=True, exist_ok=True); "
            f"[((r/f'folder_{{d:02d}}').mkdir(exist_ok=True), [(r/f'folder_{{d:02d}}'/f'rec_{{d:02d}}_{{f:04d}}.txt').write_text('k') for f in range(500)]) for d in range(20)]; "
            f"(r/'folder_09'/'special_tamil_needle.txt').write_text('needle')"
        )
        subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "python3", "-c", prep_py], check=True)
        try:
            proc = subprocess.Popen(
                ["wsl", "-d", "Ubuntu-24.04", "--", kain_files_bin, "--server-only", f"--root={wsl_root}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            try:
                assert proc.stdout is not None
                info = json.loads(proc.stdout.readline().strip())
                hdr = {"X-Kain-Token": info["token"]}
                _, _, hbody = _http_get(f"http://127.0.0.1:{info['port']}/api/v1/health", hdr)
                h = json.loads(hbody)
                assert h["index_count"] >= 10000
                assert h["index_ms"] < 1000, f"10k index_ms={h['index_ms']} ms (expected <1000ms)"

                code, _, sbody = _http_get(
                    f"http://127.0.0.1:{info['port']}/api/v1/search?q=special_tamil_needle", hdr
                )
                assert code == 200
                sdata = json.loads(sbody)
                assert any(hit["name"] == "special_tamil_needle.txt" for hit in sdata["hits"])
                assert sdata["elapsed_ms"] < 100, f"Core search took {sdata['elapsed_ms']} ms"
            finally:
                proc.terminate()
                proc.wait(timeout=3)
        finally:
            subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "rm", "-rf", wsl_root], check=False)
        return

    with tempfile.TemporaryDirectory(prefix="kf_10k_") as td:
        root = Path(td)
        for d in range(20):
            sub = root / f"folder_{d:02d}"
            sub.mkdir()
            for f in range(500):
                (sub / f"rec_{d:02d}_{f:04d}.txt").write_text("k", encoding="utf-8")
        (root / "folder_09" / "special_tamil_needle.txt").write_text("needle", encoding="utf-8")

        with KainFilesServer(kain_files_bin, root) as srv:
            hdr = {"X-Kain-Token": srv.token}
            _, _, hbody = _http_get(f"http://127.0.0.1:{srv.port}/api/v1/health", hdr)
            h = json.loads(hbody)
            assert h["index_count"] >= 10000
            assert h["index_ms"] < 1000, f"10k index_ms={h['index_ms']} ms"

            code, _, sbody = _http_get(
                f"http://127.0.0.1:{srv.port}/api/v1/search?q=special_tamil_needle", hdr
            )
            assert code == 200
            sdata = json.loads(sbody)
            assert any(hit["name"] == "special_tamil_needle.txt" for hit in sdata["hits"])
            assert sdata["elapsed_ms"] < 100, f"Core search took {sdata['elapsed_ms']} ms"


def test_e2e_playwright_viewports_fixtures_and_review_shots(kain_files_bin: str) -> None:
    REVIEW_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kf_e2e_") as td:
        root = Path(td) / "corpus"
        shutil.copytree(FIXTURES_DIR, root)
        # The deterministic 52 MiB sample is intentionally excluded from Git.
        # Run the copied generator so the repository itself remains untouched.
        large_csv = root / "large" / "large_dataset_52mb.csv"
        if not large_csv.exists():
            runpy.run_path(str(root / "generate_corpus.py"))["generate_large"]([])
        manifest = json.loads((root / "MANIFEST.json").read_text(encoding="utf-8"))
        expected = next(item for item in manifest["files"]
                        if item["path"] == large_csv.relative_to(root).as_posix())
        with large_csv.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == expected["sha256"]


        with KainFilesServer(kain_files_bin, root) as srv:
            with sync_playwright() as p:
                browser = _launch_browser(p)
                try:
                    # 1. Desktop 1366x768 full feature walkthrough
                    ctx = browser.new_context(viewport={"width": 1366, "height": 768})
                    page = ctx.new_page()
                    page_errors: list[str] = []
                    page.on("pageerror", lambda err: page_errors.append(str(err)))

                    page.goto(srv.url, wait_until="networkidle")
                    page.wait_for_selector(".file-row")
                    audit_desktop = _audit_dom_geometry(page, 1366)
                    assert not audit_desktop["docOverflow"], audit_desktop
                    assert audit_desktop["overlaps"] == 0, audit_desktop
                    assert not audit_desktop["issues"], audit_desktop
                    _save_compact_shot(page, REVIEW_ASSETS_DIR / "desktop_1366x768_files.png")

                    # Open documents/ -> project_specification.docx (fidelity banner + Tamil/Hindi)
                    page.locator(".file-row", has_text="documents").click()
                    page.wait_for_selector('.file-row:has-text("project_specification.docx")')
                    page.locator('.file-row', has_text="project_specification.docx").click()
                    page.wait_for_selector("#pv-banner:not(.hidden)")
                    assert "OOXML v1" in page.locator("#pv-banner").inner_text()
                    _save_compact_shot(page, REVIEW_ASSETS_DIR / "desktop_1366x768_docx_preview.png")

                    # Check XLSX, PPTX, EPUB, PDF
                    for doc_name in [
                        "budget_metrics_2026.xlsx",
                        "kain_os_briefing.pptx",
                        "kain_handbook.epub",
                        "kain_architecture_overview.pdf",
                    ]:
                        page.locator(".file-row", has_text=doc_name).click()
                        page.wait_for_function(
                            "(expected) => document.getElementById('pv-title')?.textContent === expected",
                            arg=doc_name,
                            timeout=10000,
                        )

                    # Test 52MB CSV streaming chunked view
                    page.locator(".crumb-btn", has_text="Root").click()
                    page.locator(".file-row", has_text="large").click()
                    page.wait_for_selector('.file-row:has-text("large_dataset_52mb.csv")')
                    page.locator(".file-row", has_text="large_dataset_52mb.csv").click()
                    page.wait_for_selector(".data-table tbody tr")
                    page.locator("button:has-text('Load Next 256 KB Chunk')").click()
                    page.wait_for_selector(".data-table tbody tr")

                    # Test weird_names (Tamil/Hindi/emoji/236-char path)
                    page.locator(".crumb-btn", has_text="Root").click()
                    page.locator(".file-row", has_text="weird_names").click()
                    for wname in ["தமிழ்_ஆவணம்.txt", "हिन्दी_फ़ाइल.md", "🚀_notes_📄.txt"]:
                        page.locator(".file-row", has_text=wname).click()
                        page.wait_for_function(
                            "(expected) => document.getElementById('pv-title')?.textContent === expected",
                            arg=wname,
                            timeout=10000,
                        )

                    # Test corrupted files show graceful CORRUPT_OR_UNSUPPORTED banner
                    page.locator(".crumb-btn", has_text="Root").click()
                    page.locator(".file-row", has_text="corrupted").click()
                    for bad in [
                        "bad_magic.jpg",
                        "corrupt_archive.zip",
                        "malformed.docx",
                        "truncated.pdf",
                        "zero_byte.png",
                    ]:
                        page.locator(".file-row", has_text=bad).click()
                        page.wait_for_selector(".error-card")
                        assert "CORRUPT_OR_UNSUPPORTED" in page.locator(".error-card").inner_text()

                    # Test Photos & Light Theme + EXIF scrub
                    page.locator("#btn-theme").click()
                    page.locator('.nav-item[data-cat="photos"]').click()
                    page.wait_for_selector('.file-row:has-text("chennai_marina_2026.jpg")')
                    page.locator(".file-row", has_text="chennai_marina_2026.jpg").click()
                    page.wait_for_selector("text=KAIN Optics")
                    _save_compact_shot(page, REVIEW_ASSETS_DIR / "desktop_1366x768_light_photos.png")
                    page.locator("#btn-theme").click()

                    # Test Media (audio/video) & Archive extract
                    page.locator('.nav-item[data-cat="audio"]').click()
                    page.wait_for_selector('.file-row:has-text("sine_880hz.wav")')
                    page.locator(".file-row", has_text="sine_880hz.wav").click()
                    page.wait_for_selector("audio.pv-media")

                    page.locator('.nav-item[data-cat="archives"]').click()
                    page.wait_for_selector('.file-row:has-text("sample_bundle.zip")')
                    page.locator(".file-row", has_text="sample_bundle.zip").click()
                    page.wait_for_selector("button:has-text('Extract Safely')")

                    # Test Notes, Safe Folder, Trash, Storage, Share
                    page.locator('.nav-item[data-nav="notes"]').click()
                    page.wait_for_selector("#note-editor")
                    page.fill("#note-name-input", "qa_note.md")
                    page.fill("#note-editor", "# QA Note\n\nVerified atomic save.")
                    page.locator("#btn-note-save").click()
                    page.wait_for_timeout(150)

                    page.locator('.nav-item[data-nav="safe"]').click()
                    page.fill("#safe-pass-input", "e2e-safe-pass-2026")
                    page.locator("#btn-safe-unlock").click()
                    page.wait_for_selector("#safe-unlocked-card:not(.hidden)")
                    page.fill("#safe-seal-name", "vault_secret.txt")
                    page.fill("#safe-seal-text", "Top Secret AEAD")
                    page.locator("#btn-safe-seal").click()
                    page.wait_for_selector("button:has-text('Decrypt & View')")
                    page.locator("button:has-text('Decrypt & View')").first.click()
                    page.wait_for_selector("#safe-opened-view:not(.hidden)")
                    assert "Top Secret AEAD" in page.locator("#safe-opened-view").inner_text()

                    page.locator('.nav-item[data-nav="storage"]').click()
                    page.wait_for_selector("text=By Category")
                    page.locator('.nav-item[data-nav="share"]').click()
                    page.locator("#btn-share-start").click()
                    page.wait_for_selector("text=Receiver Listening")

                    # Keyboard-only navigation test
                    page.locator('.nav-item[data-cat="all"]').click()
                    page.wait_for_selector(".file-row")
                    page.keyboard.press("/")
                    page.keyboard.type("welcome_note")
                    page.wait_for_selector('.file-row:has-text("welcome_note.md")')
                    page.locator("#search-input").blur()
                    page.keyboard.press("ArrowDown")
                    page.keyboard.press("Enter")
                    page.wait_for_selector("#pv-title")

                    assert not page_errors, f"Uncaught JS errors: {page_errors}"
                    ctx.close()

                    # 2. Tablet 820x1180 audit & screenshot
                    ctx_tab = browser.new_context(viewport={"width": 820, "height": 1180})
                    ptab = ctx_tab.new_page()
                    ptab.goto(srv.url, wait_until="networkidle")
                    ptab.wait_for_selector(".file-row")
                    audit_tab = _audit_dom_geometry(ptab, 820)
                    assert not audit_tab["docOverflow"], audit_tab
                    assert audit_tab["overlaps"] == 0, audit_tab
                    assert audit_tab["minTouch"] >= 44, audit_tab
                    assert not audit_tab["issues"], audit_tab
                    _save_compact_shot(ptab, REVIEW_ASSETS_DIR / "tablet_820x1180_files.png")
                    ctx_tab.close()

                    # 3. Phone 390x844 audit & screenshot + corrupt error banner
                    ctx_ph = browser.new_context(viewport={"width": 390, "height": 844})
                    pph = ctx_ph.new_page()
                    pph.goto(srv.url, wait_until="networkidle")
                    pph.wait_for_selector(".file-row")
                    audit_ph = _audit_dom_geometry(pph, 390)
                    assert not audit_ph["docOverflow"], audit_ph
                    assert audit_ph["overlaps"] == 0, audit_ph
                    assert audit_ph["minTouch"] >= 44, audit_ph
                    assert not audit_ph["issues"], audit_ph
                    _save_compact_shot(pph, REVIEW_ASSETS_DIR / "phone_390x844_files.png")

                    pph.locator(".file-row", has_text="corrupted").click()
                    pph.wait_for_selector('.file-row:has-text("truncated.pdf")')
                    pph.locator(".file-row", has_text="truncated.pdf").click()
                    pph.wait_for_selector(".error-card")
                    _save_compact_shot(pph, REVIEW_ASSETS_DIR / "phone_390x844_corrupt_banner.png")
                    ctx_ph.close()
                finally:
                    browser.close()

        # Verify total review assets <= 2 MB
        total_bytes = sum(f.stat().st_size for f in REVIEW_ASSETS_DIR.glob("*.png"))
        assert total_bytes <= 2 * 1024 * 1024, f"Review assets too large: {total_bytes}"
