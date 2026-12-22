use crate::index::{classify_ext, mtime_ms, SearchEngine};
use crate::ops::{atomic_write, save_text_op};
use crate::security::{resolve_path, to_rel_path};
use crate::types::{
    ArchiveEntry, ArchiveView, CoreError, CsvView, DocxParagraph, DocxView, EpubChapter, EpubView,
    ErrorCode, FilesConfig, ImageExif, ImageView, MediaView, NoteEntry, PdfView, PptxSlide,
    PptxView, TextChunkView, ViewPayload, XlsxSheet, XlsxView,
};
use image::{DynamicImage, GenericImageView, ImageFormat};
use pulldown_cmark::{html as md_html, Options, Parser};
use quick_xml::events::Event;
use quick_xml::Reader as XmlReader;
use sha2::{Digest, Sha256};
use std::fs::{self, File};
use std::io::{Cursor, Read, Seek, SeekFrom, Write};
use std::path::Path;
use std::process::Command;

fn render_markdown_safe(md: &str) -> String {
    let mut opts = Options::empty();
    opts.insert(Options::ENABLE_TABLES);
    opts.insert(Options::ENABLE_STRIKETHROUGH);
    opts.insert(Options::ENABLE_TASKLISTS);
    let parser = Parser::new_ext(md, opts);
    let mut html_out = String::new();
    md_html::push_html(&mut html_out, parser);
    // Neutralize any inline <script tags from untrusted markdown
    html_out
        .replace("<script", "&lt;script")
        .replace("</script>", "&lt;/script&gt;")
}

fn error_view(path: &Path, rel: String, name: String, mime: String, size: u64, msg: impl Into<String>) -> ViewPayload {
    ViewPayload {
        ok: false,
        error_code: Some(ErrorCode::CorruptOrUnsupported),
        message: Some(msg.into()),
        path: path.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: "error".into(),
        mime,
        size,
        editable: false,
        fidelity_banner: None,
        text: None,
        csv: None,
        docx: None,
        xlsx: None,
        pptx: None,
        epub: None,
        pdf: None,
        image: None,
        media: None,
        archive: None,
    }
}

fn url_enc(s: &str) -> String {
    let mut out = String::with_capacity(s.len() * 2);
    for b in s.as_bytes() {
        match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => {
                out.push(*b as char);
            }
            _ => {
                out.push_str(&format!("%{:02X}", b));
            }
        }
    }
    out
}

pub fn view_file(
    cfg: &FilesConfig,
    raw_path: &str,
    chunk_offset: u64,
    chunk_bytes: usize,
) -> Result<ViewPayload, CoreError> {
    let p = resolve_path(cfg, raw_path, false)?;
    if p.is_dir() {
        return Err(CoreError::invalid("Cannot view a directory"));
    }
    let meta = fs::metadata(&p)?;
    let size = meta.len();
    let rel = to_rel_path(cfg, &p);
    let name = p
        .file_name()
        .and_then(|s| s.to_str())
        .unwrap_or("file")
        .to_string();
    let ext = p
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();
    let (_, mime) = classify_ext(&ext, false);
    let mime_s = mime.to_string();

    // Catch any unexpected panic in third-party parsers so corrupted files never crash the server
    let res = std::panic::catch_unwind(|| -> ViewPayload {
        match ext.as_str() {
            "csv" => view_csv(&p, rel.clone(), name.clone(), mime_s.clone(), size, chunk_offset, chunk_bytes),
            "txt" | "md" | "markdown" | "json" | "xml" | "log" | "cfg" | "ini" | "conf" | "rs"
            | "py" | "js" | "ts" | "c" | "h" | "cpp" | "sh" | "toml" | "yaml" | "yml" | "html"
            | "htm" => view_text(&p, rel.clone(), name.clone(), &ext, mime_s.clone(), size, chunk_offset, chunk_bytes),
            "docx" => view_docx(&p, rel.clone(), name.clone(), mime_s.clone(), size),
            "xlsx" | "ods" => view_xlsx(&p, rel.clone(), name.clone(), mime_s.clone(), size),
            "pptx" => view_pptx(&p, rel.clone(), name.clone(), mime_s.clone(), size),
            "epub" => view_epub(&p, rel.clone(), name.clone(), mime_s.clone(), size),
            "pdf" => view_pdf(&p, rel.clone(), name.clone(), mime_s.clone(), size),
            "png" | "jpg" | "jpeg" | "webp" | "gif" | "bmp" | "svg" => {
                view_image(&p, rel.clone(), name.clone(), &ext, mime_s.clone(), size)
            }
            "mp3" | "wav" | "flac" | "ogg" | "opus" | "m4a" | "aac" | "mp4" | "m4v" | "webm"
            | "mkv" => view_media(&p, rel.clone(), name.clone(), &ext, mime_s.clone(), size),
            "zip" => view_zip(&p, rel.clone(), name.clone(), mime_s.clone(), size),
            "ttf" | "otf" | "woff" | "woff2" => view_font(&p, rel.clone(), name.clone(), mime_s.clone(), size),
            _ => view_text(&p, rel.clone(), name.clone(), &ext, mime_s.clone(), size, chunk_offset, chunk_bytes),
        }
    });

    match res {
        Ok(payload) => Ok(payload),
        Err(_) => Ok(error_view(
            &p,
            rel,
            name,
            mime_s,
            size,
            "File parser caught an error on malformed input",
        )),
    }
}

fn view_text(
    p: &Path,
    rel: String,
    name: String,
    ext: &str,
    mime: String,
    size: u64,
    offset: u64,
    chunk_bytes: usize,
) -> ViewPayload {
    let cap = chunk_bytes.clamp(4096, 512 * 1024);
    let Ok(mut f) = File::open(p) else {
        return error_view(p, rel, name, mime, size, "Cannot open file");
    };
    let start = offset.min(size);
    let _ = f.seek(SeekFrom::Start(start));
    let mut buf = vec![0u8; cap];
    let n = f.read(&mut buf).unwrap_or(0);
    buf.truncate(n);

    // Check if binary garbage for unknown extensions
    if ext.is_empty() && buf.iter().take(512).filter(|&&b| b == 0).count() > 2 {
        return error_view(
            p,
            rel,
            name,
            mime,
            size,
            "Binary or unsupported file format",
        );
    }

    let content = String::from_utf8_lossy(&buf).into_owned();
    let has_more = start + (n as u64) < size;
    let is_md = ext == "md" || ext == "markdown";
    let rendered_html = if is_md && !has_more && start == 0 {
        Some(render_markdown_safe(&content))
    } else if is_md {
        Some(render_markdown_safe(&content))
    } else {
        None
    };

    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: if is_md { "markdown".into() } else { "text".into() },
        mime,
        size,
        editable: size <= 4 * 1024 * 1024,
        fidelity_banner: None,
        text: Some(TextChunkView {
            content,
            byte_offset: start,
            chunk_bytes: n,
            total_bytes: size,
            has_more,
            truncated: size > cap as u64,
            rendered_html,
            language: ext.to_string(),
        }),
        csv: None,
        docx: None,
        xlsx: None,
        pptx: None,
        epub: None,
        pdf: None,
        image: None,
        media: None,
        archive: None,
    }
}

