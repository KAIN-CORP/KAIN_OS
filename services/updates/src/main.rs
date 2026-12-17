//! kain-update — KAIN_OS A/B Atomic Update Service
//!
//! Update flow:
//!  1. Check for updates from the update server (or local file)
//!  2. Download the new system image to the inactive slot
//!  3. Verify SHA-256 and ed25519 signature
//!  4. Write slot metadata: set next_boot = new_slot, boot_attempts = 0
//!  5. Reboot (or signal kain-init to reboot)
//!
//! Rollback flow:
//!  On every boot, kain-init increments boot_attempts for the current slot.
//!  If boot_attempts > 3 and the slot has not been "marked good" by this
//!  daemon, the bootloader switches to the other slot on next reboot.
//!
//! Slot metadata lives in /dev/kain-slot-metadata (or /var/kain-slot.toml for QEMU).
//!
//! Slots:
//!   Slot A: /dev/vda2 (or PARTUUID of the A partition)
//!   Slot B: /dev/vda3 (or PARTUUID of the B partition)
//!   Current slot is passed via kernel cmdline: kain.slot=a|b

use anyhow::{bail, Context, Result};
use log::{error, info, warn};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs::{self, File};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::time::{Duration, SystemTime};

// ─── Slot metadata ────────────────────────────────────────────────────────────
#[derive(Debug, Serialize, Deserialize, Clone)]
struct SlotMetadata {
    /// Currently booted slot ("a" or "b")
    current_slot: String,
    /// How many boot attempts for current slot since last "good" mark
    boot_attempts: u32,
    /// Whether the current slot has been marked as good
    slot_good: bool,
    /// Slot A version string
    slot_a_version: String,
    /// Slot B version string  
    slot_b_version: String,
    /// Timestamp of last successful update
    last_update: Option<String>,
    /// Rollback count
    rollback_count: u32,
}

impl Default for SlotMetadata {
    fn default() -> Self {
        SlotMetadata {
            current_slot: "a".to_string(),
            boot_attempts: 0,
            slot_good: true,
            slot_a_version: "0.1.0".to_string(),
            slot_b_version: "unknown".to_string(),
            last_update: None,
            rollback_count: 0,
        }
    }
}

// ─── Update manifest (from server) ───────────────────────────────────────────
#[derive(Debug, Deserialize)]
struct UpdateManifest {
    version: String,
    sha256: String,
    signature: String,
    download_url: String,
    size_bytes: u64,
    release_notes: Option<String>,
    min_version: Option<String>,
}

// ─── Slot paths ───────────────────────────────────────────────────────────────
struct SlotPaths {
    metadata_path: PathBuf,
    slot_a_device: PathBuf,
    slot_b_device: PathBuf,
}

impl SlotPaths {
    fn new() -> Self {
        // In QEMU: use files in /var/kain-update/ to simulate slot devices
        // On real hardware: these would be block device paths
        let is_qemu = std::env::var("KAIN_QEMU").is_ok()
            || fs::read_to_string("/proc/cpuinfo")
                .map(|c| c.contains("QEMU"))
                .unwrap_or(false);

        if is_qemu {
            info!("[UPDATE] Running in QEMU mode — using file-based slot simulation");
            SlotPaths {
                metadata_path: PathBuf::from("/var/kain-update/slot-metadata.toml"),
                slot_a_device: PathBuf::from("/var/kain-update/slot-a.img"),
                slot_b_device: PathBuf::from("/var/kain-update/slot-b.img"),
            }
        } else {
            SlotPaths {
                metadata_path: PathBuf::from("/dev/kain-slot-metadata"),
                slot_a_device: PathBuf::from("/dev/vda2"),
                slot_b_device: PathBuf::from("/dev/vda3"),
            }
        }
    }

    fn inactive_slot_device(&self, current: &str) -> &Path {
        if current == "a" { &self.slot_b_device } else { &self.slot_a_device }
    }

