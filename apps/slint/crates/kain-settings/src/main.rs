//! kain-settings (Slint Wayland Edition) — Real Linux sysfs/procfs/getifaddrs,
//! power summary, theme/scale/boot-theme/reduced-motion prefs, authd lockdown & kain-portal grants.
use kain_theme::{
    audit_layout, init_slint_backend, is_touch_profile_width, kain_store_dir, load_portal_grants,
    probe_firewall_status, read_authd_status, read_boot_theme, read_mem_mb, read_power_summary,
    read_reduced_motion, read_scale_pct, read_theme_dark, read_trimmed, save_boot_theme,
    save_reduced_motion, save_scale_pct, save_theme_dark, toggle_authd_lockdown,
    toggle_portal_grant, write_synced, LayoutBox,
};
use slint::{ComponentHandle, LogicalSize, ModelRc, SharedString, Timer, TimerMode, VecModel};
use std::collections::HashMap;
use std::ffi::CStr;
use std::fs;
use std::rc::Rc;
use std::time::Duration;

slint::include_modules!();

fn collect_ipv4_addrs() -> HashMap<String, String> {
    let mut map = HashMap::new();
    unsafe {
        let mut ifap: *mut libc::ifaddrs = std::ptr::null_mut();
        if libc::getifaddrs(&mut ifap) != 0 {
            return map;
        }
        let mut cur = ifap;
        while !cur.is_null() {
            let ifa = &*cur;
            if !ifa.ifa_addr.is_null() && (*ifa.ifa_addr).sa_family as i32 == libc::AF_INET {
                let sa_in = &*(ifa.ifa_addr as *const libc::sockaddr_in);
                let name = CStr::from_ptr(ifa.ifa_name).to_string_lossy().into_owned();
                let ip = std::net::Ipv4Addr::from(u32::from_be(sa_in.sin_addr.s_addr)).to_string();
                map.insert(name, ip);
            }
            cur = ifa.ifa_next;
        }
        libc::freeifaddrs(ifap);
    }
    map
}

fn collect_ifaces() -> Vec<NetIfaceRow> {
    let ips = collect_ipv4_addrs();
    let mut rows = Vec::new();
    if let Ok(entries) = fs::read_dir("/sys/class/net") {
        let mut names: Vec<String> = entries
            .flatten()
            .map(|e| e.file_name().to_string_lossy().into_owned())
            .collect();
        names.sort();
        for name in names {
            let state = read_trimmed(&format!("/sys/class/net/{}/operstate", name))
                .unwrap_or_else(|| "unknown".into());
            let mac = read_trimmed(&format!("/sys/class/net/{}/address", name))
                .unwrap_or_else(|| "00:00:00:00:00:00".into());
            let ip = ips.get(&name).cloned().unwrap_or_else(|| "unassigned".into());
            rows.push(NetIfaceRow {
                name: SharedString::from(name),
                state: SharedString::from(state),
                ip: SharedString::from(ip),
                mac: SharedString::from(mac),
            });
        }
    }
    rows
}

fn refresh_portal_ui(ui: &KainSettingsApp) {
    let (raw_grants, portal_status) = load_portal_grants();
    let rows: Vec<PortalGrantRow> = raw_grants
        .into_iter()
        .map(|g| PortalGrantRow {
            app: SharedString::from(g.app),
            cap: SharedString::from(g.cap),
            allowed: g.allowed,
        })
        .collect();
    ui.set_portal_status(SharedString::from(portal_status));
    ui.set_grants(ModelRc::from(Rc::new(VecModel::from(rows))));
}

fn populate(ui: &KainSettingsApp) {
    let rel = read_trimmed("/proc/sys/kernel/osrelease").unwrap_or_else(|| "unknown".into());
    ui.set_kernel_str(SharedString::from(format!("Linux {} {}", rel, std::env::consts::ARCH)));
    ui.set_hostname_str(SharedString::from(
        read_trimmed("/etc/hostname").unwrap_or_else(|| "kain-os".into()),
    ));
    let (used, total) = read_mem_mb();
    ui.set_mem_str(SharedString::from(format!("{} / {} MB", used, total)));
    ui.set_lsm_str(SharedString::from(
        read_trimmed("/sys/kernel/security/lsm").unwrap_or_else(|| "unavailable".into()),
    ));
    ui.set_fw_str(SharedString::from(probe_firewall_status()));

    let pwr = read_power_summary();
    ui.set_battery_str(SharedString::from(pwr.battery_text));
    ui.set_backlight_str(SharedString::from(pwr.backlight_text));
    ui.set_thermal_str(SharedString::from(pwr.thermal_text));

    let (lockdown, auth_s) = read_authd_status();
    ui.set_lockdown_active(lockdown);
    ui.set_auth_str(SharedString::from(auth_s));

    refresh_portal_ui(ui);
    ui.set_ifaces(ModelRc::from(Rc::new(VecModel::from(collect_ifaces()))));
}

fn load_prefs() -> (i32, bool, String) {
    let (dir, _) = kain_store_dir("settings");
    let mut lang = 0i32;
    let mut reduced = read_reduced_motion();
    let mut prof = "Balanced".to_string();
    if let Ok(txt) = fs::read_to_string(dir.join("prefs.conf")) {
        for line in txt.lines() {
            if let Some(v) = line.strip_prefix("lang=") {
                lang = v.trim().parse().unwrap_or(0);
            } else if let Some(v) = line.strip_prefix("reduced_motion=") {
                reduced = v.trim() == "1";
            } else if let Some(v) = line.strip_prefix("profile=") {
                prof = v.trim().to_string();
            }
        }
    }
    (lang, reduced, prof)
}

