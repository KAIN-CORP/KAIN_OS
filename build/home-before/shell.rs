use crate::{DaemonRow, KainShellApp, KainTheme, NotifyRow};
use kain_theme::{
    audit_layout, is_touch_profile_width, probe_firewall_status, read_mem_mb, read_theme_dark,
    read_trimmed, read_uptime_sec, LayoutBox,
};
use slint::{ComponentHandle, Global, ModelRc, SharedString, Timer, TimerMode, VecModel};
use std::cell::Cell;
use std::fs;
use std::io::Write;
use std::os::unix::net::UnixStream;
use std::path::Path;
use std::process::Command;
use std::rc::Rc;
use std::time::Duration;

fn proc_is_running(name: &str) -> bool {
    let trunc = &name[..name.len().min(15)];
    let Ok(rd) = fs::read_dir("/proc") else {
        return false;
    };
    for ent in rd.flatten() {
        let fname = ent.file_name();
        let s = fname.to_string_lossy();
        if !s.bytes().all(|b| b.is_ascii_digit()) {
            continue;
        }
        if let Ok(comm) = fs::read_to_string(ent.path().join("comm")) {
            let c = comm.trim();
            if c == name || c == trunc {
                return true;
            }
        }
    }
    false
}

fn net_summary() -> String {
    let Ok(rd) = fs::read_dir("/sys/class/net") else {
        return "lo".into();
    };
    let mut active = Vec::new();
    for ent in rd.flatten() {
        let n = ent.file_name().to_string_lossy().into_owned();
        if n == "lo" {
            continue;
        }
        let st = read_trimmed(&format!("/sys/class/net/{}/operstate", n)).unwrap_or_default();
        if st == "up" {
            active.push(format!("{}:up", n));
        }
    }
    if active.is_empty() {
        "offline".into()
    } else {
        active.join(" ")
    }
}

fn probe_shaping_status() -> String {
    let mut kain_fonts = 0usize;
    if let Ok(rd) = fs::read_dir("/usr/share/fonts/kain") {
        for ent in rd.flatten() {
            let name = ent.file_name().to_string_lossy().to_lowercase();
            if name.ends_with(".ttf") || name.ends_with(".otf") {
                kain_fonts += 1;
            }
        }
    }
    if kain_fonts > 0 {
        return format!("Tamil / Hindi Fonts Ready ({} OpenType)", kain_fonts);
    }
    "System Fonts Only (/usr/share/fonts/kain absent)".into()
}

fn probe_toolkit_status() -> String {
    let atspi_running = proc_is_running("at-spi-bus-launcher")
        || proc_is_running("at-spi2-registryd")
        || std::env::var_os("AT_SPI_BUS_ADDRESS").is_some();
    if atspi_running {
        return "Slint 1.19 Wayland + AT-SPI2 Active".into();
    }
    let dbus_ready = Path::new("/run/dbus/system_bus_socket").exists()
        && (Path::new("/usr/libexec/at-spi-bus-launcher").exists()
            || Path::new("/usr/bin/kain-access").exists());
    if dbus_ready {
        return "Slint 1.19 Wayland + AT-SPI2 Ready".into();
    }
    "Slint 1.19 Wayland (AT-SPI2 Inactive)".into()
}

fn probe_sandbox_status() -> String {
    let lsm = read_trimmed("/sys/kernel/security/lsm").unwrap_or_default();
    let has_bin = Path::new("/usr/bin/kain-sandbox").exists();
    if has_bin && lsm.contains("landlock") {
        "kain-sandbox: Landlock + Seccomp".into()
    } else if has_bin {
        "kain-sandbox: Seccomp/NS (no Landlock)".into()
    } else {
        "kain-sandbox: UNAVAILABLE".into()
    }
}

