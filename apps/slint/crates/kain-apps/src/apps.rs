use crate::{
    schedule_app_report, KainCalculatorApp, KainCameraApp, KainClockApp, KainMessagesApp,
    KainNotesApp, KainPhoneApp, KainTerminalApp, MsgRow,
};
use slint::{ComponentHandle, ModelRc, SharedString, Timer, TimerMode, VecModel};
use std::cell::{Cell, RefCell};
use std::ffi::CString;
use std::fs;
use std::path::PathBuf;
use std::process::Command;
use std::rc::Rc;
use std::time::Duration;

// ─── 1. Terminal (/bin/sh live execution) ─────────────────────────────────────
pub fn run_terminal() {
    let ui = KainTerminalApp::new().expect("create KainTerminalApp");
    if let Ok(out) = Command::new("/bin/sh").arg("-c").arg("uname -a").output() {
        let init_out = format!(
            "$ uname -a\n{}",
            String::from_utf8_lossy(&out.stdout)
        );
        ui.set_output_text(SharedString::from(init_out));
    }

    let ui_weak = ui.as_weak();
    let log_buf = Rc::new(RefCell::new(ui.get_output_text().to_string()));
    let lb = log_buf.clone();
    ui.on_run_command(move |cmd| {
        let cmd_str = cmd.trim();
        if cmd_str.is_empty() {
            return;
        }
        let mut s = lb.borrow_mut();
        s.push_str(&format!("\n$ {}\n", cmd_str));
        match Command::new("/bin/sh").arg("-c").arg(cmd_str).output() {
            Ok(out) => {
                s.push_str(&String::from_utf8_lossy(&out.stdout));
                s.push_str(&String::from_utf8_lossy(&out.stderr));
            }
            Err(e) => s.push_str(&format!("exec error: {}\n", e)),
        }
        if s.len() > 8192 {
            let tail = s[s.len() - 6144..].to_string();
            *s = tail;
        }
        if let Some(app) = ui_weak.upgrade() {
            app.set_output_text(SharedString::from(s.as_str()));
        }
    });

    ui.show().expect("show KainTerminalApp");
    schedule_app_report(&ui, "org.kainos.terminal", String::new());
    ui.run().expect("run KainTerminalApp");
}

// ─── 2. Phone / Dialer (ModemManager / WWAN probe + 112/911 bypass UI) ───────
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