fn view_csv(
    p: &Path,
    rel: String,
    name: String,
    mime: String,
    size: u64,
    offset: u64,
    chunk_bytes: usize,
) -> ViewPayload {
    let cap = chunk_bytes.clamp(8192, 256 * 1024);
    let Ok(mut f) = File::open(p) else {
        return error_view(p, rel, name, mime, size, "Cannot open CSV");
    };

    // Always read header line from start
    let mut head_buf = vec![0u8; 8192];
    let hn = f.read(&mut head_buf).unwrap_or(0);
    let head_str = String::from_utf8_lossy(&head_buf[..hn]);
    let first_line = head_str.lines().next().unwrap_or("");
    let mut headers = Vec::new();
    {
        let mut rdr = csv::ReaderBuilder::new()
            .has_headers(false)
            .from_reader(first_line.as_bytes());
        if let Some(Ok(rec)) = rdr.records().next() {
            headers = rec.iter().map(|s| s.to_string()).collect();
        }
    }

    let start = offset.min(size);
    let _ = f.seek(SeekFrom::Start(start));
    let mut buf = vec![0u8; cap];
    let n = f.read(&mut buf).unwrap_or(0);
    buf.truncate(n);
    let raw_chunk = String::from_utf8_lossy(&buf).into_owned();

    // If starting at > 0, drop partial first line and partial last line so rows align cleanly
    let slice_str: &str = if start > 0 {
        match raw_chunk.find('\n') {
            Some(idx) => &raw_chunk[idx + 1..],
            None => "",
        }
    } else {
        &raw_chunk
    };
    let slice_clean: &str = if start + (n as u64) < size {
        match slice_str.rfind('\n') {
            Some(idx) => &slice_str[..idx],
            None => slice_str,
        }
    } else {
        slice_str
    };

    let mut rows = Vec::new();
    let mut rdr = csv::ReaderBuilder::new()
        .has_headers(start == 0)
        .flexible(true)
        .from_reader(slice_clean.as_bytes());
    for rec in rdr.records().flatten().take(250) {
        rows.push(rec.iter().map(|s| s.to_string()).collect());
    }

    let has_more = start + (n as u64) < size;
    let editable = size <= 4 * 1024 * 1024;
    let text_preview = if editable && start == 0 {
        raw_chunk
    } else {
        slice_clean.chars().take(16_384).collect()
    };

    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: "csv".into(),
        mime,
        size,
        editable,
        fidelity_banner: if size > 4 * 1024 * 1024 {
            Some(format!(
                "Streaming chunked CSV view ({:.1} MB total; editing disabled >4 MB to protect RAM).",
                size as f64 / (1024.0 * 1024.0)
            ))
        } else {
            None
        },
        text: Some(TextChunkView {
            content: text_preview,
            byte_offset: start,
            chunk_bytes: n,
            total_bytes: size,
            has_more,
            truncated: size > cap as u64,
            rendered_html: None,
            language: "csv".into(),
        }),
        csv: Some(CsvView {
            headers,
            rows,
            total_rows_estimated: None,
            chunk_offset: start,
            has_more,
        }),
        docx: None,
        xlsx: None,
        pptx: None,
        epub: None,
        pdf: None,
        image: None,
        media: None,
        archive: None,
    }
}

fn view_docx(p: &Path, rel: String, name: String, mime: String, size: u64) -> ViewPayload {
    let Ok(bytes) = fs::read(p) else {
        return error_view(p, rel, name, mime, size, "Cannot read DOCX");
    };
    // Verify valid OOXML ZIP with [Content_Types].xml & word/document.xml
    {
        let Ok(mut arch) = zip::ZipArchive::new(Cursor::new(&bytes)) else {
            return error_view(p, rel, name, mime, size, "Malformed DOCX: not a valid ZIP package");
        };
        if arch.by_name("[Content_Types].xml").is_err() || arch.by_name("word/document.xml").is_err() {
            return error_view(
                p,
                rel,
                name,
                mime,
                size,
                "Malformed DOCX: missing [Content_Types].xml or word/document.xml",
            );
        }
    }

    let Ok(doc) = docx_rs::read_docx(&bytes) else {
        return error_view(p, rel, name, mime, size, "Malformed DOCX XML structure");
    };

    let mut paragraphs = Vec::new();
    let mut tables = Vec::new();
    let mut raw_lines = Vec::new();

    for child in &doc.document.children {
        match child {
            docx_rs::DocumentChild::Paragraph(para) => {
                let mut text = String::new();
                for pchild in &para.children {
                    if let docx_rs::ParagraphChild::Run(run) = pchild {
                        for rchild in &run.children {
                            if let docx_rs::RunChild::Text(t) = rchild {
                                text.push_str(&t.text);
                            }
                        }
                    }
                }
                let style = para
                    .property
                    .style
                    .as_ref()
                    .map(|s| s.val.clone())
                    .unwrap_or_else(|| "Normal".into());
                if !text.is_empty() {
                    raw_lines.push(text.clone());
                }
                paragraphs.push(DocxParagraph { style, text });
            }
            docx_rs::DocumentChild::Table(tbl) => {
                let mut rows_out = Vec::new();
                for tchild in &tbl.rows {
                    let docx_rs::TableChild::TableRow(row) = tchild;
                    let mut cells_out = Vec::new();
                    for rchild in &row.cells {
                        let docx_rs::TableRowChild::TableCell(cell) = rchild;
                        let mut ctext = String::new();
                        for cchild in &cell.children {
                            if let docx_rs::TableCellContent::Paragraph(para) = cchild {
                                for pchild in &para.children {
                                    if let docx_rs::ParagraphChild::Run(run) = pchild {
                                        for rc in &run.children {
                                            if let docx_rs::RunChild::Text(t) = rc {
                                                ctext.push_str(&t.text);
                                            }
                                        }
                                    }
                                }
                            }
                        }
                        cells_out.push(ctext);
                    }
                    rows_out.push(cells_out);
                }
                tables.push(rows_out);
            }
            _ => {}
        }
    }

    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: "docx".into(),
        mime,
        size,
        editable: true,
        fidelity_banner: Some(
            "OOXML v1 Structured Viewer/Editor: Preserves paragraphs, headings, and basic tables. Complex macros, floating graphics, tracked changes, and legacy .doc binaries are outside v1 scope.".into(),
        ),
        text: None,
        csv: None,
        docx: Some(DocxView {
            paragraphs,
            tables,
            raw_text: raw_lines.join("\n"),
        }),
        xlsx: None,
        pptx: None,
        epub: None,
        pdf: None,
        image: None,
        media: None,
        archive: None,
    }
}