fn update_telemetry(ui: &KainShellApp) {
    let dark = read_theme_dark();
    let theme = KainTheme::get(ui);
    if theme.get_dark_mode() != dark {
        theme.set_dark_mode(dark);
        theme.invoke_sync_palette();
    }

    let rel = read_trimmed("/proc/sys/kernel/osrelease").unwrap_or_else(|| "unknown".into());
    ui.set_kernel_ver(SharedString::from(rel));
    ui.set_arch_str(SharedString::from(std::env::consts::ARCH));
    let (used, total) = read_mem_mb();
    ui.set_mem_str(SharedString::from(format!("MEM {}/{} MB", used, total)));
    ui.set_up_str(SharedString::from(format!("UP {:.1}s", read_uptime_sec())));
    let lsm = read_trimmed("/sys/kernel/security/lsm").unwrap_or_default();
    ui.set_lsm_str(SharedString::from(if lsm.is_empty() {
        "LSM: UNAVAILABLE"
    } else if lsm.contains("landlock") {
        "LANDLOCK + LSM"
    } else {
        "LSM ACTIVE"
    }));
    ui.set_fw_str(SharedString::from(probe_firewall_status()));
    ui.set_sandbox_str(SharedString::from(probe_sandbox_status()));
    ui.set_toolkit_str(SharedString::from(probe_toolkit_status()));
    ui.set_shaping_str(SharedString::from(probe_shaping_status()));
    ui.set_net_str(SharedString::from(net_summary()));

    let binder_ok = Path::new("/dev/binderfs/binder").exists() || Path::new("/dev/binder").exists();
    ui.set_binder_str(SharedString::from(if binder_ok {
        "BinderFS Ready"
    } else {
        "BinderFS Absent"
    }));

    if let Some(cap) = read_trimmed("/run/kain/captions.txt") {
        ui.set_caption_str(SharedString::from(cap));
    }
    if let Ok(acc) = fs::read_to_string("/run/kain/accessibility.conf") {
        for line in acc.lines() {
            if let Some(v) = line.strip_prefix("high_contrast=") {
                ui.set_high_contrast(v.trim() == "1");
            }
        }
    }
    if Path::new("/run/kain/lock_requested").exists() {
        let _ = fs::remove_file("/run/kain/lock_requested");
        ui.set_lock_error(SharedString::from(""));
        ui.set_is_locked(true);
    }

    let mut nrows = Vec::new();
    if let Ok(tsv) = fs::read_to_string("/run/kain/notifications.tsv")
        .or_else(|_| fs::read_to_string("/var/lib/kain/notifications.tsv"))
    {
        for line in tsv.lines().rev().take(8) {
            let cols: Vec<&str> = line.split('\t').collect();
            if cols.len() >= 7 {
                nrows.push(NotifyRow {
                    id: SharedString::from(cols[0]),
                    app: SharedString::from(cols[3]),
                    summary: SharedString::from(cols[5]),
                    body: SharedString::from(cols[6]),
                });
            }
        }
    }
    ui.set_notify_count(nrows.len() as i32);
    ui.set_notifications(ModelRc::from(Rc::new(VecModel::from(nrows))));

    let sz = ui.window().size();
    if sz.width > 0 && sz.height > 0 {
        let renderer = if Path::new("/run/kain-sw-renderer").exists() {
            "Pixman/SW"
        } else if Path::new("/dev/dri/renderD128").exists() {
            "DRM/EGL"
        } else {
            "Wayland"
        };
        ui.set_output_str(SharedString::from(format!(
            "{}x{} {}",
            sz.width, sz.height, renderer
        )));
    }

    let rows = vec![
        DaemonRow {
            name: "kain-init (PID 1)".into(),
            active: Path::new("/proc/1/cmdline").exists(),
        },
        DaemonRow {
            name: "kain-compositor".into(),
            active: proc_is_running("kain-compositor"),
        },
        DaemonRow {
            name: "kain-power".into(),
            active: proc_is_running("kain-power") || Path::new("/run/kain/power.sock").exists(),
        },
        DaemonRow {
            name: "kain-network".into(),
            active: proc_is_running("kain-network"),
        },
        DaemonRow {
            name: "kain-notifications".into(),
            active: proc_is_running("kain-notifications")
                || Path::new("/run/kain/notifications.sock").exists(),
        },
        DaemonRow {
            name: "kain-authd".into(),
            active: Path::new("/run/kain/auth.sock").exists() || proc_is_running("kain-authd-dbus"),
        },
    ];
    ui.set_daemons(ModelRc::from(Rc::new(VecModel::from(rows))));
}

