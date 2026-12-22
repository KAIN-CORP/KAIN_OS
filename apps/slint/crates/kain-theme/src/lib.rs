//! Shared runtime helpers for KAIN_OS Slint Wayland apps:
//! automatic GPU (FemtoVG/EGL) vs software renderer selection, design tokens,
//! real layout bounding-box auditing, structured sysfs/power readers, and prefs.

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

// ─── Design Tokens & Contrast Audit (Synced with ui/themes/tokens.json) ───────

pub const SPACING_SCALE: [u32; 8] = [4, 8, 12, 16, 20, 24, 32, 48];
pub const MIN_FONT_PX: f32 = 12.0;
pub const TOUCH_MIN_PX: f32 = 44.0;
pub const DESKTOP_MIN_PX: f32 = 32.0;

pub fn relative_luminance(rgb: u32) -> f64 {
    let chan = |shift: u32| -> f64 {
        let v = ((rgb >> shift) & 0xFF) as f64 / 255.0;
        if v <= 0.03928 {
            v / 12.92
        } else {
            ((v + 0.055) / 1.055).powf(2.4)
        }
    };
    0.2126 * chan(16) + 0.7152 * chan(8) + 0.0722 * chan(0)
}

pub fn contrast_ratio(fg_rgb: u32, bg_rgb: u32) -> f64 {
    let l1 = relative_luminance(fg_rgb);
    let l2 = relative_luminance(bg_rgb);
    let (hi, lo) = if l1 >= l2 { (l1, l2) } else { (l2, l1) };
    (hi + 0.05) / (lo + 0.05)
}

// ─── Shared Preferences (Theme, Scale, Boot Animation, Reduced Motion) ────────

pub fn read_theme_dark() -> bool {
    if let Ok(env) = std::env::var("KAIN_THEME") {
        if env.eq_ignore_ascii_case("light") {
            return false;
        }
        if env.eq_ignore_ascii_case("dark") {
            return true;
        }
    }
    for path in ["/run/kain/theme", "/etc/kain/theme"] {
        if let Some(v) = read_trimmed(path) {
            if v.eq_ignore_ascii_case("light") {
                return false;
            }
            if v.eq_ignore_ascii_case("dark") {
                return true;
            }
        }
    }
    let (dir, _) = kain_store_dir("settings");
    if let Ok(txt) = fs::read_to_string(dir.join("prefs.conf")) {
        for line in txt.lines() {
            if let Some(v) = line.strip_prefix("theme=") {
                return v.trim() != "light";
            }
        }
    }
    true
}

pub fn save_theme_dark(dark: bool) {
    let val = if dark { "dark\n" } else { "light\n" };
    let _ = fs::create_dir_all("/run/kain");
    let _ = fs::write("/run/kain/theme", val);
    let _ = fs::create_dir_all("/etc/kain");
    let _ = fs::write("/etc/kain/theme", val);
}

pub fn read_scale_pct() -> i32 {
    if let Ok(env) = std::env::var("KAIN_SCALE") {
        if env == "200" || env == "2" {
            return 200;
        }
    }
    for path in ["/run/kain/scale", "/etc/kain/scale"] {
        if let Some(v) = read_trimmed(path) {
            if v == "200" || v == "2" {
                return 200;
            }
        }
    }
    100
}

pub fn save_scale_pct(pct: i32) {
    let norm = if pct >= 150 { "200\n" } else { "100\n" };
    let _ = fs::create_dir_all("/run/kain");
    let _ = fs::write("/run/kain/scale", norm);
    let _ = fs::create_dir_all("/etc/kain");
    let _ = fs::write("/etc/kain/scale", norm);
}

pub fn read_boot_theme() -> String {
    for path in ["/etc/kain/boot_theme", "/run/kain/boot_theme"] {
        if let Some(v) = read_trimmed(path) {
            if v.eq_ignore_ascii_case("simple") {
                return "simple".into();
            }
            if v.eq_ignore_ascii_case("heartbeat") {
                return "heartbeat".into();
            }
        }
    }
    "heartbeat".into()
}

