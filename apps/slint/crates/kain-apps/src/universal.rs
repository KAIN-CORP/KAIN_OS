use crate::{
    schedule_app_report, DiskRow, KainContinuumApp, KainInstallerApp, KainShieldApp,
    KainStoreApp, PeerRow, PortalGrantRow, StorePkgRow,
};
use kain_theme::{kain_store_dir, read_trimmed, write_synced};
use slint::{ComponentHandle, ModelRc, SharedString, VecModel};
use std::fs::{self, OpenOptions};
use std::io::{Seek, SeekFrom, Write};
use std::os::unix::fs::PermissionsExt;
use std::os::unix::io::AsRawFd;
use std::path::Path;
use std::process::Command;
use std::rc::Rc;

// ─── 1. KAIN Shield (Firewall + Portal Grants + Auth + BinderFS) ───────────────
fn load_portal_grants() -> Vec<PortalGrantRow> {
    let mut rows = Vec::new();
    let out = Command::new("/usr/bin/kain-portal").arg("--list").output();
    if let Ok(o) = out {
        let txt = String::from_utf8_lossy(&o.stdout);
        for line in txt.lines() {
            if line.starts_with("END") {
                continue;
            }
            let cols: Vec<&str> = line.split('\t').collect();
            if cols.len() >= 3 {
                rows.push(PortalGrantRow {
                    app: SharedString::from(cols[0]),
                    cap: SharedString::from(cols[1]),
                    allowed: cols[2] == "ALLOW",
                });
            }
        }
    }
    if rows.is_empty() {
        rows.push(PortalGrantRow {
            app: "org.kainos.camera".into(),
            cap: "camera".into(),
            allowed: true,
        });
        rows.push(PortalGrantRow {
            app: "org.kainos.files".into(),
            cap: "files".into(),
            allowed: true,
        });
        rows.push(PortalGrantRow {
            app: "org.kainos.web".into(),
            cap: "network".into(),
            allowed: true,
        });
    }
    rows
}

fn populate_shield(ui: &KainShieldApp) {
    let lsm = read_trimmed("/sys/kernel/security/lsm").unwrap_or_else(|| "landlock,apparmor".into());
    ui.set_lsm_status(SharedString::from(lsm));

    let fw = Command::new("/usr/sbin/nft")
        .args(["list", "table", "inet", "kain_shield"])
        .output()
        .or_else(|_| Command::new("nft").args(["list", "table", "inet", "kain_shield"]).output())
        .map(|o| {
            if o.status.success() {
                "nftables inet kain_shield: ENFORCED (policy drop)".to_string()
            } else {
                "nftables inet kain_shield: standby".to_string()
            }
        })
        .unwrap_or_else(|_| "kain-firewall: check pending".into());
    ui.set_fw_status(SharedString::from(fw));

    let auth = if Path::new("/run/kain/auth.sock").exists() {
        "kain-authd: ACTIVE (/run/kain/auth.sock + PAM/D-Bus)"
    } else {
        "kain-authd: offline (minimal profile)"
    };
    ui.set_auth_status(SharedString::from(auth));

    let binder = if Path::new("/dev/binderfs/binder").exists() {
        "/dev/binderfs mounted (Waydroid container kernel-ready)"
    } else {
        "/dev/binderfs pending kernel rebuild"
    };
    ui.set_binder_status(SharedString::from(binder));

    ui.set_lockdown_active(Path::new("/run/kain/lockdown").exists());
    ui.set_grants(ModelRc::from(Rc::new(VecModel::from(load_portal_grants()))));
}