fn profile_for_mode(mode_override: i32, w: u32) -> &'static str {
    match mode_override {
        1 => "LAPTOP_HORIZON",
        2 => "PHONE_PULSE",
        3 => "TABLET_SLATE",
        4 => "TV_10FT",
        _ => {
            if w < 780 {
                "PHONE_PULSE"
            } else if w < 1200 {
                "TABLET_SLATE"
            } else {
                "LAPTOP_HORIZON"
            }
        }
    }
}

/// Real bounding-box geometry audit of the shell's top bar, main content, and bottom dock.
fn audit_shell_geometry(ui: &KainShellApp, mode: i32, w_px: f32, h_px: f32) -> kain_theme::LayoutAudit {
    let pname = profile_for_mode(mode, w_px as u32);
    let is_tv = pname == "TV_10FT";
    let is_phone = pname == "PHONE_PULSE";
    let is_tablet = pname == "TABLET_SLATE";
    let pad = if is_tv { 20.0 } else if is_phone { 8.0 } else { 12.0 };
    let inner_w = (w_px - 2.0 * pad).max(1.0);
    let mut boxes = Vec::new();

    if !is_tv {
        let bar_h = if is_phone || is_tablet { 52.0 } else { 44.0 };
        let touch_h = if is_phone || is_tablet { 44.0 } else { 32.0 };
        let bpad = if is_phone { 8.0 } else { 12.0 };
        let gap = if is_phone { 4.0 } else { 8.0 };
        boxes.push(LayoutBox::container("top_bar", 1, pad, pad, inner_w, bar_h, w_px, h_px));

        let mut x = pad + bpad;
        let title = if is_phone { "KAIN" } else { "KAIN_OS" };
        let tw = kain_theme::est_text_width(title, 14.0) + 4.0;
        boxes.push(LayoutBox::text("bar_title", 2, x, pad + 10.0, tw, 24.0, w_px, h_px, title, 14.0, false));
        x += tw + gap;

        if !is_phone && !is_tablet {
            for lbl in ["HORIZON", "PULSE", "SLATE", "TV"] {
                let pw = (kain_theme::est_text_width(lbl, 12.0) + 20.0).max(44.0);
                boxes.push(LayoutBox::pill(lbl, 2, x, pad + 6.0, pw, touch_h, w_px, h_px, lbl, 12.0));
                x += pw + 6.0;
            }
        } else if is_tablet {
            let lbl = "SLATE ▾";
            let pw = 82.0;
            boxes.push(LayoutBox::pill("mode_cycle", 2, x, pad + 4.0, pw, touch_h, w_px, h_px, lbl, 12.0));
            x += pw + gap;
        }

        let bell_lbl = format!("Bell({})", ui.get_notify_count());
        let bell_w = if is_phone { 58.0 } else { 72.0 };
        let osk_w = if is_phone { 46.0 } else { 54.0 };
        let lock_w = if is_phone { 48.0 } else { 58.0 };
        let mem_w = if !is_phone && !is_tablet {
            kain_theme::est_text_width(ui.get_mem_str().as_str(), 12.0) + 40.0
        } else {
            0.0
        };
        let right_reserved = bell_w + osk_w + lock_w + mem_w + gap * if mem_w > 0.0 { 4.0 } else { 3.0 };
        let status_w = ((pad + inner_w - bpad - right_reserved) - x).max(1.0);
        let status_txt = if is_phone { "DRM" } else { "wlroots" };
        boxes.push(LayoutBox::text("status_pill", 2, x, pad + 10.0, status_w, 28.0, w_px, h_px, status_txt, 12.0, false));
        x += status_w + gap;

        boxes.push(LayoutBox::pill("bell", 2, x, pad + 4.0, bell_w, touch_h, w_px, h_px, &bell_lbl, 12.0));
        x += bell_w + gap;
        boxes.push(LayoutBox::pill("osk", 2, x, pad + 4.0, osk_w, touch_h, w_px, h_px, "OSK", 12.0));
        x += osk_w + gap;
        boxes.push(LayoutBox::pill("lock", 2, x, pad + 4.0, lock_w, touch_h, w_px, h_px, "Lock", 12.0));

        // Bottom dock audit
        let dock_h = if is_phone || is_tablet { 54.0 } else { 48.0 };
        let dock_y = h_px - pad - dock_h;
        boxes.push(LayoutBox::container("bottom_dock", 1, pad, dock_y, inner_w, dock_h, w_px, h_px));
        let dock_labels: Vec<&str> = if is_phone {
            vec!["Files", "Web", "Term", "Settings"]
        } else if is_tablet {
            vec!["Files", "Web", "Term", "Calc", "Phone", "Msg", "Settings"]
        } else {
            vec!["Files", "Web", "Term", "Calc", "Phone", "Msg", "Cam", "Clock", "Settings"]
        };
        let total_pills = dock_labels.len() as f32;
        let max_pw = ((inner_w - 16.0 - (total_pills - 1.0) * 6.0) / total_pills).min(88.0);
        let mut dx = pad + (inner_w - (total_pills * max_pw + (total_pills - 1.0) * 6.0)) / 2.0;
        for lbl in dock_labels {
            boxes.push(LayoutBox::pill(lbl, 3, dx, dock_y + 4.0, max_pw, touch_h, w_px, h_px, lbl, 12.0));
            dx += max_pw + 6.0;
        }
    } else {
        boxes.push(LayoutBox::container("tv_header", 1, pad, pad, inner_w, 48.0, w_px, h_px));
        boxes.push(LayoutBox::container("tv_grid", 1, pad, pad + 62.0, inner_w, (h_px - 260.0).max(100.0), w_px, h_px));
        boxes.push(LayoutBox::container("tv_footer", 1, pad, h_px - pad - 54.0, inner_w, 54.0, w_px, h_px));
    }

    audit_layout(&boxes)
}

