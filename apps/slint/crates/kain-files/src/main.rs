//! kain-files — Unified KAIN Files & KAIN Notes application.
//! Embeds kain-files-core loopback HTTP/WS server + single responsive SPA,
//! rendered in GTK3 + WebKitGTK 2.44.2 on Buildroot targets (cfg(has_webkitgtk))
//! with --server-only (Playwright), --chooser (kain-portal), and Slint fallback.

mod server;

use kain_files_core::security::generate_token_hex;
use kain_files_core::types::{FilesConfig, ListQuery};
use kain_files_core::KainFilesCore;
use kain_theme::{init_slint_backend, is_touch_profile_width, kain_store_dir, read_theme_dark, LayoutBox};
use server::{start_loopback_server, BootOptions};
use slint::{ComponentHandle, LogicalSize, ModelRc, SharedString, VecModel};
#[cfg(all(target_os = "linux", has_webkitgtk))]
use std::ffi::CString;
use std::fs;
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::sync::Arc;
use std::time::Duration;

slint::include_modules!();

#[cfg(all(target_os = "linux", has_webkitgtk))]
extern "C" {
    fn kain_files_run_webkit_window(
        url: *const std::os::raw::c_char,
        title: *const std::os::raw::c_char,
        app_id: *const std::os::raw::c_char,
        start_dir: *const std::os::raw::c_char,
        entries_count: std::os::raw::c_int,
        is_chooser: std::os::raw::c_int,
    ) -> std::os::raw::c_int;
}

struct CliArgs {
    server_only: bool,
    print_url: bool,
    port: u16,
    root: Option<PathBuf>,
    token_file: Option<PathBuf>,
    chooser: bool,
    chooser_multiple: bool,
    chooser_save: bool,
    chooser_title: String,
    chooser_accept: Vec<String>,
    start_dir: Option<PathBuf>,
    notes_mode: bool,
}

fn parse_args() -> CliArgs {
    let argv0 = std::env::args().next().unwrap_or_default();
    let base0 = Path::new(&argv0)
        .file_name()
        .and_then(|s| s.to_str())
        .unwrap_or("kain-files");
    let mut notes_mode = base0.contains("kain-notes") || base0 == "notes";

    let mut cli = CliArgs {
        server_only: false,
        print_url: false,
        port: 0,
        root: None,
        token_file: None,
        chooser: false,
        chooser_multiple: false,
        chooser_save: false,
        chooser_title: "Choose File — KAIN Files".into(),
        chooser_accept: Vec::new(),
        start_dir: None,
        notes_mode,
    };

    for arg in std::env::args().skip(1) {
        if arg == "--server-only" {
            cli.server_only = true;
        } else if arg == "--print-url" {
            cli.print_url = true;
        } else if let Some(v) = arg.strip_prefix("--port=") {
            cli.port = v.parse().unwrap_or(0);
        } else if let Some(v) = arg.strip_prefix("--root=") {
            cli.root = Some(PathBuf::from(v));
        } else if let Some(v) = arg.strip_prefix("--token-file=") {
            cli.token_file = Some(PathBuf::from(v));
        } else if arg == "--chooser" {
            cli.chooser = true;
        } else if arg == "--multiple" {
            cli.chooser_multiple = true;
        } else if arg == "--save" {
            cli.chooser_save = true;
        } else if let Some(v) = arg.strip_prefix("--title=") {
            cli.chooser_title = v.to_string();
        } else if let Some(v) = arg.strip_prefix("--start-dir=") {
            cli.start_dir = Some(PathBuf::from(v));
        } else if let Some(v) = arg.strip_prefix("--accept=") {
            cli.chooser_accept = v
                .split(',')
                .map(|s| s.trim().to_string())
                .filter(|s| !s.is_empty())
                .collect();
        } else if arg == "--notes" || arg == "--app=kain-notes" {
            notes_mode = true;
            cli.notes_mode = true;
        } else if !arg.starts_with("--") && cli.start_dir.is_none() {
            let p = PathBuf::from(&arg);
            if p.is_dir() {
                cli.start_dir = Some(p);
            }
        }
    }

    cli.notes_mode = notes_mode;
    cli
}

fn default_notes_dir(root: &Path, data_dir: &Path) -> PathBuf {
    if root.join("notes").is_dir() {
        return root.join("notes");
    }
    if let Ok(home) = std::env::var("HOME") {
        if !home.is_empty() {
            let hn = PathBuf::from(home).join("Notes");
            if hn.is_dir() {
                return hn;
            }
        }
    }
    data_dir.join("notes")
}

fn resolve_data_dir(root: &Path, server_only: bool) -> PathBuf {
    if server_only {
        let d = std::env::temp_dir().join(format!("kain-files-data-{}", std::process::id()));
        let _ = fs::create_dir_all(&d);
        return d;
    }
    let _ = root;
    kain_store_dir("files").0
}