fn save_prefs(lang: i32, reduced: bool, prof: &str) {
    let (dir, _) = kain_store_dir("settings");
    let body = format!(
        "lang={}\nreduced_motion={}\nprofile={}\n",
        lang,
        if reduced { 1 } else { 0 },
        prof
    );
    let _ = write_synced(&dir.join("prefs.conf"), &body);
    save_reduced_motion(reduced);
}

fn main() {
    init_slint_backend();
    let ui = KainSettingsApp::new().expect("create KainSettingsApp");
    let (lang, reduced, prof) = load_prefs();
    ui.set_lang_idx(lang);
    ui.set_dark_mode(read_theme_dark());
    ui.set_scale_pct(read_scale_pct());
    ui.set_boot_theme(SharedString::from(read_boot_theme()));
    ui.set_reduced_motion(reduced);
    ui.set_active_profile(SharedString::from(prof));
    populate(&ui);

    let ui_weak = ui.as_weak();
    ui.on_refresh_requested(move || {
        if let Some(app) = ui_weak.upgrade() {
            populate(&app);
        }
    });

    let ui_w2 = ui.as_weak();
    ui.on_profile_selected(move |gov| {
        let _ = fs::write(
            "/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor",
            format!("{}\n", gov),
        );
        if let Some(app) = ui_w2.upgrade() {
            save_prefs(
                app.get_lang_idx(),
                app.get_reduced_motion(),
                app.get_active_profile().as_str(),
            );
        }
    });

    let ui_w3 = ui.as_weak();
    ui.on_lang_selected(move |idx| {
        if let Some(app) = ui_w3.upgrade() {
            save_prefs(
                idx,
                app.get_reduced_motion(),
                app.get_active_profile().as_str(),
            );
        }
    });

    let ui_wt = ui.as_weak();
    ui.on_toggle_theme(move || {
        if let Some(app) = ui_wt.upgrade() {
            let next = !app.get_dark_mode();
            app.set_dark_mode(next);
            save_theme_dark(next);
        }
    });

    ui.on_scale_selected(move |pct| {
        save_scale_pct(pct);
    });

    ui.on_boot_theme_selected(move |bt| {
        save_boot_theme(bt.as_str());
    });

    let ui_w4 = ui.as_weak();
    ui.on_toggle_reduced_motion(move || {
        if let Some(app) = ui_w4.upgrade() {
            let next = !app.get_reduced_motion();
            app.set_reduced_motion(next);
            save_prefs(
                app.get_lang_idx(),
                next,
                app.get_active_profile().as_str(),
            );
        }
    });

    let ui_wl = ui.as_weak();
    ui.on_toggle_lockdown(move || {
        if let Some(app) = ui_wl.upgrade() {
            let enable = !app.get_lockdown_active();
            let (next_lockdown, msg) = toggle_authd_lockdown(enable, None);
            app.set_lockdown_active(next_lockdown);
            app.set_auth_str(SharedString::from(msg));
            refresh_portal_ui(&app);
        }
    });

    let ui_wg = ui.as_weak();
    ui.on_toggle_grant(move |app_id, cap, allow| {
        let _ = toggle_portal_grant(app_id.as_str(), cap.as_str(), allow);
        if let Some(app) = ui_wg.upgrade() {
            refresh_portal_ui(&app);
        }
    });

    ui.on_close_window(|| {
        let _ = slint::quit_event_loop();
    });
    ui.window().on_close_requested(|| slint::CloseRequestResponse::HideWindow);

    ui.show().expect("show KainSettingsApp");

    let ui_rep = ui.as_weak();
    let timer = Timer::default();
    timer.start(TimerMode::SingleShot, Duration::from_millis(350), move || {
        if let Some(app) = ui_rep.upgrade() {
            let win = app.window();
            let sz: LogicalSize = win.size().to_logical(win.scale_factor());
            let w = sz.width;
            let h = sz.height;
            let th = if is_touch_profile_width(w) { 44.0 } else { 32.0 };
            let inner_w = (w - 24.0).max(1.0);
            let boxes = vec![
                LayoutBox::container("settings_hdr", 1, 12.0, 12.0, inner_w, 96.0, w, h),
                LayoutBox::pill("settings_sync", 2, (w - 134.0).max(12.0), 20.0, 64.0, th, w, h, "SYNC", 12.0),
                LayoutBox::pill("settings_close", 2, (w - 64.0).max(82.0), 20.0, 44.0, th, w, h, "X", 12.0),
                LayoutBox::container("settings_body", 1, 12.0, 118.0, inner_w, (h - 130.0).max(40.0), w, h),
            ];
            let audit = audit_layout(&boxes);
            let line = format!(
                "KAIN_APP app=org.kainos.settings.slint size={}x{} {}",
                w.round() as u32,
                h.round() as u32,
                audit.format_kv()
            );
            println!("{}", line);
            let _ = fs::write("/tmp/kain-settings-slint.report", format!("{}\n", line));
        }
    });
    std::mem::forget(timer);

    ui.run().expect("run Slint event loop");
}
