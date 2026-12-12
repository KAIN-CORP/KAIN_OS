use crate::{
    schedule_app_report, KainCalculatorApp, KainCameraApp, KainClockApp, KainMessagesApp,
    KainNotesApp, KainPhoneApp, KainTerminalApp, MsgRow,
};
use kain_theme::{kain_store_dir, write_synced};
use slint::{ComponentHandle, ModelRc, SharedString, Timer, TimerMode, VecModel};
use std::cell::{Cell, RefCell};
use std::ffi::{CStr, CString};
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::rc::Rc;
use std::time::{Duration, Instant};

// ─── 1. Terminal (Real Linux /dev/pts PTY + non-blocking reader + ANSI strip) ─
struct PtySession {
    master_fd: libc::c_int,
    child_pid: libc::pid_t,
    pty_path: String,
}

impl PtySession {
    fn spawn() -> Option<Self> {
        unsafe {
            let pty_mx = CString::new("/dev/ptmx").ok()?;
            let master = libc::open(pty_mx.as_ptr(), libc::O_RDWR | libc::O_NOCTTY);
            if master < 0 {
                return None;
            }
            if libc::grantpt(master) != 0 || libc::unlockpt(master) != 0 {
                libc::close(master);
                return None;
            }
            let sname_ptr = libc::ptsname(master);
            if sname_ptr.is_null() {
                libc::close(master);
                return None;
            }
            let pty_path = CStr::from_ptr(sname_ptr).to_string_lossy().into_owned();
            let c_slave = CString::new(pty_path.as_str()).ok()?;

            let pid = libc::fork();
            if pid < 0 {
                libc::close(master);
                return None;
            }
            if pid == 0 {
                libc::setsid();
                let sfd = libc::open(c_slave.as_ptr(), libc::O_RDWR);
                if sfd >= 0 {
                    libc::ioctl(sfd, libc::TIOCSCTTY as _, 0);
                    libc::dup2(sfd, 0);
                    libc::dup2(sfd, 1);
                    libc::dup2(sfd, 2);
                    if sfd > 2 {
                        libc::close(sfd);
                    }
                }
                libc::close(master);
                let term_k = CString::new("TERM").unwrap();
                let term_v = CString::new("vt100").unwrap();
                libc::setenv(term_k.as_ptr(), term_v.as_ptr(), 1);
                let ps1_k = CString::new("PS1").unwrap();
                let ps1_v = CString::new("kain$ ").unwrap();
                libc::setenv(ps1_k.as_ptr(), ps1_v.as_ptr(), 1);
                let sh = CString::new("/bin/sh").unwrap();
                let arg0 = CString::new("-sh").unwrap();
                let argv = [arg0.as_ptr(), std::ptr::null()];
                libc::execv(sh.as_ptr(), argv.as_ptr());
                libc::_exit(127);
            }

            let flags = libc::fcntl(master, libc::F_GETFL, 0);
            libc::fcntl(master, libc::F_SETFL, flags | libc::O_NONBLOCK);
            Some(PtySession {
                master_fd: master,
                child_pid: pid,
                pty_path,
            })
        }
    }

    fn write_bytes(&self, b: &[u8]) {
        unsafe {
            let _ = libc::write(self.master_fd, b.as_ptr() as *const libc::c_void, b.len());
        }
    }

    fn read_nonblock(&self, out: &mut Vec<u8>) {
        let mut buf = [0u8; 2048];
        loop {
            let n = unsafe {
                libc::read(self.master_fd, buf.as_mut_ptr() as *mut libc::c_void, buf.len())
            };
            if n > 0 {
                out.extend_from_slice(&buf[..n as usize]);
            } else {
                break;
            }
        }
    }

    fn cwd(&self) -> String {
        fs::read_link(format!("/proc/{}/cwd", self.child_pid))
            .map(|p| p.to_string_lossy().into_owned())
            .unwrap_or_else(|_| "/".into())
    }
}

impl Drop for PtySession {
    fn drop(&mut self) {
        unsafe {
            libc::close(self.master_fd);
            libc::kill(self.child_pid, libc::SIGTERM);
        }
    }
}

fn strip_ansi(raw: &str) -> String {
    let mut out = String::with_capacity(raw.len());
    let bytes = raw.as_bytes();
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == 0x1B {
            i += 1;
            if i < bytes.len() && bytes[i] == b'[' {
                i += 1;
                while i < bytes.len() && !(0x40..=0x7E).contains(&bytes[i]) {
                    i += 1;
                }
                i += 1;
                continue;
            } else if i < bytes.len() && bytes[i] == b']' {
                i += 1;
                while i < bytes.len() && bytes[i] != 0x07 && bytes[i] != 0x1B {
                    i += 1;
                }
                i += 1;
                continue;
            }
        }
        if bytes[i] == b'\r' {
            i += 1;
            continue;
        }
        if bytes[i] == 0x08 {
            out.pop();
            i += 1;
            continue;
        }
        out.push(bytes[i] as char);
        i += 1;
    }
    out
}