fn fallback_slint_run(start_dir: &Path, app_id: &'static str) {
    init_slint_backend();
    let ui = KainFilesApp::new().expect("create KainFilesApp");

    let load_dir = |app: &KainFilesApp, path: &Path| -> Vec<PathBuf> {
        let mut items: Vec<(bool, String, u64, PathBuf)> = Vec::new();
        if let Ok(rd) = fs::read_dir(path) {
            for ent in rd.flatten() {
                let name = ent.file_name().to_string_lossy().into_owned();
                let meta = fs::symlink_metadata(ent.path());
                let is_dir = meta.as_ref().map(|m| m.is_dir()).unwrap_or(false);
                let sz = meta.as_ref().map(|m| m.len()).unwrap_or(0);
                items.push((is_dir, name, sz, ent.path()));
            }
        }
        items.sort_by(|a, b| b.0.cmp(&a.0).then_with(|| a.1.cmp(&b.1)));
        let rows: Vec<FileRow> = items
            .iter()
            .map(|(is_dir, name, sz, _)| FileRow {
                name: SharedString::from(name.as_str()),
                kind: SharedString::from(if *is_dir { "DIR" } else { "FILE" }),
                size_str: SharedString::from(if *is_dir {
                    "-".into()
                } else if *sz >= 1024 * 1024 {
                    format!("{:.1} MB", *sz as f64 / (1024.0 * 1024.0))
                } else if *sz >= 1024 {
                    format!("{} KB", sz / 1024)
                } else {
                    format!("{} B", sz)
                }),
                is_dir: *is_dir,
            })
            .collect();
        let cnt = rows.len();
        app.set_current_path(SharedString::from(path.to_string_lossy().as_ref()));
        app.set_entries(ModelRc::from(Rc::new(VecModel::from(rows))));
        app.set_selected_info(SharedString::from(format!(
            "Path: {}\nEntries: {}",
            path.display(),
            cnt
        )));
        items.into_iter().map(|x| x.3).collect()
    };

    let cur = Rc::new(std::cell::RefCell::new(start_dir.to_path_buf()));
    let cache = Rc::new(std::cell::RefCell::new(load_dir(&ui, start_dir)));

    let ui_w1 = ui.as_weak();
    let cur1 = cur.clone();
    let cache1 = cache.clone();
    ui.on_open_entry(move |idx| {
        let Some(target) = cache1.borrow().get(idx as usize).cloned() else {
            return;
        };
        if let Some(app) = ui_w1.upgrade() {
            if target.is_dir() {
                *cur1.borrow_mut() = target.clone();
                *cache1.borrow_mut() = load_dir(&app, &target);
            }
        }
    });

    let ui_w2 = ui.as_weak();
    let cur2 = cur.clone();
    let cache2 = cache.clone();
    ui.on_go_up(move || {
        let parent = cur2
            .borrow()
            .parent()
            .map(|p| p.to_path_buf())
            .unwrap_or_else(|| PathBuf::from("/"));
        *cur2.borrow_mut() = parent.clone();
        if let Some(app) = ui_w2.upgrade() {
            *cache2.borrow_mut() = load_dir(&app, &parent);
        }
    });

    let ui_w3 = ui.as_weak();
    let cur3 = cur.clone();
    let cache3 = cache.clone();
    ui.on_jump_to(move |s| {
        let p = PathBuf::from(s.as_str());
        if p.is_dir() {
            *cur3.borrow_mut() = p.clone();
            if let Some(app) = ui_w3.upgrade() {
                *cache3.borrow_mut() = load_dir(&app, &p);
            }
        }
    });

    ui.show().expect("show KainFilesApp");
    let cnt = cache.borrow().len();
    let sd_str = start_dir.display().to_string();
    let w_weak = ui.as_weak();
    let timer = slint::Timer::default();
    timer.start(
        slint::TimerMode::SingleShot,
        Duration::from_millis(300),
        move || {
            if let Some(inst) = w_weak.upgrade() {
                let win = inst.window();
                let sz: LogicalSize = win.size().to_logical(win.scale_factor());
                let w = sz.width;
                let h = sz.height;
                let touch = is_touch_profile_width(w);
                let nav_h: f32 = if touch { 52.0 } else { 44.0 };
                let btn_h: f32 = if touch { 44.0 } else { 32.0 };
                let audit = kain_theme::audit_layout(&[
                    LayoutBox::container("files_nav", 1, 12.0, 12.0, (w - 24.0).max(80.0), nav_h, w, h),
                    LayoutBox::pill("files_up", 2, 24.0, 12.0 + (nav_h - btn_h) * 0.5, 56.0, btn_h, w, h, "UP", 12.0),
                    LayoutBox::container("files_list", 1, 12.0, 22.0 + nav_h, (w - 24.0).max(80.0), (h - nav_h - 34.0).max(80.0), w, h),
                ]);
                let line = format!(
                    "KAIN_APP app={} size={}x{} {} path={} entries={}",
                    app_id,
                    w.round() as u32,
                    h.round() as u32,
                    audit.format_kv(),
                    sd_str,
                    cnt
                );
                println!("{}", line);
                let _ = fs::write(format!("/tmp/{}.report", app_id), format!("{}\n", line));
            }
        },
    );
    std::mem::forget(timer);
    ui.run().expect("run KainFilesApp");
}

