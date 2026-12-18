//! kain-init — KAIN_OS Init Daemon (PID 1)
//!
//! Responsibilities:
//!  1. Mount essential filesystems (proc, sys, devtmpfs, tmpfs)
//!  2. Set system hostname
//!  3. Read service units from /etc/kain/services/*.toml
//!  4. Start services in dependency order
//!  5. Reap zombie processes (PID 1 responsibility)
//!  6. Handle signals: SIGCHLD (reap), SIGTERM (shutdown), SIGINT (reboot)
//!
//! Service unit format (TOML):
//!   name = "kain-compositor"
//!   description = "KAIN_OS Wayland compositor"
//!   exec = "/usr/bin/kain-compositor"
//!   args = ["--profile=desktop"]
//!   after = ["dbus", "udev"]
//!   restart = "always"   # always | on-failure | never
//!   user = "kain"
//!   env = { WAYLAND_DISPLAY = "wayland-0", XDG_RUNTIME_DIR = "/run/user/1000" }

use anyhow::{Context, Result};
use log::{error, info, warn};
use nix::sys::signal::{Signal, SigAction, SigHandler, SaFlags, SigSet, sigaction};
use nix::sys::wait::{waitpid, WaitStatus, WaitPidFlag};
use nix::unistd::{fork, execvpe, ForkResult, Pid, sethostname, getpid, setsid};
use serde::Deserialize;
use std::collections::HashMap;
use std::ffi::CString;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU8, Ordering};
use std::time::{Duration, Instant};
use std::{fs, thread};

const SHUTDOWN_NONE: u8 = 0;
const SHUTDOWN_POWEROFF: u8 = 1;
const SHUTDOWN_REBOOT: u8 = 2;

static SHUTDOWN_MODE: AtomicU8 = AtomicU8::new(SHUTDOWN_NONE);

extern "C" fn handle_term_signal(sig: nix::libc::c_int) {
    let mode = if sig == nix::libc::SIGINT {
        SHUTDOWN_REBOOT
    } else {
        SHUTDOWN_POWEROFF
    };
    SHUTDOWN_MODE.store(mode, Ordering::SeqCst);
}

fn splash_arg_for_shutdown_mode(mode: u8) -> &'static str {
    if mode == SHUTDOWN_REBOOT {
        "--restart"
    } else {
        "--shutdown"
    }
}

fn write_file_atomic(path: &Path, content: &str) -> std::io::Result<()> {
    let parent = path.parent().unwrap_or_else(|| Path::new("/run"));
    let fname = path.file_name().and_then(|s| s.to_str()).unwrap_or("state");
    let tmp_path = parent.join(format!(".{}.tmp.{}", fname, std::process::id()));
    fs::write(&tmp_path, content)?;
    fs::rename(&tmp_path, path)
}

fn write_boot_stage_to(stage_path: &Path, status_path: Option<&Path>, stage: &str) {
    let _ = write_file_atomic(stage_path, &format!("{}\n", stage));
    if let Some(sp) = status_path {
        let status_line = match stage {
            "1" => "15 Initializing monitor\n",
            "2" => "40 Securing system\n",
            "3" => "65 Starting services\n",
            "4" => "90 Loading apps\n",
            "fade" => "100 Ready\n",
            _ => "50 Booting\n",
        };
        let _ = write_file_atomic(sp, status_line);
    }
}

fn emit_boot_stage(stage: &str) {
    write_boot_stage_to(
        Path::new("/run/kain-boot-stage"),
        Some(Path::new("/run/kain-boot-status")),
        stage,
    );
}

fn is_compositor_stage_service(unit: &ServiceUnit) -> bool {
    if unit.name == "kain-compositor" {
        return true;
    }
    unit.after
        .as_ref()
        .map(|deps| deps.iter().any(|d| d == "kain-compositor"))
        .unwrap_or(false)
}