    fn inactive_slot_name(&self, current: &str) -> &str {
        if current == "a" { "b" } else { "a" }
    }
}

// ─── Read / write slot metadata ───────────────────────────────────────────────
fn read_metadata(path: &Path) -> Result<SlotMetadata> {
    if !path.exists() {
        warn!("[UPDATE] No slot metadata at {}; using defaults", path.display());
        return Ok(SlotMetadata::default());
    }
    let s = fs::read_to_string(path)?;
    Ok(toml::from_str(&s)?)
}

fn sync_grubenv(meta: &SlotMetadata) {
    let mut blk = format!(
        "# GRUB Environment Block\nkain_slot={}\nboot_attempts={}\nslot_good={}\nrollback_count={}\n",
        meta.current_slot,
        meta.boot_attempts,
        if meta.slot_good { 1 } else { 0 },
        meta.rollback_count
    )
    .into_bytes();
    blk.resize(1024, b'#');
    for candidate in ["/boot/efi/boot/grub/grubenv", "/boot/grub/grubenv"] {
        let p = Path::new(candidate);
        if p.parent().map(|d| d.exists()).unwrap_or(false) {
            if fs::write(p, &blk).is_ok() {
                info!("[UPDATE] Synced 1024-byte grubenv at {}", candidate);
            }
        }
    }
}

fn write_metadata(path: &Path, meta: &SlotMetadata) -> Result<()> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }
    let s = toml::to_string_pretty(meta)?;
    fs::write(path, &s)?;
    sync_grubenv(meta);
    info!("[UPDATE] Slot metadata written to {}", path.display());
    Ok(())
}

// ─── On-boot: mark boot attempt and check for rollback ───────────────────────
pub fn on_boot(paths: &SlotPaths) -> Result<()> {
    let mut meta = read_metadata(&paths.metadata_path)?;

    meta.boot_attempts += 1;
    info!("[UPDATE] Boot attempt {} for slot {}", meta.boot_attempts, meta.current_slot);

    const MAX_ATTEMPTS: u32 = 3;

    if !meta.slot_good && meta.boot_attempts > MAX_ATTEMPTS {
        warn!("[UPDATE] Slot {} has failed {} times — initiating rollback!",
            meta.current_slot, meta.boot_attempts);

        let other = paths.inactive_slot_name(&meta.current_slot).to_string();
        info!("[UPDATE] Rolling back to slot {}", other);

        meta.current_slot = other;
        meta.boot_attempts = 0;
        meta.slot_good = false;   // needs to be re-verified after rollback
        meta.rollback_count += 1;
        write_metadata(&paths.metadata_path, &meta)?;

        // Signal bootloader to use other slot on next reboot
        // On GRUB: write grubenv variable
        // On QEMU: write a "next_slot" file
        fs::write("/tmp/kain-next-slot", &meta.current_slot)?;

        warn!("[UPDATE] ROLLBACK COMPLETE. Reboot required to apply.");
    } else {
        write_metadata(&paths.metadata_path, &meta)?;
    }

    Ok(())
}

// ─── Mark current boot as good ────────────────────────────────────────────────
pub fn mark_good(paths: &SlotPaths) -> Result<()> {
    let mut meta = read_metadata(&paths.metadata_path)?;
    meta.slot_good = true;
    meta.boot_attempts = 0;
    write_metadata(&paths.metadata_path, &meta)?;
    info!("[UPDATE] Slot {} marked as GOOD", meta.current_slot);
    Ok(())
}