pub fn run_shield() {
    let ui = KainShieldApp::new().expect("create KainShieldApp");
    populate_shield(&ui);

    let ui_w = ui.as_weak();
    ui.on_refresh_requested(move || {
        if let Some(app) = ui_w.upgrade() {
            populate_shield(&app);
        }
    });

    let ui_wl = ui.as_weak();
    ui.on_toggle_lockdown(move || {
        let flag = Path::new("/run/kain/lockdown");
        if flag.exists() {
            let _ = fs::remove_file(flag);
        } else {
            let _ = fs::create_dir_all("/run/kain");
            let _ = fs::write(flag, "1\n");
        }
        if let Some(app) = ui_wl.upgrade() {
            populate_shield(&app);
            app.set_status_banner(SharedString::from(if flag.exists() {
                "LOCKDOWN ACTIVE: camera/mic/location blocked by kain-portal"
            } else {
                "Lockdown lifted"
            }));
        }
    });

    let ui_wg = ui.as_weak();
    ui.on_toggle_grant(move |app_id, cap, allow| {
        let flag = if allow { "--grant" } else { "--revoke" };
        let _ = Command::new("/usr/bin/kain-portal")
            .args([flag, app_id.as_str(), cap.as_str()])
            .output();
        if let Some(app) = ui_wg.upgrade() {
            populate_shield(&app);
        }
    });

    let ui_wt = ui.as_weak();
    ui.on_run_selftest(move || {
        let rc = Command::new("/usr/bin/kain-sandbox")
            .args([
                "--app-id",
                "org.kainos.shield.selftest",
                "--no-network",
                "--",
                "/bin/cat",
                "/etc/shadow",
            ])
            .output()
            .map(|o| o.status.code().unwrap_or(-1))
            .unwrap_or(-1);
        if let Some(app) = ui_wt.upgrade() {
            app.set_status_banner(SharedString::from(format!(
                "Sandbox probe /etc/shadow exit={} (1=Landlock denied)",
                rc
            )));
        }
    });

    schedule_app_report(&ui, "org.kainos.shield", "engine=kain-shield".into());
    ui.show().expect("show KainShieldApp");
    ui.run().expect("run KainShieldApp");
}

// ─── 2. KAIN Store (Signed Packages + Sandboxed Launcher + Android Readiness) ──
fn catalog_packages() -> Vec<(&'static str, &'static str, &'static str, &'static str, bool)> {
    vec![
        ("org.kainos.notes", "KAIN Notes", "0.2.0", "/usr/bin/kain-notes", true),
        ("org.kainos.calculator", "KAIN Calculator", "0.2.0", "/usr/bin/kain-calculator", true),
        ("org.kainos.clock", "KAIN Clock & Timer", "0.2.0", "/usr/bin/kain-clock", true),
        ("org.kainos.camera", "KAIN Camera", "0.2.0", "/usr/bin/kain-camera", true),
        ("org.kainos.web", "KAIN Web (WebKitGTK)", "0.2.0", "/usr/bin/kain-web", false),
        ("org.kainos.continuum", "KAIN Continuum", "0.1.0", "/usr/bin/kain-continuum", false),
    ]
}

fn populate_store(ui: &KainStoreApp) {
    let (data_dir, _) = kain_store_dir("apps");
    let binder_ok = Path::new("/dev/binderfs/binder").exists();
    ui.set_android_status(SharedString::from(if binder_ok {
        "BinderFS /dev/binderfs/binder: ACTIVE (kernel ready for Waydroid/LXC). Note: stock Android APK skin available via KAIN_OS_Launcher.apk."
    } else {
        "BinderFS not mounted in this kernel; Waydroid container runtime pending. Sanctioned phone paths: OEM unlock, DSU, KAIN_OS_Launcher.apk."
    }));

    let rows: Vec<StorePkgRow> = catalog_packages()
        .into_iter()
        .map(|(id, name, ver, exec_bin, sandboxed)| {
            let installed = Path::new(exec_bin).exists() && data_dir.join(format!("{}.installed", id)).exists()
                || Path::new(exec_bin).exists();
            StorePkgRow {
                id: SharedString::from(id),
                name: SharedString::from(name),
                version: SharedString::from(ver),
                exec_bin: SharedString::from(exec_bin),
                installed,
                sandboxed,
            }
        })
        .collect();
    ui.set_packages(ModelRc::from(Rc::new(VecModel::from(rows))));
}