fn wait_for_splash_release(splash_child: &mut Option<std::process::Child>, timeout: Duration) {
    let Some(mut child) = splash_child.take() else {
        return;
    };
    let start = Instant::now();
    loop {
        match child.try_wait() {
            Ok(Some(status)) => {
                info!("[INIT] kain-splash exited cleanly ({}) — DRM/fb released", status);
                return;
            }
            Ok(None) => {
                if start.elapsed() >= timeout {
                    warn!("[INIT] kain-splash timeout awaiting fade exit; sending SIGTERM");
                    let _ = child.kill();
                    let _ = child.wait();
                    return;
                }
                thread::sleep(Duration::from_millis(20));
            }
            Err(e) => {
                warn!("[INIT] Failed waiting on kain-splash: {}", e);
                return;
            }
        }
    }
}

// ─── Service unit definition ──────────────────────────────────────────────────
#[derive(Debug, Deserialize, Clone)]
#[allow(dead_code)]
struct ServiceUnit {
    name:        String,
    description: Option<String>,
    exec:        String,
    args:        Option<Vec<String>>,
    after:       Option<Vec<String>>,
    restart:     Option<String>,
    user:        Option<String>,
    env:         Option<HashMap<String, String>>,
}

// ─── Service state ────────────────────────────────────────────────────────────
#[derive(Debug, Clone, PartialEq)]
#[allow(dead_code)]
enum ServiceState {
    Pending,
    Starting,
    Running(Pid),
    Stopped,
    Failed,
}

struct Service {
    unit:    ServiceUnit,
    state:   ServiceState,
    restarts: u32,
    started_at: Option<Instant>,
}

impl Service {
    fn new(unit: ServiceUnit) -> Self {
        Service {
            unit,
            state: ServiceState::Pending,
            restarts: 0,
            started_at: None,
        }
    }
}

// ─── Mount essential filesystems ──────────────────────────────────────────────
fn mount_essential_filesystems() -> Result<()> {
    use nix::mount::{mount, MsFlags};

    let mounts: &[(&str, &str, &str, MsFlags)] = &[
        ("proc",    "/proc",    "proc",    MsFlags::MS_NOEXEC | MsFlags::MS_NOSUID | MsFlags::MS_NODEV),
        ("sysfs",   "/sys",     "sysfs",   MsFlags::MS_NOEXEC | MsFlags::MS_NOSUID | MsFlags::MS_NODEV),
        ("devtmpfs","/dev",     "devtmpfs",MsFlags::MS_NOSUID | MsFlags::MS_STRICTATIME),
        ("tmpfs",   "/run",     "tmpfs",   MsFlags::MS_NOEXEC | MsFlags::MS_NOSUID | MsFlags::MS_NODEV),
        ("tmpfs",   "/tmp",     "tmpfs",   MsFlags::MS_NOSUID | MsFlags::MS_NODEV),
    ];

    for (src, dst, fs, flags) in mounts {
        // Create mountpoint if missing
        fs::create_dir_all(dst).ok();
        match mount(Some(*src), *dst, Some(*fs), *flags, None::<&str>) {
            Ok(_) => info!("[INIT] Mounted {} on {}", src, dst),
            Err(e) => warn!("[INIT] Mount {} on {}: {} (may already be mounted)", src, dst, e),
        }
    }

    // Create /dev/pts for TTY support
    fs::create_dir_all("/dev/pts").ok();
    mount(
        Some("devpts"),
        "/dev/pts",
        Some("devpts"),
        MsFlags::MS_NOSUID | MsFlags::MS_NOEXEC,
        Some("gid=5,mode=0620"),
    )
    .ok(); // non-fatal

    // Mount /dev/shm for POSIX shared memory and portal/IPC tooling
    fs::create_dir_all("/dev/shm").ok();
    mount(
        Some("tmpfs"),
        "/dev/shm",
        Some("tmpfs"),
        MsFlags::MS_NOSUID | MsFlags::MS_NODEV,
        None::<&str>,
    )
    .ok();

    // Mount cgroup v2 unified hierarchy for per-app CPU/IO energy accounting and sandboxing
    fs::create_dir_all("/sys/fs/cgroup").ok();
    match mount(
        Some("cgroup2"),
        "/sys/fs/cgroup",
        Some("cgroup2"),
        MsFlags::MS_NOSUID | MsFlags::MS_NODEV | MsFlags::MS_NOEXEC,
        None::<&str>,
    ) {
        Ok(_) => info!("[INIT] Mounted cgroup2 on /sys/fs/cgroup"),
        Err(e) => warn!("[INIT] Mount cgroup2 on /sys/fs/cgroup: {}", e),
    }

    // Mount Android BinderFS for Waydroid/ART runtime containers
    fs::create_dir_all("/dev/binderfs").ok();
    match mount(
        Some("binder"),
        "/dev/binderfs",
        Some("binder"),
        MsFlags::MS_NOSUID | MsFlags::MS_NOEXEC,
        None::<&str>,
    ) {
        Ok(_) => info!("[INIT] Mounted binderfs on /dev/binderfs"),
        Err(e) => warn!("[INIT] Mount binderfs on /dev/binderfs: {} (optional)", e),
    }

    // Mount securityfs for Landlock/AppArmor runtime inspection
    fs::create_dir_all("/sys/kernel/security").ok();
    mount(
        Some("securityfs"),
        "/sys/kernel/security",
        Some("securityfs"),
        MsFlags::MS_NOSUID | MsFlags::MS_NODEV | MsFlags::MS_NOEXEC,
        None::<&str>,
    )
    .ok();

    // Create essential /dev nodes if not auto-created
    for node in &["/dev/null", "/dev/zero", "/dev/random", "/dev/urandom"] {
        if !Path::new(node).exists() {
            warn!("[INIT] {} missing — udev should create it", node);
        }
    }

    Ok(())
}