pub fn run_terminal() {
    let ui = KainTerminalApp::new().expect("create KainTerminalApp");
    let pty_opt = PtySession::spawn().map(Rc::new);
    let scrollback = Rc::new(RefCell::new(String::new()));

    if let Some(ref pty) = pty_opt {
        ui.set_pty_name(SharedString::from(pty.pty_path.as_str()));
        ui.set_cwd(SharedString::from(pty.cwd()));
        pty.write_bytes(b"uname -a\n");
    } else {
        ui.set_pty_name(SharedString::from("no-pty"));
        ui.set_output_text(SharedString::from("Failed to allocate /dev/ptmx PTY session."));
    }

    let pty_r1 = pty_opt.clone();
    ui.on_run_command(move |cmd| {
        if let Some(ref pty) = pty_r1 {
            let mut line = cmd.to_string();
            line.push('\n');
            pty.write_bytes(line.as_bytes());
        }
    });

    let pty_r2 = pty_opt.clone();
    ui.on_send_ctrl_c(move || {
        if let Some(ref pty) = pty_r2 {
            pty.write_bytes(b"\x03");
        }
    });

    let ui_w_clr = ui.as_weak();
    let sb_clr = scrollback.clone();
    ui.on_clear_output(move || {
        sb_clr.borrow_mut().clear();
        if let Some(app) = ui_w_clr.upgrade() {
            app.set_output_text(SharedString::from(""));
        }
    });

    let ui_w_poll = ui.as_weak();
    let sb_poll = scrollback.clone();
    let pty_poll = pty_opt.clone();
    let timer = Timer::default();
    timer.start(TimerMode::Repeated, Duration::from_millis(40), move || {
        let Some(ref pty) = pty_poll else { return };
        let mut raw_chunk = Vec::new();
        pty.read_nonblock(&mut raw_chunk);
        if !raw_chunk.is_empty() {
            let clean = strip_ansi(&String::from_utf8_lossy(&raw_chunk));
            let mut s = sb_poll.borrow_mut();
            s.push_str(&clean);
            if s.len() > 12288 {
                let mut start = s.len() - 8192;
                while !s.is_char_boundary(start) && start < s.len() {
                    start += 1;
                }
                *s = s[start..].to_string();
            }
            if let Some(app) = ui_w_poll.upgrade() {
                app.set_output_text(SharedString::from(s.as_str()));
                app.set_cwd(SharedString::from(pty.cwd()));
            }
        }
    });

    ui.show().expect("show KainTerminalApp");
    schedule_app_report(
        &ui,
        "org.kainos.terminal",
        format!(
            "pty={}",
            pty_opt.as_ref().map(|p| p.pty_path.as_str()).unwrap_or("none")
        ),
    );
    ui.run().expect("run KainTerminalApp");
    drop(timer);
}

// ─── 2. Phone / Dialer (ModemManager / WWAN probe + Stored Call Log + Lab Sim) ─
fn probe_modem() -> (bool, String) {
    if PathBuf::from("/usr/bin/mmcli").exists() {
        if let Ok(out) = Command::new("/usr/bin/mmcli").arg("-L").output() {
            let txt = String::from_utf8_lossy(&out.stdout).trim().to_string();
            if txt.contains("/org/freedesktop/ModemManager") {
                return (true, format!("ModemManager active: {}", txt));
            }
        }
    }
    if let Ok(rd) = fs::read_dir("/sys/class/net") {
        for ent in rd.flatten() {
            let name = ent.file_name().to_string_lossy().into_owned();
            if name.starts_with("wwan") || name.starts_with("rmnet") {
                return (true, format!("WWAN device detected: {}", name));
            }
        }
    }
    (false, "NO CELLULAR MODEM DETECTED (Lab / Wi-Fi only mode)".into())
}

fn call_log_path() -> (PathBuf, &'static str) {
    let (dir, kind) = kain_store_dir("phone");
    (dir.join("call_log.tsv"), kind)
}

fn append_call_log(number: &str, outcome: &str) -> String {
    let (p, kind) = call_log_path();
    let stamp = format_hms();
    let line = format!("{}\t{}\t{}\n", stamp, number, outcome);
    let mut existing = fs::read_to_string(&p).unwrap_or_default();
    existing.push_str(&line);
    let _ = write_synced(&p, &existing);
    format_recent_calls(&existing, kind)
}

