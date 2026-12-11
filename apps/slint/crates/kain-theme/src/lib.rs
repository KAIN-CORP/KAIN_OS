//! Shared runtime helpers for KAIN_OS Slint Wayland apps:
//! automatic GPU (FemtoVG/EGL) vs software renderer selection, layout telemetry, and sysfs readers.

use std::fs;
use std::path::Path;

/// Select the fastest safe Slint backend: FemtoVG OpenGL ES when a DRI render node exists and
/// software rendering isn't explicitly requested, otherwise softbuffer over wl_shm.
pub fn init_slint_backend() {
    if std::env::var_os("SLINT_BACKEND").is_some() {
        return;
    }
    let has_dri_render = Path::new("/dev/dri/renderD128").exists();
    let wlr_pixman = std::env::var("WLR_RENDERER")
        .map(|v| v.eq_ignore_ascii_case("pixman"))
        .unwrap_or(false);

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