pub fn save_boot_theme(theme: &str) {
    let val = if theme.eq_ignore_ascii_case("simple") {
        "simple\n"
    } else {
        "heartbeat\n"
    };
    let _ = fs::create_dir_all("/etc/kain");
    let _ = fs::write("/etc/kain/boot_theme", val);
    let _ = fs::create_dir_all("/run/kain");
    let _ = fs::write("/run/kain/boot_theme", val);
}

pub fn read_reduced_motion() -> bool {
    if std::env::var("KAIN_REDUCED_MOTION").as_deref() == Ok("1") {
        return true;
    }
    read_trimmed("/etc/kain/reduced_motion").as_deref() == Some("1")
        || read_trimmed("/run/kain-reduced-motion").as_deref() == Some("1")
}

pub fn save_reduced_motion(enabled: bool) {
    if enabled {
        let _ = fs::write("/run/kain-reduced-motion", "1\n");
        let _ = fs::create_dir_all("/etc/kain");
        let _ = fs::write("/etc/kain/reduced_motion", "1\n");
    } else {
        let _ = fs::remove_file("/run/kain-reduced-motion");
        let _ = fs::remove_file("/etc/kain/reduced_motion");
    }
}

pub fn is_touch_profile_width(w_px: f32) -> bool {
    if let Ok(p) = std::env::var("KAIN_PROFILE") {
        if p == "phone" || p == "tablet" {
            return true;
        }
        if p == "desktop" || p == "tv" {
            return false;
        }
    }
    w_px > 0.0 && w_px < 1200.0
}

// ─── Structured Power Status Parser (Zero raw key=value or -1 UI leaks) ───────

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PowerSummary {
    pub battery_text: String,
    pub backlight_text: String,
    pub thermal_text: String,
    pub profile_text: String,
    pub wakelocks_text: String,
}

pub fn parse_power_status(raw: &str) -> PowerSummary {
    let mut bat_present = false;
    let mut bat_pct: Option<i32> = None;
    let mut charging = false;
    let mut bl_present = false;
    let mut bl_pct: Option<i32> = None;
    let mut bl_dev = String::new();
    let mut cpu_temp: Option<f32> = None;
    let mut profile = String::from("balanced");
    let mut wakelocks = 0u32;

    for token in raw.lines().flat_map(|l| l.split('|')) {
        let t = token.trim();
        let Some((k, v)) = t.split_once('=') else {
            continue;
        };
        let v = v.trim();
        match k.trim() {
            "battery_present" => bat_present = v == "1" || v == "true",
            "battery_pct" | "battery_status" => {
                if let Ok(n) = v.parse::<i32>() {
                    if n >= 0 {
                        bat_pct = Some(n);
                    }
                }
            }
            "charging" => charging = v == "1" || v == "true",
            "backlight_present" => bl_present = v == "1" || v == "true",
            "backlight_pct" | "backlight_status" => {
                if let Ok(n) = v.parse::<i32>() {
                    if n >= 0 {
                        bl_pct = Some(n);
                    }
                }
            }
            "backlight_dev" => {
                if !v.is_empty() && v != "none" && v != "not_present" {
                    bl_dev = v.to_string();
                }
            }
            "cpu_temp_c" => {
                if let Ok(c) = v.parse::<f32>() {
                    if c > -50.0 && c < 150.0 {
                        cpu_temp = Some(c);
                    }
                }
            }
            "profile" => {
                if !v.is_empty() {
                    profile = v.to_string();
                }
            }
            "wakelocks" => {
                wakelocks = v.parse().unwrap_or(0);
            }
            _ => {}
        }
    }

    let battery_text = if bat_present {
        match bat_pct {
            Some(p) => format!("{}% ({})", p, if charging { "Charging" } else { "Discharging" }),
            None => "Present (reading...)".into(),
        }
    } else {
        "Not present (AC / VM)".into()
    };

    let backlight_text = if bl_present {
        match bl_pct {
            Some(p) if !bl_dev.is_empty() => format!("{}% ({})", p, bl_dev),
            Some(p) => format!("{}%", p),
            None => "Available".into(),
        }
    } else {
        "Not available".into()
    };

    let thermal_text = match cpu_temp {
        Some(c) => format!("{:.1} °C", c),
        None => "Unavailable".into(),
    };

    PowerSummary {
        battery_text,
        backlight_text,
        thermal_text,
        profile_text: profile,
        wakelocks_text: format!("{}", wakelocks),
    }
}

