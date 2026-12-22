use crate::{schedule_app_report, FileRow, KainFilesApp};
use kain_theme::{is_touch_profile_width, LayoutBox};
use slint::{ComponentHandle, ModelRc, SharedString, VecModel};
use std::ffi::CString;
use std::fs;
use std::path::{Path, PathBuf};
use std::rc::Rc;

pub(crate) fn statvfs_str(path: &Path) -> String {
    let Ok(cstr) = CString::new(path.to_string_lossy().as_bytes()) else {
        return "FS".into();
    };
    unsafe {
        let mut vfs: libc::statvfs = std::mem::zeroed();
        if libc::statvfs(cstr.as_ptr(), &mut vfs) == 0 {
            let total_mb = (vfs.f_blocks as u64 * vfs.f_frsize as u64) / (1024 * 1024);
            let avail_mb = (vfs.f_bavail as u64 * vfs.f_frsize as u64) / (1024 * 1024);
            return format!("{} MB free / {} MB", avail_mb, total_mb);
        }
    }
    "FS".into()
}

fn load_dir(ui: &KainFilesApp, path: &Path) -> Vec<PathBuf> {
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

    let count = rows.len();
    ui.set_current_path(SharedString::from(path.to_string_lossy().as_ref()));
    ui.set_storage_str(SharedString::from(statvfs_str(path)));
    ui.set_entries(ModelRc::from(Rc::new(VecModel::from(rows))));
    ui.set_selected_info(SharedString::from(format!(
        "Path: {}\nEntries: {}",
        path.display(),
        count
    )));
    items.into_iter().map(|x| x.3).collect()
}

pub fn run() {
    let start_dir = std::env::args()
        .skip(1)
        .filter(|a| !a.starts_with("--"))
        .map(PathBuf::from)
        .find(|p| p.is_dir())
        .unwrap_or_else(|| PathBuf::from("/"));

    let ui = KainFilesApp::new().expect("create KainFilesApp");
    let cur = Rc::new(std::cell::RefCell::new(start_dir.clone()));
    let paths_cache = Rc::new(std::cell::RefCell::new(load_dir(&ui, &start_dir)));

    let ui_w1 = ui.as_weak();
    let cur1 = cur.clone();
    let cache1 = paths_cache.clone();
    ui.on_open_entry(move |idx| {
        let Some(target) = cache1.borrow().get(idx as usize).cloned() else {
            return;
        };
        if let Some(app) = ui_w1.upgrade() {
            if target.is_dir() {
                *cur1.borrow_mut() = target.clone();
                *cache1.borrow_mut() = load_dir(&app, &target);
            } else if let Ok(meta) = fs::symlink_metadata(&target) {
                app.set_selected_info(SharedString::from(format!(
                    "File: {}\nSize: {} bytes\nReadonly: {}",
                    target.display(),
                    meta.len(),
                    meta.permissions().readonly()
                )));
            }
        }
    });

    let ui_w2 = ui.as_weak();
    let cur2 = cur.clone();
    let cache2 = paths_cache.clone();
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
    let cache3 = paths_cache.clone();
    ui.on_jump_to(move |target_str| {
        let p = PathBuf::from(target_str.as_str());
        if p.is_dir() {
            *cur3.borrow_mut() = p.clone();
            if let Some(app) = ui_w3.upgrade() {
                *cache3.borrow_mut() = load_dir(&app, &p);
            }
        }
    });

    ui.show().expect("show KainFilesApp");
    let cnt = paths_cache.borrow().len();
    schedule_app_report(
        &ui,
        "org.kainos.files",
        format!("path={} entries={}", start_dir.display(), cnt),
        |w, h| {
            let touch = is_touch_profile_width(w);
            let nav_h: f32 = if touch { 52.0 } else { 44.0 };
            let pad: f32 = 12.0;
            let btn_h: f32 = if touch { 44.0 } else { 32.0 };
            let wide = w >= 720.0;
            let list_w = if wide {
                (w - pad * 2.0 - 10.0 - 250.0).max(120.0)
            } else {
                (w - pad * 2.0).max(120.0)
            };
            let body_h = (h - pad * 2.0 - nav_h - 10.0).max(80.0);
            let mut boxes = vec![
                LayoutBox::container("files_nav", 1, pad, pad, (w - pad * 2.0).max(80.0), nav_h, w, h),
                LayoutBox::pill("files_up", 2, pad + 12.0, pad + (nav_h - btn_h) * 0.5, 56.0, btn_h, w, h, "UP", 12.0),
                LayoutBox::container("files_list", 1, pad, pad + nav_h + 10.0, list_w, body_h, w, h),
            ];
            if wide {
                boxes.push(LayoutBox::container(
                    "files_inspector",
                    1,
                    pad + list_w + 10.0,
                    pad + nav_h + 10.0,
                    250.0,
                    body_h,
                    w,
                    h,
                ));
            }
            boxes
        },
    );
    ui.run().expect("run KainFilesApp");
}
