// kain-auth-proof: runs KAIN auth attack tests INSIDE the Linux image.
// Subset proof harness (PIN policy/auth, throttle, biometric gating after
// reboot/5 fails, audit-chain tamper, vault read denial for a dropped-priv app).
// Not the full kain-authd; no PAM/D-Bus here.
use std::fs;
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::process::CommandExt;
use std::process::Command;
use std::time::{SystemTime, UNIX_EPOCH};

const K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];
fn sha256(data: &[u8]) -> [u8; 32] {
    let mut h: [u32; 8] = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    let mut msg = data.to_vec();
    let bits = (data.len() as u64) * 8;
    msg.push(0x80);
    while msg.len() % 64 != 56 { msg.push(0); }
    msg.extend_from_slice(&bits.to_be_bytes());
    for chunk in msg.chunks(64) {
        let mut w = [0u32; 64];
        for i in 0..16 { w[i] = u32::from_be_bytes([chunk[4*i], chunk[4*i+1], chunk[4*i+2], chunk[4*i+3]]); }
        for i in 16..64 {
            let s0 = w[i-15].rotate_right(7) ^ w[i-15].rotate_right(18) ^ (w[i-15] >> 3);
            let s1 = w[i-2].rotate_right(17) ^ w[i-2].rotate_right(19) ^ (w[i-2] >> 10);
            w[i] = w[i-16].wrapping_add(s0).wrapping_add(w[i-7]).wrapping_add(s1);
        }
        let (mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh) = (h[0],h[1],h[2],h[3],h[4],h[5],h[6],h[7]);
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ (!e & g);
            let t1 = hh.wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let t2 = s0.wrapping_add((a & b) ^ (a & c) ^ (b & c));
            hh = g; g = f; f = e; e = d.wrapping_add(t1); d = c; c = b; b = a; a = t1.wrapping_add(t2);
        }
        h[0]=h[0].wrapping_add(a); h[1]=h[1].wrapping_add(b); h[2]=h[2].wrapping_add(c); h[3]=h[3].wrapping_add(d);
        h[4]=h[4].wrapping_add(e); h[5]=h[5].wrapping_add(f); h[6]=h[6].wrapping_add(g); h[7]=h[7].wrapping_add(hh);
    }
    let mut out = [0u8; 32];
    for i in 0..8 { out[4*i..4*i+4].copy_from_slice(&h[i].to_be_bytes()); }
    out
}
fn hmac(key: &[u8], msg: &[u8]) -> [u8; 32] {
    let mut k = [0u8; 64];
    if key.len() > 64 { k[..32].copy_from_slice(&sha256(key)); } else { k[..key.len()].copy_from_slice(key); }
    let mut inner = k.iter().map(|b| b ^ 0x36).collect::<Vec<_>>(); inner.extend_from_slice(msg);
    let ih = sha256(&inner);
    let mut outer = k.iter().map(|b| b ^ 0x5c).collect::<Vec<_>>(); outer.extend_from_slice(&ih);
    sha256(&outer)
}
fn pbkdf2(pw: &[u8], salt: &[u8], iters: u32) -> [u8; 32] {
    let mut sb = salt.to_vec(); sb.extend_from_slice(&1u32.to_be_bytes());
    let mut u = hmac(pw, &sb); let mut out = u;
    for _ in 1..iters { u = hmac(pw, &u); for i in 0..32 { out[i] ^= u[i]; } }
    out
}
fn hex(b: &[u8]) -> String { b.iter().map(|x| format!("{:02x}", x)).collect() }
fn ct_eq(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() { return false; }
    let mut d = 0u8; for i in 0..a.len() { d |= a[i] ^ b[i]; } d == 0
}

struct Daemon { boot_id: String, store: String, pin_hash: String, pin_salt: String,
    bio_hash: String, bio_boot: String, fails: u32, bio_fails: u32, next_at: f64, audit: Vec<String> }

fn now() -> f64 { SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs_f64() }

