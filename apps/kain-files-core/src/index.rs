use crate::security::to_rel_path;
use crate::types::{CoreError, FilesConfig, SearchHit, SearchResponse};
use rusqlite::{params, Connection};
use std::collections::HashSet;
use std::fs;
use std::io::Read;
use std::path::Path;
use std::sync::{Arc, Mutex};
use std::time::{Instant, UNIX_EPOCH};
use tantivy::collector::TopDocs;
use tantivy::query::QueryParser;
use tantivy::schema::{Field, Schema, STORED, TEXT};
use tantivy::{doc, Index, IndexWriter, ReloadPolicy};
use walkdir::WalkDir;

pub fn classify_ext(ext: &str, is_dir: bool) -> (&'static str, &'static str) {
    if is_dir {
        return ("dir", "inode/directory");
    }
    match ext.to_ascii_lowercase().as_str() {
        "txt" | "log" | "cfg" | "ini" | "conf" => ("text", "text/plain; charset=utf-8"),
        "md" | "markdown" => ("notes", "text/markdown; charset=utf-8"),
        "csv" => ("docs", "text/csv; charset=utf-8"),
        "json" => ("text", "application/json; charset=utf-8"),
        "xml" => ("text", "application/xml; charset=utf-8"),
        "html" | "htm" => ("text", "text/html; charset=utf-8"),
        "rs" | "py" | "js" | "ts" | "c" | "h" | "cpp" | "sh" | "toml" | "yaml" | "yml" => {
            ("text", "text/plain; charset=utf-8")
        }
        "pdf" => ("docs", "application/pdf"),
        "docx" => (
            "docs",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        "xlsx" => (
            "docs",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ),
        "ods" => ("docs", "application/vnd.oasis.opendocument.spreadsheet"),
        "pptx" => (
            "docs",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ),
        "epub" => ("docs", "application/epub+zip"),
        "png" => ("images", "image/png"),
        "jpg" | "jpeg" => ("images", "image/jpeg"),
        "webp" => ("images", "image/webp"),
        "svg" => ("images", "image/svg+xml"),
        "gif" => ("images", "image/gif"),
        "bmp" => ("images", "image/bmp"),
        "dng" | "cr2" | "nef" | "arw" | "raw" => ("images", "image/x-raw"),
        "mp3" => ("audio", "audio/mpeg"),
        "wav" => ("audio", "audio/wav"),
        "flac" => ("audio", "audio/flac"),
        "ogg" | "opus" => ("audio", "audio/ogg"),
        "m4a" | "aac" => ("audio", "audio/mp4"),
        "mp4" | "m4v" => ("video", "video/mp4"),
        "webm" => ("video", "video/webm"),
        "mkv" => ("video", "video/x-matroska"),
        "zip" => ("archives", "application/zip"),
        "tar" | "gz" | "xz" => ("archives", "application/x-archive"),
        "ttf" | "otf" | "woff" | "woff2" => ("fonts", "font/ttf"),
        _ => ("other", "application/octet-stream"),
    }
}

pub fn mtime_ms(meta: &fs::Metadata) -> i64 {
    meta.modified()
        .ok()
        .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
        .map(|d| d.as_millis() as i64)
        .unwrap_or(0)
}

fn extract_index_snippet(path: &Path, ext: &str, size: u64) -> String {
    // Keep indexing bounded and fast: skip > 2 MB files for full-text extraction
    if size == 0 || size > 2 * 1024 * 1024 {
        return String::new();
    }
    let lc = ext.to_ascii_lowercase();
    match lc.as_str() {
        "txt" | "md" | "markdown" | "json" | "xml" | "csv" | "log" | "rs" | "py" | "js" | "c"
        | "h" | "toml" | "sh" | "html" => {
            let Ok(mut f) = fs::File::open(path) else {
                return String::new();
            };
            let mut buf = vec![0u8; (size as usize).min(16_384)];
            let n = f.read(&mut buf).unwrap_or(0);
            String::from_utf8_lossy(&buf[..n]).into_owned()
        }
        "docx" | "pptx" | "epub" => extract_zip_xml_text(path, 16_384),
        "xlsx" => {
            use calamine::{open_workbook_auto, Reader};
            let Ok(mut wb) = open_workbook_auto(path) else {
                return String::new();
            };
            let mut out = String::new();
            for name in wb.sheet_names().into_iter().take(3) {
                if let Ok(range) = wb.worksheet_range(&name) {
                    for row in range.rows().take(40) {
                        for cell in row.iter().take(12) {
                            let s = cell.to_string();
                            if !s.is_empty() {
                                out.push_str(&s);
                                out.push(' ');
                            }
                            if out.len() > 8192 {
                                return out;
                            }
                        }
                    }
                }
            }
            out
        }
        _ => String::new(),
    }
}

fn extract_zip_xml_text(path: &Path, max_chars: usize) -> String {
    let Ok(f) = fs::File::open(path) else {
        return String::new();
    };
    let Ok(mut arch) = zip::ZipArchive::new(f) else {
        return String::new();
    };
    let mut out = String::new();
    for i in 0..arch.len().min(20) {
        let Ok(mut entry) = arch.by_index(i) else {
            continue;
        };
        let n = entry.name().to_ascii_lowercase();
        if !(n.ends_with(".xml") || n.ends_with(".xhtml") || n.ends_with(".html")) {
            continue;
        }
        let mut raw = String::new();
        if entry.read_to_string(&mut raw).is_ok() {
            let mut in_tag = false;
            for ch in raw.chars() {
                match ch {
                    '<' => {
                        in_tag = true;
                        out.push(' ');
                    }
                    '>' => in_tag = false,
                    _ if !in_tag => out.push(ch),
                    _ => {}
                }
                if out.len() >= max_chars {
                    return out;
                }
            }
        }
    }
    out
}

pub struct SearchEngine {
    pub db: Arc<Mutex<Connection>>,
    tantivy_index: Index,
    tantivy_writer: Mutex<IndexWriter>,
    f_path: Field,
    f_rel: Field,
    f_name: Field,
    f_cat: Field,
    f_body: Field,
    pub last_index_count: Mutex<usize>,
    pub last_index_ms: Mutex<u64>,
}

impl SearchEngine {
    pub fn open(data_dir: &Path) -> Result<Self, CoreError> {
        fs::create_dir_all(data_dir)?;
        let db_path = data_dir.join("kain_files.db");
        let conn = Connection::open(&db_path).map_err(|e| CoreError::io(e.to_string()))?;
        conn.execute_batch(
            "PRAGMA journal_mode = WAL;
             PRAGMA synchronous = NORMAL;
             PRAGMA temp_store = MEMORY;
             CREATE TABLE IF NOT EXISTS files_meta (
                 path TEXT PRIMARY KEY,
                 rel_path TEXT NOT NULL,
                 name TEXT NOT NULL,
                 is_dir INTEGER NOT NULL,
                 size INTEGER NOT NULL,
                 mtime_ms INTEGER NOT NULL,
                 category TEXT NOT NULL,
                 snippet TEXT NOT NULL
             );
             CREATE VIRTUAL TABLE IF NOT EXISTS files_fts USING fts5(
                 path UNINDEXED,
                 name,
                 rel_path,
                 category,
                 snippet,
                 tokenize = 'unicode61'
             );
             CREATE TABLE IF NOT EXISTS undo_log (
                 id INTEGER PRIMARY KEY AUTOINCREMENT,
                 op TEXT NOT NULL,
                 summary TEXT NOT NULL,
                 payload_json TEXT NOT NULL,
                 created_ms INTEGER NOT NULL
             );",
        )
        .map_err(|e| CoreError::io(e.to_string()))?;

        let mut sb = Schema::builder();
        let f_path = sb.add_text_field("path", STORED);
        let f_rel = sb.add_text_field("rel_path", TEXT | STORED);
        let f_name = sb.add_text_field("name", TEXT | STORED);
        let f_cat = sb.add_text_field("category", TEXT | STORED);
        let f_body = sb.add_text_field("body", TEXT | STORED);
        let schema = sb.build();

        // Bounded RAM Tantivy writer (15 MB heap cap) in RAM directory for instant cross-platform speed
        let tantivy_index = Index::create_in_ram(schema);
        let writer = tantivy_index
            .writer_with_num_threads(1, 15_000_000)
            .map_err(|e| CoreError::io(e.to_string()))?;

        Ok(Self {
            db: Arc::new(Mutex::new(conn)),
            tantivy_index,
            tantivy_writer: Mutex::new(writer),
            f_path,
            f_rel,
            f_name,
            f_cat,
            f_body,
            last_index_count: Mutex::new(0),
            last_index_ms: Mutex::new(0),
        })
    }

    pub fn reindex_all(&self, cfg: &FilesConfig) -> Result<(usize, u64), CoreError> {
        let t0 = Instant::now();
        let mut records: Vec<(String, String, String, bool, u64, i64, String, String)> =
            Vec::with_capacity(1024);

        for root in &cfg.roots {
            if !root.exists() {
                continue;
            }
            for ent in WalkDir::new(root)
                .follow_links(false)
                .into_iter()
                .filter_entry(|e| {
                    let n = e.file_name().to_string_lossy();
                    n != ".kain-trash" && n != ".kain-safe" && !n.contains(".kain_tmp.")
                })
                .flatten()
            {
                if ent.depth() == 0 {
                    continue;
                }
                let p = ent.path();
                let Ok(meta) = ent.metadata() else {
                    continue;
                };
                let is_dir = meta.is_dir();
                let name = ent.file_name().to_string_lossy().into_owned();
                let ext = p
                    .extension()
                    .and_then(|e| e.to_str())
                    .unwrap_or("")
                    .to_string();
                let (cat, _) = classify_ext(&ext, is_dir);
                let sz = if is_dir { 0 } else { meta.len() };
                let mt = mtime_ms(&meta);
                let rel = to_rel_path(cfg, p);
                // Extract snippet when total corpus <= 2000 files or file is small text/doc
                let snippet = if !is_dir && records.len() < 1500 {
                    extract_index_snippet(p, &ext, sz)
                } else {
                    String::new()
                };
                records.push((
                    p.to_string_lossy().into_owned(),
                    rel,
                    name,
                    is_dir,
                    sz,
                    mt,
                    cat.to_string(),
                    snippet,
                ));
            }
        }

        let count = records.len();
        {
            let mut conn = self.db.lock().map_err(|_| CoreError::io("db lock"))?;
            let tx = conn.transaction().map_err(|e| CoreError::io(e.to_string()))?;
            tx.execute("DELETE FROM files_meta", [])
                .map_err(|e| CoreError::io(e.to_string()))?;
            tx.execute("DELETE FROM files_fts", [])
                .map_err(|e| CoreError::io(e.to_string()))?;

            {
                let mut ins_meta = tx
                    .prepare_cached(
                        "INSERT INTO files_meta (path, rel_path, name, is_dir, size, mtime_ms, category, snippet)
                         VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)",
                    )
                    .map_err(|e| CoreError::io(e.to_string()))?;
                let mut ins_fts = tx
                    .prepare_cached(
                        "INSERT INTO files_fts (path, name, rel_path, category, snippet)
                         VALUES (?1, ?2, ?3, ?4, ?5)",
                    )
                    .map_err(|e| CoreError::io(e.to_string()))?;

                for (path, rel, name, is_dir, sz, mt, cat, snip) in &records {
                    ins_meta
                        .execute(params![
                            path,
                            rel,
                            name,
                            if *is_dir { 1i64 } else { 0i64 },
                            *sz as i64,
                            *mt,
                            cat,
                            snip
                        ])
                        .map_err(|e| CoreError::io(e.to_string()))?;
                    ins_fts
                        .execute(params![path, name, rel, cat, snip])
                        .map_err(|e| CoreError::io(e.to_string()))?;
                }
            }
            tx.commit().map_err(|e| CoreError::io(e.to_string()))?;
        }

        {
            let mut writer = self
                .tantivy_writer
                .lock()
                .map_err(|_| CoreError::io("tantivy lock"))?;
            writer
                .delete_all_documents()
                .map_err(|e| CoreError::io(e.to_string()))?;
            for (path, rel, name, _, _, _, cat, snip) in &records {
                writer
                    .add_document(doc!(
                        self.f_path => path.as_str(),
                        self.f_rel => rel.as_str(),
                        self.f_name => name.as_str(),
                        self.f_cat => cat.as_str(),
                        self.f_body => snip.as_str()
                    ))
                    .map_err(|e| CoreError::io(e.to_string()))?;
            }
            writer.commit().map_err(|e| CoreError::io(e.to_string()))?;
        }

        let elapsed = t0.elapsed().as_millis() as u64;
        *self.last_index_count.lock().unwrap() = count;
        *self.last_index_ms.lock().unwrap() = elapsed;
        Ok((count, elapsed))
    }

    pub fn upsert_file(&self, cfg: &FilesConfig, path: &Path) {
        let Ok(meta) = fs::symlink_metadata(path) else {
            return;
        };
        let is_dir = meta.is_dir();
        let name = path
            .file_name()
            .and_then(|n| n.to_str())
            .unwrap_or("")
            .to_string();
        let ext = path.extension().and_then(|e| e.to_str()).unwrap_or("");
        let (cat, _) = classify_ext(ext, is_dir);
        let sz = if is_dir { 0 } else { meta.len() };
        let mt = mtime_ms(&meta);
        let rel = to_rel_path(cfg, path);
        let path_s = path.to_string_lossy().into_owned();
        let snip = if !is_dir {
            extract_index_snippet(path, ext, sz)
        } else {
            String::new()
        };

        if let Ok(conn) = self.db.lock() {
            let _ = conn.execute(
                "INSERT OR REPLACE INTO files_meta (path, rel_path, name, is_dir, size, mtime_ms, category, snippet)
                 VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)",
                params![path_s, rel, name, if is_dir { 1 } else { 0 }, sz as i64, mt, cat, snip],
            );
            let _ = conn.execute("DELETE FROM files_fts WHERE path = ?1", params![path_s]);
            let _ = conn.execute(
                "INSERT INTO files_fts (path, name, rel_path, category, snippet) VALUES (?1, ?2, ?3, ?4, ?5)",
                params![path_s, name, rel, cat, snip],
            );
        }
        if let Ok(mut w) = self.tantivy_writer.lock() {
            let _ = w.add_document(doc!(
                self.f_path => path_s.as_str(),
                self.f_rel => rel.as_str(),
                self.f_name => name.as_str(),
                self.f_cat => cat,
                self.f_body => snip.as_str()
            ));
            let _ = w.commit();
        }
    }

    pub fn remove_path(&self, path: &Path) {
        let p = path.to_string_lossy().into_owned();
        if let Ok(conn) = self.db.lock() {
            let _ = conn.execute("DELETE FROM files_meta WHERE path = ?1", params![p]);
            let _ = conn.execute("DELETE FROM files_fts WHERE path = ?1", params![p]);
        }
    }

    pub fn search(&self, query: &str, limit: usize) -> Result<SearchResponse, CoreError> {
        let t0 = Instant::now();
        let q_trim = query.trim();
        let lim = limit.clamp(1, 250);
        let total_indexed = *self.last_index_count.lock().unwrap();
        if q_trim.is_empty() {
            return Ok(SearchResponse {
                query: String::new(),
                hits: Vec::new(),
                elapsed_ms: 0,
                total_indexed,
            });
        }

        let mut seen = HashSet::new();
        let mut hits = Vec::new();

        // 1. Tantivy query across name, rel_path, category, body
        if let Ok(reader) = self
            .tantivy_index
            .reader_builder()
            .reload_policy(ReloadPolicy::OnCommitWithDelay)
            .try_into()
        {
            let searcher = reader.searcher();
            let mut qp = QueryParser::for_index(
                &self.tantivy_index,
                vec![self.f_name, self.f_rel, self.f_cat, self.f_body],
            );
            qp.set_conjunction_by_default();
            if let Ok(parsed) = qp.parse_query(q_trim) {
                if let Ok(top_docs) = searcher.search(&parsed, &TopDocs::with_limit(lim)) {
                    let conn = self.db.lock().map_err(|_| CoreError::io("db lock"))?;
                    for (score, addr) in top_docs {
                        if let Ok(doc) = searcher.doc::<tantivy::TantivyDocument>(addr) {
                            if let Some(p_val) = doc.get_first(self.f_path).and_then(|v| {
                                use tantivy::schema::Value;
                                v.as_str().map(|s| s.to_string())
                            }) {
                                if seen.insert(p_val.clone()) {
                                    if let Ok(mut stmt) = conn.prepare_cached(
                                        "SELECT rel_path, name, is_dir, size, mtime_ms, category, snippet
                                         FROM files_meta WHERE path = ?1",
                                    ) {
                                        if let Ok(hit) = stmt.query_row(params![p_val], |r| {
                                            let snip: String = r.get(6)?;
                                            Ok(SearchHit {
                                                path: p_val.clone(),
                                                rel_path: r.get(0)?,
                                                name: r.get(1)?,
                                                is_dir: r.get::<_, i64>(2)? != 0,
                                                size: r.get::<_, i64>(3)? as u64,
                                                mtime_ms: r.get(4)?,
                                                category: r.get(5)?,
                                                snippet: snip.chars().take(180).collect(),
                                                score,
                                            })
                                        }) {
                                            hits.push(hit);
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // 2. SQLite FTS5 + substring LIKE fallback (covers partial words, Unicode Tamil/Hindi, emojis)
        if hits.len() < lim {
            let conn = self.db.lock().map_err(|_| CoreError::io("db lock"))?;
            let fts_q = q_trim
                .split_whitespace()
                .map(|w| format!("\"{}\"*", w.replace('"', "")))
                .collect::<Vec<_>>()
                .join(" ");
            if !fts_q.is_empty() {
                if let Ok(mut stmt) = conn.prepare_cached(
                    "SELECT m.path, m.rel_path, m.name, m.is_dir, m.size, m.mtime_ms, m.category, m.snippet
                     FROM files_fts f
                     JOIN files_meta m ON m.path = f.path
                     WHERE files_fts MATCH ?1
                     LIMIT ?2",
                ) {
                    if let Ok(rows) = stmt.query_map(params![fts_q, lim as i64], |r| {
                        let snip: String = r.get(7)?;
                        Ok(SearchHit {
                            path: r.get(0)?,
                            rel_path: r.get(1)?,
                            name: r.get(2)?,
                            is_dir: r.get::<_, i64>(3)? != 0,
                            size: r.get::<_, i64>(4)? as u64,
                            mtime_ms: r.get(5)?,
                            category: r.get(6)?,
                            snippet: snip.chars().take(180).collect(),
                            score: 0.9,
                        })
                    }) {
                        for h in rows.flatten() {
                            if seen.insert(h.path.clone()) {
                                hits.push(h);
                            }
                        }
                    }
                }
            }

            if hits.len() < lim {
                let like = format!("%{}%", q_trim);
                if let Ok(mut stmt) = conn.prepare_cached(
                    "SELECT path, rel_path, name, is_dir, size, mtime_ms, category, snippet
                     FROM files_meta
                     WHERE name LIKE ?1 OR rel_path LIKE ?1 OR snippet LIKE ?1
                     LIMIT ?2",
                ) {
                    if let Ok(rows) = stmt.query_map(params![like, lim as i64], |r| {
                        let snip: String = r.get(7)?;
                        Ok(SearchHit {
                            path: r.get(0)?,
                            rel_path: r.get(1)?,
                            name: r.get(2)?,
                            is_dir: r.get::<_, i64>(3)? != 0,
                            size: r.get::<_, i64>(4)? as u64,
                            mtime_ms: r.get(5)?,
                            category: r.get(6)?,
                            snippet: snip.chars().take(180).collect(),
                            score: 0.5,
                        })
                    }) {
                        for h in rows.flatten() {
                            if hits.len() >= lim {
                                break;
                            }
                            if seen.insert(h.path.clone()) {
                                hits.push(h);
                            }
                        }
                    }
                }
            }
        }

        Ok(SearchResponse {
            query: q_trim.to_string(),
            hits,
            elapsed_ms: t0.elapsed().as_millis() as u64,
            total_indexed,
        })
    }
}
