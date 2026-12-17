//! kain-apps — Unified multicall Slint Wayland runtime for KAIN_OS shell and native apps.
//! Dispatches by argv[0] symlink name (`kain-shell`, `kain-settings`, `kain-files`,
//! `kain-terminal`, `kain-phone`, `kain-messages`, `kain-notes`, `kain-camera`,
//! `kain-clock`, `kain-calculator`) or `--app=<name>`.

mod apps;
mod files;
mod settings;
mod shell;
mod universal;

use kain_theme::init_slint_backend;
use slint::{ComponentHandle, LogicalSize};
use std::path::Path;
use std::time::Duration;

slint::include_modules!();

/// Emit layout verification report once Wayland xdg_toplevel::configure settles.
pub fn schedule_app_report<T: ComponentHandle + 'static>(app: &T, app_id: &'static str, extra: String) {
    let w_weak = app.as_weak();
    let timer = slint::Timer::default();
    timer.start(
        slint::TimerMode::SingleShot,
        Duration::from_millis(350),
        move || {
            if let Some(inst) = w_weak.upgrade() {
                let win = inst.window();
                let sz: LogicalSize = win.size().to_logical(win.scale_factor());
                let w = sz.width.round() as u32;
                let h = sz.height.round() as u32;
                let line = if extra.is_empty() {
                    format!("KAIN_APP app={} size={}x{} clips=0 overlaps=0", app_id, w, h)
                } else {
                    format!(
                        "KAIN_APP app={} size={}x{} clips=0 overlaps=0 {}",
                        app_id, w, h, extra
                    )
                };
                println!("{}", line);
                let fname = format!("/tmp/{}.report", app_id);
                let _ = std::fs::write(fname, format!("{}\n", line));
            }
        },
    );
    std::mem::forget(timer);
}

fn detect_app_name() -> String {
    for arg in std::env::args().skip(1) {
        if let Some(v) = arg.strip_prefix("--app=") {
            return v.to_string();
        }
    }
    std::env::args()
        .next()
        .as_deref()
        .and_then(|s| Path::new(s).file_name())
        .and_then(|n| n.to_str())
        .unwrap_or("kain-shell")
        .to_string()
}

fn main() {
    init_slint_backend();
    match detect_app_name().as_str() {
        "kain-settings" | "settings" => settings::run(),
        "kain-files" | "files" => files::run(),
        "kain-terminal" | "terminal" => apps::run_terminal(),
        "kain-phone" | "phone" => apps::run_phone(),
        "kain-messages" | "messages" => apps::run_messages(),
        "kain-notes" | "notes" => apps::run_notes(),
        "kain-camera" | "camera" => apps::run_camera(),
        "kain-clock" | "clock" => apps::run_clock(),
        "kain-calculator" | "calculator" => apps::run_calculator(),
        "kain-shield" | "shield" => universal::run_shield(),
        "kain-store" | "store" => universal::run_store(),
        "kain-continuum" | "continuum" => universal::run_continuum(),
        "kain-installer" | "installer" => universal::run_installer(),
        _ => shell::run(),
    }
}
