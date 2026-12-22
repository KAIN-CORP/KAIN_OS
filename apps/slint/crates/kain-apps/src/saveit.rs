use crate::{KainTheme, SaveIt};
use slint::{ComponentHandle, Global, ModelRc, SharedString, VecModel};
use std::{cell::RefCell, fs, os::unix::fs::DirBuilderExt, path::Path, rc::Rc};
#[path = "library.rs"]
mod library;
use library::*;
const LIBRARY: &str = "/var/lib/kain/saveit";

fn refresh(app: &SaveIt) {
    let dir = Path::new(LIBRARY);
    let query = app.get_query().to_lowercase();
    let mut names = Vec::new();
    let Ok(entries) = fs::read_dir(dir) else {
        app.set_status("Could not open the local library.".into());
        return;
    };
    for item in entries.flatten() {
        let Ok(name) = item.file_name().into_string() else {
            continue;
        };
        if item.file_type().is_ok_and(|t| t.is_file())
            && file_path(dir, &name).is_ok()
            && (!app.get_pictures() || photo(&name))
            && name.to_lowercase().contains(&query)
        {
            names.push(SharedString::from(name));
        }
    }
    names.sort_by_cached_key(|s| s.to_lowercase());
    app.set_files(ModelRc::from(Rc::new(VecModel::from(names))));
    app.set_storage(crate::files::statvfs_str(dir).into());
    app.set_status(LIBRARY.into());
}

pub fn run() {
    let app = SaveIt::new().expect("SaveIt window");
    let theme = KainTheme::get(&app);
    theme.set_dark_mode(kain_theme::read_theme_dark());
    theme.invoke_sync_palette();
    let dir = Path::new(LIBRARY);
    if let Err(err) = fs::DirBuilder::new()
        .recursive(true)
        .mode(0o700)
        .create(dir)
    {
        app.set_status(err.to_string().into());
    } else {
        refresh(&app);
    }
    let doc = Rc::new(RefCell::new(Document::default()));
    let weak = app.as_weak();
    app.on_refresh(move || {
        if let Some(ui) = weak.upgrade() {
            refresh(&ui);
        }
    });
    let weak = app.as_weak();
    let current = doc.clone();
    app.on_open_file(move |name| {
        let Some(ui) = weak.upgrade() else { return };
        let Ok(path) = file_path(dir, &name) else {
            return;
        };
        let picture = photo(&name);
        let body = if picture {
            if !path
                .symlink_metadata()
                .is_ok_and(|m| m.is_file() && m.len() <= 16 * LIMIT)
            {
                ui.set_status("Choose an image up to 16 MiB.".into());
                return;
            }
            match slint::Image::load_from_path(&path) {
                Ok(image) => ui.set_photo(image),
                Err(_) => {
                    ui.set_status("Cannot decode this image.".into());
                    return;
                }
            }
            String::new()
        } else {
            match read_document(&path) {
                Ok(text) => text,
                Err(err) => {
                    ui.set_status(err.to_string().into());
                    return;
                }
            }
        };
        *current.borrow_mut() = Document {
            name: name.to_string(),
            body: body.clone(),
        };
        ui.set_name(name);
        ui.set_body(body.into());
        ui.set_preview(picture);
        ui.set_status(
            if picture {
                "Photo preview"
            } else {
                "Change the name to save a copy."
            }
            .into(),
        );
        ui.set_editing(true);
    });
    let weak = app.as_weak();
    let current = doc.clone();
    app.on_save_file(move || {
        let Some(ui) = weak.upgrade() else { return };
        let name = ui.get_name().to_string();
        let body = ui.get_body().to_string();
        let result = save(dir, &current.borrow(), &name, &body);
        match result {
            Ok(()) => {
                *current.borrow_mut() = Document { name, body };
                ui.set_confirm_close(false);
                ui.set_status("Saved on this device.".into());
            }
            Err(err) => ui.set_status(err.to_string().into()),
        }
    });
    let weak = app.as_weak();
    app.on_close_file(move || {
        let Some(ui) = weak.upgrade() else { return };
        if !ui.get_confirm_close()
            && (ui.get_body().as_str() != doc.borrow().body
                || ui.get_name().as_str() != doc.borrow().name)
        {
            ui.set_confirm_close(true);
            ui.set_status("Discard unsaved changes?".into());
            return;
        }
        *doc.borrow_mut() = Document::default();
        ui.set_photo(slint::Image::default());
        ui.set_confirm_close(false);
        ui.set_editing(false);
        refresh(&ui);
    });
    app.run().expect("SaveIt event loop");
}
