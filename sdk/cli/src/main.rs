//! kain-sdk — KAIN_OS App SDK Command-Line Interface
//!
//! Commands:
//!   kain-sdk new <name>           — create new app project
//!   kain-sdk build                — build the current project into a .kaip
//!   kain-sdk sign --key <key.pem> — sign a .kaip with ed25519
//!   kain-sdk verify <app.kaip>    — verify a .kaip signature
//!   kain-sdk install <app.kaip>   — install a .kaip on the local device
//!   kain-sdk run <app.kaip>       — run a .kaip in the sandbox
//!   kain-sdk info <app.kaip>      — show manifest info
//!
//! .kaip format (ZIP archive):
//!   manifest.toml    — app metadata, capabilities, entry point
//!   main.qml         — primary QML source (or binary)
//!   assets/          — images, fonts, data
//!   SIGNATURE        — ed25519 signature over SHA-256 of archive contents

use anyhow::{bail, Context, Result};
use clap::{Parser, Subcommand};
use colored::Colorize;
use ed25519_dalek::{SigningKey, VerifyingKey, Signer, Verifier, Signature};
use indicatif::{ProgressBar, ProgressStyle};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs::{self, File};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::time::Duration;
use walkdir::WalkDir;
use zip::{write::FileOptions, ZipArchive, ZipWriter};

// ─── CLI Definition ───────────────────────────────────────────────────────────
#[derive(Parser)]
#[command(
    name = "kain-sdk",
    about = "KAIN_OS App SDK CLI",
    version = env!("CARGO_PKG_VERSION"),
    long_about = "Build, sign, install, and run KAIN_OS apps (.kaip packages)"
)]
struct Cli {
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Create a new KAIN app project
    New {
        /// App name
        name: String,
        /// Template: qml (default), flutter, cli
        #[arg(long, default_value = "qml")]
        template: String,
    },
    /// Build the current app project into a .kaip package
    Build {
        /// Output directory [default: ./dist]
        #[arg(short, long, default_value = "dist")]
        output: PathBuf,
    },
    /// Sign a .kaip package with an ed25519 private key
    Sign {
        /// Path to the .kaip file
        package: PathBuf,
        /// Path to the private signing key (PEM or raw bytes)
        #[arg(long)]
        key: PathBuf,
    },
    /// Verify a .kaip package signature
    Verify {
        /// Path to the .kaip file
        package: PathBuf,
        /// Path to the public key (hex string file)
        #[arg(long)]
        pubkey: Option<PathBuf>,
    },
    /// Install a .kaip package on the local device
    Install {
        /// Path to the .kaip file
        package: PathBuf,
        #[arg(long, default_value = "/data/apps")]
        apps_dir: PathBuf,
    },
    /// Run a .kaip package in the KAIN sandbox
    Run {
        /// Path to the .kaip file  
        package: PathBuf,
        #[arg(long)]
        profile: Option<String>,
    },
    /// Show manifest information for a .kaip package
    Info {
        /// Path to the .kaip file
        package: PathBuf,
    },
    /// Generate a new ed25519 signing keypair
    Keygen {
        /// Output prefix [generates <prefix>.sk and <prefix>.pk]
        #[arg(default_value = "kain-signing-key")]
        prefix: String,
    },
}

// ─── App Manifest (manifest.toml) ─────────────────────────────────────────────
#[derive(Debug, Serialize, Deserialize, Clone)]
struct AppManifest {
    /// Unique reverse-domain ID: com.example.myapp
    id: String,
    /// Display name
    name: String,
    /// Semantic version
    version: String,
    /// Minimum KAIN_OS version required
    min_kain_version: Option<String>,
    /// Author name or organization
    author: String,
    /// Short description (max 120 chars)
    description: Option<String>,
    /// Entry point (relative path within package)
    entry: String,
    /// App category
    category: Option<String>,
    /// Required capabilities (permissions)
    capabilities: Option<Vec<String>>,
    /// Target form factors
    targets: Option<Vec<String>>,
}