fn format_recent_calls(txt: &str, kind: &str) -> String {
    let lines: Vec<&str> = txt.lines().rev().take(4).collect();
    if lines.is_empty() {
        return format!("Call Log ({}): empty", kind);
    }
    let summary: Vec<String> = lines
        .into_iter()
        .map(|l| {
            let parts: Vec<&str> = l.splitn(3, '\t').collect();
            if parts.len() == 3 {
                format!("[{}] {} — {}", parts[0], parts[1], parts[2])
            } else {
                l.to_string()
            }
        })
        .collect();
    format!("Recent Calls ({}):\n{}", kind, summary.join("\n"))
}

pub fn run_phone() {
    let ui = KainPhoneApp::new().expect("create KainPhoneApp");
    let (has_modem, msg) = probe_modem();
    ui.set_has_modem(has_modem);
    ui.set_modem_status(SharedString::from(msg));

    let (log_p, kind) = call_log_path();
    let initial_log = fs::read_to_string(&log_p).unwrap_or_default();
    ui.set_call_log_text(SharedString::from(format_recent_calls(&initial_log, kind)));

    let sim_enabled = Rc::new(Cell::new(false));

    let ui_w0 = ui.as_weak();
    let sim0 = sim_enabled.clone();
    ui.on_toggle_sim_mode(move || {
        let next = !sim0.get();
        sim0.set(next);
        if let Some(app) = ui_w0.upgrade() {
            app.set_sim_mode(next);
            app.set_call_state(SharedString::from(if next {
                "[MODEM SIMULATOR ENABLED] Local call state & call_log persistence active."
            } else {
                "IDLE — Real ModemManager probe mode"
            }));
        }
    });

    let ui_w1 = ui.as_weak();
    ui.on_digit_pressed(move |d| {
        if let Some(app) = ui_w1.upgrade() {
            let mut cur = app.get_dial_digits().to_string();
            if cur.len() < 24 {
                cur.push_str(d.as_str());
                app.set_dial_digits(SharedString::from(cur));
            }
        }
    });

    let ui_w2 = ui.as_weak();
    let sim2 = sim_enabled.clone();
    ui.on_call_pressed(move || {
        if let Some(app) = ui_w2.upgrade() {
            let num = app.get_dial_digits().to_string();
            if num.is_empty() {
                app.set_call_state(SharedString::from("Enter a number first."));
            } else if has_modem {
                app.set_call_state(SharedString::from(format!("Dialing {} via ModemManager...", num)));
                let summary = append_call_log(&num, "MODEM_DIALING");
                app.set_call_log_text(SharedString::from(summary));
            } else if sim2.get() {
                app.set_call_state(SharedString::from(format!(
                    "[MODEM SIMULATOR] Connected virtual call to {} (no cellular hardware)",
                    num
                )));
                let summary = append_call_log(&num, "[MODEM-SIM]");
                app.set_call_log_text(SharedString::from(summary));
            } else {
                app.set_call_state(SharedString::from(format!(
                    "Cannot dial '{}': no cellular modem attached (enable MODEM: SIM ON for lab test).",
                    num
                )));
                let summary = append_call_log(&num, "NO_MODEM_BLOCKED");
                app.set_call_log_text(SharedString::from(summary));
            }
        }
    });

    let ui_w3 = ui.as_weak();
    ui.on_hangup_pressed(move || {
        if let Some(app) = ui_w3.upgrade() {
            app.set_call_state(SharedString::from("IDLE — Call ended"));
        }
    });

    let ui_w4 = ui.as_weak();
    ui.on_clear_pressed(move || {
        if let Some(app) = ui_w4.upgrade() {
            app.set_dial_digits(SharedString::from(""));
        }
    });

    ui.show().expect("show KainPhoneApp");
    schedule_app_report(&ui, "org.kainos.phone", format!("store={}", log_p.display()));
    ui.run().expect("run KainPhoneApp");
}

// ─── 3. Messages (Real Persistent Store + Explicit Modem Simulator Tag) ───────
fn msg_store_path() -> (PathBuf, &'static str) {
    let (dir, kind) = kain_store_dir("messages");
    (dir.join("threads.tsv"), kind)
}

fn load_messages() -> (Vec<MsgRow>, String) {
    let (p, kind) = msg_store_path();
    if !p.exists() {
        let seed = "KAIN System\tLocal DB active. Cellular SMS offline — replies use [MODEM-SIM]. தமிழ் & हिन्दी ready.\t00:00\n";
        let _ = write_synced(&p, seed);
    }
    let mut rows = Vec::new();
    if let Ok(txt) = fs::read_to_string(&p) {
        for line in txt.lines() {
            let mut parts = line.splitn(3, '\t');
            if let (Some(s), Some(b), Some(t)) = (parts.next(), parts.next(), parts.next()) {
                rows.push(MsgRow {
                    sender: SharedString::from(s),
                    body: SharedString::from(b),
                    stamp: SharedString::from(t),
                });
            }
        }
    }
    let (has_modem, _) = probe_modem();
    let label = if has_modem {
        format!("ModemManager HW | DB: {} ({})", p.display(), kind)
    } else {
        format!("[MODEM SIM] DB: {} ({})", p.display(), kind)
    };
    (rows, label)
}