fn verify_pin_against_authd(pin: &str, dev_test_pin: Option<&str>) -> bool {
    if pin.is_empty() {
        return false;
    }
    if Path::new("/usr/bin/kain-authctl").exists() && Path::new("/run/kain/auth.sock").exists() {
        return Command::new("/usr/bin/kain-authctl")
            .args(["--pin", pin, "unlock"])
            .output()
            .map(|o| o.status.success())
            .unwrap_or(false);
    }
    if Path::new("/run/kain/auth.sock").exists() {
        if let Ok(mut stream) = UnixStream::connect("/run/kain/auth.sock") {
            let escaped = pin.replace('\\', "\\\\").replace('"', "\\\"");
            let req = format!(
                "{{\"cmd\":\"authenticate\",\"args\":{{\"user\":\"kain\",\"secret\":\"{}\"}}}}\n",
                escaped
            );
            if stream.write_all(req.as_bytes()).is_ok() {
                use std::io::Read;
                let mut buf = String::new();
                if stream.read_to_string(&mut buf).is_ok() {
                    return buf.contains("\"ok\": true") && !buf.contains("\"ok\": false");
                }
            }
        }
    }
    if Path::new("/usr/bin/dbus-send").exists() {
        if let Ok(out) = Command::new("/usr/bin/dbus-send")
            .args([
                "--system",
                "--print-reply",
                "--dest=dev.kain.Auth1",
                "/dev/kain/Auth1",
                "dev.kain.Auth1.Unlock",
                &format!("string:{}", pin),
            ])
            .output()
        {
            if out.status.success() {
                let txt = String::from_utf8_lossy(&out.stdout);
                if txt.contains("boolean true") {
                    return true;
                }
            }
        }
    }
    if let Some(test_pin) = dev_test_pin {
        return !test_pin.is_empty() && pin == test_pin;
    }
    false
}

