use crate::index::{classify_ext, mtime_ms};
use crate::ops::storage_summary;
use crate::security::to_rel_path;
use crate::types::{
    CategoryBreakdown, CoreError, DuplicateGroup, FileEntry, FilesConfig, MountInfo,
    StorageAnalysis,
};
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::fs::{self, File};
use std::io::Read;
use std::path::Path;
use walkdir::WalkDir;

fn is_junk_name(name: &str) -> bool {
    let lc = name.to_ascii_lowercase();
    lc == ".ds_store"
        || lc == "thumbs.db"
        || lc == "desktop.ini"
        || lc.ends_with(".tmp")
        || lc.ends_with(".bak")
        || lc.ends_with("~")
        || lc.contains(".kain_tmp.")
}

fn sha256_quick(path: &Path) -> Option<String> {
    let mut f = File::open(path).ok()?;
    let mut h = Sha256::new();
    let mut buf = [0u8; 32768];
    loop {
        let n = f.read(&mut buf).ok()?;
        if n == 0 {
            break;
        }
        h.update(&buf[..n]);
    }
    Some(hex::encode(h.finalize()))
}

pub fn analyze_storage(cfg: &FilesConfig) -> Result<StorageAnalysis, CoreError> {
    let primary = cfg
        .roots
        .first()
        .ok_or_else(|| CoreError::invalid("No configured root"))?;
    let summary = storage_summary(primary);

    let mut cat_map: HashMap<String, (usize, u64)> = HashMap::new();
    let mut all_files: Vec<FileEntry> = Vec::new();
    let mut by_size: HashMap<u64, Vec<String>> = HashMap::new();
    let mut junk_files: Vec<String> = Vec::new();
    let mut junk_bytes: u64 = 0;
    let mut scanned_files = 0usize;
    let mut scanned_bytes = 0u64;

    for root in &cfg.roots {
        if !root.exists() {
            continue;
        }
        for ent in WalkDir::new(root)
            .follow_links(false)
            .into_iter()
            .filter_entry(|e| {
                let n = e.file_name().to_string_lossy();
                n != ".kain-trash" && n != ".kain-safe"
            })
            .flatten()
        {
            if ent.depth() == 0 {
                continue;
            }
            let Ok(meta) = ent.metadata() else {
                continue;
            };
            if meta.is_dir() {
                continue;
            }
            let p = ent.path();
            let sz = meta.len();
            let name = ent.file_name().to_string_lossy().into_owned();
            let ext = p
                .extension()
                .and_then(|e| e.to_str())
                .unwrap_or("")
                .to_ascii_lowercase();
            let (cat, mime) = classify_ext(&ext, false);

            scanned_files += 1;
            scanned_bytes += sz;
            let entry = cat_map.entry(cat.to_string()).or_insert((0, 0));
            entry.0 += 1;
            entry.1 += sz;

            let p_str = p.to_string_lossy().into_owned();
            if is_junk_name(&name) {
                junk_files.push(p_str.clone());
                junk_bytes += sz;
            }
            if sz > 0 && sz <= 50 * 1024 * 1024 {
                by_size.entry(sz).or_default().push(p_str.clone());
            }
            all_files.push(FileEntry {
                path: p_str,
                rel_path: to_rel_path(cfg, p),
                name,
                is_dir: false,
                size: sz,
                mtime_ms: mtime_ms(&meta),
                ext,
                category: cat.to_string(),
                mime: mime.to_string(),
                readonly: meta.permissions().readonly(),
                hidden: false,
            });
        }
    }

    all_files.sort_by(|a, b| b.size.cmp(&a.size));
    let largest_files = all_files.into_iter().take(15).collect();

    let mut duplicates: Vec<DuplicateGroup> = Vec::new();
    for (sz, paths) in by_size {
        if paths.len() < 2 {
            continue;
        }
        let mut by_hash: HashMap<String, Vec<String>> = HashMap::new();
        for p in paths {
            if let Some(h) = sha256_quick(Path::new(&p)) {
                by_hash.entry(h).or_default().push(p);
            }
        }
        for (sha256, dup_paths) in by_hash {
            if dup_paths.len() > 1 {
                let reclaimable = sz * (dup_paths.len() as u64 - 1);
                duplicates.push(DuplicateGroup {
                    sha256,
                    size: sz,
                    paths: dup_paths,
                    reclaimable_bytes: reclaimable,
                });
            }
        }
    }
    duplicates.sort_by(|a, b| b.reclaimable_bytes.cmp(&a.reclaimable_bytes));

    let mut categories: Vec<CategoryBreakdown> = cat_map
        .into_iter()
        .map(|(category, (count, bytes))| CategoryBreakdown {
            category,
            count,
            bytes,
        })
        .collect();
    categories.sort_by(|a, b| b.bytes.cmp(&a.bytes));

    Ok(StorageAnalysis {
        storage: summary,
        scanned_files,
        scanned_bytes,
        categories,
        largest_files,
        duplicates,
        junk_files,
        junk_bytes,
    })
}

