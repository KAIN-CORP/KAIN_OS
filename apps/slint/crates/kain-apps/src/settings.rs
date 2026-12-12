use crate::{schedule_app_report, KainSettingsApp, NetIfaceRow};
use kain_theme::{kain_store_dir, read_mem_mb, read_trimmed, write_synced};
use slint::{ComponentHandle, ModelRc, SharedString, VecModel};
use std::collections::HashMap;
use std::ffi::CStr;
use std::fs;
use std::rc::Rc;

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

fn populate(ui: &KainSettingsApp) {
    let rel = read_trimmed("/proc/sys/kernel/osrelease").unwrap_or_else(|| "6.12.121".into());
    ui.set_kernel_str(SharedString::from(format!("Linux {} {}", rel, std::env::consts::ARCH)));
    ui.set_hostname_str(SharedString::from(
        read_trimmed("/etc/hostname").unwrap_or_else(|| "kain-os".into()),
    ));
    let (used, total) = read_mem_mb();
    ui.set_mem_str(SharedString::from(format!("{} / {} MB", used, total)));
    ui.set_lsm_str(SharedString::from(
        read_trimmed("/sys/kernel/security/lsm").unwrap_or_else(|| "landlock,apparmor".into()),
    ));
    let pwr = fs::read_to_string("/run/kain-power.status")
        .ok()
        .map(|s| s.lines().collect::<Vec<_>>().join(" | "))
        .unwrap_or_else(|| "kain-power active (AC / schedutil)".into());
    ui.set_power_str(SharedString::from(pwr));
    ui.set_ifaces(ModelRc::from(Rc::new(VecModel::from(collect_ifaces()))));
}

fn load_prefs() -> (i32, bool, String) {
    let (dir, _) = kain_store_dir("settings");
    let mut lang = 0i32;
    let mut reduced = std::path::Path::new("/etc/kain/reduced_motion").exists()
        || std::path::Path::new("/run/kain-reduced-motion").exists();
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
    let body = format!("lang={}\nreduced_motion={}\nprofile={}\n", lang, if reduced { 1 } else { 0 }, prof);
    let _ = write_synced(&dir.join("prefs.conf"), &body);
    if reduced {
        let _ = fs::write("/run/kain-reduced-motion", "1\n");
    } else {
        let _ = fs::remove_file("/run/kain-reduced-motion");
    }
}

pub fn run() {
    let ui = KainSettingsApp::new().expect("create KainSettingsApp");
    let (lang, reduced, prof) = load_prefs();
    ui.set_lang_idx(lang);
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
        let _ = fs::write("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor", format!("{}\n", gov));
        if let Some(app) = ui_w2.upgrade() {
            save_prefs(app.get_lang_idx(), app.get_reduced_motion(), app.get_active_profile().as_str());
        }
    });
    let ui_w3 = ui.as_weak();
    ui.on_lang_selected(move |idx| {
        if let Some(app) = ui_w3.upgrade() {
            save_prefs(idx, app.get_reduced_motion(), app.get_active_profile().as_str());
        }
    });
    let ui_w4 = ui.as_weak();
    ui.on_toggle_reduced_motion(move || {
        if let Some(app) = ui_w4.upgrade() {
            let next = !app.get_reduced_motion();
            app.set_reduced_motion(next);
            save_prefs(app.get_lang_idx(), next, app.get_active_profile().as_str());
        }
    });

    ui.show().expect("show KainSettingsApp");
    schedule_app_report(&ui, "org.kainos.settings", String::new());
    ui.run().expect("run KainSettingsApp");
}
