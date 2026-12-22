use crate::index::{classify_ext, mtime_ms, SearchEngine};
use crate::security::{resolve_path, to_rel_path};
use crate::types::{
    BatchRenameItem, Breadcrumb, ChecksumInfo, CoreError, FileEntry, FilesConfig, ListQuery,
    ListResponse, StatInfo, StorageSummary, TrashItem, UndoResult,
};
use regex::Regex;
use rusqlite::params;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

static TMP_SEQ: AtomicU64 = AtomicU64::new(1);

fn now_ms() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_millis() as i64)
        .unwrap_or(0)
}

fn now_sec() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

fn format_iso8601_utc(epoch_sec: u64) -> String {
    // Simple civil-from-days UTC formatter without external chrono dep
    let days = (epoch_sec / 86400) as i64;
    let secs_of_day = epoch_sec % 86400;
    let hh = secs_of_day / 3600;
    let mm = (secs_of_day % 3600) / 60;
    let ss = secs_of_day % 60;

    let z = days + 719468;
    let era = if z >= 0 { z } else { z - 146096 } / 146097;
    let doe = z - era * 146097;
    let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    let y = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = mp + if mp < 10 { 3 } else { -9 };
    let yr = y + if m <= 2 { 1 } else { 0 };
    format!("{:04}-{:02}-{:02}T{:02}:{:02}:{:02}", yr, m, d, hh, mm, ss)
}

/// Crash-safe atomic write: `<target>.kain_tmp.<pid>.<seq>` -> `sync_all` -> `rename` -> fsync parent.
pub fn atomic_write(target: &Path, data: &[u8]) -> Result<(), CoreError> {
    let parent = target
        .parent()
        .ok_or_else(|| CoreError::invalid("Target has no parent directory"))?;
    fs::create_dir_all(parent)?;
    let fname = target
        .file_name()
        .and_then(|n| n.to_str())
        .ok_or_else(|| CoreError::invalid("Invalid target filename"))?;
    let seq = TMP_SEQ.fetch_add(1, Ordering::Relaxed);
    let tmp_name = format!("{}.kain_tmp.{}.{}", fname, std::process::id(), seq);
    let tmp_path = parent.join(tmp_name);

    {
        let mut f = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&tmp_path)?;
        f.write_all(data)?;
        f.sync_all()?;
    }

    if let Err(e) = fs::rename(&tmp_path, target) {
        let _ = fs::remove_file(&tmp_path);
        return Err(e.into());
    }

    #[cfg(unix)]
    {
        if let Ok(dir_f) = File::open(parent) {
            let _ = dir_f.sync_all();
        }
    }
    Ok(())
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(tag = "kind")]
enum UndoPayload {
    Mkdir { path: String },
    Rename { from: String, to: String },
    BatchRename { pairs: Vec<BatchRenameItem> },
    Save { path: String, backup_path: Option<String>, existed: bool },
    Trash { trash_id: String, original_path: String },
}

fn push_undo(engine: &SearchEngine, op: &str, summary: &str, payload: &UndoPayload) {
    if let Ok(json) = serde_json::to_string(payload) {
        if let Ok(conn) = engine.db.lock() {
            let _ = conn.execute(
                "INSERT INTO undo_log (op, summary, payload_json, created_ms) VALUES (?1, ?2, ?3, ?4)",
                params![op, summary, json, now_ms()],
            );
        }
    }
}

pub fn storage_summary(path: &Path) -> StorageSummary {
    #[cfg(unix)]
    {
        use std::ffi::CString;
        if let Ok(cstr) = CString::new(path.to_string_lossy().as_bytes()) {
            unsafe {
                let mut vfs: libc::statvfs = std::mem::zeroed();
                if libc::statvfs(cstr.as_ptr(), &mut vfs) == 0 {
                    let total = (vfs.f_blocks as u64).saturating_mul(vfs.f_frsize as u64);
                    let avail = (vfs.f_bavail as u64).saturating_mul(vfs.f_frsize as u64);
                    let used = total.saturating_sub(avail);
                    return StorageSummary {
                        total_bytes: total,
                        avail_bytes: avail,
                        used_bytes: used,
                        label: format!(
                            "{:.1} GB free / {:.1} GB",
                            avail as f64 / (1024.0 * 1024.0 * 1024.0),
                            total as f64 / (1024.0 * 1024.0 * 1024.0)
                        ),
                    };
                }
            }
        }
    }
    StorageSummary {
        total_bytes: 0,
        avail_bytes: 0,
        used_bytes: 0,
        label: path.display().to_string(),
    }
}