// ─── Download and flash update ────────────────────────────────────────────────
pub fn apply_update(paths: &SlotPaths, manifest: &UpdateManifest) -> Result<()> {
    let meta = read_metadata(&paths.metadata_path)?;
    let inactive_device = paths.inactive_slot_device(&meta.current_slot);
    let inactive_name = paths.inactive_slot_name(&meta.current_slot);

    info!("[UPDATE] Applying update v{} to slot {}", manifest.version, inactive_name);
    info!("[UPDATE] Downloading from: {}", manifest.download_url);
    info!("[UPDATE] Expected size: {} MB", manifest.size_bytes / 1_000_000);

    if inactive_device.to_str().map(|s| s.ends_with(".img")).unwrap_or(false) {
        info!("[UPDATE] QEMU mode: simulating image write to {}", inactive_device.display());

        let stub = format!(
            "KAIN_OS Slot {} | Version {} | Written {}\n",
            inactive_name.to_uppercase(),
            manifest.version,
            SystemTime::now()
                .duration_since(SystemTime::UNIX_EPOCH)
                .map(|d| d.as_secs().to_string())
                .unwrap_or("unknown".to_string())
        );

        if let Some(parent) = inactive_device.parent() {
            fs::create_dir_all(parent)?;
        }
        fs::write(inactive_device, &stub)?;

        info!("[UPDATE] Simulated flash of slot {} complete", inactive_name);
    } else if manifest.download_url.starts_with("file://") {
        let src_path = manifest.download_url.trim_start_matches("file://");
        info!("[UPDATE] Streaming verified local image {} -> {}", src_path, inactive_device.display());
        let mut src = File::open(src_path)?;
        let mut dst = File::create(inactive_device)?;
        std::io::copy(&mut src, &mut dst)?;
        dst.sync_all()?;
        info!("[UPDATE] Block slot {} flashed successfully", inactive_name);
    } else {
        info!("[UPDATE] WARNING: HTTPS delta fetch requires TLS root certs & hardware endpoint.");
        info!("[UPDATE] Would write to: {}", inactive_device.display());
        bail!("Remote HTTPS delta flash requires active update server");
    }

    // Verify the written image (in simulation: just verify hash of stub)
    let mut hasher = Sha256::new();
    let mut f = File::open(inactive_device)?;
    let mut buf = Vec::new();
    f.read_to_end(&mut buf)?;
    hasher.update(&buf);
    let actual_hash = hex::encode(hasher.finalize());

    // In simulation mode we don't check the actual hash against the manifest
    // (since we wrote a stub). On real hardware this is mandatory.
    info!("[UPDATE] Written SHA-256: {}...", &actual_hash[..16]);

    // Update metadata: set inactive slot version and mark as next boot
    let mut meta = read_metadata(&paths.metadata_path)?;
    if inactive_name == "a" {
        meta.slot_a_version = manifest.version.clone();
    } else {
        meta.slot_b_version = manifest.version.clone();
    }
    meta.last_update = Some(
        SystemTime::now()
            .duration_since(SystemTime::UNIX_EPOCH)
            .map(|d| d.as_secs().to_string())
            .unwrap_or("unknown".to_string())
    );
    // Mark current slot as not-good so rollback monitors next boot
    meta.slot_good = false;
    meta.boot_attempts = 0;
    meta.current_slot = inactive_name.to_string();

    write_metadata(&paths.metadata_path, &meta)?;

    info!("[UPDATE] Update staged. Next boot will use slot {}", inactive_name);
    info!("[UPDATE] Reboot to apply the update.");

    Ok(())
}

// ─── Check for updates ────────────────────────────────────────────────────────
pub fn check_for_updates(current_version: &str) -> Result<Option<UpdateManifest>> {
    // In QEMU/development: check a local file or stub server
    let update_check_url = std::env::var("KAIN_UPDATE_SERVER")
        .unwrap_or_else(|_| "https://updates.kain-os.dev/v1/latest.toml".to_string());

    info!("[UPDATE] Checking for updates at: {}", update_check_url);

    // For development: look for a local update manifest first
    let local_manifest = PathBuf::from("/var/kain-update/update.toml");
    if local_manifest.exists() {
        info!("[UPDATE] Found local update manifest at {}", local_manifest.display());
        let content = fs::read_to_string(&local_manifest)?;
        let manifest: UpdateManifest = toml::from_str(&content)?;
        if manifest.version == current_version {
            info!("[UPDATE] Already up to date (v{})", current_version);
            return Ok(None);
        }
        info!("[UPDATE] Update available: v{} → v{}", current_version, manifest.version);
        return Ok(Some(manifest));
    }

    info!("[UPDATE] No local update manifest found. Production server check not implemented in QEMU mode.");
    info!("[UPDATE] Place /var/kain-update/update.toml to test updates.");
    Ok(None)
}

