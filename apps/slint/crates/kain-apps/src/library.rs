use std::{
    fs,
    io::{self, Read, Write},
    os::unix::fs::OpenOptionsExt,
    path::{Path, PathBuf},
};
pub(super) const LIMIT: u64 = 1024 * 1024;

pub(super) fn photo(name: &str) -> bool {
    matches!(
        name.rsplit('.')
            .next()
            .unwrap_or("")
            .to_ascii_lowercase()
            .as_str(),
        "jpg" | "jpeg" | "png"
    )
}

pub(super) fn file_path(dir: &Path, name: &str) -> io::Result<PathBuf> {
    if name.is_empty()
        || name.starts_with('.')
        || name.contains('/')
        || name.chars().any(char::is_control)
        || name.trim() != name
    {
        return Err(io::Error::other(
            "Use a file name without slashes or surrounding spaces.",
        ));
    }
    Ok(dir.join(name))
}

pub(super) fn read_document(path: &Path) -> io::Result<String> {
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    if !file.metadata()?.is_file() {
        return Err(io::Error::other("Only regular files can be opened."));
    }
    let mut body = String::new();
    file.take(LIMIT + 1).read_to_string(&mut body)?;
    if body.len() as u64 > LIMIT || body.contains('\0') {
        return Err(io::Error::other("Choose a UTF-8 text file up to 1 MiB."));
    }
    Ok(body)
}

#[derive(Default)]
pub(super) struct Document {
    pub name: String,
    pub body: String,
}

pub(super) fn save(dir: &Path, previous: &Document, name: &str, body: &str) -> io::Result<()> {
    let target = file_path(dir, name)?;
    if photo(name) || body.len() as u64 > LIMIT || body.contains('\0') {
        return Err(io::Error::other("Save as text or source code up to 1 MiB."));
    }
    let temp = dir.join(format!(".saving-{}", std::process::id()));
    let mut file = fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(&temp)?;
    let result = (|| {
        file.write_all(body.as_bytes())?;
        file.sync_all()?;
        if previous.name == name {
            if read_document(&target)? != previous.body {
                return Err(io::Error::other(
                    "The file changed on disk. Save with a new name.",
                ));
            }
            fs::rename(&temp, &target)?;
        } else {
            fs::hard_link(&temp, &target)?;
        }
        Ok(())
    })();
    let _ = fs::remove_file(temp);
    result
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reject_unsafe_names() {
        for name in [
            "",
            "../root",
            ".hidden",
            "/etc/shadow",
            "a/b",
            " trailing ",
            "a\nb",
        ] {
            assert!(file_path(Path::new("/tmp"), name).is_err());
        }
    }

    #[test]
    fn save_reopen_edit_and_protect_existing_work() {
        let dir = std::env::temp_dir().join(format!("saveit-test-{}", std::process::id()));
        fs::create_dir(&dir).unwrap();
        let name = "குறிப்பு.md";
        let path = dir.join(name);
        save(&dir, &Document::default(), name, "hello").unwrap();
        assert_eq!(read_document(&path).unwrap(), "hello");
        assert!(save(&dir, &Document::default(), name, "collision").is_err());
        let original = Document {
            name: name.into(),
            body: "hello".into(),
        };
        save(&dir, &original, name, "edited").unwrap();
        assert!(save(&dir, &original, name, "stale").is_err());
        assert_eq!(read_document(&path).unwrap(), "edited");
        let link = dir.join("link.txt");
        std::os::unix::fs::symlink(&path, &link).unwrap();
        assert!(read_document(&link).is_err());
        fs::remove_file(link).unwrap();
        fs::remove_file(path).unwrap();
        fs::remove_dir(dir).unwrap();
    }
}