fn entry_from_path(cfg: &FilesConfig, path: &Path, meta: &fs::Metadata) -> FileEntry {
    let is_dir = meta.is_dir();
    let name = path
        .file_name()
        .and_then(|n| n.to_str())
        .unwrap_or("")
        .to_string();
    let ext = if is_dir {
        String::new()
    } else {
        path.extension()
            .and_then(|e| e.to_str())
            .unwrap_or("")
            .to_ascii_lowercase()
    };
    let (cat, mime) = classify_ext(&ext, is_dir);
    let hidden = name.starts_with('.');
    FileEntry {
        path: path.to_string_lossy().into_owned(),
        rel_path: to_rel_path(cfg, path),
        name,
        is_dir,
        size: if is_dir { 0 } else { meta.len() },
        mtime_ms: mtime_ms(meta),
        ext,
        category: cat.to_string(),
        mime: mime.to_string(),
        readonly: meta.permissions().readonly(),
        hidden,
    }
}

pub fn list_dir(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    query: &ListQuery,
) -> Result<ListResponse, CoreError> {
    let raw_p = query.path.as_deref().unwrap_or("");
    let dir = resolve_path(cfg, raw_p, false)?;
    if !dir.is_dir() {
        return Err(CoreError::invalid(format!(
            "Not a directory: {}",
            dir.display()
        )));
    }

    let category = query
        .category
        .as_deref()
        .unwrap_or("all")
        .to_ascii_lowercase();
    let filter_lc = query
        .filter
        .as_deref()
        .unwrap_or("")
        .trim()
        .to_ascii_lowercase();

    let mut items: Vec<FileEntry> = Vec::new();
    let is_root = cfg
        .roots
        .iter()
        .any(|r| fs::canonicalize(r).unwrap_or_else(|_| r.clone()) == dir);

    if category != "all" && (raw_p.is_empty() || raw_p == "/" || is_root) {
        // Cross-directory category view from SQLite metadata index
        let conn = engine.db.lock().map_err(|_| CoreError::io("db lock"))?;
        let mut sql = String::from(
            "SELECT path, rel_path, name, is_dir, size, mtime_ms, category FROM files_meta WHERE is_dir = 0",
        );
        if category == "photos" {
            sql.push_str(" AND category = 'images'");
        } else if category != "all" {
            sql.push_str(" AND category = ?1");
        }
        let mut stmt = conn.prepare(&sql).map_err(|e| CoreError::io(e.to_string()))?;
        let map_row = |r: &rusqlite::Row<'_>| -> rusqlite::Result<FileEntry> {
            let p_str: String = r.get(0)?;
            let rel: String = r.get(1)?;
            let name: String = r.get(2)?;
            let is_dir = r.get::<_, i64>(3)? != 0;
            let sz = r.get::<_, i64>(4)? as u64;
            let mt = r.get::<_, i64>(5)?;
            let cat: String = r.get(6)?;
            let ext = Path::new(&name)
                .extension()
                .and_then(|e| e.to_str())
                .unwrap_or("")
                .to_ascii_lowercase();
            let (_, mime) = classify_ext(&ext, is_dir);
            Ok(FileEntry {
                path: p_str,
                rel_path: rel,
                name: name.clone(),
                is_dir,
                size: sz,
                mtime_ms: mt,
                ext,
                category: cat,
                mime: mime.to_string(),
                readonly: false,
                hidden: name.starts_with('.'),
            })
        };
        let collected: Vec<FileEntry> = if category == "photos" {
            stmt.query_map([], map_row)
                .map_err(|e| CoreError::io(e.to_string()))?
                .flatten()
                .collect()
        } else {
            stmt.query_map(params![category], map_row)
                .map_err(|e| CoreError::io(e.to_string()))?
                .flatten()
                .collect()
        };
        for fe in collected {
            if !filter_lc.is_empty() && !fe.name.to_ascii_lowercase().contains(&filter_lc) {
                continue;
            }
            items.push(fe);
        }
    } else {
        for ent in fs::read_dir(&dir)?.flatten() {
            let name = ent.file_name().to_string_lossy().into_owned();
            if name == ".kain-trash" || name == ".kain-safe" || name.contains(".kain_tmp.") {
                continue;
            }
            let Ok(meta) = fs::symlink_metadata(ent.path()) else {
                continue;
            };
            let fe = entry_from_path(cfg, &ent.path(), &meta);
            if category != "all" {
                let want = if category == "photos" { "images" } else { category.as_str() };
                if fe.category != want {
                    continue;
                }
            }
            if !filter_lc.is_empty() && !fe.name.to_ascii_lowercase().contains(&filter_lc) {
                continue;
            }
            items.push(fe);
        }
    }

    let sort_key = query.sort.as_deref().unwrap_or("name");
    let desc = query
        .order
        .as_deref()
        .map(|o| o.eq_ignore_ascii_case("desc"))
        .unwrap_or(false);

    items.sort_by(|a, b| {
        let dir_ord = b.is_dir.cmp(&a.is_dir);
        if dir_ord != std::cmp::Ordering::Equal {
            return dir_ord;
        }
        let ord = match sort_key {
            "size" => a.size.cmp(&b.size),
            "mtime" => a.mtime_ms.cmp(&b.mtime_ms),
            "type" => a.ext.cmp(&b.ext).then_with(|| a.name.to_lowercase().cmp(&b.name.to_lowercase())),
            _ => a.name.to_lowercase().cmp(&b.name.to_lowercase()),
        };
        if desc { ord.reverse() } else { ord }
    });

    let total = items.len();
    let offset = query.offset.unwrap_or(0).min(total);
    let limit = query.limit.unwrap_or(200).clamp(1, 2000);
    let end = (offset + limit).min(total);
    let paged = items[offset..end].to_vec();

    // Build breadcrumbs relative to primary root
    let mut breadcrumbs = vec![Breadcrumb {
        name: "Root".into(),
        path: "/".into(),
    }];
    let rel = to_rel_path(cfg, &dir);
    if rel != "/" && !rel.is_empty() {
        let mut acc = String::new();
        for seg in rel.split('/').filter(|s| !s.is_empty()) {
            if !acc.is_empty() {
                acc.push('/');
            }
            acc.push_str(seg);
            breadcrumbs.push(Breadcrumb {
                name: seg.to_string(),
                path: acc.clone(),
            });
        }
    }

    Ok(ListResponse {
        path: dir.to_string_lossy().into_owned(),
        rel_path: rel,
        entries: paged,
        total,
        offset,
        limit,
        storage: storage_summary(&dir),
        breadcrumbs,
    })
}