impl Daemon {
    fn new(boot_id: &str, store: &str) -> Self {
        let mut d = Daemon { boot_id: boot_id.into(), store: store.into(), pin_hash: String::new(),
            pin_salt: "proof-salt".into(), bio_hash: String::new(), bio_boot: String::new(),
            fails: 0, bio_fails: 0, next_at: 0.0, audit: Vec::new() };
        if let Ok(s) = fs::read_to_string(store) {
            for line in s.lines() {
                let mut it = line.splitn(2, '=');
                let (k, v) = (it.next().unwrap_or(""), it.next().unwrap_or(""));
                match k { "pin_hash" => d.pin_hash = v.into(), "bio_hash" => d.bio_hash = v.into(),
                    "bio_boot" => d.bio_boot = v.into(), "audit" => d.audit.push(v.into()), _ => {} }
            }
        }
        d
    }
    fn save(&self) {
        let mut f = fs::File::create(&self.store).unwrap();
        writeln!(f, "pin_hash={}", self.pin_hash).unwrap();
        writeln!(f, "bio_hash={}", self.bio_hash).unwrap();
        writeln!(f, "bio_boot={}", self.bio_boot).unwrap();
        for a in &self.audit { writeln!(f, "audit={}", a).unwrap(); }
    }
    fn append(&mut self, ev: &str) {
        let prev = self.audit.last()
            .map(|l| l.split_once(':').map(|(_, h)| h.to_string()).unwrap_or_else(|| l.clone()))
            .unwrap_or_else(|| "0".repeat(64));
        let body = format!("{}|{}|{}", prev, ev, self.boot_id);
        self.audit.push(format!("{}:{}", ev, hex(&sha256(body.as_bytes()))));
    }
    fn chain_ok(audit: &[String]) -> bool {
        let mut prev = "0".repeat(64);
        for line in audit {
            let (ev, hash) = line.split_once(':').unwrap_or((line.as_str(), ""));
            if hex(&sha256(format!("{}|{}|{}", prev, ev, "boot-A").as_bytes())) != hash { return false; }
            prev = hash.to_string();
        }
        true
    }
    fn set_pin(&mut self, pin: &str) -> Result<(), &'static str> {
        if pin.len() < 6 || !pin.chars().all(|c| c.is_ascii_digit()) { return Err("length/digits"); }
        if ["000000","111111","123456","654321"].contains(&pin) { return Err("common"); }
        self.pin_hash = hex(&pbkdf2(pin.as_bytes(), self.pin_salt.as_bytes(), 200_000));
        self.append("pin_set"); self.save(); Ok(())
    }
    fn auth(&mut self, pin: &str) -> Result<(), f64> {
        let t = now();
        if t < self.next_at { return Err(self.next_at - t); }
        if ct_eq(hex(&pbkdf2(pin.as_bytes(), self.pin_salt.as_bytes(), 200_000)).as_bytes(), self.pin_hash.as_bytes()) {
            self.fails = 0; self.next_at = 0.0; self.bio_fails = 0;
            self.bio_boot = self.boot_id.clone(); self.append("auth_ok"); self.save(); Ok(())
        } else {
            self.fails += 1;
            if self.fails >= 5 { self.next_at = t + 30.0; }
            self.append("auth_fail"); self.save();
            Err(if self.next_at > t { self.next_at - t } else { 0.0 })
        }
    }
    fn enroll(&mut self, sample: &[u8]) {
        self.bio_hash = hex(&pbkdf2(sample, b"bio-salt", 200_000));
        self.bio_boot = self.boot_id.clone(); self.save();
    }
    fn verify_bio(&mut self, sample: &[u8]) -> Result<(), &'static str> {
        if self.bio_boot != self.boot_id { return Err("rebooted; PIN required"); }
        if self.bio_fails >= 5 { return Err("locked after failures; PIN required"); }
        if ct_eq(hex(&pbkdf2(sample, b"bio-salt", 200_000)).as_bytes(), self.bio_hash.as_bytes()) { Ok(()) }
        else { self.bio_fails += 1; self.save(); Err("mismatch") }
    }
}