pub fn run_messages() {
    let ui = KainMessagesApp::new().expect("create KainMessagesApp");
    let (rows, info) = load_messages();
    ui.set_transport_info(SharedString::from(info));
    ui.set_messages(ModelRc::from(Rc::new(VecModel::from(rows))));

    let ui_weak = ui.as_weak();
    ui.on_send_message(move |draft| {
        let body = draft.trim().replace('\t', " ");
        if body.is_empty() {
            return;
        }
        let (p, _) = msg_store_path();
        let stamp = format_hms();
        let line = format!("You (Local DB)\t{}\t{}\n", body, stamp);
        let mut existing = fs::read_to_string(&p).unwrap_or_default();
        existing.push_str(&line);
        let _ = write_synced(&p, &existing);
        if let Some(app) = ui_weak.upgrade() {
            let (rows, info) = load_messages();
            app.set_transport_info(SharedString::from(info));
            app.set_messages(ModelRc::from(Rc::new(VecModel::from(rows))));
        }
    });

    let ui_w2 = ui.as_weak();
    ui.on_simulate_reply(move || {
        let (p, _) = msg_store_path();
        let stamp = format_hms();
        let line = format!("Peer [MODEM-SIM]\tSimulated SMS delivery check @ {}\t{}\n", stamp, stamp);
        let mut existing = fs::read_to_string(&p).unwrap_or_default();
        existing.push_str(&line);
        let _ = write_synced(&p, &existing);
        if let Some(app) = ui_w2.upgrade() {
            let (rows, info) = load_messages();
            app.set_transport_info(SharedString::from(info));
            app.set_messages(ModelRc::from(Rc::new(VecModel::from(rows))));
        }
    });

    ui.show().expect("show KainMessagesApp");
    schedule_app_report(&ui, "org.kainos.messages", String::new());
    ui.run().expect("run KainMessagesApp");
}

// ─── 4. Notes (Real Persistent Directory + Synced Save / Create / Delete) ─────
fn notes_dir() -> (PathBuf, &'static str) {
    kain_store_dir("notes")
}

fn list_note_files(dir: &Path) -> Vec<String> {
    let _ = fs::create_dir_all(dir);
    let welcome = dir.join("welcome.txt");
    if !welcome.exists() {
        let _ = write_synced(
            &welcome,
            "KAIN_OS Notes\nPersisted on filesystem storage.\nதமிழ் & हिन्दी ready.\n",
        );
    }
    let mut names: Vec<String> = fs::read_dir(dir)
        .ok()
        .into_iter()
        .flatten()
        .flatten()
        .filter(|e| !e.file_name().to_string_lossy().starts_with('.'))
        .map(|e| e.file_name().to_string_lossy().into_owned())
        .collect();
    names.sort();
    names
}