pub fn mkdir_op(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    raw_path: &str,
) -> Result<FileEntry, CoreError> {
    let target = resolve_path(cfg, raw_path, true)?;
    if target.exists() {
        return Err(CoreError::new(
            crate::types::ErrorCode::AlreadyExists,
            "Directory already exists",
        ));
    }
    fs::create_dir_all(&target)?;
    engine.upsert_file(cfg, &target);
    push_undo(
        engine,
        "mkdir",
        &format!("Created folder {}", target.file_name().and_then(|s| s.to_str()).unwrap_or("")),
        &UndoPayload::Mkdir {
            path: target.to_string_lossy().into_owned(),
        },
    );
    let meta = fs::symlink_metadata(&target)?;
    Ok(entry_from_path(cfg, &target, &meta))
}

pub fn save_text_op(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    raw_path: &str,
    content: &[u8],
) -> Result<FileEntry, CoreError> {
    let target = resolve_path(cfg, raw_path, true)?;
    let existed = target.exists();
    let backup_path = if existed {
        let sz = fs::metadata(&target).map(|m| m.len()).unwrap_or(0);
        if sz <= 10 * 1024 * 1024 {
            let bdir = cfg.data_dir.join("undo_backups");
            let _ = fs::create_dir_all(&bdir);
            let bpath = bdir.join(format!("bak_{}_{}", now_ms(), TMP_SEQ.fetch_add(1, Ordering::Relaxed)));
            if fs::copy(&target, &bpath).is_ok() {
                Some(bpath.to_string_lossy().into_owned())
            } else {
                None
            }
        } else {
            None
        }
    } else {
        None
    };

    atomic_write(&target, content)?;
    engine.upsert_file(cfg, &target);
    push_undo(
        engine,
        "save",
        &format!("Saved {}", target.file_name().and_then(|s| s.to_str()).unwrap_or("")),
        &UndoPayload::Save {
            path: target.to_string_lossy().into_owned(),
            backup_path,
            existed,
        },
    );
    let meta = fs::symlink_metadata(&target)?;
    Ok(entry_from_path(cfg, &target, &meta))
}