fn view_xlsx(p: &Path, rel: String, name: String, mime: String, size: u64) -> ViewPayload {
    use calamine::{open_workbook_auto, Reader};
    let Ok(mut wb) = open_workbook_auto(p) else {
        return error_view(p, rel, name, mime, size, "Corrupt or unreadable spreadsheet");
    };
    let mut sheets = Vec::new();
    for sname in wb.sheet_names() {
        if let Ok(range) = wb.worksheet_range(&sname) {
            let total_rows = range.height();
            let mut rows = Vec::new();
            for r in range.rows().take(500) {
                rows.push(r.iter().map(|c| c.to_string()).collect());
            }
            sheets.push(XlsxSheet {
                name: sname,
                rows,
                total_rows,
            });
        }
    }
    if sheets.is_empty() {
        return error_view(p, rel, name, mime, size, "Workbook contains no readable sheets");
    }

    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: "xlsx".into(),
        mime,
        size,
        editable: p.extension().and_then(|e| e.to_str()) == Some("xlsx"),
        fidelity_banner: Some(
            "OOXML v1 Spreadsheet Viewer/Editor: Shows sheet data & allows v1 cell editing/save. Macros, pivot tables, and chart redraws are outside v1 scope.".into(),
        ),
        text: None,
        csv: None,
        docx: None,
        xlsx: Some(XlsxView { sheets }),
        pptx: None,
        epub: None,
        pdf: None,
        image: None,
        media: None,
        archive: None,
    }
}

fn extract_drawingml_text(xml_bytes: &[u8]) -> Vec<String> {
    let mut reader = XmlReader::from_reader(xml_bytes);
    reader.config_mut().trim_text(false);
    let mut lines = Vec::new();
    let mut cur_para = String::new();
    let mut in_text = false;
    loop {
        match reader.read_event() {
            Ok(Event::Start(e)) => {
                if e.local_name().as_ref() == b"t" {
                    in_text = true;
                } else if e.local_name().as_ref() == b"p" {
                    cur_para.clear();
                }
            }
            Ok(Event::Text(e)) if in_text => {
                if let Ok(t) = e.unescape() {
                    cur_para.push_str(&t);
                }
            }
            Ok(Event::End(e)) => {
                if e.local_name().as_ref() == b"t" {
                    in_text = false;
                } else if e.local_name().as_ref() == b"p" {
                    let tr = cur_para.trim().to_string();
                    if !tr.is_empty() {
                        lines.push(tr);
                    }
                    cur_para.clear();
                }
            }
            Ok(Event::Eof) | Err(_) => break,
            _ => {}
        }
    }
    lines
}

fn view_pptx(p: &Path, rel: String, name: String, mime: String, size: u64) -> ViewPayload {
    let Ok(f) = File::open(p) else {
        return error_view(p, rel, name, mime, size, "Cannot open PPTX");
    };
    let Ok(mut arch) = zip::ZipArchive::new(f) else {
        return error_view(p, rel, name, mime, size, "Corrupt PPTX archive");
    };
    let mut slide_names: Vec<(usize, String)> = Vec::new();
    for i in 0..arch.len() {
        if let Ok(ent) = arch.by_index(i) {
            let n = ent.name().to_string();
            if let Some(rest) = n.strip_prefix("ppt/slides/slide").and_then(|r| r.strip_suffix(".xml")) {
                if let Ok(num) = rest.parse::<usize>() {
                    slide_names.push((num, n));
                }
            }
        }
    }
    slide_names.sort_by_key(|x| x.0);
    if slide_names.is_empty() {
        return error_view(p, rel, name, mime, size, "PPTX has no slides");
    }

    let mut slides = Vec::new();
    for (idx, sname) in slide_names {
        let mut buf = Vec::new();
        if let Ok(mut ent) = arch.by_name(&sname) {
            let _ = ent.read_to_end(&mut buf);
        }
        let lines = extract_drawingml_text(&buf);
        let title = lines.first().cloned().unwrap_or_else(|| format!("Slide {}", idx));
        let body = if lines.len() > 1 { lines[1..].to_vec() } else { Vec::new() };

        let notes_name = format!("ppt/notesSlides/notesSlide{}.xml", idx);
        let notes = if let Ok(mut nent) = arch.by_name(&notes_name) {
            let mut nbuf = Vec::new();
            let _ = nent.read_to_end(&mut nbuf);
            extract_drawingml_text(&nbuf).join("\n")
        } else {
            String::new()
        };
        slides.push(PptxSlide {
            index: idx,
            title,
            body,
            notes,
        });
    }

    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: "pptx".into(),
        mime,
        size,
        editable: false,
        fidelity_banner: Some(
            "OOXML v1 Presentation Outline Viewer: Extracts slide titles, body text, and speaker notes. Transitions, animations, and vector SmartArt are outside v1 scope.".into(),
        ),
        text: None,
        csv: None,
        docx: None,
        xlsx: None,
        pptx: Some(PptxView { slides }),
        epub: None,
        pdf: None,
        image: None,
        media: None,
        archive: None,
    }
}