// ─── Set hostname ─────────────────────────────────────────────────────────────
fn set_hostname() {
    let hostname = fs::read_to_string("/etc/hostname")
        .unwrap_or_else(|_| "kain-os".to_string())
        .trim()
        .to_string();

    match sethostname(&hostname) {
        Ok(_)  => info!("[INIT] Hostname: {}", hostname),
        Err(e) => warn!("[INIT] sethostname: {}", e),
    }
}

// ─── Load service units ───────────────────────────────────────────────────────
fn load_service_units(services_dir: &Path) -> Result<Vec<ServiceUnit>> {
    let mut units = Vec::new();

    if !services_dir.exists() {
        warn!("[INIT] Services directory not found: {}", services_dir.display());
        return Ok(units);
    }

    for entry in fs::read_dir(services_dir)
        .with_context(|| format!("reading {}", services_dir.display()))?
    {
        let entry = entry?;
        let path = entry.path();

        if path.extension().and_then(|e| e.to_str()) != Some("toml") {
            continue;
        }

        let content = fs::read_to_string(&path)
            .with_context(|| format!("reading {}", path.display()))?;

        match toml::from_str::<ServiceUnit>(&content) {
            Ok(unit) => {
                info!("[INIT] Loaded service: {} ({})",
                    unit.name, unit.description.as_deref().unwrap_or(""));
                units.push(unit);
            }
            Err(e) => {
                error!("[INIT] Failed to parse {}: {}", path.display(), e);
            }
        }
    }

    Ok(units)
}