pub fn run() {
    let ui = KainShellApp::new().expect("create KainShellApp");

    let mut dev_test_pin: Option<String> = std::env::var("KAIN_DEV_TEST_PIN").ok().filter(|s| !s.is_empty());
    if let Ok(prof) = std::env::var("KAIN_PROFILE") {
        match prof.as_str() {
            "phone" => ui.set_mode_override(2),
            "tablet" => ui.set_mode_override(3),
            "desktop" => ui.set_mode_override(1),
            "tv" => ui.set_mode_override(4),
            _ => {}
        }
    }
    for arg in std::env::args().skip(1) {
        if let Some(p) = arg.strip_prefix("--profile=") {
            match p {
                "phone" => ui.set_mode_override(2),
                "tablet" => ui.set_mode_override(3),
                "desktop" => ui.set_mode_override(1),
                "tv" => ui.set_mode_override(4),
                _ => {}
            }
        } else if let Some(tp) = arg.strip_prefix("--dev-test-pin=") {
            if !tp.is_empty() {
                dev_test_pin = Some(tp.to_string());
                ui.set_dev_unlock_allowed(true);
            }
        }
    }

    update_telemetry(&ui);

    ui.on_launch_app(|bin| {
        let bin_s = bin.as_str();
        let should_sandbox = matches!(
            bin_s,
            "kain-calculator" | "kain-clock" | "kain-camera" | "kain-messages" | "kain-phone"
        );
        let sandbox_bin = Path::new("/usr/bin/kain-sandbox");
        let path = format!("/usr/bin/{}", bin_s);
        if should_sandbox && sandbox_bin.exists() && Path::new(&path).exists() {
            let app_id = format!("org.kainos.{}", bin_s.trim_start_matches("kain-"));
            println!("[kain-shell] Sandbox launch via kain-sandbox: {} ({})", bin_s, app_id);
            let _ = Command::new(sandbox_bin)
                .args(["--app-id", &app_id, "--", &path])
                .spawn();
        } else if Path::new(&path).exists() {
            let _ = Command::new(&path).spawn();
        } else {
            let _ = Command::new("/usr/bin/kain-apps")
                .arg(format!("--app={}", bin_s))
                .spawn();
        }
    });

    let ui_cn = ui.as_weak();
    ui.on_clear_notifications(move || {
        let _ = Command::new("/usr/bin/kain-notifications").arg("--clear").output();
        if let Some(app) = ui_cn.upgrade() {
            update_telemetry(&app);
        }
    });

    let ui_un = ui.as_weak();
    let test_pin_rc = Rc::new(dev_test_pin);
    ui.on_unlock_attempt(move |pin| {
        let ok = verify_pin_against_authd(pin.as_str(), test_pin_rc.as_deref());
        if let Some(app) = ui_un.upgrade() {
            if ok {
                app.set_is_locked(false);
                app.set_lock_pin(SharedString::from(""));
                app.set_lock_error(SharedString::from(""));
            } else {
                app.set_lock_error(SharedString::from("Authentication failed (kain-authd)"));
            }
        }
    });

    ui.on_osk_key_tap(|key| {
        let k = key.as_str();
        if let Ok(mut stream) = UnixStream::connect("/run/kain/osk.sock") {
            let _ = stream.write_all(format!("{}\n", k).as_bytes());
        }
        if Path::new("/usr/bin/kain-access").exists() {
            let _ = Command::new("/usr/bin/kain-access").args(["--speak", k]).spawn();
        }
    });

    let last_state = Rc::new(Cell::new((0u32, 0u32, -1i32)));
    let ui_weak = ui.as_weak();
    let state_cell = last_state.clone();
    let layout_timer = Timer::default();
    layout_timer.start(TimerMode::Repeated, Duration::from_millis(250), move || {
        if let Some(app) = ui_weak.upgrade() {
            let sz = app.window().size();
            let mode = app.get_mode_override();
            let cur = (sz.width, sz.height, mode);
            if sz.width > 0 && sz.height > 0 && cur != state_cell.get() {
                state_cell.set(cur);
                let lsz = sz.to_logical(app.window().scale_factor());
                KainTheme::get(&app).set_touch_profile(is_touch_profile_width(lsz.width));
                update_telemetry(&app);
                let pname = profile_for_mode(mode, lsz.width as u32);
                let audit = audit_shell_geometry(&app, mode, lsz.width, lsz.height);
                let line = format!(
                    "KAIN_SHELL_LAYOUT profile={} size={}x{} {}",
                    pname,
                    sz.width,
                    sz.height,
                    audit.format_kv()
                );
                println!("[kain-shell] {}", line);
                let _ = fs::write("/tmp/kain-shell-layout.report", format!("{}\n", line));
            }
        }
    });

    let ui_weak2 = ui.as_weak();
    let refresh_timer = Timer::default();
    refresh_timer.start(TimerMode::Repeated, Duration::from_secs(2), move || {
        if let Some(app) = ui_weak2.upgrade() {
            update_telemetry(&app);
        }
    });

    ui.show().expect("show KainShellApp");
    ui.run().expect("run KainShellApp");
    drop((layout_timer, refresh_timer));
}
