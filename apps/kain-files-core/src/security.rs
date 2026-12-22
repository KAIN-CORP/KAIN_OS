use crate::types::{CoreError, FilesConfig};
use rand::RngCore;
use std::path::{Component, Path, PathBuf};

/// Generate a 256-bit (32-byte) CSPRNG hex token.
pub fn generate_token_hex() -> String {
    let mut bytes = [0u8; 32];
    rand::rngs::OsRng.fill_bytes(&mut bytes);
    hex::encode(bytes)
}

/// Constant-time string equality for bearer token validation.
pub fn constant_time_eq(a: &str, b: &str) -> bool {
    let ab = a.as_bytes();
    let bb = b.as_bytes();
    if ab.len() != bb.len() {
        return false;
    }
    let mut diff = 0u8;
    for (&x, &y) in ab.iter().zip(bb.iter()) {
        diff |= x ^ y;
    }
    diff == 0
}

pub fn canonical_roots(cfg: &FilesConfig) -> Vec<PathBuf> {
    cfg.roots
        .iter()
        .map(|r| std::fs::canonicalize(r).unwrap_or_else(|_| r.clone()))
        .collect()
}

/// Normalize path separators on input strings and reject null bytes / `..` segments.
fn check_raw_safety(raw: &str) -> Result<(), CoreError> {
    if raw.contains('\0') {
        return Err(CoreError::traversal("NUL byte in path"));
    }
    let norm = raw.replace('\\', "/");
    for seg in norm.split('/') {
        if seg == ".." {
            return Err(CoreError::traversal("Parent traversal '..' is forbidden"));
        }
    }
    Ok(())
}

/// Resolve an input path (absolute or relative to `roots[0]`) and enforce root containment
/// when `cfg.strict_roots` is true.
pub fn resolve_path(
    cfg: &FilesConfig,
    raw_path: &str,
    allow_nonexistent_leaf: bool,
) -> Result<PathBuf, CoreError> {
    let trimmed = raw_path.trim();
    if trimmed.is_empty() || trimmed == "/" || trimmed == "." {
        let base = cfg
            .roots
            .first()
            .ok_or_else(|| CoreError::invalid("No configured root"))?;
        return Ok(std::fs::canonicalize(base).unwrap_or_else(|_| base.clone()));
    }
    check_raw_safety(trimmed)?;

    let roots = canonical_roots(cfg);
    let primary = roots
        .first()
        .ok_or_else(|| CoreError::invalid("No configured root"))?;

    // Build candidate path. If a Unix-style "/foo/bar" is passed when primary is not "/",
    // interpret relative to primary unless it already starts with primary.
    let raw_p = Path::new(trimmed);
    let candidate = if raw_p.is_absolute() {
        let canon_cand = std::fs::canonicalize(raw_p);
        if let Ok(c) = &canon_cand {
            if !cfg.strict_roots || roots.iter().any(|r| c.starts_with(r)) {
                return Ok(c.clone());
            }
        }
        // Check if raw_p already starts with an uncanonicalized root or notes_dir
        let notes_canon = std::fs::canonicalize(&cfg.notes_dir).unwrap_or_else(|_| cfg.notes_dir.clone());
        if raw_p.starts_with(primary) || raw_p.starts_with(&notes_canon) {
            raw_p.to_path_buf()
        } else if cfg.roots.iter().any(|r| raw_p.starts_with(r)) {
            raw_p.to_path_buf()
        } else if let Some(stripped) = trimmed.strip_prefix('/') {
            // Treat leading '/' as virtual root inside primary when strict_roots is active
            let mut clean = primary.clone();
            for comp in Path::new(stripped).components() {
                match comp {
                    Component::Normal(seg) => clean.push(seg),
                    Component::CurDir => {}
                    Component::ParentDir | Component::RootDir | Component::Prefix(_) => {
                        return Err(CoreError::traversal("Invalid path component"));
                    }
                }
            }
            clean
        } else {
            return Err(CoreError::traversal("Path outside permitted root"));
        }
    } else {
        let mut clean = primary.clone();
        for comp in raw_p.components() {
            match comp {
                Component::Normal(seg) => clean.push(seg),
                Component::CurDir => {}
                Component::ParentDir | Component::RootDir | Component::Prefix(_) => {
                    return Err(CoreError::traversal("Invalid relative path component"));
                }
            }
        }
        clean
    };

    let resolved = if candidate.exists() {
        std::fs::canonicalize(&candidate)?
    } else if allow_nonexistent_leaf {
        // Walk up until an existing ancestor is found, canonicalize it, and re-append tail.
        let mut cur = candidate.as_path();
        let mut tail: Vec<&std::ffi::OsStr> = Vec::new();
        while !cur.exists() {
            let Some(name) = cur.file_name() else {
                return Err(CoreError::not_found("Parent directory does not exist"));
            };
            tail.push(name);
            cur = cur
                .parent()
                .ok_or_else(|| CoreError::not_found("No existing ancestor"))?;
        }
        let mut base = std::fs::canonicalize(cur)?;
        for seg in tail.into_iter().rev() {
            base.push(seg);
        }
        base
    } else {
        return Err(CoreError::not_found(format!(
            "Path does not exist: {}",
            trimmed
        )));
    };

    if cfg.strict_roots {
        let notes_canon =
            std::fs::canonicalize(&cfg.notes_dir).unwrap_or_else(|_| cfg.notes_dir.clone());
        let allowed = roots.iter().any(|r| resolved.starts_with(r))
            || resolved.starts_with(&notes_canon);
        if !allowed {
            return Err(CoreError::traversal(format!(
                "Path escapes configured root: {}",
                resolved.display()
            )));
        }
    }

    Ok(resolved)
}

pub fn to_rel_path(cfg: &FilesConfig, abs: &Path) -> String {
    let abs_c = std::fs::canonicalize(abs).unwrap_or_else(|_| abs.to_path_buf());
    for r in canonical_roots(cfg) {
        if let Ok(rel) = abs_c.strip_prefix(&r) {
            let s = rel.to_string_lossy().replace('\\', "/");
            return if s.is_empty() { "/".into() } else { s };
        }
    }
    abs.to_string_lossy().replace('\\', "/")
}