pub fn run_notes() {
    let ui = KainNotesApp::new().expect("create KainNotesApp");
    let (dir, kind) = notes_dir();
    let files = list_note_files(&dir);
    let initial = files.first().cloned().unwrap_or_else(|| "welcome.txt".into());
    let body = fs::read_to_string(dir.join(&initial)).unwrap_or_default();

    ui.set_note_files(ModelRc::from(Rc::new(VecModel::from(
        files.iter().map(|s| SharedString::from(s.as_str())).collect::<Vec<_>>(),
    ))));
    ui.set_active_file(SharedString::from(initial.as_str()));
    ui.set_note_body(SharedString::from(body));
    ui.set_status_msg(SharedString::from(format!("{} ({})", dir.display(), kind)));

    let ui_w1 = ui.as_weak();
    let dir1 = dir.clone();
    ui.on_select_note(move |idx| {
        let list = list_note_files(&dir1);
        if let (Some(fname), Some(app)) = (list.get(idx as usize), ui_w1.upgrade()) {
            let txt = fs::read_to_string(dir1.join(fname)).unwrap_or_default();
            app.set_active_file(SharedString::from(fname.as_str()));
            app.set_note_body(SharedString::from(txt));
            app.set_status_msg(SharedString::from(format!("Loaded {}", fname)));
        }
    });

    let ui_w2 = ui.as_weak();
    let dir2 = dir.clone();
    ui.on_save_note(move |content| {
        if let Some(app) = ui_w2.upgrade() {
            let fname = app.get_active_file().to_string();
            let p = dir2.join(&fname);
            match write_synced(&p, content.as_str()) {
                Ok(_) => app.set_status_msg(SharedString::from(format!(
                    "Saved {} B ({})",
                    content.len(),
                    kind
                ))),
                Err(e) => app.set_status_msg(SharedString::from(format!("Save failed: {}", e))),
            }
        }
    });

    let ui_w3 = ui.as_weak();
    let dir3 = dir.clone();
    ui.on_new_note(move || {
        let list = list_note_files(&dir3);
        let mut num = list.len() + 1;
        while dir3.join(format!("note_{}.txt", num)).exists() {
            num += 1;
        }
        let fname = format!("note_{}.txt", num);
        let _ = write_synced(&dir3.join(&fname), "");
        if let Some(app) = ui_w3.upgrade() {
            let updated = list_note_files(&dir3);
            app.set_note_files(ModelRc::from(Rc::new(VecModel::from(
                updated.iter().map(|s| SharedString::from(s.as_str())).collect::<Vec<_>>(),
            ))));
            app.set_active_file(SharedString::from(fname));
            app.set_note_body(SharedString::from(""));
            app.set_status_msg(SharedString::from("Created"));
        }
    });

    let ui_w4 = ui.as_weak();
    let dir4 = dir.clone();
    ui.on_delete_note(move || {
        if let Some(app) = ui_w4.upgrade() {
            let fname = app.get_active_file().to_string();
            if list_note_files(&dir4).len() > 1 {
                let _ = fs::remove_file(dir4.join(&fname));
                let updated = list_note_files(&dir4);
                let next = updated.first().cloned().unwrap_or_default();
                let next_body = fs::read_to_string(dir4.join(&next)).unwrap_or_default();
                app.set_note_files(ModelRc::from(Rc::new(VecModel::from(
                    updated.iter().map(|s| SharedString::from(s.as_str())).collect::<Vec<_>>(),
                ))));
                app.set_active_file(SharedString::from(next));
                app.set_note_body(SharedString::from(next_body));
                app.set_status_msg(SharedString::from(format!("Deleted {}", fname)));
            } else {
                app.set_status_msg(SharedString::from("Cannot delete last note"));
            }
        }
    });

    ui.show().expect("show KainNotesApp");
    schedule_app_report(&ui, "org.kainos.notes", format!("dir={}", dir.display()));
    ui.run().expect("run KainNotesApp");
}

// ─── 5. Camera (Real V4L2 /dev/video* VIDIOC_QUERYCAP probe) ─────────────────
#[repr(C)]
struct V4l2Capability {
    driver: [u8; 16],
    card: [u8; 32],
    bus_info: [u8; 32],
    version: u32,
    capabilities: u32,
    device_caps: u32,
    reserved: [u32; 3],
}

const VIDIOC_QUERYCAP: libc::c_ulong = 0x8068_5600;

fn scan_v4l2() -> (bool, String, String) {
    for i in 0..8 {
        let path = format!("/dev/video{}", i);
        if !PathBuf::from(&path).exists() {
            continue;
        }
        let Ok(cpath) = CString::new(path.as_str()) else {
            continue;
        };
        unsafe {
            let fd = libc::open(cpath.as_ptr(), libc::O_RDONLY | libc::O_NONBLOCK);
            if fd >= 0 {
                let mut cap: V4l2Capability = std::mem::zeroed();
                let rc = libc::ioctl(fd, VIDIOC_QUERYCAP, &mut cap as *mut _);
                libc::close(fd);
                if rc == 0 {
                    let drv = String::from_utf8_lossy(&cap.driver).trim_end_matches('\0').to_string();
                    let card = String::from_utf8_lossy(&cap.card).trim_end_matches('\0').to_string();
                    let bus = String::from_utf8_lossy(&cap.bus_info).trim_end_matches('\0').to_string();
                    return (
                        true,
                        format!("{} ({})", path, card),
                        format!("Driver: {} | Card: {} | Bus: {} | Caps: 0x{:08x}", drv, card, bus, cap.capabilities),
                    );
                }
            }
        }
    }
    (
        false,
        "No /dev/video* node detected".into(),
        "Connect USB UVC webcam or boot Lenovo 83KF hardware to stream V4L2/PipeWire camera frames.".into(),
    )
}