// ─── Start a service ─────────────────────────────────────────────────────────
fn start_service(service: &mut Service) -> Result<()> {
    let unit = &service.unit;
    info!("[INIT] Starting: {}", unit.name);

    let exec_path = CString::new(unit.exec.clone())?;

    let mut argv: Vec<CString> = vec![exec_path.clone()];
    if let Some(ref args) = unit.args {
        for arg in args {
            argv.push(CString::new(arg.as_str())?);
        }
    }

    // Build environment
    let mut env_vec: Vec<CString> = std::env::vars()
        .map(|(k, v)| CString::new(format!("{}={}", k, v)).unwrap())
        .collect();

    if let Some(ref env_map) = unit.env {
        for (k, v) in env_map {
            env_vec.push(CString::new(format!("{}={}", k, v))?);
        }
    }

    match unsafe { fork()? } {
        ForkResult::Parent { child } => {
            info!("[INIT] Service {} started with PID {}", unit.name, child);
            service.state = ServiceState::Running(child);
            service.started_at = Some(Instant::now());
        }
        ForkResult::Child => {
            setsid().ok();
            // In child: execute the service binary
            let err = execvpe(&exec_path, &argv, &env_vec);
            eprintln!("[INIT] execvpe {} failed: {:?}", unit.exec, err);
            std::process::exit(127);
        }
    }

    Ok(())
}

// ─── Reap zombie children ─────────────────────────────────────────────────────
fn reap_children(services: &mut Vec<Service>) {
    loop {
        match waitpid(None, Some(WaitPidFlag::WNOHANG)) {
            Ok(WaitStatus::Exited(pid, code)) => {
                info!("[INIT] Child {} exited with code {}", pid, code);
                handle_child_exit(services, pid, code != 0);
            }
            Ok(WaitStatus::Signaled(pid, sig, _)) => {
                warn!("[INIT] Child {} killed by signal {:?}", pid, sig);
                handle_child_exit(services, pid, true);
            }
            Ok(WaitStatus::StillAlive) => break,
            Err(nix::errno::Errno::ECHILD) => break,
            Err(e) => {
                warn!("[INIT] waitpid error: {}", e);
                break;
            }
            _ => {}
        }
    }
}

fn handle_child_exit(services: &mut Vec<Service>, pid: Pid, failed: bool) {
    for svc in services.iter_mut() {
        if svc.state == ServiceState::Running(pid) {
            svc.state = if failed {
                ServiceState::Failed
            } else {
                ServiceState::Stopped
            };

            let restart_policy = svc.unit.restart.as_deref().unwrap_or("never");
            let should_restart = match restart_policy {
                "always"     => true,
                "on-failure" => failed,
                _            => false,
            };

            if should_restart && svc.restarts < 5 {
                svc.restarts += 1;
                info!("[INIT] Restarting {} (attempt {})", svc.unit.name, svc.restarts);
                // Restart will happen in the next main loop iteration
                svc.state = ServiceState::Pending;
            } else if should_restart {
                error!("[INIT] Service {} failed {} times — giving up", svc.unit.name, svc.restarts);
            }
            break;
        }
    }
}

// ─── Graceful shutdown / reboot ───────────────────────────────────────────────
fn shutdown(services: &mut Vec<Service>, mode: u8) {
    let is_reboot = mode == SHUTDOWN_REBOOT;
    let splash_flag = splash_arg_for_shutdown_mode(mode);
    info!(
        "[INIT] Initiating {} (splash {})...",
        if is_reboot { "reboot" } else { "poweroff" },
        splash_flag
    );

    if Path::new("/usr/bin/kain-splash").exists() {
        let _ = std::process::Command::new("/usr/bin/kain-splash")
            .arg(splash_flag)
            .status();
    }

    // Send SIGTERM to all running services
    for svc in services.iter_mut() {
        if let ServiceState::Running(pid) = svc.state {
            info!("[INIT] Sending SIGTERM to {} ({})", svc.unit.name, pid);
            nix::sys::signal::kill(pid, Signal::SIGTERM).ok();
        }
    }

    // Wait up to 5s for graceful exit, polling reap_children so fast exit finishes immediately
    let deadline = Instant::now() + Duration::from_secs(5);
    while Instant::now() < deadline {
        reap_children(services);
        let any_running = services
            .iter()
            .any(|s| matches!(s.state, ServiceState::Running(_)));
        if !any_running {
            break;
        }
        thread::sleep(Duration::from_millis(50));
    }

    for svc in services.iter_mut() {
        if let ServiceState::Running(pid) = svc.state {
            warn!("[INIT] Sending SIGKILL to {} ({})", svc.unit.name, pid);
            nix::sys::signal::kill(pid, Signal::SIGKILL).ok();
        }
    }
    reap_children(services);

    info!(
        "[INIT] {} complete",
        if is_reboot { "Reboot" } else { "Shutdown" }
    );
}