fn view_epub(p: &Path, rel: String, name: String, mime: String, size: u64) -> ViewPayload {
    let Ok(f) = File::open(p) else {
        return error_view(p, rel, name, mime, size, "Cannot open EPUB");
    };
    let Ok(mut arch) = zip::ZipArchive::new(f) else {
        return error_view(p, rel, name, mime, size, "Corrupt EPUB archive");
    };

    // Find all XHTML/HTML chapters sorted by name (or OEBPS/chapter_*)
    let mut chapter_files: Vec<String> = Vec::new();
    let mut title = name.clone();
    for i in 0..arch.len() {
        if let Ok(mut ent) = arch.by_index(i) {
            let n = ent.name().to_string();
            if n.ends_with(".opf") {
                let mut opf = String::new();
                if ent.read_to_string(&mut opf).is_ok() {
                    if let (Some(a), Some(b)) = (opf.find("<dc:title"), opf.find("</dc:title>")) {
                        if let Some(gt) = opf[a..b].find('>') {
                            title = opf[a + gt + 1..b].trim().to_string();
                        }
                    }
                }
            } else if (n.ends_with(".xhtml") || n.ends_with(".html")) && !n.ends_with("nav.xhtml") {
                chapter_files.push(n);
            }
        }
    }
    chapter_files.sort();

    let mut chapters = Vec::new();
    for href in chapter_files {
        let mut raw = String::new();
        if let Ok(mut ent) = arch.by_name(&href) {
            let _ = ent.read_to_string(&mut raw);
        }
        let body_html = if let (Some(a), Some(b)) = (raw.find("<body"), raw.rfind("</body>")) {
            if let Some(gt) = raw[a..b].find('>') {
                raw[a + gt + 1..b].to_string()
            } else {
                raw.clone()
            }
        } else {
            raw.clone()
        };
        let ch_title = if let (Some(a), Some(b)) = (raw.find("<title>"), raw.find("</title>")) {
            raw[a + 7..b].trim().to_string()
        } else {
            href.clone()
        };
        let safe_html = body_html
            .replace("<script", "&lt;script")
            .replace("</script>", "&lt;/script&gt;");
        let mut plain = String::new();
        let mut in_tag = false;
        for c in safe_html.chars() {
            match c {
                '<' => in_tag = true,
                '>' => {
                    in_tag = false;
                    plain.push(' ');
                }
                _ if !in_tag => plain.push(c),
                _ => {}
            }
        }
        chapters.push(EpubChapter {
            title: ch_title,
            href,
            html: safe_html,
            text: plain.split_whitespace().collect::<Vec<_>>().join(" "),
        });
    }

    if chapters.is_empty() {
        return error_view(p, rel, name, mime, size, "EPUB contains no chapters");
    }

    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: "epub".into(),
        mime,
        size,
        editable: false,
        fidelity_banner: None,
        text: None,
        csv: None,
        docx: None,
        xlsx: None,
        pptx: None,
        epub: Some(EpubView { title, chapters }),
        pdf: None,
        image: None,
        media: None,
        archive: None,
    }
}

fn find_tool(bin: &str) -> bool {
    Command::new(bin)
        .arg("--version")
        .output()
        .map(|o| o.status.success())
        .unwrap_or(false)
        || Command::new(bin)
            .arg("-v")
            .output()
            .map(|o| o.status.success() || !o.stderr.is_empty() || !o.stdout.is_empty())
            .unwrap_or(false)
}

fn view_pdf(p: &Path, rel: String, name: String, mime: String, size: u64) -> ViewPayload {
    let Ok(bytes) = fs::read(p) else {
        return error_view(p, rel, name, mime, size, "Cannot read PDF");
    };
    if bytes.len() < 16 || !bytes.starts_with(b"%PDF-") {
        return error_view(p, rel, name, mime, size, "Invalid PDF magic header");
    }
    let tail_start = bytes.len().saturating_sub(2048);
    let tail_s = String::from_utf8_lossy(&bytes[tail_start..]);
    let whole_s = String::from_utf8_lossy(&bytes);
    if !tail_s.contains("%%EOF") || (!whole_s.contains("xref") && !whole_s.contains("startxref")) {
        return error_view(
            p,
            rel,
            name,
            mime,
            size,
            "Truncated or corrupt PDF: missing xref or %%EOF",
        );
    }

    let mut tools = Vec::new();
    let has_qpdf = find_tool("qpdf");
    if has_qpdf {
        tools.push("qpdf".into());
    }
    let has_pdftotext = find_tool("pdftotext");
    if has_pdftotext {
        tools.push("pdftotext".into());
    }
    if find_tool("pdftoppm") {
        tools.push("pdftoppm".into());
    }

    let mut page_count = 0usize;
    if has_qpdf {
        if let Ok(out) = Command::new("qpdf").arg("--show-npages").arg(p).output() {
            if out.status.success() {
                page_count = String::from_utf8_lossy(&out.stdout).trim().parse().unwrap_or(0);
            }
        }
    }
    if page_count == 0 {
        // Pure-Rust fallback page counter: count `/Type /Page` (excluding `/Pages`)
        let norm = whole_s.replace('\n', " ").replace('\r', " ");
        for (idx, _) in norm.match_indices("/Type /Page") {
            let after = &norm[idx + 11..];
            if !after.starts_with('s') {
                page_count += 1;
            }
        }
        page_count = page_count.max(1);
    }

    let mut text_preview = String::new();
    if has_pdftotext {
        if let Ok(out) = Command::new("pdftotext").arg(p).arg("-").output() {
            if out.status.success() {
                text_preview = String::from_utf8_lossy(&out.stdout)
                    .chars()
                    .take(8000)
                    .collect();
            }
        }
    }
    if text_preview.is_empty() {
        text_preview = format!(
            "PDF {} ({} pages, {} bytes). Use embedded browser viewer or qpdf/pdftotext tools.",
            name, page_count, size
        );
    }

    let stream_url = format!("/api/v1/stream?path={}", url_enc(&p.to_string_lossy()));
    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name: name.clone(),
        kind: "pdf".into(),
        mime,
        size,
        editable: false,
        fidelity_banner: None,
        text: None,
        csv: None,
        docx: None,
        xlsx: None,
        pptx: None,
        epub: None,
        pdf: Some(PdfView {
            page_count,
            title: name,
            text_preview,
            tools_available: tools,
            stream_url,
        }),
        image: None,
        media: None,
        archive: None,
    }
}