pub fn rename_op(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    from_raw: &str,
    to_raw: &str,
) -> Result<FileEntry, CoreError> {
    let from = resolve_path(cfg, from_raw, false)?;
    let to = if !to_raw.contains('/') && !to_raw.contains('\\') {
        let parent = from
            .parent()
            .ok_or_else(|| CoreError::invalid("Missing parent"))?;
        if to_raw.contains("..") || to_raw.contains('\0') || to_raw.trim().is_empty() {
            return Err(CoreError::invalid("Invalid new filename"));
        }
        parent.join(to_raw.trim())
    } else {
        resolve_path(cfg, to_raw, true)?
    };

    if to.exists() {
        return Err(CoreError::new(
            crate::types::ErrorCode::AlreadyExists,
            "Destination already exists",
        ));
    }
    fs::rename(&from, &to)?;
    engine.remove_path(&from);
    engine.upsert_file(cfg, &to);
    push_undo(
        engine,
        "rename",
        &format!(
            "Renamed {} -> {}",
            from.file_name().and_then(|s| s.to_str()).unwrap_or(""),
            to.file_name().and_then(|s| s.to_str()).unwrap_or("")
        ),
        &UndoPayload::Rename {
            from: from.to_string_lossy().into_owned(),
            to: to.to_string_lossy().into_owned(),
        },
    );
    let meta = fs::symlink_metadata(&to)?;
    Ok(entry_from_path(cfg, &to, &meta))
}

fn copy_dir_recursive(src: &Path, dst: &Path) -> Result<(), CoreError> {
    fs::create_dir_all(dst)?;
    for ent in fs::read_dir(src)?.flatten() {
        let sp = ent.path();
        let dp = dst.join(ent.file_name());
        if sp.is_dir() {
            copy_dir_recursive(&sp, &dp)?;
        } else {
            let data = fs::read(&sp)?;
            atomic_write(&dp, &data)?;
        }
    }
    Ok(())
}

pub fn copy_op(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    from_raw: &str,
    to_raw: &str,
) -> Result<FileEntry, CoreError> {
    let from = resolve_path(cfg, from_raw, false)?;
    let mut to = resolve_path(cfg, to_raw, true)?;
    if to.is_dir() {
        if let Some(name) = from.file_name() {
            to = to.join(name);
        }
    }
    if from.is_dir() {
        copy_dir_recursive(&from, &to)?;
    } else {
        let data = fs::read(&from)?;
        atomic_write(&to, &data)?;
    }
    engine.upsert_file(cfg, &to);
    let meta = fs::symlink_metadata(&to)?;
    Ok(entry_from_path(cfg, &to, &meta))
}

