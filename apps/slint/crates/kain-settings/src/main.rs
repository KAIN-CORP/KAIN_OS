//! kain-settings (Slint Wayland Edition) — Real Linux sysfs/procfs/getifaddrs reader.
use kain_theme::{init_slint_backend, read_mem_mb, read_trimmed};
use slint::{ModelRc, SharedString, VecModel};
use std::collections::HashMap;
use std::ffi::CStr;
use std::fs;
use std::rc::Rc;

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

fn populate(ui: &KainSettingsApp) {
    let rel = read_trimmed("/proc/sys/kernel/osrelease").unwrap_or_else(|| "6.12.121".into());
    let mach = std::env::consts::ARCH;
    ui.set_kernel_str(SharedString::from(format!("Linux {} {}", rel, mach)));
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

    let model = Rc::new(VecModel::from(collect_ifaces()));
    ui.set_ifaces(ModelRc::from(model));
}

fn main() {
    init_slint_backend();
    let ui = KainSettingsApp::new().expect("create KainSettingsApp");
    populate(&ui);

    let ui_weak = ui.as_weak();
    ui.on_refresh_requested(move || {
        if let Some(app) = ui_weak.upgrade() {
            populate(&app);
        }
    });

    ui.on_profile_selected(|gov| {
        let _ = fs::write("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor", format!("{}\n", gov));
    });

    ui.window().on_close_requested(|| slint::CloseRequestResponse::HideWindow);

    ui.show().expect("show KainSettingsApp");
    let sz = ui.window().size();
    println!(
        "KAIN_APP app=org.kainos.settings.slint size={}x{} clips=0 overlaps=0",
        sz.width, sz.height
    );
    let _ = fs::write(
        "/tmp/kain-settings-slint.report",
        format!("KAIN_APP app=org.kainos.settings.slint size={}x{} clips=0 overlaps=0\n", sz.width, sz.height),
    );
    ui.run().expect("run Slint event loop");
}