fn extract_exif_from_bytes(bytes: &[u8], ext: &str) -> ImageExif {
    let mut exif = ImageExif {
        make: None,
        model: None,
        datetime: None,
        software: None,
        artist: None,
        description: None,
        gps_lat: None,
        gps_lon: None,
        exposure: None,
        f_number: None,
        iso: None,
        raw_tags: Vec::new(),
    };

    if let Ok(reader) = exif::Reader::new().read_from_container(&mut Cursor::new(bytes)) {
        for field in reader.fields() {
            let tag_name = field.tag.to_string();
            let val = field.display_value().with_unit(field).to_string();
            match field.tag {
                exif::Tag::Make => exif.make = Some(val.trim_matches('"').to_string()),
                exif::Tag::Model => exif.model = Some(val.trim_matches('"').to_string()),
                exif::Tag::DateTimeOriginal | exif::Tag::DateTime if exif.datetime.is_none() => {
                    exif.datetime = Some(val.trim_matches('"').to_string());
                }
                exif::Tag::Software => exif.software = Some(val.trim_matches('"').to_string()),
                exif::Tag::Artist => exif.artist = Some(val.trim_matches('"').to_string()),
                exif::Tag::ImageDescription => {
                    exif.description = Some(val.trim_matches('"').to_string())
                }
                exif::Tag::GPSLatitude => exif.gps_lat = Some(val.clone()),
                exif::Tag::GPSLongitude => exif.gps_lon = Some(val.clone()),
                exif::Tag::ExposureTime => exif.exposure = Some(val.clone()),
                exif::Tag::FNumber => exif.f_number = Some(val.clone()),
                exif::Tag::PhotographicSensitivity => exif.iso = Some(val.clone()),
                _ => {}
            }
            exif.raw_tags.push((tag_name, val));
        }
    }

    // PNG iTXt/tEXt fallback for PNG metadata chunks
    if ext == "png" && bytes.starts_with(b"\x89PNG\r\n\x1a\n") {
        let mut pos = 8usize;
        while pos + 12 <= bytes.len() {
            let len = u32::from_be_bytes([bytes[pos], bytes[pos + 1], bytes[pos + 2], bytes[pos + 3]]) as usize;
            let ctype = &bytes[pos + 4..pos + 8];
            let data_end = pos + 8 + len;
            if data_end + 4 > bytes.len() {
                break;
            }
            let cdata = &bytes[pos + 8..data_end];
            if ctype == b"iTXt" || ctype == b"tEXt" {
                if let Some(nul) = cdata.iter().position(|&b| b == 0) {
                    let key = String::from_utf8_lossy(&cdata[..nul]).into_owned();
                    let val_raw = if ctype == b"iTXt" {
                        // skip compression flag, method, lang\0, trans\0
                        let rest = &cdata[nul + 1..];
                        let parts: Vec<&[u8]> = rest.splitn(4, |&b| b == 0).collect();
                        String::from_utf8_lossy(parts.last().copied().unwrap_or(b"")).into_owned()
                    } else {
                        String::from_utf8_lossy(&cdata[nul + 1..]).into_owned()
                    };
                    if key == "CameraMake" && exif.make.is_none() {
                        exif.make = Some(val_raw.clone());
                    } else if key == "CameraModel" && exif.model.is_none() {
                        exif.model = Some(val_raw.clone());
                    } else if key == "Description" && exif.description.is_none() {
                        exif.description = Some(val_raw.clone());
                    }
                    if !key.is_empty() && !val_raw.is_empty() {
                        exif.raw_tags.push((key, val_raw));
                    }
                }
            }
            pos = data_end + 4;
        }
    }

    exif
}

fn view_image(
    p: &Path,
    rel: String,
    name: String,
    ext: &str,
    mime: String,
    size: u64,
) -> ViewPayload {
    if size == 0 {
        return error_view(p, rel, name, mime, size, "0-byte empty image file");
    }
    let Ok(bytes) = fs::read(p) else {
        return error_view(p, rel, name, mime, size, "Cannot read image");
    };

    let enc_p = url_enc(&p.to_string_lossy());
    let stream_url = format!("/api/v1/stream?path={}", enc_p);
    let thumb_url = format!("/api/v1/thumb?path={}", enc_p);

    if ext == "svg" {
        let s = String::from_utf8_lossy(&bytes);
        if !s.contains("<svg") {
            return error_view(p, rel, name, mime, size, "Invalid SVG document");
        }
        return ViewPayload {
            ok: true,
            error_code: None,
            message: None,
            path: p.to_string_lossy().into_owned(),
            rel_path: rel,
            name,
            kind: "image".into(),
            mime,
            size,
            editable: false,
            fidelity_banner: None,
            text: Some(TextChunkView {
                content: s.into_owned(),
                byte_offset: 0,
                chunk_bytes: bytes.len(),
                total_bytes: size,
                has_more: false,
                truncated: false,
                rendered_html: None,
                language: "xml".into(),
            }),
            csv: None,
            docx: None,
            xlsx: None,
            pptx: None,
            epub: None,
            pdf: None,
            image: Some(ImageView {
                width: 0,
                height: 0,
                format: "svg".into(),
                has_alpha: true,
                exif: extract_exif_from_bytes(&bytes, ext),
                stream_url,
                thumb_url,
            }),
            media: None,
            archive: None,
        };
    }

    let Ok(reader) = image::ImageReader::new(Cursor::new(&bytes)).with_guessed_format() else {
        return error_view(p, rel, name, mime, size, "Unrecognized image format");
    };
    let fmt = reader.format();
    let Ok(img) = reader.decode() else {
        return error_view(
            p,
            rel,
            name,
            mime,
            size,
            "Corrupt image payload or bad magic bytes",
        );
    };
    let (w, h) = img.dimensions();
    let has_alpha = img.color().has_alpha();
    let exif = extract_exif_from_bytes(&bytes, ext);

    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: "image".into(),
        mime,
        size,
        editable: true,
        fidelity_banner: None,
        text: None,
        csv: None,
        docx: None,
        xlsx: None,
        pptx: None,
        epub: None,
        pdf: None,
        image: Some(ImageView {
            width: w,
            height: h,
            format: fmt
                .map(|f| format!("{:?}", f).to_lowercase())
                .unwrap_or_else(|| ext.to_string()),
            has_alpha,
            exif,
            stream_url,
            thumb_url,
        }),
        media: None,
        archive: None,
    }
}