pub fn move_op(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    from_raw: &str,
    to_raw: &str,
) -> Result<FileEntry, CoreError> {
    let from = resolve_path(cfg, from_raw, false)?;
    let mut to = resolve_path(cfg, to_raw, true)?;
    if to.is_dir() {
        if let Some(name) = from.file_name() {
            to = to.join(name);
        }
    }
    if to.exists() {
        return Err(CoreError::new(
            crate::types::ErrorCode::AlreadyExists,
            "Destination already exists",
        ));
    }
    if fs::rename(&from, &to).is_err() {
        // Cross-filesystem move fallback: copy atomically then remove source
        if from.is_dir() {
            copy_dir_recursive(&from, &to)?;
            fs::remove_dir_all(&from)?;
        } else {
            let data = fs::read(&from)?;
            atomic_write(&to, &data)?;
            fs::remove_file(&from)?;
        }
    }
    engine.remove_path(&from);
    engine.upsert_file(cfg, &to);
    push_undo(
        engine,
        "move",
        &format!("Moved {}", from.file_name().and_then(|s| s.to_str()).unwrap_or("")),
        &UndoPayload::Rename {
            from: from.to_string_lossy().into_owned(),
            to: to.to_string_lossy().into_owned(),
        },
    );
    let meta = fs::symlink_metadata(&to)?;
    Ok(entry_from_path(cfg, &to, &meta))
}

pub fn batch_rename_op(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    paths: &[String],
    pattern: &str,
    replace: &str,
    prefix: &str,
    suffix: &str,
) -> Result<Vec<BatchRenameItem>, CoreError> {
    let re = if !pattern.is_empty() {
        Some(Regex::new(pattern).map_err(|e| CoreError::invalid(format!("Invalid regex: {}", e)))?)
    } else {
        None
    };

    let mut planned: Vec<(PathBuf, PathBuf)> = Vec::new();
    for raw in paths {
        let src = resolve_path(cfg, raw, false)?;
        let fname = src
            .file_name()
            .and_then(|s| s.to_str())
            .ok_or_else(|| CoreError::invalid("Bad filename"))?;
        let (stem, ext) = match fname.rsplit_once('.') {
            Some((s, e)) if !src.is_dir() => (s, Some(e)),
            _ => (fname, None),
        };
        let replaced = match &re {
            Some(r) => r.replace_all(stem, replace).into_owned(),
            None => stem.to_string(),
        };
        let new_stem = format!("{}{}{}", prefix, replaced, suffix);
        if new_stem.contains('/') || new_stem.contains('\\') || new_stem.contains("..") {
            return Err(CoreError::traversal("Invalid batch-rename target"));
        }
        let new_name = match ext {
            Some(e) => format!("{}.{}", new_stem, e),
            None => new_stem,
        };
        let dst = src.parent().unwrap().join(new_name);
        if dst != src {
            planned.push((src, dst));
        }
    }

    let mut done = Vec::new();
    for (src, dst) in planned {
        if dst.exists() {
            return Err(CoreError::new(
                crate::types::ErrorCode::AlreadyExists,
                format!("Target exists: {}", dst.display()),
            ));
        }
        fs::rename(&src, &dst)?;
        engine.remove_path(&src);
        engine.upsert_file(cfg, &dst);
        done.push(BatchRenameItem {
            from: src.to_string_lossy().into_owned(),
            to: dst.to_string_lossy().into_owned(),
        });
    }

    if !done.is_empty() {
        push_undo(
            engine,
            "batch-rename",
            &format!("Batch renamed {} items", done.len()),
            &UndoPayload::BatchRename {
                pairs: done.clone(),
            },
        );
    }
    Ok(done)
}

fn trash_dirs(cfg: &FilesConfig) -> (PathBuf, PathBuf) {
    let base = cfg.data_dir.join("Trash");
    (base.join("files"), base.join("info"))
}