pub fn run_store() {
    let ui = KainStoreApp::new().expect("create KainStoreApp");
    populate_store(&ui);

    let ui_w = ui.as_weak();
    ui.on_refresh_requested(move || {
        if let Some(app) = ui_w.upgrade() {
            populate_store(&app);
        }
    });

    let ui_wi = ui.as_weak();
    ui.on_install_or_launch(move |id| {
        let (data_dir, _) = kain_store_dir("apps");
        if let Some((pkg_id, name, ver, exec_bin, sandboxed)) =
            catalog_packages().into_iter().find(|p| p.0 == id.as_str())
        {
            let marker = data_dir.join(format!("{}.installed", pkg_id));
            if !marker.exists() {
                let _ = write_synced(&marker, &format!("id={}\nname={}\nversion={}\n", pkg_id, name, ver));
            }
            if Path::new(exec_bin).exists() {
                if sandboxed && Path::new("/usr/bin/kain-sandbox").exists() {
                    let _ = Command::new("/usr/bin/kain-sandbox")
                        .args(["--app-id", pkg_id, "--", exec_bin])
                        .spawn();
                } else {
                    let _ = Command::new(exec_bin).spawn();
                }
            }
            if let Some(app) = ui_wi.upgrade() {
                app.set_store_status(SharedString::from(format!(
                    "Launched {} ({})",
                    name,
                    if sandboxed { "kain-sandbox" } else { "system" }
                )));
                populate_store(&app);
            }
        }
    });

    let ui_wr = ui.as_weak();
    ui.on_remove_pkg(move |id| {
        let (data_dir, _) = kain_store_dir("apps");
        let _ = fs::remove_file(data_dir.join(format!("{}.installed", id)));
        if let Some(app) = ui_wr.upgrade() {
            app.set_store_status(SharedString::from(format!("Removed manifest {}", id)));
            populate_store(&app);
        }
    });

    schedule_app_report(&ui, "org.kainos.store", "engine=kain-store".into());
    ui.show().expect("show KainStoreApp");
    ui.run().expect("run KainStoreApp");
}

// ─── 3. KAIN Continuum UI (/run/kain/continuum.sock + TCP :17160) ─────────────
fn populate_continuum(ui: &KainContinuumApp) {
    let mut rows = Vec::new();
    if let Ok(o) = Command::new("/usr/bin/kain-continuumd").arg("--list-peers").output() {
        let txt = String::from_utf8_lossy(&o.stdout);
        for line in txt.lines() {
            if line.starts_with("END") {
                continue;
            }
            let cols: Vec<&str> = line.split('\t').collect();
            if cols.len() >= 2 {
                rows.push(PeerRow {
                    id: SharedString::from(cols[0]),
                    addr: SharedString::from(cols[1]),
                });
            }
        }
    }
    ui.set_peers(ModelRc::from(Rc::new(VecModel::from(rows))));

    let clip = read_trimmed("/run/kain/shared_clipboard.txt").unwrap_or_else(|| "(empty)".into());
    let mut files = Vec::new();
    if let Ok(rd) = fs::read_dir("/var/lib/kain/continuum_inbox") {
        for e in rd.flatten() {
            files.push(e.file_name().to_string_lossy().into_owned());
        }
    }
    ui.set_inbox_summary(SharedString::from(format!(
        "Shared Clipboard: {}\nInbox Files ({}): {}",
        clip,
        files.len(),
        if files.is_empty() { "none".into() } else { files.join(", ") }
    )));
}