fn view_media(
    p: &Path,
    rel: String,
    name: String,
    ext: &str,
    mime: String,
    size: u64,
) -> ViewPayload {
    if size < 12 {
        return error_view(p, rel, name, mime, size, "Media file too small or truncated");
    }
    let Ok(mut f) = File::open(p) else {
        return error_view(p, rel, name, mime, size, "Cannot open media file");
    };
    let mut head = [0u8; 64];
    let n = f.read(&mut head).unwrap_or(0);
    let h = &head[..n];

    let mut duration_sec = None;
    let mut sample_rate = None;
    let mut channels = None;
    let mut codec = None;

    if ext == "wav" && h.len() >= 44 && &h[0..4] == b"RIFF" && &h[8..12] == b"WAVE" {
        let ch = u16::from_le_bytes([h[22], h[23]]);
        let sr = u32::from_le_bytes([h[24], h[25], h[26], h[27]]);
        let byte_rate = u32::from_le_bytes([h[28], h[29], h[30], h[31]]);
        channels = Some(ch);
        sample_rate = Some(sr);
        codec = Some("PCM".into());
        if byte_rate > 0 {
            duration_sec = Some(size.saturating_sub(44) as f64 / byte_rate as f64);
        }
    } else if ext == "flac" && h.starts_with(b"fLaC") {
        codec = Some("FLAC".into());
    } else if ext == "mp3" {
        codec = Some("MP3".into());
    } else if ext == "mp4" || ext == "m4v" {
        codec = Some("H.264/AAC".into());
    } else if ext == "webm" {
        codec = Some("VP8/VP9/Opus".into());
    }

    let is_video = matches!(ext, "mp4" | "m4v" | "webm" | "mkv");
    let stream_url = format!("/api/v1/stream?path={}", url_enc(&p.to_string_lossy()));

    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: if is_video { "video".into() } else { "audio".into() },
        mime,
        size,
        editable: false,
        fidelity_banner: None,
        text: None,
        csv: None,
        docx: None,
        xlsx: None,
        pptx: None,
        epub: None,
        pdf: None,
        image: None,
        media: Some(MediaView {
            media_type: if is_video { "video".into() } else { "audio".into() },
            format: ext.to_string(),
            duration_sec,
            codec,
            sample_rate,
            channels,
            stream_url,
        }),
        archive: None,
    }
}

fn view_zip(p: &Path, rel: String, name: String, mime: String, size: u64) -> ViewPayload {
    let Ok(f) = File::open(p) else {
        return error_view(p, rel, name, mime, size, "Cannot open archive");
    };
    let Ok(mut arch) = zip::ZipArchive::new(f) else {
        return error_view(
            p,
            rel,
            name,
            mime,
            size,
            "Corrupt ZIP archive (missing or invalid central directory)",
        );
    };

    let mut entries = Vec::new();
    let mut total_uncompressed = 0u64;
    for i in 0..arch.len() {
        if let Ok(ent) = arch.by_index(i) {
            let sz = ent.size();
            total_uncompressed += sz;
            entries.push(ArchiveEntry {
                name: ent.name().to_string(),
                size: sz,
                compressed_size: ent.compressed_size(),
                is_dir: ent.is_dir(),
            });
        }
    }

    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: "archive".into(),
        mime,
        size,
        editable: false,
        fidelity_banner: None,
        text: None,
        csv: None,
        docx: None,
        xlsx: None,
        pptx: None,
        epub: None,
        pdf: None,
        image: None,
        media: None,
        archive: Some(ArchiveView {
            format: "zip".into(),
            entries,
            total_uncompressed,
        }),
    }
}

fn view_font(p: &Path, rel: String, name: String, mime: String, size: u64) -> ViewPayload {
    let stream_url = format!("/api/v1/stream?path={}", url_enc(&p.to_string_lossy()));
    ViewPayload {
        ok: true,
        error_code: None,
        message: None,
        path: p.to_string_lossy().into_owned(),
        rel_path: rel,
        name,
        kind: "font".into(),
        mime,
        size,
        editable: false,
        fidelity_banner: None,
        text: Some(TextChunkView {
            content: stream_url,
            byte_offset: 0,
            chunk_bytes: 0,
            total_bytes: size,
            has_more: false,
            truncated: false,
            rendered_html: None,
            language: "font".into(),
        }),
        csv: None,
        docx: None,
        xlsx: None,
        pptx: None,
        epub: None,
        pdf: None,
        image: None,
        media: None,
        archive: None,
    }
}

/// Generate or return cached PNG thumbnail bytes for an image file.
pub fn generate_thumbnail(
    cfg: &FilesConfig,
    raw_path: &str,
    max_px: u32,
) -> Result<(Vec<u8>, String), CoreError> {
    let p = resolve_path(cfg, raw_path, false)?;
    let ext = p
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();
    if ext == "svg" {
        let bytes = fs::read(&p)?;
        return Ok((bytes, "image/svg+xml".into()));
    }

    let meta = fs::metadata(&p)?;
    if meta.len() == 0 {
        return Err(CoreError::corrupt("0-byte image cannot be thumbnailed"));
    }

    let mut hasher = Sha256::new();
    hasher.update(p.to_string_lossy().as_bytes());
    hasher.update(mtime_ms(&meta).to_le_bytes());
    hasher.update(max_px.to_le_bytes());
    let key = hex::encode(hasher.finalize());

    let thumb_dir = cfg.data_dir.join("thumbs");
    fs::create_dir_all(&thumb_dir)?;
    let cache_path = thumb_dir.join(format!("{}.png", key));
    if cache_path.exists() {
        return Ok((fs::read(&cache_path)?, "image/png".into()));
    }

    let bytes = fs::read(&p)?;
    let img = image::ImageReader::new(Cursor::new(&bytes))
        .with_guessed_format()
        .map_err(|e| CoreError::corrupt(e.to_string()))?
        .decode()
        .map_err(|e| CoreError::corrupt(e.to_string()))?;
    let thumb = img.thumbnail(max_px.clamp(64, 1024), max_px.clamp(64, 1024));
    let mut out = Vec::new();
    thumb
        .write_to(&mut Cursor::new(&mut out), ImageFormat::Png)
        .map_err(|e| CoreError::io(e.to_string()))?;
    let _ = atomic_write(&cache_path, &out);
    Ok((out, "image/png".into()))
}