pub fn clean_storage(
    cfg: &FilesConfig,
    remove_junk: bool,
    dedup_paths: &[String],
) -> Result<(usize, u64), CoreError> {
    let mut removed_count = 0usize;
    let mut freed_bytes = 0u64;

    if remove_junk {
        let analysis = analyze_storage(cfg)?;
        for jp in analysis.junk_files {
            let p = Path::new(&jp);
            if let Ok(m) = fs::metadata(p) {
                let sz = m.len();
                if fs::remove_file(p).is_ok() {
                    removed_count += 1;
                    freed_bytes += sz;
                }
            }
        }
    }

    for raw in dedup_paths {
        let p = crate::security::resolve_path(cfg, raw, false)?;
        if p.is_file() {
            let sz = fs::metadata(&p).map(|m| m.len()).unwrap_or(0);
            fs::remove_file(&p)?;
            removed_count += 1;
            freed_bytes += sz;
        }
    }

    Ok((removed_count, freed_bytes))
}

pub fn list_mounts() -> Vec<MountInfo> {
    let mut out = Vec::new();
    #[cfg(target_os = "linux")]
    {
        if let Ok(txt) = fs::read_to_string("/proc/mounts") {
            for line in txt.lines() {
                let cols: Vec<&str> = line.split_whitespace().collect();
                if cols.len() < 4 {
                    continue;
                }
                let dev = cols[0];
                let mp = cols[1];
                let fstype = cols[2];
                let opts = cols[3];
                if matches!(
                    fstype,
                    "proc" | "sysfs" | "devtmpfs" | "devpts" | "cgroup2" | "pstore" | "bpf" | "tracefs" | "securityfs" | "debugfs" | "configfs" | "fusectl" | "hugetlbfs" | "mqueue" | "rpc_pipefs" | "autofs"
                ) {
                    continue;
                }
                let dev_name = Path::new(dev)
                    .file_name()
                    .and_then(|s| s.to_str())
                    .unwrap_or("");
                let base_dev = dev_name.trim_end_matches(|c: char| c.is_ascii_digit());
                let removable = fs::read_to_string(format!("/sys/block/{}/removable", base_dev))
                    .map(|s| s.trim() == "1")
                    .unwrap_or(false)
                    || fstype == "cifs"
                    || fstype == "smb3"
                    || fstype == "vfat"
                    || fstype == "exfat";
                let s = storage_summary(Path::new(mp));
                out.push(MountInfo {
                    device: dev.to_string(),
                    mountpoint: mp.to_string(),
                    fstype: fstype.to_string(),
                    options: opts.to_string(),
                    removable,
                    total_bytes: s.total_bytes,
                    avail_bytes: s.avail_bytes,
                });
            }
        }
    }
    #[cfg(not(target_os = "linux"))]
    {
        if let Ok(cwd) = std::env::current_dir() {
            out.push(MountInfo {
                device: "host-fs".into(),
                mountpoint: cwd.to_string_lossy().into_owned(),
                fstype: "host".into(),
                options: "rw".into(),
                removable: false,
                total_bytes: 0,
                avail_bytes: 0,
            });
        }
    }
    out
}
