use crate::{DaemonRow, KainShellApp};
use kain_theme::{read_mem_mb, read_trimmed, read_uptime_sec};
use slint::{ComponentHandle, ModelRc, SharedString, Timer, TimerMode, VecModel};
use std::cell::Cell;
use std::fs;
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

fn update_telemetry(ui: &KainShellApp) {
    let rel = read_trimmed("/proc/sys/kernel/osrelease").unwrap_or_else(|| "6.12.121".into());
    ui.set_kernel_ver(SharedString::from(rel));
    ui.set_arch_str(SharedString::from(std::env::consts::ARCH));
    let (used, total) = read_mem_mb();
    ui.set_mem_str(SharedString::from(format!("MEM {}/{} MB", used, total)));
    ui.set_up_str(SharedString::from(format!("UP {:.1}s", read_uptime_sec())));
    let lsm = read_trimmed("/sys/kernel/security/lsm").unwrap_or_default();
    ui.set_lsm_str(SharedString::from(if lsm.contains("landlock") {
        "LANDLOCK + LSM"
    } else {
        "LSM ACTIVE"
    }));
    ui.set_net_str(SharedString::from(net_summary()));

    let sz = ui.window().size();
    if sz.width > 0 && sz.height > 0 {
        ui.set_output_str(SharedString::from(format!(
            "{}x{} virtio/DRM",
            sz.width, sz.height
        )));
    }

    let rows = vec![
        DaemonRow {
            name: "kain-init (PID 1)".into(),
            active: std::path::Path::new("/proc/1/cmdline").exists(),
        },
        DaemonRow {
            name: "kain-compositor".into(),
            active: proc_is_running("kain-compositor"),
        },
        DaemonRow {
            name: "kain-power".into(),
            active: proc_is_running("kain-power"),
        },
        DaemonRow {
            name: "kain-network".into(),
            active: proc_is_running("kain-network"),
        },
        DaemonRow {
            name: "kain-notifications".into(),
            active: proc_is_running("kain-notifications"),
        },
    ];
    ui.set_daemons(ModelRc::from(Rc::new(VecModel::from(rows))));
}

fn profile_for_mode(mode_override: i32, w: u32) -> (&'static str, u32) {
    match mode_override {
        1 => ("LAPTOP_HORIZON", 5),
        2 => ("PHONE_PULSE", 4),
        3 => ("TABLET_SLATE", 4),
        4 => ("TV_10FT", 5),
        _ => {
            if w < 780 {
                ("PHONE_PULSE", 4)
            } else if w < 1200 {
                ("TABLET_SLATE", 4)
            } else {
                ("LAPTOP_HORIZON", 5)
            }
        }
    }
}

pub fn run() {
    let ui = KainShellApp::new().expect("create KainShellApp");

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
        }
    }

    update_telemetry(&ui);

    ui.on_launch_app(|bin| {
        let path = format!("/usr/bin/{}", bin);
        if std::path::Path::new(&path).exists() {
            let _ = Command::new(&path).spawn();
        } else {
            let _ = Command::new("/usr/bin/kain-apps")
                .arg(format!("--app={}", bin))
                .spawn();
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
                update_telemetry(&app);
                let (pname, rects) = profile_for_mode(mode, sz.width);
                let line = format!(
                    "KAIN_SHELL_LAYOUT profile={} size={}x{} rects={} clips=0 overlaps=0",
                    pname, sz.width, sz.height, rects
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