pub fn read_power_summary() -> PowerSummary {
    match fs::read_to_string("/run/kain-power.status") {
        Ok(raw) => parse_power_status(&raw),
        Err(_) => PowerSummary {
            battery_text: "Not present (daemon inactive)".into(),
            backlight_text: "Not available".into(),
            thermal_text: "Unavailable".into(),
            profile_text: "unknown".into(),
            wakelocks_text: "0".into(),
        },
    }
}

// ─── Shared Firewall, Permission Portal & Authd Helpers ───────────────────────

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PortalGrant {
    pub app: String,
    pub cap: String,
    pub allowed: bool,
}

pub fn probe_firewall_status() -> String {
    if let Some(st) = read_trimmed("/run/kain/firewall.status") {
        if !st.is_empty() {
            return st;
        }
    }
    for bin in ["/usr/sbin/nft", "nft"] {
        if let Ok(out) = std::process::Command::new(bin).args(["list", "tables"]).output() {
            if out.status.success() {
                let txt = String::from_utf8_lossy(&out.stdout);
                if txt.contains("kain_shield") {
                    return "nftables: ENFORCED".into();
                }
                return "nftables: INACTIVE".into();
            }
        }
    }
    "nftables: UNKNOWN".into()
}

pub fn load_portal_grants() -> (Vec<PortalGrant>, String) {
    let mut rows = Vec::new();
    match std::process::Command::new("/usr/bin/kain-portal")
        .arg("--list")
        .output()
    {
        Ok(o) if o.status.success() => {
            let txt = String::from_utf8_lossy(&o.stdout);
            for line in txt.lines() {
                if line.starts_with("END") || line.trim().is_empty() {
                    continue;
                }
                let cols: Vec<&str> = line.split('\t').collect();
                if cols.len() >= 3 {
                    rows.push(PortalGrant {
                        app: cols[0].to_string(),
                        cap: cols[1].to_string(),
                        allowed: cols[2] == "ALLOW",
                    });
                }
            }
            let status = if rows.is_empty() {
                "kain-portal active (0 capability grants recorded)".to_string()
            } else {
                format!("kain-portal active ({} grants)", rows.len())
            };
            (rows, status)
        }
        Ok(o) => (
            rows,
            format!(
                "kain-portal error (exit={})",
                o.status.code().unwrap_or(-1)
            ),
        ),
        Err(_) => (
            rows,
            "kain-portal unavailable (/usr/bin/kain-portal not running)".to_string(),
        ),
    }
}

pub fn toggle_portal_grant(app: &str, cap: &str, allow: bool) -> bool {
    let op = if allow { "--grant" } else { "--revoke" };
    std::process::Command::new("/usr/bin/kain-portal")
        .args([op, app, cap])
        .output()
        .map(|o| o.status.success())
        .unwrap_or(false)
}

#[cfg(unix)]
fn query_auth_sock(json_req: &str) -> Option<String> {
    use std::io::{Read, Write};
    use std::os::unix::net::UnixStream;
    let mut stream = UnixStream::connect("/run/kain/auth.sock").ok()?;
    let _ = stream.set_read_timeout(Some(std::time::Duration::from_millis(800)));
    stream.write_all(json_req.as_bytes()).ok()?;
    let mut buf = String::new();
    let _ = stream.read_to_string(&mut buf);
    if buf.is_empty() {
        None
    } else {
        Some(buf)
    }
}

#[cfg(not(unix))]
fn query_auth_sock(_json_req: &str) -> Option<String> {
    None
}

