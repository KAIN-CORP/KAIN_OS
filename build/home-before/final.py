from pathlib import Path
p=Path("apps/slint/crates/kain-apps")
f=p/'src/shell.rs'
s=f.read_text()
def cut(start,end):
 global s
 i=s.index(start)
 s=s[:i]+s[s.index(end,i):]
cut('fn process_names','fn net_summary')
cut('fn probe_shaping_status','fn probe_sandbox_status')
cut('    let names = process_names','    ui.set_auth_available')
cut('    ui.set_toolkit_str','    ui.set_net_str')
cut('    let binder_ok','    if let Some(cap)')
cut('    let rows = vec![','}\n\nfn profile_for_mode')
s=s.replace('DaemonRow, ', '').replace('if ui.get_auth_available() && Path::new("/run/kain/lock_requested")','if Path::new("/run/kain/lock_requested")')
s=s.replace('fn local_time() -> String','fn local_time() -> (String, String)').replace('return "--:--".into();','return ("--:--".into(), String::new());')
s=s.replace('format!("{:02}:{:02}", t.tm_hour, t.tm_min)', '''let months = ["January","February","March","April","May","June","July","August","September","October","November","December"];
        let days = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"];
        (format!("{:02}:{:02}", t.tm_hour, t.tm_min), format!("{}, {} {}", days[t.tm_wday as usize], t.tm_mday, months[t.tm_mon as usize]))''')
s=s.replace('    ui.set_clock_text(local_time().into());','''    let (clock, date) = local_time();
    ui.set_clock_text(clock.into());
    ui.set_date_text(date.into());''')
s=s.replace('    let lsm = read_trimmed("/sys/kernel/security/lsm").unwrap_or_default();\n    ui.set_lsm_str','    if ui.get_mode_override() == 4 {\n    let lsm = read_trimmed("/sys/kernel/security/lsm").unwrap_or_default();\n    ui.set_lsm_str').replace('    ui.set_auth_available','    }\n    ui.set_auth_available')
s=s.replace('let status_txt = if is_phone { "DRM" } else { "wlroots" };','let link = ui.get_net_str();\n        let status_txt = link.as_str();').replace('format!("Bell({})",','format!("Alerts {}",').replace('"OSK", 12.0','"Keys", 12.0')
s=s.replace('        boxes.push(LayoutBox::pill("lock", 2, x, pad + 4.0, lock_w, touch_h, w_px, h_px, "Lock", 12.0));','        if ui.get_auth_available() { boxes.push(LayoutBox::pill("lock", 2, x, pad + 4.0, lock_w, touch_h, w_px, h_px, "Lock", 12.0)); }')
s=s.replace('/// Real bounding-box geometry audit of the shell\'s top bar, main content, and bottom dock.', '/// Estimate bar and dock geometry. Guest screenshots are checked separately.')
f.write_bytes((s.rstrip()+'\n').encode())
f=p/'ui/shell.slint'
s=f.read_text()
cut('export struct DaemonRow','export struct NotifyRow')
cut('    in-out property <[DaemonRow]> daemons','    callback launch-app')
s='\n'.join(l.rstrip() for l in s.splitlines() if not any(k in l for k in ['toolkit-str:', 'shaping-str:', 'binder-str:']))
s=s.replace('    in-out property <string> clock-text;', '    in-out property <string> clock-text;\n    in-out property <string> date-text;')
cut('                // Bounded status','                NeonPill {\n                    label: "Alerts')
s=s.replace('                NeonPill {\n                    label: "Alerts','''                Text {
                    text: root.net-str;
                    horizontal-stretch: 1;
                    min-width: 48px;
                    horizontal-alignment: center;
                    vertical-alignment: center;
                    overflow: elide;
                    color: KainTheme.text-secondary;
                    font-size: 13px;
                }
                NeonPill {
                    label: "Alerts''')
s=s.replace('            network: root.net-str;\n            memory: root.mem-str;', '            date-text: root.date-text;')
f.write_bytes((s.rstrip()+'\n').encode())
f=p/'ui/home.slint'
s=f.read_text().replace('    in property <string> network;\n    in property <string> memory;', '    in property <string> date-text;').replace('root.network + "   ·   " + root.memory','root.date-text')
f.write_bytes((s.rstrip()+'\n').encode())
f=p/'ui/all.slint'
f.write_bytes(f.read_text().replace('KainShellApp, DaemonRow, NotifyRow','KainShellApp, NotifyRow').encode())