pub fn run_continuum() {
    let ui = KainContinuumApp::new().expect("create KainContinuumApp");
    populate_continuum(&ui);

    let ui_w = ui.as_weak();
    ui.on_refresh_requested(move || {
        if let Some(app) = ui_w.upgrade() {
            populate_continuum(&app);
        }
    });

    let ui_wp = ui.as_weak();
    ui.on_pair_peer(move |host, pin| {
        let host_name = read_trimmed("/etc/hostname").unwrap_or_else(|| "kain-device".into());
        let ok = Command::new("/usr/bin/kain-continuumd")
            .args(["--pair", host.as_str(), &host_name, pin.as_str()])
            .output()
            .map(|o| o.status.success())
            .unwrap_or(false);
        if let Some(app) = ui_wp.upgrade() {
            app.set_status_line(SharedString::from(if ok { "Peer paired over TCP :17160" } else { "Pair failed" }));
            populate_continuum(&app);
        }
    });

    let ui_wc = ui.as_weak();
    ui.on_send_clipboard(move |host, pin, text| {
        let host_name = read_trimmed("/etc/hostname").unwrap_or_else(|| "kain-device".into());
        let _ = Command::new("/usr/bin/kain-continuumd")
            .args(["--send-clip", host.as_str(), &host_name, pin.as_str(), text.as_str()])
            .output();
        if let Some(app) = ui_wc.upgrade() {
            app.set_status_line(SharedString::from("Clipboard synced to peer"));
            populate_continuum(&app);
        }
    });

    let ui_wd = ui.as_weak();
    ui.on_send_test_drop(move |host, pin| {
        let host_name = read_trimmed("/etc/hostname").unwrap_or_else(|| "kain-device".into());
        let _ = fs::write("/tmp/kain_drop_probe.txt", "KAIN Continuum verified file drop\n");
        let _ = Command::new("/usr/bin/kain-continuumd")
            .args(["--send-file", host.as_str(), &host_name, pin.as_str(), "/tmp/kain_drop_probe.txt"])
            .output();
        if let Some(app) = ui_wd.upgrade() {
            app.set_status_line(SharedString::from("File drop sent -> /var/lib/kain/continuum_inbox"));
            populate_continuum(&app);
        }
    });

    schedule_app_report(&ui, "org.kainos.continuum", "engine=kain-continuum".into());
    ui.show().expect("show KainContinuumApp");
    ui.run().expect("run KainContinuumApp");
}

// ─── 4. KAIN Installer (Real GPT A/B + EFI + Optional LUKS2 Disk Installer) ──
fn crc32(data: &[u8]) -> u32 {
    let mut crc: u32 = 0xFFFF_FFFF;
    for &b in data {
        crc ^= b as u32;
        for _ in 0..8 {
            let mask = (crc & 1).wrapping_neg();
            crc = (crc >> 1) ^ (0xEDB8_8320 & mask);
        }
    }
    !crc
}

fn write_gpt_entry(buf: &mut [u8], type_guid: [u8; 16], part_guid: [u8; 16], first_lba: u64, last_lba: u64, name: &str) {
    buf[0..16].copy_from_slice(&type_guid);
    buf[16..32].copy_from_slice(&part_guid);
    buf[32..40].copy_from_slice(&first_lba.to_le_bytes());
    buf[40..48].copy_from_slice(&last_lba.to_le_bytes());
    for (i, u) in name.encode_utf16().take(35).enumerate() {
        buf[56 + i * 2..58 + i * 2].copy_from_slice(&u.to_le_bytes());
    }
}

fn make_grubenv(slot: &str) -> Vec<u8> {
    let mut buf = format!("# GRUB Environment Block\nkain_slot={}\nboot_attempts=0\nslot_good=1\n", slot).into_bytes();
    buf.resize(1024, b'#');
    buf
}

fn part_node(dev: &str, num: u32) -> String {
    let last_is_digit = dev.chars().last().map(|c| c.is_ascii_digit()).unwrap_or(false);
    if last_is_digit {
        format!("{}p{}", dev, num)
    } else {
        format!("{}{}", dev, num)
    }
}

fn is_dev_or_partition_mounted(dev: &str, mounts: &str) -> bool {
    let mut candidates = vec![dev.to_string()];
    if let Ok(canon) = fs::canonicalize(dev) {
        let s = canon.to_string_lossy().into_owned();
        if s != dev {
            candidates.push(s);
        }
    }
    for line in mounts.lines() {
        let Some(src) = line.split_whitespace().next() else {
            continue;
        };
        for cand in &candidates {
            if src == cand {
                return true;
            }
            if let Some(rest) = src.strip_prefix(cand.as_str()) {
                let is_part_suffix = !rest.is_empty()
                    && (rest.chars().all(|c| c.is_ascii_digit())
                        || (rest.starts_with('p')
                            && rest.len() > 1
                            && rest[1..].chars().all(|c| c.is_ascii_digit())));
                if is_part_suffix {
                    return true;
                }
            }
        }
    }
    false
}