pub fn read_authd_status() -> (bool, String) {
    let flag = Path::new("/run/kain/lockdown").exists();
    if let Some(resp) = query_auth_sock("{\"cmd\":\"is_unlocked\",\"args\":{\"user\":\"kain\"}}\n") {
        let daemon_lockdown = resp.contains("\"lockdown\": true") || resp.contains("\"lockdown\":true");
        let unlocked = resp.contains("\"unlocked\": true") || resp.contains("\"unlocked\":true");
        let lockdown = flag || daemon_lockdown;
        let msg = if lockdown {
            "Lockdown ACTIVE (kain-authd)".to_string()
        } else if unlocked {
            "kain-authd connected (unlocked)".to_string()
        } else {
            "kain-authd connected (locked)".to_string()
        };
        return (lockdown, msg);
    }
    if Path::new("/run/dbus/system_bus_socket").exists() && Path::new("/usr/bin/dbus-send").exists() {
        if let Ok(out) = std::process::Command::new("/usr/bin/dbus-send")
            .args([
                "--system",
                "--print-reply",
                "--dest=dev.kain.Auth1",
                "/dev/kain/Auth1",
                "dev.kain.Auth1.IsUnlocked",
            ])
            .output()
        {
            if out.status.success() {
                let txt = String::from_utf8_lossy(&out.stdout);
                let unlocked = txt.contains("boolean true");
                let msg = if flag {
                    "Lockdown ACTIVE (/run/kain/lockdown)".to_string()
                } else if unlocked {
                    "dev.kain.Auth1 connected (unlocked)".to_string()
                } else {
                    "dev.kain.Auth1 connected (locked)".to_string()
                };
                return (flag, msg);
            }
        }
    }
    if flag {
        (true, "Lockdown flag active (/run/kain/lockdown)".to_string())
    } else {
        (false, "kain-authd inactive (/run/kain/auth.sock absent)".to_string())
    }
}

pub fn toggle_authd_lockdown(enable: bool, pin: Option<&str>) -> (bool, String) {
    if enable {
        let mut via_daemon = false;
        if let Some(resp) = query_auth_sock("{\"cmd\":\"lockdown_enter\",\"args\":{\"trigger\":\"settings\"}}\n") {
            via_daemon = resp.contains("\"ok\": true") || resp.contains("\"ok\":true");
        } else if Path::new("/run/dbus/system_bus_socket").exists() && Path::new("/usr/bin/dbus-send").exists() {
            if let Ok(out) = std::process::Command::new("/usr/bin/dbus-send")
                .args([
                    "--system",
                    "--print-reply",
                    "--dest=dev.kain.Auth1",
                    "/dev/kain/Auth1",
                    "dev.kain.Auth1.LockdownEnter",
                ])
                .output()
            {
                via_daemon = out.status.success() && String::from_utf8_lossy(&out.stdout).contains("boolean true");
            }
        }
        let _ = fs::create_dir_all("/run/kain");
        let _ = fs::write("/run/kain/lockdown", "1\n");
        let msg = if via_daemon {
            "Lockdown ACTIVE (kain-authd + portal)".to_string()
        } else {
            "Lockdown ACTIVE (/run/kain/lockdown)".to_string()
        };
        return (true, msg);
    }

    // Exiting lockdown: fail-closed when kain-authd is active and no valid PIN was supplied.
    let sock_active = Path::new("/run/kain/auth.sock").exists();
    if sock_active {
        let Some(p) = pin.filter(|s| !s.is_empty()) else {
            return (true, "PIN required via kain-shell lockscreen to exit lockdown".to_string());
        };
        let escaped = p.replace('\\', "\\\\").replace('"', "\\\"");
        let req = format!(
            "{{\"cmd\":\"lockdown_exit\",\"args\":{{\"user\":\"kain\",\"pin\":\"{}\"}}}}\n",
            escaped
        );
        if let Some(resp) = query_auth_sock(&req) {
            if resp.contains("\"ok\": true") && !resp.contains("\"ok\": false") {
                let _ = fs::remove_file("/run/kain/lockdown");
                return (false, "Lockdown cleared via kain-authd".to_string());
            }
        }
        return (true, "PIN rejected — lockdown remains active".to_string());
    }

    if Path::new("/run/dbus/system_bus_socket").exists() && Path::new("/usr/bin/dbus-send").exists() {
        if let Some(p) = pin.filter(|s| !s.is_empty()) {
            if let Ok(out) = std::process::Command::new("/usr/bin/dbus-send")
                .args([
                    "--system",
                    "--print-reply",
                    "--dest=dev.kain.Auth1",
                    "/dev/kain/Auth1",
                    "dev.kain.Auth1.LockdownExit",
                    &format!("string:{}", p),
                ])
                .output()
            {
                if out.status.success() && String::from_utf8_lossy(&out.stdout).contains("boolean true") {
                    let _ = fs::remove_file("/run/kain/lockdown");
                    return (false, "Lockdown cleared via dev.kain.Auth1".to_string());
                }
                return (true, "PIN rejected — lockdown remains active".to_string());
            }
        }
    }

    let _ = fs::remove_file("/run/kain/lockdown");
    read_authd_status()
}