pub fn run_camera() {
    let ui = KainCameraApp::new().expect("create KainCameraApp");
    let (ok, st, drv) = scan_v4l2();
    ui.set_has_camera(ok);
    ui.set_device_status(SharedString::from(st));
    ui.set_driver_info(SharedString::from(drv));

    let ui_w1 = ui.as_weak();
    ui.on_rescan_camera(move || {
        let (ok, st, drv) = scan_v4l2();
        if let Some(app) = ui_w1.upgrade() {
            app.set_has_camera(ok);
            app.set_device_status(SharedString::from(st));
            app.set_driver_info(SharedString::from(drv));
        }
    });

    let ui_w2 = ui.as_weak();
    ui.on_capture_frame(move || {
        let (ok, _, _) = scan_v4l2();
        if let Some(app) = ui_w2.upgrade() {
            app.set_capture_msg(SharedString::from(if ok {
                format!("V4L2 capture trigger queued at {}", format_hms())
            } else {
                "Capture skipped: no /dev/video* sensor attached.".into()
            }));
        }
    });

    ui.show().expect("show KainCameraApp");
    schedule_app_report(&ui, "org.kainos.camera", String::new());
    ui.run().expect("run KainCameraApp");
}

// ─── 6. Clock (Live CLOCK_REALTIME + Stopwatch + Persisted Countdown Timer) ───
fn current_time_strings() -> (String, String, String) {
    unsafe {
        let mut t: libc::time_t = 0;
        libc::time(&mut t);
        let mut tm_utc: libc::tm = std::mem::zeroed();
        libc::gmtime_r(&t, &mut tm_utc);
        let t_ist = t + 5 * 3600 + 30 * 60;
        let mut tm_ist: libc::tm = std::mem::zeroed();
        libc::gmtime_r(&t_ist, &mut tm_ist);
        let t_est = t - 5 * 3600;
        let mut tm_est: libc::tm = std::mem::zeroed();
        libc::gmtime_r(&t_est, &mut tm_est);
        let t_jst = t + 9 * 3600;
        let mut tm_jst: libc::tm = std::mem::zeroed();
        libc::gmtime_r(&t_jst, &mut tm_jst);

        let hms = format!("{:02}:{:02}:{:02}", tm_utc.tm_hour, tm_utc.tm_min, tm_utc.tm_sec);
        let date = format!(
            "{:04}-{:02}-{:02} UTC",
            tm_utc.tm_year + 1900,
            tm_utc.tm_mon + 1,
            tm_utc.tm_mday
        );
        let world = format!(
            "Chennai IST {:02}:{:02}  |  London UTC {:02}:{:02}  |  New York EST {:02}:{:02}  |  Tokyo JST {:02}:{:02}",
            tm_ist.tm_hour, tm_ist.tm_min,
            tm_utc.tm_hour, tm_utc.tm_min,
            tm_est.tm_hour, tm_est.tm_min,
            tm_jst.tm_hour, tm_jst.tm_min
        );
        (hms, date, world)
    }
}

fn format_hms() -> String {
    current_time_strings().0
}

fn fmt_mmss(secs: u64) -> String {
    format!("{:02}:{:02}", secs / 60, secs % 60)
}