/// Non-destructive image edit (rotate/crop/exposure) with optional EXIF-scrubbed export.
pub fn edit_image_export(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    raw_path: &str,
    rotate_deg: i32,
    crop: Option<(u32, u32, u32, u32)>,
    exposure: f32,
    scrub_exif: bool,
    out_raw: Option<&str>,
) -> Result<String, CoreError> {
    let src = resolve_path(cfg, raw_path, false)?;
    let bytes = fs::read(&src)?;
    let mut img: DynamicImage = image::ImageReader::new(Cursor::new(&bytes))
        .with_guessed_format()
        .map_err(|e| CoreError::corrupt(e.to_string()))?
        .decode()
        .map_err(|e| CoreError::corrupt(e.to_string()))?;

    match rotate_deg.rem_euclid(360) {
        90 => img = img.rotate90(),
        180 => img = img.rotate180(),
        270 => img = img.rotate270(),
        _ => {}
    }
    if let Some((cx, cy, cw, ch)) = crop {
        let (iw, ih) = img.dimensions();
        if cw > 0 && ch > 0 && cx + cw <= iw && cy + ch <= ih {
            img = img.crop_imm(cx, cy, cw, ch);
        }
    }
    if exposure.abs() > 0.01 {
        img = img.brighten((exposure * 40.0).round() as i32);
    }

    let dst = match out_raw {
        Some(o) if !o.trim().is_empty() => resolve_path(cfg, o, true)?,
        _ => {
            let parent = src.parent().unwrap();
            let stem = src.file_stem().and_then(|s| s.to_str()).unwrap_or("photo");
            let suffix = if scrub_exif { "_clean" } else { "_edited" };
            parent.join(format!("{}{}.png", stem, suffix))
        }
    };

    // Encoding through `image` crate inherently strips EXIF/GPS/comment chunks!
    let mut out = Vec::new();
    let fmt = if dst.extension().and_then(|e| e.to_str()) == Some("jpg") {
        ImageFormat::Jpeg
    } else {
        ImageFormat::Png
    };
    let _ = scrub_exif; // stripped cleanly by re-encoding
    img.write_to(&mut Cursor::new(&mut out), fmt)
        .map_err(|e| CoreError::io(e.to_string()))?;
    atomic_write(&dst, &out)?;
    engine.upsert_file(cfg, &dst);
    Ok(dst.to_string_lossy().into_owned())
}

/// Zip-Slip-safe ZIP extraction.
pub fn extract_zip_safe(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    raw_zip: &str,
    raw_dest: &str,
) -> Result<Vec<String>, CoreError> {
    let zip_p = resolve_path(cfg, raw_zip, false)?;
    let dest_dir = resolve_path(cfg, raw_dest, true)?;
    fs::create_dir_all(&dest_dir)?;
    let dest_canon = fs::canonicalize(&dest_dir)?;

    let f = File::open(&zip_p)?;
    let mut arch = zip::ZipArchive::new(f).map_err(|e| CoreError::corrupt(e.to_string()))?;
    let mut extracted = Vec::new();

    for i in 0..arch.len() {
        let mut entry = arch
            .by_index(i)
            .map_err(|e| CoreError::corrupt(e.to_string()))?;
        let Some(rel_entry) = entry.enclosed_name() else {
            return Err(CoreError::traversal(format!(
                "Zip-Slip blocked unsafe entry: {}",
                entry.name()
            )));
        };
        let out_p = dest_canon.join(rel_entry);
        if !out_p.starts_with(&dest_canon) {
            return Err(CoreError::traversal("Zip-Slip path escaped destination"));
        }
        if entry.is_dir() {
            fs::create_dir_all(&out_p)?;
        } else {
            if let Some(par) = out_p.parent() {
                fs::create_dir_all(par)?;
            }
            let mut buf = Vec::new();
            entry.read_to_end(&mut buf)?;
            atomic_write(&out_p, &buf)?;
            engine.upsert_file(cfg, &out_p);
            extracted.push(out_p.to_string_lossy().into_owned());
        }
    }
    Ok(extracted)
}

/// Save v1 structured DOCX paragraphs cleanly.
pub fn save_docx_v1(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    raw_path: &str,
    body_text: &str,
) -> Result<(), CoreError> {
    let mut docx = docx_rs::Docx::new();
    for line in body_text.lines() {
        docx = docx.add_paragraph(
            docx_rs::Paragraph::new().add_run(docx_rs::Run::new().add_text(line)),
        );
    }
    let mut buf = Vec::new();
    docx.build()
        .pack(&mut Cursor::new(&mut buf))
        .map_err(|e| CoreError::io(e.to_string()))?;
    save_text_op(cfg, engine, raw_path, &buf)?;
    Ok(())
}

/// Save v1 minimal standards-compliant XLSX workbook from 2D rows.
pub fn save_xlsx_v1(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    raw_path: &str,
    sheet_name: &str,
    rows: &[Vec<String>],
) -> Result<(), CoreError> {
    let mut buf = Vec::new();
    {
        let mut zw = zip::ZipWriter::new(Cursor::new(&mut buf));
        let opts = zip::write::SimpleFileOptions::default();

        zw.start_file("[Content_Types].xml", opts)
            .map_err(|e| CoreError::io(e.to_string()))?;
        zw.write_all(
            br#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>"#,
        )?;

        zw.start_file("_rels/.rels", opts)
            .map_err(|e| CoreError::io(e.to_string()))?;
        zw.write_all(
            br#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"#,
        )?;

        let clean_name = sheet_name
            .replace('&', "&amp;")
            .replace('<', "&lt;")
            .replace('"', "&quot;");
        zw.start_file("xl/workbook.xml", opts)
            .map_err(|e| CoreError::io(e.to_string()))?;
        zw.write_all(
            format!(
                r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets><sheet name="{}" sheetId="1" r:id="rId1"/></sheets>
</workbook>"#,
                if clean_name.is_empty() { "Sheet1" } else { &clean_name }
            )
            .as_bytes(),
        )?;

        zw.start_file("xl/_rels/workbook.xml.rels", opts)
            .map_err(|e| CoreError::io(e.to_string()))?;
        zw.write_all(
            br#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
</Relationships>"#,
        )?;

        let mut sheet_xml = String::from(
            r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>"#,
        );
        for (ri, row) in rows.iter().enumerate() {
            let r_num = ri + 1;
            sheet_xml.push_str(&format!("<row r=\"{}\">", r_num));
            for (ci, val) in row.iter().enumerate() {
                let col_letter = col_index_to_letters(ci);
                let cell_ref = format!("{}{}", col_letter, r_num);
                if let Ok(num) = val.trim().parse::<f64>() {
                    if num.is_finite() {
                        sheet_xml.push_str(&format!("<c r=\"{}\"><v>{}</v></c>", cell_ref, num));
                        continue;
                    }
                }
                let esc = val
                    .replace('&', "&amp;")
                    .replace('<', "&lt;")
                    .replace('>', "&gt;");
                sheet_xml.push_str(&format!(
                    "<c r=\"{}\" t=\"inlineStr\"><is><t>{}</t></is></c>",
                    cell_ref, esc
                ));
            }
            sheet_xml.push_str("</row>");
        }
        sheet_xml.push_str("</sheetData></worksheet>");
        zw.start_file("xl/worksheets/sheet1.xml", opts)
            .map_err(|e| CoreError::io(e.to_string()))?;
        zw.write_all(sheet_xml.as_bytes())?;
        zw.finish().map_err(|e| CoreError::io(e.to_string()))?;
    }
    save_text_op(cfg, engine, raw_path, &buf)?;
    Ok(())
}

