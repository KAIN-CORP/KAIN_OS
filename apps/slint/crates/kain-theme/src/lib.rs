//! Shared runtime helpers for KAIN_OS Slint Wayland apps:
//! automatic GPU (FemtoVG/EGL) vs software renderer selection, layout telemetry, and sysfs readers.

use std::fs;
use std::path::{Path, PathBuf};

/// Select the fastest safe Slint backend: FemtoVG OpenGL ES when a DRI render node exists and
/// software rendering isn't explicitly requested, otherwise softbuffer over wl_shm.
pub fn init_slint_backend() {
    if std::env::var_os("SLINT_BACKEND").is_some() {
        return;
    }
    let has_dri_render = Path::new("/dev/dri/renderD128").exists();
    let wlr_pixman = std::env::var("WLR_RENDERER")
        .map(|v| v.eq_ignore_ascii_case("pixman"))
        .unwrap_or(false)
        || Path::new("/run/kain-sw-renderer").exists();

    if has_dri_render && !wlr_pixman {
        std::env::set_var("SLINT_BACKEND", "winit-femtovg");
    } else {
        std::env::set_var("SLINT_BACKEND", "winit-software");
    }
}

pub fn read_trimmed(path: &str) -> Option<String> {
    fs::read_to_string(path).ok().map(|s| s.trim().to_string())
}

pub fn read_mem_mb() -> (u64, u64) {
    let Ok(txt) = fs::read_to_string("/proc/meminfo") else {
        return (0, 0);
    };
    let mut total_kb = 0u64;
    let mut avail_kb = 0u64;
    for line in txt.lines() {
        if let Some(rest) = line.strip_prefix("MemTotal:") {
            total_kb = rest.split_whitespace().next().and_then(|v| v.parse().ok()).unwrap_or(0);
        } else if let Some(rest) = line.strip_prefix("MemAvailable:") {
            avail_kb = rest.split_whitespace().next().and_then(|v| v.parse().ok()).unwrap_or(0);
        }
    }
    let used_mb = total_kb.saturating_sub(avail_kb) / 1024;
    let total_mb = total_kb / 1024;
    (used_mb, total_mb)
}

pub fn read_uptime_sec() -> f64 {
    fs::read_to_string("/proc/uptime")
        .ok()
        .and_then(|s| s.split_whitespace().next()?.parse::<f64>().ok())
        .unwrap_or(0.0)
}

/// Resolve a writable persistent data directory (`/var/lib/kain/<sub>`, `$HOME/.local/share/kain/<sub>`,
/// or `/tmp/kain/<sub>`) and report whether rootfs is backed by disk ext4 or RAM Live OverlayFS.
pub fn kain_store_dir(sub: &str) -> (PathBuf, &'static str) {
    let is_overlay = fs::read_to_string("/proc/mounts")
        .map(|m| m.lines().any(|l| l.contains(" / overlay ") || l.starts_with("overlay / ")))
        .unwrap_or(false);

    let mut candidates = vec![PathBuf::from(format!("/var/lib/kain/{}", sub))];
    if let Ok(home) = std::env::var("HOME") {
        if !home.is_empty() {
            candidates.push(PathBuf::from(format!("{}/.local/share/kain/{}", home, sub)));
        }
    }
    candidates.push(PathBuf::from(format!("/tmp/kain/{}", sub)));

    for dir in candidates {
        if fs::create_dir_all(&dir).is_ok() {
            let probe = dir.join(".probe");
            if fs::write(&probe, b"1").is_ok() {
                let _ = fs::remove_file(&probe);
                let kind = if dir.starts_with("/tmp") {
                    "tmpfs (volatile)"
                } else if is_overlay {
                    "OverlayFS (session RW)"
                } else {
                    "ext4 disk (persistent)"
                };
                return (dir, kind);
            }
        }
    }
    (PathBuf::from("/tmp"), "tmpfs (volatile)")
}

/// Sync a written file descriptor to backing storage cleanly.
pub fn write_synced(path: &Path, content: &str) -> std::io::Result<()> {
    use std::io::Write;
    let mut f = fs::File::create(path)?;
    f.write_all(content.as_bytes())?;
    let _ = f.sync_all();
    Ok(())
}