// ─── main ─────────────────────────────────────────────────────────────────────
fn main() -> Result<()> {
    // Init logging (goes to console/kmsg)
    env_logger::Builder::from_default_env()
        .filter_level(log::LevelFilter::Info)
        .format_timestamp_millis()
        .init();

    let my_pid = getpid();
    info!("==============================================");
    info!("  KAIN_OS Init Daemon v{}", env!("CARGO_PKG_VERSION"));
    info!("  PID: {}", my_pid);
    info!("==============================================");

    if my_pid.as_raw() != 1 {
        warn!("[INIT] Not running as PID 1 (PID={}). Some features disabled.", my_pid);
    }

    // Install SIGTERM / SIGINT handlers for graceful shutdown
    let term_action = SigAction::new(
        SigHandler::Handler(handle_term_signal),
        SaFlags::SA_RESTART,
        SigSet::empty(),
    );
    unsafe {
        sigaction(Signal::SIGTERM, &term_action).ok();
        sigaction(Signal::SIGINT, &term_action).ok();
    }

    // ── Phase 1: Mount filesystems ──
    if std::env::var_os("PATH").is_none() {
        std::env::set_var("PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin");
    }
    mount_essential_filesystems()?;
    set_hostname();

    // Ensure /dev/pts, /dev/shm, /sys/fs/cgroup, /sys/kernel/security, /run/user/1000 exist
    fs::create_dir_all("/dev/shm").ok();
    fs::create_dir_all("/sys/fs/cgroup").ok();
    nix::mount::mount(None::<&str>, "/sys/fs/cgroup", Some("cgroup2"), nix::mount::MsFlags::empty(), None::<&str>).ok();
    fs::create_dir_all("/sys/kernel/security").ok();
    nix::mount::mount(None::<&str>, "/sys/kernel/security", Some("securityfs"), nix::mount::MsFlags::empty(), None::<&str>).ok();
    fs::create_dir_all("/run/user/1000").ok();
    fs::create_dir_all("/run/dbus").ok();
    fs::create_dir_all("/var/lib/dbus").ok();
    fs::create_dir_all("/var/lib/iwd").ok();
    fs::create_dir_all("/tmp/dbus").ok();
    fs::create_dir_all("/tmp/iwd/hotspot").ok();

    // Ensure D-Bus machine-id exists on live/clean rootfs
    if Path::new("/usr/bin/dbus-uuidgen").exists() {
        let _ = std::process::Command::new("/usr/bin/dbus-uuidgen").arg("--ensure").status();
    }

    emit_boot_stage("1");
    let mut splash_child: Option<std::process::Child> = if Path::new("/usr/bin/kain-splash").exists() {
        match std::process::Command::new("/usr/bin/kain-splash")
            .arg("--watch")
            .spawn()
        {
            Ok(ch) => {
                info!("[INIT] Spawned kain-splash --watch asynchronously (PID {})", ch.id());
                Some(ch)
            }
            Err(e) => {
                warn!("[INIT] Failed to spawn kain-splash --watch: {}", e);
                None
            }
        }
    } else {
        None
    };

    // Bring up eudev if installed so DRM/libinput nodes get udev tags before compositor starts
    if Path::new("/sbin/udevd").exists() {
        let _ = std::process::Command::new("/sbin/udevd").arg("--daemon").status();
        if Path::new("/bin/udevadm").exists() {
            let _ = std::process::Command::new("/bin/udevadm").args(["trigger", "--type=subsystems", "--action=add"]).status();
            let _ = std::process::Command::new("/bin/udevadm").args(["trigger", "--type=devices", "--action=add"]).status();
            let _ = std::process::Command::new("/bin/udevadm").args(["settle", "--timeout=5"]).status();
        }
        info!("[INIT] udevd initialized");
    }
    emit_boot_stage("2");

    // ── Phase 2: Load service units ──
    let services_dir = PathBuf::from("/etc/kain/services");
    let units = load_service_units(&services_dir)?;

    if units.is_empty() {
        warn!("[INIT] No service units found in {}. Starting emergency shell.", services_dir.display());
        // Fallback: launch /bin/sh
        let sh = CString::new("/bin/sh")?;
        let env: Vec<CString> = std::env::vars()
            .map(|(k, v)| CString::new(format!("{}={}", k, v)).unwrap())
            .collect();
        if let ForkResult::Child = unsafe { fork()? } {
            execvpe(&sh, &[sh.clone()], &env).ok();
            std::process::exit(1);
        }
    }

    let mut services: Vec<Service> = units.into_iter().map(Service::new).collect();

    // ── Phase 3: Start non-compositor services first while splash animates ──
    emit_boot_stage("3");
    let start_wave = |services: &mut Vec<Service>, include_compositor: bool| {
        let mut all_started = false;
        let mut iterations = 0;
        while !all_started && iterations < 10 {
            all_started = true;
            let running_names: Vec<String> = services
                .iter()
                .filter(|s| matches!(s.state, ServiceState::Running(_)))
                .map(|s| s.unit.name.clone())
                .collect();

            for i in 0..services.len() {
                if services[i].state != ServiceState::Pending {
                    continue;
                }
                if !include_compositor && is_compositor_stage_service(&services[i].unit) {
                    continue;
                }
                all_started = false;

                // Check dependencies: satisfy if Running OR if target unit is absent/Failed after retry wait
                let deps_met = services[i]
                    .unit
                    .after
                    .as_ref()
                    .map(|deps| {
                        deps.iter().all(|dep| {
                            running_names.contains(dep)
                                || !services.iter().any(|s| &s.unit.name == dep)
                                || (iterations >= 4
                                    && services
                                        .iter()
                                        .any(|s| &s.unit.name == dep && s.state == ServiceState::Failed))
                        })
                    })
                    .unwrap_or(true);

                if deps_met {
                    let mut svc = services[i].clone();
                    if let Err(e) = start_service(&mut svc) {
                        error!("[INIT] Failed to start {}: {}", svc.unit.name, e);
                        svc.state = ServiceState::Failed;
                    }
                    services[i] = svc;
                }
            }

            if !all_started {
                thread::sleep(Duration::from_millis(100));
                iterations += 1;
            }
        }
    };

    start_wave(&mut services, false);

    // Signal fade & await clean DRM/fb release before starting kain-compositor
    emit_boot_stage("4");
    emit_boot_stage("fade");
    wait_for_splash_release(&mut splash_child, Duration::from_millis(1500));

    // Wave 2: Start kain-compositor and shell/notifications with DRM master free
    start_wave(&mut services, true);
    info!("[INIT] All services started. Entering main loop.");

    // ── Phase 4: Main event loop ──
    loop {
        let mode = SHUTDOWN_MODE.load(Ordering::Relaxed);
        if mode != SHUTDOWN_NONE {
            shutdown(&mut services, mode);
            break;
        }

        // Reap any zombie children
        reap_children(&mut services);

        // Restart any services that need restarting
        for i in 0..services.len() {
            if services[i].state == ServiceState::Pending {
                let mut svc = services[i].clone();
                if let Err(e) = start_service(&mut svc) {
                    error!("[INIT] Restart failed for {}: {}", svc.unit.name, e);
                    svc.state = ServiceState::Failed;
                }
                services[i] = svc;
            }
        }

        thread::sleep(Duration::from_millis(50));
    }

    info!("[INIT] Exiting.");
    Ok(())
}