pub fn delete_op(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    raw_path: &str,
    permanent: bool,
) -> Result<Option<TrashItem>, CoreError> {
    let target = resolve_path(cfg, raw_path, false)?;
    // Never delete a configured root itself
    if canonical_is_root(cfg, &target) {
        return Err(CoreError::invalid("Cannot delete root directory"));
    }

    if permanent {
        if target.is_dir() {
            fs::remove_dir_all(&target)?;
        } else {
            fs::remove_file(&target)?;
        }
        engine.remove_path(&target);
        return Ok(None);
    }

    let (files_dir, info_dir) = trash_dirs(cfg);
    fs::create_dir_all(&files_dir)?;
    fs::create_dir_all(&info_dir)?;

    let name = target
        .file_name()
        .and_then(|s| s.to_str())
        .unwrap_or("item")
        .to_string();
    let seq = TMP_SEQ.fetch_add(1, Ordering::Relaxed);
    let id = format!("{}_{}_{}", now_ms(), seq, name.replace(['/', '\\', ' '], "_"));
    let trash_file = files_dir.join(&id);
    let info_file = info_dir.join(format!("{}.trashinfo", id));

    let meta = fs::symlink_metadata(&target)?;
    let is_dir = meta.is_dir();
    let sz = if is_dir { 0 } else { meta.len() };
    let now_s = now_sec();
    let exp_s = now_s + 30 * 86400;
    let deleted_at = format_iso8601_utc(now_s);
    let expires_at = format_iso8601_utc(exp_s);

    let orig_str = target.to_string_lossy().into_owned();
    let info_content = format!(
        "[Trash Info]\nPath={}\nDeletionDate={}\nExpiresAt={}\nExpiresAtEpoch={}\nSize={}\nIsDir={}\nOriginalName={}\n",
        orig_str,
        deleted_at,
        expires_at,
        exp_s,
        sz,
        if is_dir { 1 } else { 0 },
        name
    );
    atomic_write(&info_file, info_content.as_bytes())?;

    if fs::rename(&target, &trash_file).is_err() {
        if is_dir {
            copy_dir_recursive(&target, &trash_file)?;
            fs::remove_dir_all(&target)?;
        } else {
            let bytes = fs::read(&target)?;
            atomic_write(&trash_file, &bytes)?;
            fs::remove_file(&target)?;
        }
    }
    engine.remove_path(&target);
    push_undo(
        engine,
        "trash",
        &format!("Moved {} to Trash", name),
        &UndoPayload::Trash {
            trash_id: id.clone(),
            original_path: orig_str.clone(),
        },
    );

    Ok(Some(TrashItem {
        id,
        name,
        original_path: orig_str,
        deleted_at,
        expires_at,
        size: sz,
        is_dir,
    }))
}

fn canonical_is_root(cfg: &FilesConfig, p: &Path) -> bool {
    cfg.roots
        .iter()
        .any(|r| fs::canonicalize(r).unwrap_or_else(|_| r.clone()) == p)
}

pub fn trash_list(cfg: &FilesConfig) -> Result<Vec<TrashItem>, CoreError> {
    let (files_dir, info_dir) = trash_dirs(cfg);
    if !info_dir.exists() {
        return Ok(Vec::new());
    }
    let mut items = Vec::new();
    for ent in fs::read_dir(&info_dir)?.flatten() {
        let p = ent.path();
        if p.extension().and_then(|e| e.to_str()) != Some("trashinfo") {
            continue;
        }
        let id = p
            .file_stem()
            .and_then(|s| s.to_str())
            .unwrap_or("")
            .to_string();
        if !files_dir.join(&id).exists() {
            continue;
        }
        let txt = fs::read_to_string(&p).unwrap_or_default();
        let mut orig = String::new();
        let mut del = String::new();
        let mut exp = String::new();
        let mut name = id.clone();
        let mut sz = 0u64;
        let mut is_dir = false;
        for line in txt.lines() {
            if let Some(v) = line.strip_prefix("Path=") {
                orig = v.to_string();
            } else if let Some(v) = line.strip_prefix("DeletionDate=") {
                del = v.to_string();
            } else if let Some(v) = line.strip_prefix("ExpiresAt=") {
                exp = v.to_string();
            } else if let Some(v) = line.strip_prefix("Size=") {
                sz = v.parse().unwrap_or(0);
            } else if let Some(v) = line.strip_prefix("IsDir=") {
                is_dir = v == "1";
            } else if let Some(v) = line.strip_prefix("OriginalName=") {
                name = v.to_string();
            }
        }
        items.push(TrashItem {
            id,
            name,
            original_path: orig,
            deleted_at: del,
            expires_at: exp,
            size: sz,
            is_dir,
        });
    }
    items.sort_by(|a, b| b.deleted_at.cmp(&a.deleted_at));
    Ok(items)
}