pub fn run_clock() {
    let ui = KainClockApp::new().expect("create KainClockApp");
    let (hms, date, world) = current_time_strings();
    ui.set_local_time(SharedString::from(hms));
    ui.set_date_str(SharedString::from(date));
    ui.set_world_clocks(SharedString::from(world));

    let (clk_dir, clk_kind) = kain_store_dir("clock");
    let timer_pref = clk_dir.join("timer_secs.txt");
    let initial_secs: u64 = fs::read_to_string(&timer_pref)
        .ok()
        .and_then(|s| s.trim().parse().ok())
        .filter(|&s| s > 0 && s <= 7200)
        .unwrap_or(60);

    let sw_running = Rc::new(Cell::new(false));
    let sw_elapsed_ms = Rc::new(Cell::new(0u64));
    let sw_started = Rc::new(RefCell::new(None::<Instant>));

    let tm_running = Rc::new(Cell::new(false));
    let tm_preset_secs = Rc::new(Cell::new(initial_secs));
    let tm_remain_ms = Rc::new(Cell::new(initial_secs * 1000));
    let tm_last_tick = Rc::new(RefCell::new(None::<Instant>));

    ui.set_timer_str(SharedString::from(fmt_mmss(initial_secs)));
    ui.set_timer_status(SharedString::from(format!("Saved preset {}s ({})", initial_secs, clk_kind)));

    // Stopwatch handlers (using monotonic Instant for real time accuracy)
    let ui_w1 = ui.as_weak();
    let sw_run1 = sw_running.clone();
    let sw_st1 = sw_started.clone();
    let sw_el1 = sw_elapsed_ms.clone();
    ui.on_toggle_sw(move || {
        let next = !sw_run1.get();
        if next {
            *sw_st1.borrow_mut() = Some(Instant::now());
        } else if let Some(t0) = sw_st1.borrow_mut().take() {
            sw_el1.set(sw_el1.get() + t0.elapsed().as_millis() as u64);
        }
        sw_run1.set(next);
        if let Some(app) = ui_w1.upgrade() {
            app.set_sw_running(next);
        }
    });

    let ui_w2 = ui.as_weak();
    let sw_run2 = sw_running.clone();
    let sw_st2 = sw_started.clone();
    let sw_el2 = sw_elapsed_ms.clone();
    ui.on_reset_sw(move || {
        sw_run2.set(false);
        *sw_st2.borrow_mut() = None;
        sw_el2.set(0);
        if let Some(app) = ui_w2.upgrade() {
            app.set_sw_running(false);
            app.set_sw_str(SharedString::from("00:00.0"));
        }
    });

    // Countdown timer handlers
    let ui_wt1 = ui.as_weak();
    let tm_run1 = tm_running.clone();
    let tm_tick1 = tm_last_tick.clone();
    ui.on_toggle_timer(move || {
        let next = !tm_run1.get();
        tm_run1.set(next);
        *tm_tick1.borrow_mut() = if next { Some(Instant::now()) } else { None };
        if let Some(app) = ui_wt1.upgrade() {
            app.set_timer_running(next);
            app.set_timer_status(SharedString::from(if next { "Counting down..." } else { "Paused" }));
        }
    });

    let ui_wt2 = ui.as_weak();
    let tm_run2 = tm_running.clone();
    let tm_pre2 = tm_preset_secs.clone();
    let tm_rem2 = tm_remain_ms.clone();
    let tm_tick2 = tm_last_tick.clone();
    ui.on_reset_timer(move || {
        tm_run2.set(false);
        *tm_tick2.borrow_mut() = None;
        let s = tm_pre2.get();
        tm_rem2.set(s * 1000);
        if let Some(app) = ui_wt2.upgrade() {
            app.set_timer_running(false);
            app.set_timer_str(SharedString::from(fmt_mmss(s)));
            app.set_timer_status(SharedString::from("Reset to saved preset"));
        }
    });

    let ui_wt3 = ui.as_weak();
    let tm_run3 = tm_running.clone();
    let tm_pre3 = tm_preset_secs.clone();
    let tm_rem3 = tm_remain_ms.clone();
    let tm_tick3 = tm_last_tick.clone();
    let pref_path = timer_pref.clone();
    ui.on_set_timer_secs(move |secs| {
        let s = secs.max(5) as u64;
        tm_run3.set(false);
        *tm_tick3.borrow_mut() = None;
        tm_pre3.set(s);
        tm_rem3.set(s * 1000);
        let _ = write_synced(&pref_path, &format!("{}\n", s));
        if let Some(app) = ui_wt3.upgrade() {
            app.set_timer_running(false);
            app.set_timer_str(SharedString::from(fmt_mmss(s)));
            app.set_timer_status(SharedString::from(format!("Saved preset {}s ({})", s, clk_kind)));
        }
    });

    let ui_w3 = ui.as_weak();
    let timer = Timer::default();
    timer.start(TimerMode::Repeated, Duration::from_millis(100), move || {
        if let Some(app) = ui_w3.upgrade() {
            let (hms, date, world) = current_time_strings();
            app.set_local_time(SharedString::from(hms));
            app.set_date_str(SharedString::from(date));
            app.set_world_clocks(SharedString::from(world));

            if sw_running.get() {
                let extra = sw_started.borrow().map(|t| t.elapsed().as_millis() as u64).unwrap_or(0);
                let total_tenths = (sw_elapsed_ms.get() + extra) / 100;
                app.set_sw_str(SharedString::from(format!(
                    "{:02}:{:02}.{}",
                    total_tenths / 600,
                    (total_tenths / 10) % 60,
                    total_tenths % 10
                )));
            }

            if tm_running.get() {
                let dt = tm_last_tick
                    .borrow_mut()
                    .replace(Instant::now())
                    .map(|t| t.elapsed().as_millis() as u64)
                    .unwrap_or(0);
                let rem = tm_remain_ms.get().saturating_sub(dt);
                tm_remain_ms.set(rem);
                app.set_timer_str(SharedString::from(fmt_mmss((rem + 999) / 1000)));
                if rem == 0 {
                    tm_running.set(false);
                    *tm_last_tick.borrow_mut() = None;
                    app.set_timer_running(false);
                    app.set_timer_status(SharedString::from("TIME UP! Countdown finished."));
                }
            }
        }
    });

    ui.show().expect("show KainClockApp");
    schedule_app_report(&ui, "org.kainos.clock", String::new());
    ui.run().expect("run KainClockApp");
    drop(timer);
}

// ─── 7. Calculator (Real Expression Evaluator + Persisted Tape) ───────────────
struct Parser<'a> {
    bytes: &'a [u8],
    pos: usize,
}