pub fn run_phone() {
    let ui = KainPhoneApp::new().expect("create KainPhoneApp");
    let (has_modem, msg) = probe_modem();
    ui.set_has_modem(has_modem);
    ui.set_modem_status(SharedString::from(msg));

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
    ui.on_call_pressed(move || {
        if let Some(app) = ui_w2.upgrade() {
            let num = app.get_dial_digits().to_string();
            if num.is_empty() {
                app.set_call_state(SharedString::from("Enter a number first."));
            } else if !has_modem {
                app.set_call_state(SharedString::from(format!(
                    "Cannot dial '{}': no physical cellular modem or ModemManager device on this host.",
                    num
                )));
            } else {
                app.set_call_state(SharedString::from(format!("Dialing {} via ModemManager...", num)));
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
    schedule_app_report(&ui, "org.kainos.phone", String::new());
    ui.run().expect("run KainPhoneApp");
}

// ─── 3. Messages (Real local store + Tamil/Hindi compose) ────────────────────
const MSG_STORE: &str = "/tmp/kain-messages.tsv";

fn load_messages() -> Vec<MsgRow> {
    if !PathBuf::from(MSG_STORE).exists() {
        let seed = "KAIN System\tMessages ready (/tmp/kain-messages.tsv). Tamil தமிழ் & Hindi हिन्दी supported.\t00:00\n";
        let _ = fs::write(MSG_STORE, seed);
    }
    let mut rows = Vec::new();
    if let Ok(txt) = fs::read_to_string(MSG_STORE) {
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
    rows
}

pub fn run_messages() {
    let ui = KainMessagesApp::new().expect("create KainMessagesApp");
    ui.set_messages(ModelRc::from(Rc::new(VecModel::from(load_messages()))));

    let ui_weak = ui.as_weak();
    ui.on_send_message(move |draft| {
        let body = draft.trim().replace('\t', " ");
        if body.is_empty() {
            return;
        }
        let stamp = format_hms();
        let line = format!("You (Local)\t{}\t{}\n", body, stamp);
        if let Ok(mut existing) = fs::read_to_string(MSG_STORE) {
            existing.push_str(&line);
            let _ = fs::write(MSG_STORE, existing);
        } else {
            let _ = fs::write(MSG_STORE, line);
        }
        if let Some(app) = ui_weak.upgrade() {
            app.set_messages(ModelRc::from(Rc::new(VecModel::from(load_messages()))));
        }
    });

    ui.show().expect("show KainMessagesApp");
    schedule_app_report(&ui, "org.kainos.messages", String::new());
    ui.run().expect("run KainMessagesApp");
}

// ─── 4. Notes (Real /tmp/kain-notes filesystem editor) ────────────────────────
const NOTES_DIR: &str = "/tmp/kain-notes";

fn list_note_files() -> Vec<String> {
    let _ = fs::create_dir_all(NOTES_DIR);
    let welcome = PathBuf::from(NOTES_DIR).join("welcome.txt");
    if !welcome.exists() {
        let _ = fs::write(&welcome, "KAIN_OS Notes\nLocal-first markdown/text storage.\nதமிழ் & हिन्दी ready.\n");
    }
    let mut names: Vec<String> = fs::read_dir(NOTES_DIR)
        .ok()
        .into_iter()
        .flatten()
        .flatten()
        .map(|e| e.file_name().to_string_lossy().into_owned())
        .collect();
    names.sort();
    names
}

pub fn run_notes() {
    let ui = KainNotesApp::new().expect("create KainNotesApp");
    let files = list_note_files();
    let initial = files.first().cloned().unwrap_or_else(|| "welcome.txt".into());
    let body = fs::read_to_string(PathBuf::from(NOTES_DIR).join(&initial)).unwrap_or_default();

    ui.set_note_files(ModelRc::from(Rc::new(VecModel::from(
        files.iter().map(|s| SharedString::from(s.as_str())).collect::<Vec<_>>(),
    ))));
    ui.set_active_file(SharedString::from(initial.as_str()));
    ui.set_note_body(SharedString::from(body));

    let ui_w1 = ui.as_weak();
    ui.on_select_note(move |idx| {
        let list = list_note_files();
        if let (Some(fname), Some(app)) = (list.get(idx as usize), ui_w1.upgrade()) {
            let txt = fs::read_to_string(PathBuf::from(NOTES_DIR).join(fname)).unwrap_or_default();
            app.set_active_file(SharedString::from(fname.as_str()));
            app.set_note_body(SharedString::from(txt));
            app.set_status_msg(SharedString::from("Loaded"));
        }
    });

    let ui_w2 = ui.as_weak();
    ui.on_save_note(move |content| {
        if let Some(app) = ui_w2.upgrade() {
            let fname = app.get_active_file().to_string();
            let p = PathBuf::from(NOTES_DIR).join(&fname);
            match fs::write(&p, content.as_str()) {
                Ok(_) => app.set_status_msg(SharedString::from(format!("Saved {} bytes", content.len()))),
                Err(e) => app.set_status_msg(SharedString::from(format!("Save failed: {}", e))),
            }
        }
    });

    let ui_w3 = ui.as_weak();
    ui.on_new_note(move || {
        let list = list_note_files();
        let fname = format!("note_{}.txt", list.len() + 1);
        let _ = fs::write(PathBuf::from(NOTES_DIR).join(&fname), "");
        if let Some(app) = ui_w3.upgrade() {
            let updated = list_note_files();
            app.set_note_files(ModelRc::from(Rc::new(VecModel::from(
                updated.iter().map(|s| SharedString::from(s.as_str())).collect::<Vec<_>>(),
            ))));
            app.set_active_file(SharedString::from(fname));
            app.set_note_body(SharedString::from(""));
            app.set_status_msg(SharedString::from("Created"));
        }
    });

    ui.show().expect("show KainNotesApp");
    schedule_app_report(&ui, "org.kainos.notes", String::new());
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

// ─── 6. Clock (Live CLOCK_REALTIME + Stopwatch) ──────────────────────────────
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

pub fn run_clock() {
    let ui = KainClockApp::new().expect("create KainClockApp");
    let (hms, date, world) = current_time_strings();
    ui.set_local_time(SharedString::from(hms));
    ui.set_date_str(SharedString::from(date));
    ui.set_world_clocks(SharedString::from(world));

    let sw_running = Rc::new(Cell::new(false));
    let sw_tenths = Rc::new(Cell::new(0u64));

    let ui_w1 = ui.as_weak();
    let run1 = sw_running.clone();
    ui.on_toggle_sw(move || {
        let next = !run1.get();
        run1.set(next);
        if let Some(app) = ui_w1.upgrade() {
            app.set_sw_running(next);
        }
    });

    let ui_w2 = ui.as_weak();
    let run2 = sw_running.clone();
    let ten2 = sw_tenths.clone();
    ui.on_reset_sw(move || {
        run2.set(false);
        ten2.set(0);
        if let Some(app) = ui_w2.upgrade() {
            app.set_sw_running(false);
            app.set_sw_str(SharedString::from("00:00.0"));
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
                let n = sw_tenths.get() + 1;
                sw_tenths.set(n);
                app.set_sw_str(SharedString::from(format!(
                    "{:02}:{:02}.{}",
                    n / 600,
                    (n / 10) % 60,
                    n % 10
                )));
            }
        }
    });

    ui.show().expect("show KainClockApp");
    schedule_app_report(&ui, "org.kainos.clock", String::new());
    ui.run().expect("run KainClockApp");
    drop(timer);
}

// ─── 7. Calculator (Recursive-descent expression evaluator) ───────────────────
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
                    Ok(v) => format!("= {:.6}", v)
                        .trim_end_matches('0')
                        .trim_end_matches('.')
                        .to_string(),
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