pub fn trash_restore(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    id: &str,
) -> Result<String, CoreError> {
    if id.contains("..") || id.contains('/') || id.contains('\\') {
        return Err(CoreError::traversal("Invalid trash id"));
    }
    let (files_dir, info_dir) = trash_dirs(cfg);
    let src = files_dir.join(id);
    let info_p = info_dir.join(format!("{}.trashinfo", id));
    if !src.exists() || !info_p.exists() {
        return Err(CoreError::not_found("Trash item not found"));
    }
    let txt = fs::read_to_string(&info_p)?;
    let orig = txt
        .lines()
        .find_map(|l| l.strip_prefix("Path="))
        .ok_or_else(|| CoreError::corrupt("Malformed .trashinfo"))?;
    let dst = resolve_path(cfg, orig, true)?;
    if let Some(parent) = dst.parent() {
        fs::create_dir_all(parent)?;
    }
    if fs::rename(&src, &dst).is_err() {
        if src.is_dir() {
            copy_dir_recursive(&src, &dst)?;
            fs::remove_dir_all(&src)?;
        } else {
            let bytes = fs::read(&src)?;
            atomic_write(&dst, &bytes)?;
            fs::remove_file(&src)?;
        }
    }
    let _ = fs::remove_file(&info_p);
    engine.upsert_file(cfg, &dst);
    Ok(dst.to_string_lossy().into_owned())
}

pub fn trash_empty(cfg: &FilesConfig) -> Result<usize, CoreError> {
    let (files_dir, info_dir) = trash_dirs(cfg);
    let mut removed = 0usize;
    if files_dir.exists() {
        for ent in fs::read_dir(&files_dir)?.flatten() {
            let p = ent.path();
            if p.is_dir() {
                let _ = fs::remove_dir_all(&p);
            } else {
                let _ = fs::remove_file(&p);
            }
            removed += 1;
        }
    }
    if info_dir.exists() {
        for ent in fs::read_dir(&info_dir)?.flatten() {
            let _ = fs::remove_file(ent.path());
        }
    }
    Ok(removed)
}