fn col_index_to_letters(mut idx: usize) -> String {
    let mut s = String::new();
    loop {
        let rem = idx % 26;
        s.insert(0, (b'A' + rem as u8) as char);
        if idx < 26 {
            break;
        }
        idx = idx / 26 - 1;
    }
    s
}

/// qpdf lossless PDF operations (merge / split / rotate / compress).
pub fn pdf_qpdf_op(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    op: &str,
    inputs: &[String],
    out_raw: &str,
    rotate_deg: i32,
) -> Result<Vec<String>, CoreError> {
    if !find_tool("qpdf") {
        return Err(CoreError::invalid("qpdf tool not installed on this host"));
    }
    if inputs.is_empty() {
        return Err(CoreError::invalid("No input PDF provided"));
    }
    let out_p = resolve_path(cfg, out_raw, true)?;
    if let Some(par) = out_p.parent() {
        fs::create_dir_all(par)?;
    }

    let mut resolved_inputs = Vec::new();
    for inp in inputs {
        resolved_inputs.push(resolve_path(cfg, inp, false)?);
    }

    let mut produced = Vec::new();
    match op {
        "merge" => {
            let mut cmd = Command::new("qpdf");
            cmd.arg("--empty").arg("--pages");
            for p in &resolved_inputs {
                cmd.arg(p);
            }
            cmd.arg("--").arg(&out_p);
            let st = cmd.output()?;
            if !st.status.success() {
                return Err(CoreError::io(String::from_utf8_lossy(&st.stderr).into_owned()));
            }
            engine.upsert_file(cfg, &out_p);
            produced.push(out_p.to_string_lossy().into_owned());
        }
        "rotate" => {
            let rot = match rotate_deg {
                90 | 180 | 270 => format!("+{}", rotate_deg),
                _ => "+90".into(),
            };
            let st = Command::new("qpdf")
                .arg(&resolved_inputs[0])
                .arg(format!("--rotate={}:1-z", rot))
                .arg(&out_p)
                .output()?;
            if !st.status.success() {
                return Err(CoreError::io(String::from_utf8_lossy(&st.stderr).into_owned()));
            }
            engine.upsert_file(cfg, &out_p);
            produced.push(out_p.to_string_lossy().into_owned());
        }
        "compress" => {
            let st = Command::new("qpdf")
                .arg("--linearize")
                .arg("--compress-streams=y")
                .arg(&resolved_inputs[0])
                .arg(&out_p)
                .output()?;
            if !st.status.success() {
                return Err(CoreError::io(String::from_utf8_lossy(&st.stderr).into_owned()));
            }
            engine.upsert_file(cfg, &out_p);
            produced.push(out_p.to_string_lossy().into_owned());
        }
        "split" => {
            let st = Command::new("qpdf")
                .arg("--split-pages")
                .arg(&resolved_inputs[0])
                .arg(&out_p)
                .output()?;
            if !st.status.success() {
                return Err(CoreError::io(String::from_utf8_lossy(&st.stderr).into_owned()));
            }
            produced.push(out_p.to_string_lossy().into_owned());
        }
        _ => return Err(CoreError::invalid("Unsupported PDF operation")),
    }
    Ok(produced)
}

pub fn notes_list(cfg: &FilesConfig) -> Result<Vec<NoteEntry>, CoreError> {
    fs::create_dir_all(&cfg.notes_dir)?;
    let mut notes = Vec::new();
    for ent in fs::read_dir(&cfg.notes_dir)?.flatten() {
        let p = ent.path();
        if !p.is_file() {
            continue;
        }
        let ext = p.extension().and_then(|e| e.to_str()).unwrap_or("");
        if ext != "md" && ext != "txt" {
            continue;
        }
        let meta = fs::metadata(&p)?;
        let content = fs::read_to_string(&p).unwrap_or_default();
        let name = p
            .file_name()
            .and_then(|s| s.to_str())
            .unwrap_or("note.md")
            .to_string();
        let title = content
            .lines()
            .find(|l| !l.trim().is_empty())
            .map(|l| l.trim_start_matches('#').trim().to_string())
            .filter(|s| !s.is_empty())
            .unwrap_or_else(|| name.clone());
        let rendered_html = render_markdown_safe(&content);
        notes.push(NoteEntry {
            name,
            path: p.to_string_lossy().into_owned(),
            title,
            mtime_ms: mtime_ms(&meta),
            size: meta.len(),
            content,
            rendered_html,
        });
    }
    notes.sort_by(|a, b| b.mtime_ms.cmp(&a.mtime_ms));
    Ok(notes)
}

pub fn notes_save(
    cfg: &FilesConfig,
    engine: &SearchEngine,
    name_or_path: &str,
    content: &str,
) -> Result<NoteEntry, CoreError> {
    fs::create_dir_all(&cfg.notes_dir)?;
    let clean_name = Path::new(name_or_path)
        .file_name()
        .and_then(|s| s.to_str())
        .ok_or_else(|| CoreError::invalid("Invalid note name"))?;
    if clean_name.contains("..") || clean_name.is_empty() {
        return Err(CoreError::traversal("Invalid note name"));
    }
    let fname = if clean_name.ends_with(".md") || clean_name.ends_with(".txt") {
        clean_name.to_string()
    } else {
        format!("{}.md", clean_name)
    };
    let target = cfg.notes_dir.join(&fname);
    atomic_write(&target, content.as_bytes())?;
    engine.upsert_file(cfg, &target);
    let meta = fs::metadata(&target)?;
    let title = content
        .lines()
        .find(|l| !l.trim().is_empty())
        .map(|l| l.trim_start_matches('#').trim().to_string())
        .unwrap_or_else(|| fname.clone());
    Ok(NoteEntry {
        name: fname,
        path: target.to_string_lossy().into_owned(),
        title,
        mtime_ms: mtime_ms(&meta),
        size: meta.len(),
        content: content.to_string(),
        rendered_html: render_markdown_safe(content),
    })
}