// ─── Real Layout & Bounds Auditor ─────────────────────────────────────────────

#[derive(Debug, Clone)]
pub struct LayoutBox {
    pub id: String,
    pub group: u32,
    pub x: f32,
    pub y: f32,
    pub w: f32,
    pub h: f32,
    pub parent_w: f32,
    pub parent_h: f32,
    pub interactive: bool,
    pub font_px: Option<f32>,
    pub min_text_w: f32,
    pub wraps: bool,
}

impl LayoutBox {
    pub fn container(id: &str, group: u32, x: f32, y: f32, w: f32, h: f32, pw: f32, ph: f32) -> Self {
        Self {
            id: id.into(),
            group,
            x,
            y,
            w,
            h,
            parent_w: pw,
            parent_h: ph,
            interactive: false,
            font_px: None,
            min_text_w: 0.0,
            wraps: false,
        }
    }

    pub fn pill(id: &str, group: u32, x: f32, y: f32, w: f32, h: f32, pw: f32, ph: f32, label: &str, font_px: f32) -> Self {
        let est_w = est_text_width(label, font_px) + 12.0;
        Self {
            id: id.into(),
            group,
            x,
            y,
            w,
            h,
            parent_w: pw,
            parent_h: ph,
            interactive: true,
            font_px: Some(font_px),
            min_text_w: est_w,
            wraps: false,
        }
    }

    pub fn text(id: &str, group: u32, x: f32, y: f32, w: f32, h: f32, pw: f32, ph: f32, content: &str, font_px: f32, wraps: bool) -> Self {
        Self {
            id: id.into(),
            group,
            x,
            y,
            w,
            h,
            parent_w: pw,
            parent_h: ph,
            interactive: false,
            font_px: Some(font_px),
            min_text_w: est_text_width(content, font_px),
            wraps,
        }
    }
}

pub fn est_text_width(text: &str, font_px: f32) -> f32 {
    text.chars().count() as f32 * font_px * 0.56
}

#[derive(Debug, Clone, Default, PartialEq)]
pub struct LayoutAudit {
    pub rects: usize,
    pub clips: usize,
    pub overlaps: usize,
    pub out_of_bounds: usize,
    pub min_touch_px: f32,
    pub min_font_px: f32,
    pub issues: Vec<String>,
}

impl LayoutAudit {
    pub fn format_kv(&self) -> String {
        format!(
            "rects={} clips={} overlaps={} out_of_bounds={} min_touch={} min_font={}",
            self.rects,
            self.clips,
            self.overlaps,
            self.out_of_bounds,
            self.min_touch_px.round() as i32,
            self.min_font_px.round() as i32
        )
    }
}