fn main() {
    let cli = parse_args();
    let app_id = if cli.notes_mode {
        "org.kainos.notes"
    } else {
        "org.kainos.files"
    };

    let root = cli
        .root
        .clone()
        .or_else(|| {
            if cli.server_only {
                std::env::current_dir().ok()
            } else {
                Some(PathBuf::from("/"))
            }
        })
        .unwrap_or_else(|| PathBuf::from("/"));

    let data_dir = resolve_data_dir(&root, cli.server_only);
    let notes_dir = default_notes_dir(&root, &data_dir);
    let mut cfg = FilesConfig::for_root(root.clone(), data_dir);
    cfg.notes_dir = notes_dir;
    cfg.strict_roots = cli.root.is_some() || cli.server_only;

    let initial_dir = cli
        .start_dir
        .clone()
        .unwrap_or_else(|| root.clone());
    let initial_rel = if initial_dir == root {
        "/".to_string()
    } else if let Ok(rel) = initial_dir.strip_prefix(&root) {
        let s = rel.to_string_lossy().replace('\\', "/");
        if s.is_empty() { "/".into() } else { s }
    } else {
        initial_dir.to_string_lossy().into_owned()
    };

    // Per-launch 256-bit CSPRNG token (KAIN_FILES_TOKEN override permitted ONLY under --server-only)
    let token = if cli.server_only {
        std::env::var("KAIN_FILES_TOKEN")
            .ok()
            .filter(|t| !t.trim().is_empty())
            .unwrap_or_else(generate_token_hex)
    } else {
        generate_token_hex()
    };

    if let Some(tf) = &cli.token_file {
        let _ = fs::write(tf, format!("{}\n", token));
    }

    let core = Arc::new(KainFilesCore::open(cfg).expect("initialize kain-files-core"));
    let _entries_count = core
        .list(&ListQuery {
            path: Some(initial_rel.clone()),
            limit: Some(500),
            ..Default::default()
        })
        .map(|r| r.total)
        .unwrap_or(0);

    let boot = BootOptions {
        initial_path: initial_rel,
        initial_tab: if cli.notes_mode { "notes".into() } else { "files".into() },
        chooser: cli.chooser,
        chooser_multiple: cli.chooser_multiple,
        chooser_save: cli.chooser_save,
        chooser_title: cli.chooser_title.clone(),
        chooser_accept: cli.chooser_accept.clone(),
        dark_mode: read_theme_dark(),
    };

    let rt = tokio::runtime::Builder::new_multi_thread()
        .enable_all()
        .build()
        .expect("tokio runtime");

    let (port, state, _srv_handle) = rt
        .block_on(start_loopback_server(core, token.clone(), cli.port, boot))
        .expect("bind 127.0.0.1 loopback HTTP server");

    let url = format!("http://127.0.0.1:{}/?token={}", port, token);

    if cli.server_only {
        if cli.print_url {
            println!("{}", url);
        } else {
            println!(
                "{}",
                serde_json::json!({
                    "ok": true,
                    "url": url,
                    "port": port,
                    "token": token,
                    "root": root.to_string_lossy(),
                })
            );
        }
        use std::io::Write;
        let _ = std::io::stdout().flush();

        rt.block_on(async {
            let _ = tokio::signal::ctrl_c().await;
        });
        return;
    }

    #[cfg(all(target_os = "linux", has_webkitgtk))]
    {
        let c_url = CString::new(url.as_str()).unwrap();
        let c_title = CString::new(if cli.chooser {
            cli.chooser_title.as_str()
        } else if cli.notes_mode {
            "KAIN Notes"
        } else {
            "KAIN Files"
        })
        .unwrap();
        let c_appid = CString::new(app_id).unwrap();
        let c_dir = CString::new(initial_dir.to_string_lossy().as_bytes()).unwrap();
        let rc = unsafe {
            kain_files_run_webkit_window(
                c_url.as_ptr(),
                c_title.as_ptr(),
                c_appid.as_ptr(),
                c_dir.as_ptr(),
                _entries_count as std::os::raw::c_int,
                if cli.chooser { 1 } else { 0 },
            )
        };
        if cli.chooser {
            std::process::exit(rc);
        }
        if rc == 0 {
            return;
        }
    }

    // Fallback when running on non-WebKitGTK platforms (Windows / aarch64 before M7)
    if cli.chooser {
        println!(
            "{}",
            serde_json::json!({ "ok": true, "url": url, "port": port, "chooser": true })
        );
        loop {
            if let Some(res) = state.chooser_result.lock().unwrap().take() {
                match res {
                    Ok(paths) => {
                        for p in paths {
                            println!("{}", p);
                        }
                        std::process::exit(0);
                    }
                    Err(()) => std::process::exit(1),
                }
            }
            std::thread::sleep(Duration::from_millis(50));
        }
    }

    fallback_slint_run(&initial_dir, app_id);
}