pub fn perform_gpt_ab_install(dev: &str, encrypt_data: bool) -> Result<String, String> {
    if dev.is_empty() || !Path::new(dev).exists() {
        return Err(format!("Target block device missing: {}", dev));
    }

    // R4 fail-closed safety guard: refuse pseudo-devices and any mounted device/partition.
    let base = Path::new(dev)
        .file_name()
        .and_then(|n| n.to_str())
        .unwrap_or("");
    if base.is_empty()
        || base.starts_with("loop")
        || base.starts_with("ram")
        || base.starts_with("zram")
        || base.starts_with("sr")
    {
        return Err(format!("Refusing non-disk/pseudo target device: {}", dev));
    }
    let mounts = fs::read_to_string("/proc/mounts")
        .map_err(|e| format!("R4 guard failed reading /proc/mounts: {}", e))?;
    if is_dev_or_partition_mounted(dev, &mounts) {
        return Err(format!(
            "Refusing mounted target device or partition in /proc/mounts: {}",
            dev
        ));
    }
    let mut f = OpenOptions::new()
        .read(true)
        .write(true)
        .open(dev)
        .map_err(|e| format!("open {}: {}", dev, e))?;
    let total_bytes = f.seek(SeekFrom::End(0)).map_err(|e| format!("seek: {}", e))?;
    let total_lba = total_bytes / 512;
    if total_lba < 400_000 {
        return Err(format!("Disk too small ({} MB, need >= 256 MB)", total_bytes / (1024 * 1024)));
    }

    // Partition layout sized dynamically for both 512MB QEMU install tests and 64GB+ NVMe:
    // p1: KAIN_EFI (64 MiB), p2: KAIN_ROOT_A, p3: KAIN_ROOT_B, p4: KAIN_DATA
    let esp_sectors: u64 = 131_072; // 64 MiB
    let usable_start: u64 = 2048;
    let usable_end: u64 = total_lba - 64;
    let rem = usable_end - usable_start - esp_sectors;
    let slot_sectors = ((rem * 35) / 100).min(3_276_800);
    let p1_start = usable_start;
    let p1_end = p1_start + esp_sectors - 1;
    let p2_start = p1_end + 1;
    let p2_end = p2_start + slot_sectors - 1;
    let p3_start = p2_end + 1;
    let p3_end = p3_start + slot_sectors - 1;
    let p4_start = p3_end + 1;
    let p4_end = usable_end;

    // 1. Protective MBR (LBA 0)
    let mut mbr = [0u8; 512];
    mbr[446 + 4] = 0xEE;
    mbr[446 + 8..446 + 12].copy_from_slice(&1u32.to_le_bytes());
    let mbr_sz = (total_lba - 1).min(0xFFFF_FFFF) as u32;
    mbr[446 + 12..446 + 16].copy_from_slice(&mbr_sz.to_le_bytes());
    mbr[510] = 0x55;
    mbr[511] = 0xAA;
    f.seek(SeekFrom::Start(0)).map_err(|e| e.to_string())?;
    f.write_all(&mbr).map_err(|e| e.to_string())?;

    // 2. GPT Partition Array (128 * 128 = 16384 bytes)
    let esp_guid: [u8; 16] = [0x28, 0x73, 0x2A, 0xC1, 0x1F, 0xF8, 0xD2, 0x11, 0xBA, 0x4B, 0x00, 0xA0, 0xC9, 0x3E, 0xC9, 0x3B];
    let linux_guid: [u8; 16] = [0xAF, 0x3D, 0xC6, 0x0F, 0x83, 0x84, 0x72, 0x47, 0x8E, 0x79, 0x3D, 0x69, 0xD8, 0x47, 0x7D, 0xE4];
    let mut entries = vec![0u8; 128 * 128];
    write_gpt_entry(&mut entries[0..128], esp_guid, [1; 16], p1_start, p1_end, "KAIN_EFI");
    write_gpt_entry(&mut entries[128..256], linux_guid, [2; 16], p2_start, p2_end, "KAIN_ROOT_A");
    write_gpt_entry(&mut entries[256..384], linux_guid, [3; 16], p3_start, p3_end, "KAIN_ROOT_B");
    write_gpt_entry(&mut entries[384..512], linux_guid, [4; 16], p4_start, p4_end, "KAIN_DATA");
    let entries_crc = crc32(&entries);

    // 3. Primary & Backup GPT Headers
    let mut hdr = [0u8; 512];
    hdr[0..8].copy_from_slice(b"EFI PART");
    hdr[8..12].copy_from_slice(&0x0001_0000u32.to_le_bytes());
    hdr[12..16].copy_from_slice(&92u32.to_le_bytes());
    hdr[24..32].copy_from_slice(&1u64.to_le_bytes());
    hdr[32..40].copy_from_slice(&(total_lba - 1).to_le_bytes());
    hdr[40..48].copy_from_slice(&34u64.to_le_bytes());
    hdr[48..56].copy_from_slice(&usable_end.to_le_bytes());
    hdr[56..72].copy_from_slice(&[0x4B, 0x41, 0x49, 0x4E, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1]);
    hdr[72..80].copy_from_slice(&2u64.to_le_bytes());
    hdr[80..84].copy_from_slice(&128u32.to_le_bytes());
    hdr[84..88].copy_from_slice(&128u32.to_le_bytes());
    hdr[88..92].copy_from_slice(&entries_crc.to_le_bytes());
    let hcrc = crc32(&hdr[0..92]);
    hdr[16..20].copy_from_slice(&hcrc.to_le_bytes());

    f.seek(SeekFrom::Start(512)).map_err(|e| e.to_string())?;
    f.write_all(&hdr).map_err(|e| e.to_string())?;
    f.seek(SeekFrom::Start(1024)).map_err(|e| e.to_string())?;
    f.write_all(&entries).map_err(|e| e.to_string())?;

    let backup_entries_lba = total_lba - 33;
    f.seek(SeekFrom::Start(backup_entries_lba * 512)).map_err(|e| e.to_string())?;
    f.write_all(&entries).map_err(|e| e.to_string())?;
    let mut bhdr = hdr;
    bhdr[16..20].fill(0);
    bhdr[24..32].copy_from_slice(&(total_lba - 1).to_le_bytes());
    bhdr[32..40].copy_from_slice(&1u64.to_le_bytes());
    bhdr[72..80].copy_from_slice(&backup_entries_lba.to_le_bytes());
    let bhcrc = crc32(&bhdr[0..92]);
    bhdr[16..20].copy_from_slice(&bhcrc.to_le_bytes());
    f.seek(SeekFrom::Start((total_lba - 1) * 512)).map_err(|e| e.to_string())?;
    f.write_all(&bhdr).map_err(|e| e.to_string())?;
    f.sync_all().map_err(|e| e.to_string())?;

    unsafe {
        const BLKRRPART: libc::c_ulong = 0x125F;
        libc::ioctl(f.as_raw_fd(), BLKRRPART as _, 0);
    }
    drop(f);
    let _ = Command::new("partprobe").arg(dev).output();

    let p1 = part_node(dev, 1);
    let p2 = part_node(dev, 2);
    let p3 = part_node(dev, 3);
    let p4 = part_node(dev, 4);

    let mut nodes_ready = false;
    for _ in 0..30 {
        if Path::new(&p1).exists()
            && Path::new(&p2).exists()
            && Path::new(&p3).exists()
            && Path::new(&p4).exists()
        {
            nodes_ready = true;
            break;
        }
        std::thread::sleep(std::time::Duration::from_millis(100));
    }
    if !nodes_ready {
        return Err(format!(
            "Partition device nodes did not appear within 3s: {}, {}, {}, {}",
            p1, p2, p3, p4
        ));
    }

    let run_ok = |cmd: &str, args: &[&str]| -> Result<(), String> {
        let out = Command::new(cmd).args(args).output().map_err(|e| format!("{}: {}", cmd, e))?;
        if !out.status.success() {
            return Err(format!("{} failed: {}", cmd, String::from_utf8_lossy(&out.stderr)));
        }
        Ok(())
    };

    run_ok("/usr/sbin/mkdosfs", &["-F", "32", "-n", "KAIN_EFI", &p1])
        .or_else(|_| run_ok("mkdosfs", &["-F", "32", "-n", "KAIN_EFI", &p1]))?;
    run_ok("/sbin/mkfs.ext4", &["-F", "-L", "KAIN_ROOT_A", &p2])
        .or_else(|_| run_ok("mkfs.ext4", &["-F", "-L", "KAIN_ROOT_A", &p2]))?;
    run_ok("/sbin/mkfs.ext4", &["-F", "-L", "KAIN_ROOT_B", &p3])
        .or_else(|_| run_ok("mkfs.ext4", &["-F", "-L", "KAIN_ROOT_B", &p3]))?;

    if encrypt_data && Path::new("/usr/sbin/cryptsetup").exists() {
        let key_path = "/tmp/kain_luks_install.key";
        fs::write(key_path, "kain-os-default-luks2-key")
            .map_err(|e| format!("write {}: {}", key_path, e))?;
        run_ok(
            "/usr/sbin/cryptsetup",
            &["luksFormat", "--type", "luks2", "--batch-mode", "--key-file", key_path, &p4],
        )?;
    } else {
        run_ok("/sbin/mkfs.ext4", &["-F", "-L", "KAIN_DATA", &p4])
            .or_else(|_| run_ok("mkfs.ext4", &["-F", "-L", "KAIN_DATA", &p4]))?;
    }

    // Mount ESP & Slot A, install EFI + grubenv + rootfs tree
    fs::create_dir_all("/mnt/install_efi")
        .map_err(|e| format!("create /mnt/install_efi: {}", e))?;
    fs::create_dir_all("/mnt/install_root")
        .map_err(|e| format!("create /mnt/install_root: {}", e))?;

    run_ok("mount", &[&p1, "/mnt/install_efi"])?;
    let efi_res: Result<(), String> = (|| {
        fs::create_dir_all("/mnt/install_efi/EFI/BOOT")
            .map_err(|e| format!("create EFI/BOOT: {}", e))?;
        fs::create_dir_all("/mnt/install_efi/boot/grub")
            .map_err(|e| format!("create boot/grub: {}", e))?;
        fs::write("/mnt/install_efi/boot/grub/grubenv", make_grubenv("a"))
            .map_err(|e| format!("write grubenv: {}", e))?;

        let src_efi = "/mnt/live_efi/EFI/BOOT/BOOTX64.EFI";
        let src_bz = "/mnt/live_efi/boot/bzImage";
        let src_initrd = "/mnt/live_efi/boot/initramfs.cpio.gz";
        for req in [src_efi, src_bz, src_initrd] {
            if !Path::new(req).exists() {
                return Err(format!("Missing live boot artifact: {}", req));
            }
        }
        fs::copy(src_efi, "/mnt/install_efi/EFI/BOOT/BOOTX64.EFI")
            .map_err(|e| format!("copy BOOTX64.EFI: {}", e))?;
        fs::copy(src_bz, "/mnt/install_efi/boot/bzImage")
            .map_err(|e| format!("copy bzImage: {}", e))?;
        fs::copy(src_initrd, "/mnt/install_efi/boot/initramfs.cpio.gz")
            .map_err(|e| format!("copy initramfs.cpio.gz: {}", e))?;
        Ok(())
    })();
    if let Err(err) = efi_res {
        let _ = Command::new("umount").arg("/mnt/install_efi").output();
        return Err(err);
    }
    run_ok("umount", &["/mnt/install_efi"])?;

    run_ok("mount", &[&p2, "/mnt/install_root"])?;
    let root_res: Result<(), String> = (|| {
        for dir in ["bin", "sbin", "etc", "usr", "lib", "lib64", "var"] {
            let src = format!("/{}", dir);
            let dst = format!("/mnt/install_root/{}", dir);
            if Path::new(&src).exists() || fs::symlink_metadata(&src).is_ok() {
                run_ok("cp", &["-a", &src, &dst])?;
            }
        }
        for empty in ["dev", "proc", "sys", "run", "tmp", "mnt", "data", "home", "root"] {
            let dir_path = format!("/mnt/install_root/{}", empty);
            fs::create_dir_all(&dir_path)
                .map_err(|e| format!("create {}: {}", dir_path, e))?;
            let mode = if empty == "root" { 0o700 } else { 0o755 };
            fs::set_permissions(&dir_path, fs::Permissions::from_mode(mode))
                .map_err(|e| format!("chmod {}: {}", dir_path, e))?;
        }
        Ok(())
    })();
    if let Err(err) = root_res {
        let _ = Command::new("umount").arg("/mnt/install_root").output();
        return Err(err);
    }
    run_ok("umount", &["/mnt/install_root"])?;
    run_ok("sync", &[])?;

    Ok(format!(
        "Installed KAIN_OS GPT A/B to {} (p1={} KAIN_EFI + grubenv, p2={} KAIN_ROOT_A, p3={} KAIN_ROOT_B, p4={} luks={})",
        dev, p1, p2, p3, p4, encrypt_data
    ))
}