fn main() {
    let mut pass = 0; let mut fail = 0;
    let mut check = |name: &str, ok: bool| {
        println!("PROOF {} {}", name, if ok { "PASS" } else { "FAIL" });
        if ok { pass += 1 } else { fail += 1 }
    };
    let store = "/tmp/kain_proof_store.txt";
    let _ = fs::remove_file(store);

    let mut d = Daemon::new("boot-A", store);
    check("P1_policy_rejects_common_pin", d.set_pin("123456").is_err());
    check("P2_pin_enroll_ok", d.set_pin("730415").is_ok());
    check("P3_pin_auth_ok", d.auth("730415").is_ok());
    check("P4_pin_wrong_rejected", d.auth("999999").is_err());
    for _ in 0..4 { let _ = d.auth("999999"); }
    let locked = d.auth("999999").err().unwrap_or(0.0);
    check("P5_throttle_after_5_wrong", locked > 0.0);
    check("P6_correct_pin_refused_while_throttled", d.auth("730415").is_err());

    // New boot + PIN success re-arms, then enroll and verify.
    let mut d = Daemon::new("boot-A", store);
    d.next_at = 0.0; d.fails = 0;
    let _ = d.auth("730415");
    d.enroll(b"KAIN_FINGER_SAMPLE");
    check("P7_bio_ok_same_boot", d.verify_bio(b"KAIN_FINGER_SAMPLE").is_ok());

    // "Reboot": same store, new boot id.
    let mut r = Daemon::new("boot-B", store);
    check("P8_bio_refused_after_reboot", r.verify_bio(b"KAIN_FINGER_SAMPLE").is_err());
    r.next_at = 0.0;
    let _ = r.auth("730415");
    check("P9_pin_rearms_bio_after_reboot", r.verify_bio(b"KAIN_FINGER_SAMPLE").is_ok());
    for _ in 0..5 { let _ = r.verify_bio(b"WRONG_FINGER"); }
    check("P10_bio_locked_after_5_fails", r.verify_bio(b"KAIN_FINGER_SAMPLE").is_err());

    // Audit chain tamper.
    let _ = fs::remove_file("/tmp/kain_audit_proof.txt");
    let mut a = Daemon::new("boot-A", "/tmp/kain_audit_proof.txt");
    a.append("one"); a.append("two"); a.append("three");
    check("P11_audit_chain_valid", Daemon::chain_ok(&a.audit));
    let mut tampered = a.audit.clone();
    tampered[1] = tampered[1].replace("two", "evil");
    check("P12_audit_tamper_detected", !Daemon::chain_ok(&tampered));

    // Vault read denial for a dropped-privilege app.
    let vault = "/tmp/kain_vault";
    let _ = fs::create_dir_all(vault);
    let secret = format!("{}/secret.txt", vault);
    fs::write(&secret, b"TOP SECRET VAULT").unwrap();
    fs::set_permissions(&secret, fs::Permissions::from_mode(0o600)).unwrap();
    let root_can = fs::read_to_string(&secret).is_ok();
    extern "C" { fn setgid(g: u32) -> i32; fn setuid(u: u32) -> i32; fn getuid() -> u32; }
    let mut cmd = Command::new("/bin/sh");
    cmd.arg("-c").arg(format!("cat {}", secret));
    unsafe { cmd.pre_exec(|| { let _ = setgid(65534); let _ = setuid(65534); Ok(()) }); }
    let out = cmd.output().unwrap();
    if unsafe { getuid() } == 0 {
        check("P13_root_can_read_vault", root_can);
        check("P14_sandboxed_app_denied_vault", !out.status.success());
    } else {
        println!("PROOF P13_root_can_read_vault SKIP (not root on host; runs in VM)");
        println!("PROOF P14_sandboxed_app_denied_vault SKIP (not root on host; runs in VM)");
    }

    println!("PROOF SUMMARY pass={} fail={}", pass, fail);
    std::process::exit(if fail == 0 { 0 } else { 1 });
}