pub fn undo_last(cfg: &FilesConfig, engine: &SearchEngine) -> Result<UndoResult, CoreError> {
    let row: Option<(i64, String, String, String)> = {
        let conn = engine.db.lock().map_err(|_| CoreError::io("db lock"))?;
        let mut stmt = conn
            .prepare("SELECT id, op, summary, payload_json FROM undo_log ORDER BY id DESC LIMIT 1")
            .map_err(|e| CoreError::io(e.to_string()))?;
        let mut rows = stmt
            .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)))
            .map_err(|e| CoreError::io(e.to_string()))?;
        rows.next().transpose().map_err(|e| CoreError::io(e.to_string()))?
    };

    let Some((id, op, summary, json)) = row else {
        return Err(CoreError::not_found("Nothing to undo"));
    };
    let payload: UndoPayload =
        serde_json::from_str(&json).map_err(|e| CoreError::corrupt(e.to_string()))?;

    let restored_path = match payload {
        UndoPayload::Mkdir { path } => {
            let p = PathBuf::from(&path);
            if p.is_dir() {
                fs::remove_dir(&p)?;
                engine.remove_path(&p);
            }
            None
        }
        UndoPayload::Rename { from, to } => {
            let src = PathBuf::from(&to);
            let dst = PathBuf::from(&from);
            if src.exists() && !dst.exists() {
                fs::rename(&src, &dst)?;
                engine.remove_path(&src);
                engine.upsert_file(cfg, &dst);
            }
            Some(from)
        }
        UndoPayload::BatchRename { pairs } => {
            for item in pairs.into_iter().rev() {
                let src = PathBuf::from(&item.to);
                let dst = PathBuf::from(&item.from);
                if src.exists() && !dst.exists() {
                    fs::rename(&src, &dst)?;
                    engine.remove_path(&src);
                    engine.upsert_file(cfg, &dst);
                }
            }
            None
        }
        UndoPayload::Save {
            path,
            backup_path,
            existed,
        } => {
            let target = PathBuf::from(&path);
            if existed {
                if let Some(bak) = backup_path {
                    let bp = PathBuf::from(&bak);
                    if bp.exists() {
                        let bytes = fs::read(&bp)?;
                        atomic_write(&target, &bytes)?;
                        let _ = fs::remove_file(&bp);
                        engine.upsert_file(cfg, &target);
                    }
                }
            } else if target.exists() {
                let _ = fs::remove_file(&target);
                engine.remove_path(&target);
            }
            Some(path)
        }
        UndoPayload::Trash { trash_id, .. } => Some(trash_restore(cfg, engine, &trash_id)?),
    };

    if let Ok(conn) = engine.db.lock() {
        let _ = conn.execute("DELETE FROM undo_log WHERE id = ?1", params![id]);
    }

    Ok(UndoResult {
        ok: true,
        op,
        summary,
        restored_path,
    })
}

pub fn stat_op(cfg: &FilesConfig, raw_path: &str) -> Result<StatInfo, CoreError> {
    let p = resolve_path(cfg, raw_path, false)?;
    let meta = fs::symlink_metadata(&p)?;
    let is_dir = meta.is_dir();
    let name = p
        .file_name()
        .and_then(|s| s.to_str())
        .unwrap_or("/")
        .to_string();
    let ext = if is_dir {
        String::new()
    } else {
        p.extension()
            .and_then(|e| e.to_str())
            .unwrap_or("")
            .to_ascii_lowercase()
    };
    let (cat, mime) = classify_ext(&ext, is_dir);
    let created_ms = meta
        .created()
        .ok()
        .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
        .map(|d| d.as_millis() as i64)
        .unwrap_or(0);
    #[cfg(unix)]
    let mode_octal = {
        use std::os::unix::fs::PermissionsExt;
        format!("{:04o}", meta.permissions().mode() & 0o7777)
    };
    #[cfg(not(unix))]
    let mode_octal = if meta.permissions().readonly() {
        "0444".to_string()
    } else {
        "0644".to_string()
    };

    Ok(StatInfo {
        path: p.to_string_lossy().into_owned(),
        rel_path: to_rel_path(cfg, &p),
        name,
        is_dir,
        is_symlink: meta.file_type().is_symlink(),
        size: if is_dir { 0 } else { meta.len() },
        mtime_ms: mtime_ms(&meta),
        created_ms,
        ext,
        category: cat.to_string(),
        mime: mime.to_string(),
        readonly: meta.permissions().readonly(),
        mode_octal,
    })
}

pub fn checksum_op(cfg: &FilesConfig, raw_path: &str) -> Result<ChecksumInfo, CoreError> {
    let p = resolve_path(cfg, raw_path, false)?;
    if p.is_dir() {
        return Err(CoreError::invalid("Cannot compute checksum of a directory"));
    }
    let mut f = File::open(&p)?;
    let size = f.metadata()?.len();
    let mut sha = Sha256::new();
    let mut b3 = blake3::Hasher::new();
    let mut buf = vec![0u8; 64 * 1024];
    loop {
        let n = f.read(&mut buf)?;
        if n == 0 {
            break;
        }
        sha.update(&buf[..n]);
        b3.update(&buf[..n]);
    }
    Ok(ChecksumInfo {
        path: p.to_string_lossy().into_owned(),
        size,
        sha256: hex::encode(sha.finalize()),
        blake3: b3.finalize().to_hex().to_string(),
    })
}