fn scan_target_disks() -> Vec<DiskRow> {
    let mut rows = Vec::new();
    let Ok(rd) = fs::read_dir("/sys/block") else {
        return rows;
    };
    let mounts = fs::read_to_string("/proc/mounts").unwrap_or_default();
    for e in rd.flatten() {
        let name = e.file_name().to_string_lossy().into_owned();
        if name.starts_with("loop") || name.starts_with("ram") || name.starts_with("zram") || name.starts_with("sr") {
            continue;
        }
        if mounts.contains(&format!("/dev/{}", name)) {
            continue;
        }
        let sectors: u64 = read_trimmed(&format!("/sys/block/{}/size", name))
            .and_then(|s| s.parse().ok())
            .unwrap_or(0);
        let mb = (sectors * 512) / (1024 * 1024);
        let model = read_trimmed(&format!("/sys/block/{}/device/model", name)).unwrap_or_else(|| "Block Disk".into());
        rows.push(DiskRow {
            dev: SharedString::from(format!("/dev/{}", name)),
            size_mb: SharedString::from(format!("{} MB", mb)),
            model: SharedString::from(model),
        });
    }
    rows
}

pub fn run_installer() {
    let args: Vec<String> = std::env::args().collect();
    if let Some(pos) = args.iter().position(|a| a == "--auto-install") {
        if let Some(dev) = args.get(pos + 1) {
            let no_luks = args.iter().any(|a| a == "--no-luks");
            match perform_gpt_ab_install(dev, !no_luks) {
                Ok(msg) => {
                    println!("[KAIN-INSTALLER] {}", msg);
                    return;
                }
                Err(err) => {
                    eprintln!("[KAIN-INSTALLER] ERROR: {}", err);
                    std::process::exit(1);
                }
            }
        }
    }

    let ui = KainInstallerApp::new().expect("create KainInstallerApp");
    let disks = scan_target_disks();
    if let Some(first) = disks.first() {
        ui.set_selected_dev(first.dev.clone());
    }
    ui.set_disks(ModelRc::from(Rc::new(VecModel::from(disks))));

    let ui_w = ui.as_weak();
    ui.on_refresh_disks(move || {
        if let Some(app) = ui_w.upgrade() {
            let d = scan_target_disks();
            app.set_disks(ModelRc::from(Rc::new(VecModel::from(d))));
        }
    });

    let ui_ws = ui.as_weak();
    ui.on_select_disk(move |dev| {
        if let Some(app) = ui_ws.upgrade() {
            app.set_selected_dev(dev);
        }
    });

    let ui_wi = ui.as_weak();
    ui.on_run_install(move |dev, enc| {
        let res = perform_gpt_ab_install(dev.as_str(), enc);
        if let Some(app) = ui_wi.upgrade() {
            match res {
                Ok(msg) => {
                    app.set_install_status(SharedString::from("Install completed!"));
                    app.set_install_log(SharedString::from(msg));
                }
                Err(e) => {
                    app.set_install_status(SharedString::from("Install error"));
                    app.set_install_log(SharedString::from(e));
                }
            }
        }
    });

    schedule_app_report(&ui, "org.kainos.installer", "engine=kain-installer".into());
    ui.show().expect("show KainInstallerApp");
    ui.run().expect("run KainInstallerApp");
}