// ─── Clone impl for Service ───────────────────────────────────────────────────
impl Clone for Service {
    fn clone(&self) -> Self {
        Service {
            unit: self.unit.clone(),
            state: self.state.clone(),
            restarts: self.restarts,
            started_at: self.started_at,
        }
    }
}

impl PartialEq for Service {
    fn eq(&self, other: &Self) -> bool {
        self.unit.name == other.unit.name
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_atomic_boot_stage_write() {
        let dir = std::env::temp_dir().join(format!("kain_init_test_{}", std::process::id()));
        fs::create_dir_all(&dir).unwrap();
        let stage_p = dir.join("kain-boot-stage");
        let status_p = dir.join("kain-boot-status");

        for st in ["1", "2", "3", "4", "fade"] {
            write_boot_stage_to(&stage_p, Some(&status_p), st);
            assert_eq!(fs::read_to_string(&stage_p).unwrap(), format!("{}\n", st));
            assert!(!fs::read_to_string(&status_p).unwrap().trim().is_empty());
        }
        let entries: Vec<_> = fs::read_dir(&dir)
            .unwrap()
            .filter_map(|e| e.ok())
            .map(|e| e.file_name().to_string_lossy().to_string())
            .collect();
        assert_eq!(entries.len(), 2, "unexpected leftover temp files: {:?}", entries);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn test_sigterm_vs_sigint_splash_modes() {
        SHUTDOWN_MODE.store(SHUTDOWN_NONE, Ordering::SeqCst);
        handle_term_signal(nix::libc::SIGTERM);
        let m_term = SHUTDOWN_MODE.load(Ordering::SeqCst);
        assert_eq!(m_term, SHUTDOWN_POWEROFF);
        assert_eq!(splash_arg_for_shutdown_mode(m_term), "--shutdown");

        handle_term_signal(nix::libc::SIGINT);
        let m_int = SHUTDOWN_MODE.load(Ordering::SeqCst);
        assert_eq!(m_int, SHUTDOWN_REBOOT);
        assert_eq!(splash_arg_for_shutdown_mode(m_int), "--restart");
        SHUTDOWN_MODE.store(SHUTDOWN_NONE, Ordering::SeqCst);
    }

    #[test]
    fn test_compositor_wave_classification() {
        let comp = ServiceUnit {
            name: "kain-compositor".into(),
            description: None,
            exec: "/usr/bin/kain-compositor".into(),
            args: None,
            after: Some(vec!["kain-power".into()]),
            restart: None,
            user: None,
            env: None,
        };
        let shell = ServiceUnit {
            name: "kain-shell".into(),
            description: None,
            exec: "/usr/bin/kain-shell".into(),
            args: None,
            after: Some(vec!["kain-compositor".into()]),
            restart: None,
            user: None,
            env: None,
        };
        let net = ServiceUnit {
            name: "kain-network".into(),
            description: None,
            exec: "/usr/bin/kain-network".into(),
            args: None,
            after: None,
            restart: None,
            user: None,
            env: None,
        };
        assert!(is_compositor_stage_service(&comp));
        assert!(is_compositor_stage_service(&shell));
        assert!(!is_compositor_stage_service(&net));
    }

    #[test]
    fn test_wait_for_splash_release_non_blocking_after_exit() {
        let child = std::process::Command::new("/bin/true").spawn().unwrap();
        let mut opt = Some(child);
        let t0 = Instant::now();
        wait_for_splash_release(&mut opt, Duration::from_millis(500));
        assert!(opt.is_none());
        assert!(t0.elapsed() < Duration::from_millis(300));
    }
}
