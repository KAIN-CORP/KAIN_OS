from pathlib import Path
p=Path("apps/slint/crates/kain-apps")
def write(file,s):
 file.write_bytes(s.encode())
def replaceblock(s,start,end,new):
 i=s.index(start)
 return s[:i]+new+s[s.index(end,i):]
f=p/'Cargo.toml'
write(f,f.read_text().replace('[dependencies]','[dependencies]\nserde_json = "1"'))
f=p/'src/shell.rs'
s=f.read_text()
s=replaceblock(s,'fn proc_is_running','fn probe_shaping_status', '''fn process_names() -> std::collections::HashSet<String> {
    fs::read_dir("/proc").into_iter().flatten().flatten()
        .filter(|entry| entry.file_name().to_string_lossy().parse::<u32>().is_ok())
        .filter_map(|entry| fs::read_to_string(entry.path().join("comm")).ok())
        .map(|name| name.trim().to_owned())
        .collect()
}

fn net_summary() -> String {
    let Ok(entries) = fs::read_dir("/sys/class/net") else {
        return "Link unknown".into();
    };
    let mut active = Vec::new();
    let mut unknown = false;
    for entry in entries.flatten() {
        let name = entry.file_name().to_string_lossy().into_owned();
        if name == "lo" { continue; }
        match fs::read_to_string(entry.path().join("operstate")).as_deref().map(str::trim) {
            Ok("up") => active.push(name),
            Ok("down" | "lowerlayerdown" | "notpresent") => (),
            _ => unknown = true,
        }
    }
    active.sort();
    match active.first() {
        Some(first) if active.len() > 1 => format!("{first} +{}", active.len()-1),
        Some(first) => format!("{first} linked"),
        None if unknown => "Link unknown".into(),
        None => "No link".into(),
    }
}

fn local_time() -> String {
    // localtime_r writes into caller-owned memory and signals failure with null.
    unsafe {
        let now = libc::time(std::ptr::null_mut());
        let mut local = std::mem::MaybeUninit::uninit();
        if libc::localtime_r(&now, local.as_mut_ptr()).is_null() {
            return "--:--".into();
        }
        let t = local.assume_init();
        format!("{:02}:{:02}", t.tm_hour, t.tm_min)
    }
}

''')
s=s.replace('fn probe_toolkit_status()', 'fn probe_toolkit_status(proc_is_running: impl Fn(&str) -> bool)')
s=s.replace('    ui.set_toolkit_str(SharedString::from(probe_toolkit_status()));','''    let names = process_names();
    let proc_is_running = |name: &str| names.contains(&name[..name.len().min(15)]);
    ui.set_clock_text(local_time().into());
    ui.set_toolkit_str(SharedString::from(probe_toolkit_status(proc_is_running)));''')
s=replaceblock(s,'fn verify_pin_against_authd','pub fn run()', '''#[path = "session_auth.rs"]
mod session_auth;

''')
s=replaceblock(s,'    let mut dev_test_pin','    if let Ok(prof)', '')
s=replaceblock(s,'        } else if let Some(tp)', '    update_telemetry(&ui);','''        }
    }

''')
s=replaceblock(s,'    let test_pin_rc', '    ui.on_osk_key_tap', '''    ui.on_unlock_attempt(move |pin| {
        let Some(app) = ui_un.upgrade() else { return; };
        if !app.get_is_locked() || app.get_auth_pending() { return; }
        app.set_lock_pin("".into());
        app.set_auth_pending(true);
        let weak = ui_un.clone();
        let secret = pin.to_string();
        std::thread::spawn(move || {
            let ok = session_auth::verify(&secret);
            let _ = weak.upgrade_in_event_loop(move |app| {
                app.set_auth_pending(false);
                if ok {
                    app.set_is_locked(false);
                    app.set_lock_error("".into());
                } else {
                    app.set_lock_error("Could not unlock. Check your PIN or try again later.".into());
                }
            });
        });
    });

''')
s=s.replace('        let k = key.as_str();','        if ui_keys.upgrade().is_none_or(|ui| ui.get_is_locked()) { return; }\n        let k = key.as_str();').replace('    ui.on_osk_key_tap','    let ui_keys = ui.as_weak();\n    ui.on_osk_key_tap')
s=s.replace('    ui.on_launch_app(|bin| {','    let launcher = ui.as_weak();\n    ui.on_launch_app(move |bin| {\n        if launcher.upgrade().is_none_or(|ui| ui.get_is_locked()) { return; }')
write(f,s)