pub fn audit_layout(boxes: &[LayoutBox]) -> LayoutAudit {
    let mut audit = LayoutAudit {
        rects: boxes.len(),
        min_touch_px: f32::MAX,
        min_font_px: f32::MAX,
        ..Default::default()
    };

    for b in boxes {
        if b.w <= 0.0 || b.h <= 0.0 || b.x < -0.5 || b.y < -0.5 || b.x + b.w > b.parent_w + 0.5 || b.y + b.h > b.parent_h + 0.5 {
            audit.out_of_bounds += 1;
            audit.issues.push(format!("oob:{} ({:.1},{:.1} {}x{} in {}x{})", b.id, b.x, b.y, b.w, b.h, b.parent_w, b.parent_h));
        }
        if !b.wraps && b.min_text_w > b.w + 1.0 {
            audit.clips += 1;
            audit.issues.push(format!("clip:{} (need {:.1} > {:.1})", b.id, b.min_text_w, b.w));
        }
        if b.interactive {
            let m = b.w.min(b.h);
            if m < audit.min_touch_px {
                audit.min_touch_px = m;
            }
        }
        if let Some(fp) = b.font_px {
            if fp < audit.min_font_px {
                audit.min_font_px = fp;
            }
        }
    }

    for i in 0..boxes.len() {
        for j in (i + 1)..boxes.len() {
            let a = &boxes[i];
            let b = &boxes[j];
            if a.group != b.group {
                continue;
            }
            let ix = (a.x + a.w).min(b.x + b.w) - a.x.max(b.x);
            let iy = (a.y + a.h).min(b.y + b.h) - a.y.max(b.y);
            if ix > 0.5 && iy > 0.5 {
                audit.overlaps += 1;
                audit.issues.push(format!("overlap:{}+{} ({:.1}x{:.1})", a.id, b.id, ix, iy));
            }
        }
    }

    if audit.min_touch_px == f32::MAX {
        audit.min_touch_px = 0.0;
    }
    if audit.min_font_px == f32::MAX {
        audit.min_font_px = 0.0;
    }
    audit
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn wcag_aa_contrast_dark_and_light_tokens() {
        // Obsidian Neon Dark
        for bg in [0x070A12u32, 0x0E1424, 0x131B2E, 0x1A243D] {
            for fg in [0xF5F3FFu32, 0xC4C9DB, 0x9AA5BE, 0x00F0FF, 0xC084FC, 0x34D399, 0xFBBF24, 0xFB7185] {
                let r = contrast_ratio(fg, bg);
                assert!(r >= 4.5, "Dark contrast fail: fg={:#08x} bg={:#08x} ratio={:.2}", fg, bg, r);
            }
        }
        // Nordic Slate Light
        for bg in [0xF4F6FBu32, 0xFFFFFF, 0xEDF1F8, 0xE2E8F4] {
            for fg in [0x0F172Au32, 0x334155, 0x475569, 0x0369A1, 0x6D28D9, 0x065F46, 0x92400E, 0xBE123C] {
                let r = contrast_ratio(fg, bg);
                assert!(r >= 4.5, "Light contrast fail: fg={:#08x} bg={:#08x} ratio={:.2}", fg, bg, r);
            }
        }
    }

    #[test]
    fn layout_auditor_detects_real_overlap_clip_and_oob() {
        let boxes = vec![
            LayoutBox::pill("a", 1, 10.0, 10.0, 80.0, 44.0, 390.0, 844.0, "OK", 12.0),
            LayoutBox::pill("b", 1, 70.0, 10.0, 80.0, 44.0, 390.0, 844.0, "A VERY LONG CLIPPED LABEL", 14.0),
            LayoutBox::container("c", 2, 350.0, 10.0, 80.0, 44.0, 390.0, 844.0),
        ];
        let audit = audit_layout(&boxes);
        assert_eq!(audit.overlaps, 1);
        assert_eq!(audit.clips, 1);
        assert_eq!(audit.out_of_bounds, 1);
        assert_eq!(audit.min_touch_px, 44.0);
        assert_eq!(audit.min_font_px, 12.0);
    }

    #[test]
    fn power_status_never_leaks_raw_or_minus_one() {
        let raw = "battery_present=0\nbattery_pct=-1\ncharging=0\nbacklight_present=0\nbacklight_dev=\nbacklight_pct=-1\ncpu_temp_c=42.5\nprofile=balanced\n";
        let sum = parse_power_status(raw);
        assert_eq!(sum.battery_text, "Not present (AC / VM)");
        assert_eq!(sum.backlight_text, "Not available");
        assert_eq!(sum.thermal_text, "42.5 °C");
        assert!(!sum.battery_text.contains("-1"));
        assert!(!sum.backlight_text.contains("-1"));
    }

    #[test]
    fn portal_grants_and_authd_helpers_do_not_fabricate() {
        let g = PortalGrant {
            app: "org.kainos.web".into(),
            cap: "network".into(),
            allowed: true,
        };
        assert_eq!(g.app, "org.kainos.web");
        let (rows, status) = load_portal_grants();
        if !Path::new("/usr/bin/kain-portal").exists() {
            assert!(rows.is_empty());
            assert!(status.contains("unavailable"));
        }
        let (_lockdown, auth_s) = read_authd_status();
        assert!(!auth_s.is_empty());
    }
}