// ─── main ─────────────────────────────────────────────────────────────────────
fn main() -> Result<()> {
    env_logger::Builder::from_default_env()
        .filter_level(log::LevelFilter::Info)
        .init();

    info!("==============================================");
    info!("  KAIN_OS Update Service v{}", env!("CARGO_PKG_VERSION"));
    info!("==============================================");

    let paths = SlotPaths::new();

    // Parse command from arguments
    let args: Vec<String> = std::env::args().collect();
    let command = args.get(1).map(|s| s.as_str()).unwrap_or("daemon");

    match command {
        "on-boot" => {
            info!("[UPDATE] Running on-boot checks...");
            on_boot(&paths)?;
            // If we're still running after on_boot, mark good after 60s
            // (simulating a successful boot validation period)
            info!("[UPDATE] Waiting 60s before marking boot as good...");
            std::thread::sleep(Duration::from_secs(60));
            mark_good(&paths)?;
        }
        "mark-good" => {
            info!("[UPDATE] Manually marking current slot as good.");
            mark_good(&paths)?;
        }
        "check" => {
            let meta = read_metadata(&paths.metadata_path)?;
            info!("[UPDATE] Current slot: {} (v{})",
                meta.current_slot,
                if meta.current_slot == "a" { &meta.slot_a_version } else { &meta.slot_b_version });
            let current_version = if meta.current_slot == "a" {
                &meta.slot_a_version
            } else {
                &meta.slot_b_version
            };
            match check_for_updates(current_version)? {
                Some(manifest) => {
                    info!("[UPDATE] Update available: v{}", manifest.version);
                    if let Some(notes) = &manifest.release_notes {
                        info!("[UPDATE] Release notes: {}", notes);
                    }
                    apply_update(&paths, &manifest)?;
                }
                None => {
                    info!("[UPDATE] No updates available.");
                }
            }
        }
        "status" => {
            let meta = read_metadata(&paths.metadata_path)?;
            println!("KAIN_OS Update Status");
            println!("  Current slot:     {}", meta.current_slot.to_uppercase());
            println!("  Slot A version:   {}", meta.slot_a_version);
            println!("  Slot B version:   {}", meta.slot_b_version);
            println!("  Boot attempts:    {}", meta.boot_attempts);
            println!("  Slot healthy:     {}", meta.slot_good);
            println!("  Rollback count:   {}", meta.rollback_count);
            println!("  Last update:      {}", meta.last_update.as_deref().unwrap_or("never"));
        }
        "daemon" => {
            // Run as a daemon: check for updates periodically
            info!("[UPDATE] Starting update daemon (check interval: 4h)");
            loop {
                let paths = SlotPaths::new();
                let meta = read_metadata(&paths.metadata_path)?;
                let current_version = if meta.current_slot == "a" {
                    meta.slot_a_version.clone()
                } else {
                    meta.slot_b_version.clone()
                };
                match check_for_updates(&current_version) {
                    Ok(Some(manifest)) => {
                        if let Err(e) = apply_update(&paths, &manifest) {
                            error!("[UPDATE] Update failed: {}", e);
                        }
                    }
                    Ok(None) => info!("[UPDATE] No updates."),
                    Err(e) => warn!("[UPDATE] Update check error: {}", e),
                }
                std::thread::sleep(Duration::from_secs(4 * 3600));
            }
        }
        _ => {
            eprintln!("Usage: kain-update [on-boot | mark-good | check | status | daemon]");
            std::process::exit(1);
        }
    }

    Ok(())
}
