from pathlib import Path
p=Path("apps/slint/crates/kain-apps/ui")
f=p/"shell.slint"
s=(Path("build/home-before")/"shell.slint").read_text()
s='import { Home } from "home.slint";\n'+s
s=s.replace("    in-out property <bool> dev-unlock-allowed: false;", """    in-out property <bool> auth-pending: false;
    in-out property <string> clock-text;
    in-out property <bool> auth-available: false;""")
s=s.replace('if root.dev-unlock-allowed : NeonPill { label: "Cancel (Test)"; clicked => { root.is-locked = false; } }','')
s=s.replace('label: "Lock";','label: "Lock";').replace('root.lock-error = ""; root.is-locked = true;', 'root.lock-error = ""; root.show-notifications = false; root.show-osk = false; root.is-locked = true;')
s=s.replace('background: #050811eb;', 'background: KainTheme.bg-void;\n            TouchArea {}')
s=s.replace('label: "Unlock";','label: root.auth-pending ? "Checking…" : "Unlock";')
s=s.replace('Enter enrolled PIN to unlock session (kain-authd)','Enter your PIN to unlock')
s=s.replace('root.is-phone ? "DRM" : (root.is-tablet ? ("wlroots | " + root.lsm-str) : ("wlroots DRM  |  " + root.lsm-str + "  |  " + root.binder-str))','root.is-phone ? root.clock-text : root.net-str')
s=s.replace('label: "Bell(" + root.notify-count + ")";','label: "Alerts " + root.notify-count;').replace('label: "OSK";','label: "Keys";')
s=s.replace('if root.is-desktop : Text {\n                    text: root.mem-str', 'if root.is-desktop : Text {\n                    text: root.mem-str')
s=s[:s.index("        // Main Responsive")] + """        if !root.is-tv : Home {
            vertical-stretch: 1;
            clock-text: root.clock-text;
            network: root.net-str;
            memory: root.mem-str;
            launch(bin) => { root.launch-app(bin); }
        }

""" + s[s.index("        // TV 10-Foot"):]
s=s.replace('label: "Lock";','label: root.auth-available ? "Lock" : "No PIN";').replace('clicked => { root.lock-error = "";','clicked => { if !root.auth-available { return; } root.lock-error = "";')
f.write_bytes(s.encode())
home="""import { KainTheme } from "../../../ui/theme.slint";
import { ScrollView } from "std-widgets.slint";

component Tile inherits Rectangle {
    in property <string> label;
    in property <brush> ink;
    callback activate;
    horizontal-stretch: 1;
    accessible-role: button;
    accessible-label: root.label;
    accessible-action-default => { root.activate(); }
    border-radius: 16px;
    background: hit.pressed ? KainTheme.bg-elevated : hit.has-hover ? KainTheme.bg-panel : transparent;
    border-width: focus.has-focus ? 2px : 0px;
    border-color: root.ink;
    animate background { duration: 120ms; }
    Rectangle {
        width: min(parent.width - 12px, parent.height - 36px, 72px);
        height: self.width;
        x: (parent.width - self.width) / 2;
        y: (parent.height - self.height - 24px) / 2;
        background: KainTheme.bg-card;
        border-radius: self.width * 0.28;
        @children
    }
    Text {
        text: root.label;
        y: parent.height / 2 + min(parent.width - 12px, parent.height - 36px, 72px) / 2 - 6px;
        height: 20px;
        font-size: parent.width < 100px ? 12px : 14px;
        color: KainTheme.text-primary;
        horizontal-alignment: center;
        overflow: elide;
    }
    focus := FocusScope {
        key-pressed(e) => {
            if e.text == Key.Return || e.text == " " { root.activate(); return accept; }
            return reject;
        }
    }
    hit := TouchArea { clicked => { focus.focus(); root.activate(); } }
}

component Glyph inherits Path {
    width: parent.width * 0.55;
    height: self.width;
    x: (parent.width - self.width) / 2;
    y: self.x;
    viewbox-width: 24;
    viewbox-height: 24;
    stroke-width: 2px;
    stroke-line-cap: round;
}

export component Home inherits Rectangle {
    in property <string> clock-text;
    in property <string> network;
    in property <string> memory;
    callback launch(string);
    property <length> span: min(self.width - 8px, 760px);
    property <length> row: min(132px, max(96px, (self.height - 200px) / 3));
    ScrollView {
        viewport-width: self.visible-width;
        viewport-height: max(self.visible-height, root.row * 3 + 144px);
        VerticalLayout {
            x: (parent.width - root.span) / 2;
            width: root.span;
            height: parent.height;
            alignment: center;
            spacing: 8px;
            VerticalLayout {
                height: 112px;
                Text { text: root.clock-text; color: KainTheme.text-primary; font-size: 60px; font-weight: 600; horizontal-alignment: center; }
                Text { text: root.network + "   ·   " + root.memory; color: KainTheme.text-secondary; font-size: 13px; horizontal-alignment: center; overflow: elide; }
            }
"""
icons=[
("Files","files","cyan","M2 6 Q2 4 4 4 H9 L12 7 H20 Q22 7 22 9 V18 Q22 20 20 20 H4 Q2 20 2 18 Z M3 10 H21"),
("Web","web","green","M12 2 A10 10 0 1 0 12 22 A10 10 0 1 0 12 2 M2 12 H22 M12 2 Q3 12 12 22 Q21 12 12 2"),
("Notes","notes","amber","M5 2 H19 V16 L13 22 H5 Z M13 21 V16 H19 M9 7 H15 M9 11 H14"),
("Terminal","terminal","violet","M4 5 L11 12 L4 19 M13 19 H21"),
("Phone","phone","green","M3 4 L8 3 L10 9 L7 11 Q9 16 14 17 L16 14 L22 16 L21 21 Q5 22 3 4 Z"),
("Messages","messages","cyan","M7 3 H17 Q22 3 22 8 V13 Q22 18 17 18 H10 L4 22 V17 Q2 16 2 13 V8 Q2 3 7 3 Z M7 9 H17 M7 13 H13"),
("Camera","camera","pink","M2 7 H7 L9 4 H15 L17 7 H22 V20 H2 Z M12 9 A4 4 0 1 0 12 17 A4 4 0 1 0 12 9"),
("Clock","clock","amber","M12 2 A10 10 0 1 0 12 22 A10 10 0 1 0 12 2 M12 6 V12 L16 14"),
("Calculator","calculator","violet","M4 2 H20 V22 H4 Z M8 7 H16 M8 12 H9 M15 12 H16 M8 17 H9 M15 17 H16"),
("Store","store","pink","M4 8 H20 L22 21 H2 Z M8 10 V7 A4 4 0 0 1 16 7 V10"),
("Continuum","continuum","cyan","M10 7 L13 4 A5 5 0 0 1 20 11 L17 14 M7 10 L4 13 A5 5 0 0 0 11 20 L14 17 M8 16 L16 8"),
("Settings","settings","green","M3 6 H8 M13 6 H21 M3 17 H13 M18 17 H21 M8 3 H13 V9 H8 Z M13 14 H18 V20 H13 Z")]
for i,(label,bin,color,path) in enumerate(icons):
 if i%4==0: home+='            HorizontalLayout {\n                height: root.row;\n                spacing: 4px;\n'
 home+=f'''                Tile {{
                    label: "{label}";
                    ink: KainTheme.accent-{color};
                    Glyph {{ commands: "{path}"; stroke: KainTheme.accent-{color}; }}
                    activate => {{ root.launch("kain-{bin}"); }}
                }}
'''
 if i%4==3:home+='            }\n'
(p/'home.slint').write_bytes((home+'        }\n    }\n}\n').encode())