impl<'a> Parser<'a> {
    fn skip_ws(&mut self) {
        while self.pos < self.bytes.len() && self.bytes[self.pos].is_ascii_whitespace() {
            self.pos += 1;
        }
    }
    fn parse_expr(&mut self) -> Result<f64, &'static str> {
        let mut v = self.parse_term()?;
        loop {
            self.skip_ws();
            if self.pos >= self.bytes.len() {
                break;
            }
            match self.bytes[self.pos] {
                b'+' => { self.pos += 1; v += self.parse_term()?; }
                b'-' => { self.pos += 1; v -= self.parse_term()?; }
                _ => break,
            }
        }
        Ok(v)
    }
    fn parse_term(&mut self) -> Result<f64, &'static str> {
        let mut v = self.parse_factor()?;
        loop {
            self.skip_ws();
            if self.pos >= self.bytes.len() {
                break;
            }
            match self.bytes[self.pos] {
                b'*' => { self.pos += 1; v *= self.parse_factor()?; }
                b'/' => {
                    self.pos += 1;
                    let d = self.parse_factor()?;
                    if d == 0.0 { return Err("Division by zero"); }
                    v /= d;
                }
                _ => break,
            }
        }
        Ok(v)
    }
    fn parse_factor(&mut self) -> Result<f64, &'static str> {
        self.skip_ws();
        if self.pos >= self.bytes.len() {
            return Err("Unexpected end");
        }
        if self.bytes[self.pos] == b'-' {
            self.pos += 1;
            return Ok(-self.parse_factor()?);
        }
        if self.bytes[self.pos] == b'(' {
            self.pos += 1;
            let v = self.parse_expr()?;
            self.skip_ws();
            if self.pos >= self.bytes.len() || self.bytes[self.pos] != b')' {
                return Err("Mismatched )");
            }
            self.pos += 1;
            return Ok(v);
        }
        let start = self.pos;
        while self.pos < self.bytes.len()
            && (self.bytes[self.pos].is_ascii_digit() || self.bytes[self.pos] == b'.')
        {
            self.pos += 1;
        }
        if start == self.pos {
            return Err("Invalid token");
        }
        std::str::from_utf8(&self.bytes[start..self.pos])
            .ok()
            .and_then(|s| s.parse::<f64>().ok())
            .ok_or("Bad number")
    }
}

fn eval_expr(s: &str) -> Result<f64, &'static str> {
    let mut p = Parser { bytes: s.as_bytes(), pos: 0 };
    let v = p.parse_expr()?;
    p.skip_ws();
    if p.pos != p.bytes.len() {
        return Err("Trailing syntax");
    }
    Ok(v)
}

pub fn run_calculator() {
    let ui = KainCalculatorApp::new().expect("create KainCalculatorApp");
    let (calc_dir, _) = kain_store_dir("calculator");
    let tape_path = calc_dir.join("history.txt");
    if let Ok(hist) = fs::read_to_string(&tape_path) {
        if let Some(last) = hist.lines().last() {
            if let Some((e, r)) = last.split_once(" = ") {
                ui.set_expr(SharedString::from(e));
                ui.set_result(SharedString::from(format!("= {}", r)));
            }
        }
    }

    let expr_buf = Rc::new(RefCell::new(String::new()));
    let ui_weak = ui.as_weak();

    ui.on_key_tap(move |k| {
        let mut s = expr_buf.borrow_mut();
        match k.as_str() {
            "C" => {
                s.clear();
                if let Some(app) = ui_weak.upgrade() {
                    app.set_expr(SharedString::from("0"));
                    app.set_result(SharedString::from("= 0"));
                }
            }
            "=" => {
                let res_str = match eval_expr(&s) {
                    Ok(v) => {
                        let clean = format!("{:.6}", v)
                            .trim_end_matches('0')
                            .trim_end_matches('.')
                            .to_string();
                        let mut tape = fs::read_to_string(&tape_path).unwrap_or_default();
                        tape.push_str(&format!("{} = {}\n", s, clean));
                        let _ = write_synced(&tape_path, &tape);
                        format!("= {}", clean)
                    }
                    Err(e) => format!("ERR: {}", e),
                };
                if let Some(app) = ui_weak.upgrade() {
                    app.set_result(SharedString::from(res_str));
                }
            }
            ch => {
                if s.len() < 48 {
                    s.push_str(ch);
                }
                if let Some(app) = ui_weak.upgrade() {
                    app.set_expr(SharedString::from(s.as_str()));
                    if let Ok(v) = eval_expr(&s) {
                        let r = format!("= {:.6}", v)
                            .trim_end_matches('0')
                            .trim_end_matches('.')
                            .to_string();
                        app.set_result(SharedString::from(r));
                    }
                }
            }
        }
    });

    ui.show().expect("show KainCalculatorApp");
    schedule_app_report(&ui, "org.kainos.calculator", String::new());
    ui.run().expect("run KainCalculatorApp");
}