// ─── Command: new ─────────────────────────────────────────────────────────────
fn cmd_new(name: &str, template: &str) -> Result<()> {
    let dir = PathBuf::from(name);
    if dir.exists() {
        bail!("Directory '{}' already exists", name);
    }

    println!("{} Creating new KAIN app: {}", "→".blue(), name.bold());

    // Normalize app ID from name
    let app_id = format!("com.kain.{}", name.to_lowercase().replace(' ', "_"));

    fs::create_dir_all(&dir)?;
    fs::create_dir_all(dir.join("assets"))?;

    // manifest.toml
    let manifest = AppManifest {
        id: app_id.clone(),
        name: name.to_string(),
        version: "0.1.0".to_string(),
        min_kain_version: Some("0.1.0".to_string()),
        author: "Developer".to_string(),
        description: Some(format!("{} — a KAIN_OS app", name)),
        entry: "main.qml".to_string(),
        category: Some("utilities".to_string()),
        capabilities: Some(vec![]),
        targets: Some(vec!["desktop".to_string(), "phone".to_string(), "tablet".to_string()]),
    };
    let manifest_str = toml::to_string_pretty(&manifest)?;
    fs::write(dir.join("manifest.toml"), &manifest_str)?;

    // main.qml template
    let qml_template = match template {
        "qml" => format!(r#"// {name} — KAIN_OS App
// App ID: {app_id}
// Generated by kain-sdk

import QtQuick 2.15
import QtQuick.Controls 2.15

ApplicationWindow {{
    id: root
    visible: true
    title: "{name}"
    width: 480
    height: 700
    color: "#0D0D0F"

    Text {{
        anchors.centerIn: parent
        text: "Hello from {name}! 🚀"
        font.pixelSize: 24
        font.weight: Font.Bold
        color: "#4A90E2"
    }}
}}
"#),
        _ => bail!("Unknown template: {}. Available: qml", template),
    };
    fs::write(dir.join("main.qml"), qml_template)?;

    // .gitignore
    fs::write(dir.join(".gitignore"), "dist/\n*.kaip\n")?;

    println!("{} Project created at: {}/", "✓".green(), name);
    println!("  manifest.toml — edit app metadata and capabilities");
    println!("  main.qml      — your app's QML entry point");
    println!("  assets/       — put images, fonts, data here");
    println!("");
    println!("  Next: {} build", "kain-sdk".cyan());

    Ok(())
}

// ─── Command: build ───────────────────────────────────────────────────────────
fn cmd_build(output_dir: &Path) -> Result<PathBuf> {
    let manifest_path = PathBuf::from("manifest.toml");
    if !manifest_path.exists() {
        bail!("No manifest.toml found. Run 'kain-sdk new <name>' first.");
    }

    let manifest_str = fs::read_to_string(&manifest_path)?;
    let manifest: AppManifest = toml::from_str(&manifest_str)
        .context("Failed to parse manifest.toml")?;

    println!("{} Building {} v{}",
        "→".blue(), manifest.name.bold(), manifest.version);

    // Validate entry point exists
    if !Path::new(&manifest.entry).exists() {
        bail!("Entry point '{}' not found", manifest.entry);
    }

    fs::create_dir_all(output_dir)?;

    let kaip_name = format!("{}-{}.kaip", manifest.id, manifest.version);
    let kaip_path = output_dir.join(&kaip_name);

    let pb = ProgressBar::new_spinner();
    pb.set_style(ProgressStyle::default_spinner()
        .template("{spinner:.blue} {msg}")?);
    pb.enable_steady_tick(Duration::from_millis(80));

    let file = File::create(&kaip_path)?;
    let mut zip = ZipWriter::new(file);
    let options = FileOptions::default()
        .compression_method(zip::CompressionMethod::Deflated)
        .unix_permissions(0o644);

    // Add manifest
    pb.set_message("Adding manifest.toml...");
    zip.start_file("manifest.toml", options)?;
    zip.write_all(manifest_str.as_bytes())?;

    // Add all project files
    for entry in WalkDir::new(".").follow_links(true) {
        let entry = entry?;
        let path = entry.path();

        // Skip hidden files, dist/, and .kaip files
        let fname = path.file_name().and_then(|n| n.to_str()).unwrap_or("");
        if fname.starts_with('.') || path.starts_with("./dist") || fname.ends_with(".kaip") {
            continue;
        }

        if path.is_file() && path != Path::new("./manifest.toml") {
            let zip_path = path.strip_prefix(".")?.to_string_lossy().to_string();
            pb.set_message(format!("Adding {}...", zip_path));
            zip.start_file(&zip_path, options)?;
            let mut f = File::open(path)?;
            let mut buf = Vec::new();
            f.read_to_end(&mut buf)?;
            zip.write_all(&buf)?;
        }
    }

    zip.finish()?;
    pb.finish_with_message("Done");

    // Compute SHA-256 of the package for display
    let mut hasher = Sha256::new();
    let mut file = File::open(&kaip_path)?;
    let mut buf = Vec::new();
    file.read_to_end(&mut buf)?;
    hasher.update(&buf);
    let hash = hex::encode(hasher.finalize());

    println!("{} Built: {}", "✓".green(), kaip_path.display());
    println!("  SHA-256: {}", &hash[..16]);
    println!("  Size:    {} KB", buf.len() / 1024);
    println!("");
    println!("  Next: {} sign --key signing.sk {}", "kain-sdk".cyan(), kaip_path.display());

    Ok(kaip_path)
}

// ─── Command: keygen ──────────────────────────────────────────────────────────
fn cmd_keygen(prefix: &str) -> Result<()> {
    use rand::rngs::OsRng;

    println!("{} Generating ed25519 signing keypair...", "→".blue());

    let mut csprng = OsRng;
    let signing_key = SigningKey::generate(&mut csprng);
    let verifying_key = signing_key.verifying_key();

    let sk_path = format!("{}.sk", prefix);
    let pk_path = format!("{}.pk", prefix);

    // Write secret key (raw bytes, hex-encoded)
    let sk_hex = hex::encode(signing_key.to_bytes());
    fs::write(&sk_path, &sk_hex)?;

    // Write public key
    let pk_hex = hex::encode(verifying_key.to_bytes());
    fs::write(&pk_path, &pk_hex)?;

    println!("{} Keypair generated:", "✓".green());
    println!("  Private key: {}", sk_path);
    println!("  Public key:  {}", pk_path);
    println!("  {}", "⚠ Keep the private key secret!".yellow());

    Ok(())
}

// ─── Command: sign ────────────────────────────────────────────────────────────
fn cmd_sign(package: &Path, key_path: &Path) -> Result<()> {
    println!("{} Signing: {}", "→".blue(), package.display());

    // Load signing key (hex-encoded raw bytes)
    let sk_hex = fs::read_to_string(key_path)
        .with_context(|| format!("Reading key: {}", key_path.display()))?;
    let sk_bytes = hex::decode(sk_hex.trim())
        .context("Invalid hex in key file")?;
    let sk_arr: [u8; 32] = sk_bytes.try_into().map_err(|_| anyhow::anyhow!("Key must be 32 bytes"))?;
    let signing_key = SigningKey::from_bytes(&sk_arr);

    // Read the package and compute hash
    let mut package_bytes = Vec::new();
    File::open(package)?.read_to_end(&mut package_bytes)?;
    let mut hasher = Sha256::new();
    hasher.update(&package_bytes);
    let digest = hasher.finalize();

    // Sign
    let signature: Signature = signing_key.sign(&digest);
    let sig_hex = hex::encode(signature.to_bytes());

    // Append SIGNATURE file to the ZIP
    let tmp = package.with_extension("kaip.tmp");
    fs::copy(package, &tmp)?;

    let file = fs::OpenOptions::new().read(true).write(true).open(&tmp)?;
    let mut zip = ZipWriter::new_append(file)?;
    let options = FileOptions::default().unix_permissions(0o644);
    zip.start_file("SIGNATURE", options)?;
    zip.write_all(sig_hex.as_bytes())?;
    zip.write_all(b"\n")?;
    // Also write the public key for verification
    let pk_hex = hex::encode(signing_key.verifying_key().to_bytes());
    zip.write_all(format!("PUBKEY:{}\n", pk_hex).as_bytes())?;
    zip.finish()?;

    fs::rename(&tmp, package)?;

    println!("{} Signed: {}", "✓".green(), package.display());
    println!("  Signature: {}...", &sig_hex[..16]);
    Ok(())
}

// ─── Command: verify ─────────────────────────────────────────────────────────
fn cmd_verify(package: &Path, _pubkey_path: Option<&Path>) -> Result<()> {
    println!("{} Verifying: {}", "→".blue(), package.display());

    let file = File::open(package)?;
    let mut archive = ZipArchive::new(file)?;

    // Extract SIGNATURE file
    let (sig_hex, pubkey_hex) = {
        let mut sig_file = archive.by_name("SIGNATURE")
            .context("No SIGNATURE in package — not signed")?;
        let mut content = String::new();
        sig_file.read_to_string(&mut content)?;

        let mut sig_hex = String::new();
        let mut pk_hex = String::new();
        for line in content.lines() {
            if line.starts_with("PUBKEY:") {
                pk_hex = line.trim_start_matches("PUBKEY:").to_string();
            } else if !line.is_empty() {
                sig_hex = line.to_string();
            }
        }
        if sig_hex.is_empty() || pk_hex.is_empty() {
            bail!("Malformed SIGNATURE file");
        }
        (sig_hex, pk_hex)
    };

    // Reconstruct package without SIGNATURE to verify hash
    let mut package_without_sig = Vec::new();
    // Re-read raw package and hash contents except SIGNATURE
    let file = File::open(package)?;
    let mut archive2 = ZipArchive::new(file)?;
    let mut all_content = Vec::new();
    for i in 0..archive2.len() {
        let mut entry = archive2.by_index(i)?;
        if entry.name() == "SIGNATURE" { continue; }
        let mut buf = Vec::new();
        entry.read_to_end(&mut buf)?;
        all_content.extend_from_slice(&buf);
    }

    let mut hasher = Sha256::new();
    hasher.update(&all_content);
    let digest = hasher.finalize();

    // Verify signature
    let pk_bytes = hex::decode(&pubkey_hex)?;
    let pk_arr: [u8; 32] = pk_bytes.try_into().map_err(|_| anyhow::anyhow!("Pubkey must be 32 bytes"))?;
    let verifying_key = VerifyingKey::from_bytes(&pk_arr)?;

    let sig_bytes = hex::decode(&sig_hex)?;
    let sig_arr: [u8; 64] = sig_bytes.try_into().map_err(|_| anyhow::anyhow!("Signature must be 64 bytes"))?;
    let signature = Signature::from_bytes(&sig_arr);

    match verifying_key.verify(&digest, &signature) {
        Ok(_) => {
            println!("{} Signature valid!", "✓".green().bold());
            println!("  Pubkey: {}...", &pubkey_hex[..16]);
        }
        Err(e) => {
            println!("{} Signature INVALID: {}", "✗".red().bold(), e);
            bail!("Signature verification failed");
        }
    }

    Ok(())
}

// ─── Command: info ────────────────────────────────────────────────────────────
fn cmd_info(package: &Path) -> Result<()> {
    let file = File::open(package)?;
    let mut archive = ZipArchive::new(file)?;

    let mut manifest_content = String::new();
    archive.by_name("manifest.toml")?.read_to_string(&mut manifest_content)?;
    let manifest: AppManifest = toml::from_str(&manifest_content)?;

    println!("{}", "KAIN App Package Info".bold());
    println!("{}", "─".repeat(40));
    println!("  ID:          {}", manifest.id);
    println!("  Name:        {}", manifest.name.bold());
    println!("  Version:     {}", manifest.version);
    println!("  Author:      {}", manifest.author);
    println!("  Description: {}", manifest.description.as_deref().unwrap_or("—"));
    println!("  Entry:       {}", manifest.entry);
    println!("  Min KAIN:    {}", manifest.min_kain_version.as_deref().unwrap_or("any"));
    println!("  Targets:     {}", manifest.targets.as_ref().map(|t| t.join(", ")).unwrap_or("all".to_string()));
    println!("  Capabilities:");
    if let Some(caps) = &manifest.capabilities {
        if caps.is_empty() {
            println!("    (none — minimal sandbox)");
        } else {
            for cap in caps { println!("    • {}", cap); }
        }
    }

    // Check for signature
    let signed = archive.by_name("SIGNATURE").is_ok();
    println!("  Signed:      {}", if signed { "✓ Yes".green() } else { "✗ No".red() });

    Ok(())
}

// ─── Command: install ─────────────────────────────────────────────────────────
fn cmd_install(package: &Path, apps_dir: &Path) -> Result<()> {
    println!("{} Installing: {}", "→".blue(), package.display());

    let file = File::open(package)?;
    let mut archive = ZipArchive::new(file)?;

    // Read manifest to get app ID
    let mut manifest_content = String::new();
    archive.by_name("manifest.toml")?.read_to_string(&mut manifest_content)?;
    let manifest: AppManifest = toml::from_str(&manifest_content)?;

    let app_dir = apps_dir.join(&manifest.id);
    if app_dir.exists() {
        println!("  Removing existing installation...");
        fs::remove_dir_all(&app_dir)?;
    }
    fs::create_dir_all(&app_dir)?;

    let pb = ProgressBar::new(archive.len() as u64);
    pb.set_style(ProgressStyle::default_bar()
        .template("{bar:40.cyan/blue} {pos}/{len} files")?);

    let file = File::open(package)?;
    let mut archive = ZipArchive::new(file)?;

    for i in 0..archive.len() {
        let mut entry = archive.by_index(i)?;
        if entry.name() == "SIGNATURE" { pb.inc(1); continue; }

        let outpath = app_dir.join(entry.name());
        if entry.is_dir() {
            fs::create_dir_all(&outpath)?;
        } else {
            if let Some(parent) = outpath.parent() {
                fs::create_dir_all(parent)?;
            }
            let mut outfile = File::create(&outpath)?;
            let mut buf = Vec::new();
            entry.read_to_end(&mut buf)?;
            outfile.write_all(&buf)?;
        }
        pb.inc(1);
    }
    pb.finish_with_message("Done");

    println!("{} Installed {} v{} to {}", "✓".green(),
        manifest.name, manifest.version, app_dir.display());

    Ok(())
}

// ─── Command: run ─────────────────────────────────────────────────────────────
fn cmd_run(package: &Path, profile: Option<&str>) -> Result<()> {
    // Install to temp dir, then launch via kain-sandbox
    let tmp_dir = PathBuf::from("/tmp").join(format!("kain-run-{}", std::process::id()));
    cmd_install(package, &tmp_dir)?;

    let file = File::open(package)?;
    let mut archive = ZipArchive::new(file)?;
    let mut manifest_content = String::new();
    archive.by_name("manifest.toml")?.read_to_string(&mut manifest_content)?;
    let manifest: AppManifest = toml::from_str(&manifest_content)?;

    let app_dir = tmp_dir.join(&manifest.id);
    let entry = app_dir.join(&manifest.entry);

    // Build sandbox command
    let has_network = manifest.capabilities.as_ref()
        .map(|caps| caps.contains(&"network".to_string()))
        .unwrap_or(false);

    let mut cmd = std::process::Command::new("kain-sandbox");
    cmd.arg("--app-id").arg(&manifest.id);
    if !has_network { cmd.arg("--no-network"); }
    cmd.arg("--gpu");
    cmd.arg("--");
    cmd.arg("qml");    // Qt QML interpreter
    cmd.arg(&entry);

    if let Some(p) = profile {
        cmd.env("KAIN_PROFILE", p);
    }
    cmd.env("WAYLAND_DISPLAY", std::env::var("WAYLAND_DISPLAY").unwrap_or("wayland-0".to_string()));
    cmd.env("XDG_RUNTIME_DIR", "/run/user/1000");

    println!("{} Running: {} (sandbox: {:?})", "→".blue(), manifest.name, cmd);

    let status = cmd.status()
        .context("Failed to launch kain-sandbox — is it installed?")?;

    if !status.success() {
        bail!("App exited with status: {}", status);
    }

    // Cleanup
    fs::remove_dir_all(&tmp_dir).ok();
    Ok(())
}

// ─── main ─────────────────────────────────────────────────────────────────────
fn main() {
    let cli = Cli::parse();

    let result = match &cli.command {
        Commands::New { name, template } => cmd_new(name, template),
        Commands::Build { output } => cmd_build(output).map(|_| ()),
        Commands::Sign { package, key } => cmd_sign(package, key),
        Commands::Verify { package, pubkey } => cmd_verify(package, pubkey.as_deref()),
        Commands::Install { package, apps_dir } => cmd_install(package, apps_dir),
        Commands::Run { package, profile } => cmd_run(package, profile.as_deref()),
        Commands::Info { package } => cmd_info(package),
        Commands::Keygen { prefix } => cmd_keygen(prefix),
    };

    if let Err(e) = result {
        eprintln!("{} {}", "Error:".red().bold(), e);
        std::process::exit(1);
    }
}
