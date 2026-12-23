# KAIN Files (`M5_KAIN_FILES`) — Engineering & Visual Review

**Date:** `2026-12-22`  
**Status:** `VERIFIED-ON-HOST` (Rust `kain-files-core` unit/corpus/10k-perf suite + Playwright E2E across `390x844`, `820x1180`, `1366x768`; `x86_64` & `aarch64` Buildroot cross-builds clean). Target VM boot/WebKitGTK rendering (`VERIFIED-ON-VM`) is deferred to Milestone 4 (`M7_BUILDROOT_QEMU_DOCS`).

---

## 1. Architecture Summary (`docs/STACK_DECISION.md`)

- **`apps/kain-files-core/` (OS-independent Rust Library Crate):**
  - **Indexing & Search:** Bundled `rusqlite` (`SQLite FTS5` with `unicode61` tokenizer + WAL mode) + `Tantivy` (`15 MB` bounded RAM writer). Indexes `10,000+` files in `< 1 s` on Linux ext4/tmpfs and searches in `< 100 ms`.
  - **Crash-Safe Operations & Undo:** Atomic writes (`<target>.kain_tmp.<pid>.<seq>` -> `sync_all` -> `rename` -> parent dir fsync), SQLite `undo_log` (`POST /api/v1/undo`), XDG Trash (`<data>/Trash/files` + `<data>/Trash/info/*.trashinfo` 30-day retention + restore/empty), batch rename, SHA-256 + BLAKE3 checksums, Zip-Slip-safe ZIP extraction, and root-contained path canonicalization (`PATH_TRAVERSAL` rejection).
  - **Storage, Safe Folder, Nearby Share:** Category & duplicate SHA-256 analyzer + junk cleaner, `/proc/mounts` + `/sys/block` mount probe, `ChaCha20-Poly1305` + `Argon2` Safe Folder (gated by `/run/kain/auth.sock` when active), and `X25519` + `ChaCha20-Poly1305` E2E loopback Nearby Share.
  - **Viewers & v1 Editors:** Streaming chunked viewer for `>50 MB` CSV/text (`large_dataset_52mb.csv`), Markdown (`pulldown-cmark`), OOXML `.docx` (`docx-rs`), `.xlsx`/`.ods` (`calamine`), `.pptx`/`.epub` (`zip` + `quick-xml`) with explicit OOXML v1 fidelity banners + v1 DOCX/XLSX/MD/Notes editing, PDF metadata/page-count + `qpdf`/`poppler` integration, EXIF + PNG chunk parsing + thumbnail cache + non-destructive rotate/crop/exposure/EXIF-scrub export (`image` + `kamadak-exif`), HTTP `206 Partial Content` range streaming for audio/video, and zero-panic `CORRUPT_OR_UNSUPPORTED` handling.
- **`apps/slint/crates/kain-files/` (Loopback Server + Unified SPA + GTK3/WebKitGTK Host):**
  - Strictly binds `127.0.0.1:<port>` with per-launch 256-bit CSPRNG token (`X-Kain-Token`, `Authorization: Bearer`, `HttpOnly; SameSite=Strict` cookie, and `Host`/`Origin` validation).
  - Serves ONE responsive Obsidian Neon Dark / Nordic Slate Light SPA (`ui/themes/tokens.json` tokens), virtualized list/grid for `10k+` entries, `>= 44px` touch targets on `< 1200px`, `--server-only`, `--chooser` (`kain-portal` `CONTENT_OPEN`), `kain-notes` dispatch, and conditional `GTK3 + WebKitGTK 2.44.2` Wayland window (`#[cfg(all(target_os = "linux", has_webkitgtk))]`) with Slint `KainFilesApp` fallback when `webkit2gtk-4.1` is absent (`aarch64` pre-M7).

---

## 2. Visual & Layout Audit (`docs/review/assets/files/`, ~532 KB total)

| Viewport / Theme | Screenshot | Audit Findings |
| :--- | :--- | :--- |
| **Desktop `1366x768` (Obsidian Neon Dark)** | ![Desktop Root](assets/files/desktop_1366x768_files.png) | 3-column layout (sidebar, virtualized list, inspector); `0` overlaps, `0` clips, `0` horizontal overflow. |
| **Desktop `1366x768` (DOCX Preview + Fidelity Banner)** | ![DOCX Preview](assets/files/desktop_1366x768_docx_preview.png) | Explicit OOXML v1 banner visible; Tamil (`தமிழ்`) and Hindi (`हिन्दी`) render cleanly without clipping; dark-mode checkboxes styled via `color-scheme: dark`. |
| **Desktop `1366x768` (Nordic Slate Light + Photos EXIF)** | ![Photos Light](assets/files/desktop_1366x768_light_photos.png) | High-contrast Nordic Slate tokens; displays EXIF Make/Model/Date/GPS and non-destructive EXIF-scrub export control. |
| **Tablet `820x1180` (Collapsed Drawer + Touch Targets)** | ![Tablet Files](assets/files/tablet_820x1180_files.png) | Sidebar collapsed cleanly behind `☰` button; all interactive controls `>= 44px`; `0` overlaps, `0` overflow. |
| **Phone `390x844` (Wrapped Action Toolbar)** | ![Phone Files](assets/files/phone_390x844_files.png) | Fixed initial `oob:btn-undo` horizontal overflow by wrapping `.action-buttons` under `@media (max-width: 600px)`; all touch targets `>= 44px`, `0` clips. |
| **Phone `390x844` (Corrupted File Error Banner)** | ![Phone Corrupt](assets/files/phone_390x844_corrupt_banner.png) | Truncated PDF (`corrupted/truncated.pdf`) displays structured `CORRUPT_OR_UNSUPPORTED` card cleanly with zero panics or JS errors. |

---

## 3. Verification Summary

- `cargo test --manifest-path apps/kain-files-core/Cargo.toml`: **5/5 PASS** (atomic save/undo/trash/traversal, Safe Folder ChaCha20-Poly1305 + Argon2 & X25519 Nearby Share loopback, Zip-Slip protection, 10k-file load & search perf, all 60 valid/corrupted files in `tests/fixtures/files/`).
- `python -m pytest tests/files/test_kain_files_e2e.py -v`: **3/3 PASS** (`test_security_token_and_range_streaming`, `test_10k_files_load_and_search_perf` `<1s` load & `<100ms` search, `test_e2e_playwright_viewports_fixtures_and_review_shots` across `1366x768`, `820x1180`, `390x844`).
- `wsl -d Ubuntu-24.04 -- bash apps/slint/build-target.sh x86_64 -p kain-apps -p kain-files`: **0 errors** (`has_webkitgtk` linked cleanly).
- `wsl -d Ubuntu-24.04 -- bash apps/slint/build-target.sh aarch64 -p kain-apps -p kain-files`: **0 errors** (clean Slint fallback without `webkit2gtk-4.1`).
