use axum::{
    body::Body,
    extract::{
        ws::{Message, WebSocket, WebSocketUpgrade},
        Query, State,
    },
    http::{header, HeaderMap, HeaderValue, Request, StatusCode},
    middleware::{self, Next},
    response::{Html, IntoResponse, Response},
    routing::{get, post},
    Json, Router,
};
use futures_util::{SinkExt, StreamExt};
use kain_files_core::{
    index::classify_ext,
    security::constant_time_eq,
    types::{CoreError, ErrorCode, ListQuery},
    KainFilesCore,
};
use serde::{Deserialize, Serialize};
use std::io::{Read, Seek, SeekFrom};
use std::net::SocketAddr;
use std::sync::{Arc, Mutex};
use tokio::sync::broadcast;

#[derive(Clone)]
pub struct BootOptions {
    pub initial_path: String,
    pub initial_tab: String,
    pub chooser: bool,
    pub chooser_multiple: bool,
    pub chooser_save: bool,
    pub chooser_title: String,
    pub chooser_accept: Vec<String>,
    pub dark_mode: bool,
}

#[derive(Clone)]
pub struct ServerState {
    pub core: Arc<KainFilesCore>,
    pub token: String,
    pub port: u16,
    pub boot: BootOptions,
    pub events_tx: broadcast::Sender<String>,
    pub chooser_result: Arc<Mutex<Option<Result<Vec<String>, ()>>>>,
}

const INDEX_HTML: &str = include_str!("../web/index.html");
const STYLES_CSS: &str = include_str!("../web/styles.css");
const APP_JS: &str = include_str!("../web/app.js");

fn extract_cookie(headers: &HeaderMap, name: &str) -> Option<String> {
    let raw = headers.get(header::COOKIE)?.to_str().ok()?;
    for part in raw.split(';') {
        let p = part.trim();
        if let Some((k, v)) = p.split_once('=') {
            if k.trim() == name {
                return Some(v.trim().to_string());
            }
        }
    }
    None
}

fn validate_loopback_headers(headers: &HeaderMap, port: u16) -> bool {
    if let Some(host) = headers.get(header::HOST).and_then(|v| v.to_str().ok()) {
        let h_ok = host == format!("127.0.0.1:{}", port)
            || host == format!("localhost:{}", port)
            || host == "127.0.0.1"
            || host == "localhost";
        if !h_ok {
            return false;
        }
    }
    if let Some(origin) = headers.get(header::ORIGIN).and_then(|v| v.to_str().ok()) {
        let o_ok = origin == format!("http://127.0.0.1:{}", port)
            || origin == format!("http://localhost:{}", port);
        if !o_ok {
            return false;
        }
    }
    true
}

fn is_authorized(headers: &HeaderMap, query_token: Option<&str>, expected: &str) -> bool {
    if let Some(qt) = query_token {
        if constant_time_eq(qt, expected) {
            return true;
        }
    }
    if let Some(xt) = headers.get("x-kain-token").and_then(|v| v.to_str().ok()) {
        if constant_time_eq(xt.trim(), expected) {
            return true;
        }
    }
    if let Some(auth) = headers.get(header::AUTHORIZATION).and_then(|v| v.to_str().ok()) {
        if let Some(bearer) = auth.strip_prefix("Bearer ").or_else(|| auth.strip_prefix("bearer ")) {
            if constant_time_eq(bearer.trim(), expected) {
                return true;
            }
        }
    }
    if let Some(c) = extract_cookie(headers, "kain_files_session") {
        if constant_time_eq(&c, expected) {
            return true;
        }
    }
    false
}

fn query_param(uri_query: Option<&str>, key: &str) -> Option<String> {
    let q = uri_query?;
    for pair in q.split('&') {
        if let Some((k, v)) = pair.split_once('=') {
            if k == key {
                return Some(v.to_string());
            }
        }
    }
    None
}

async fn auth_middleware(
    State(st): State<ServerState>,
    req: Request<Body>,
    next: Next,
) -> Response {
    if !validate_loopback_headers(req.headers(), st.port) {
        return (
            StatusCode::FORBIDDEN,
            Json(serde_json::json!({
                "ok": false,
                "error_code": "FORBIDDEN_ORIGIN",
                "message": "Invalid Host or Origin header"
            })),
        )
            .into_response();
    }

    let path = req.uri().path();
    let q_tok = query_param(req.uri().query(), "token");

    if path == "/" {
        if !is_authorized(req.headers(), q_tok.as_deref(), &st.token) {
            return (
                StatusCode::UNAUTHORIZED,
                "401 Unauthorized: valid KAIN Files launch token required",
            )
                .into_response();
        }
        let mut resp = next.run(req).await;
        let cookie = format!(
            "kain_files_session={}; HttpOnly; SameSite=Strict; Path=/",
            st.token
        );
        if let Ok(val) = HeaderValue::from_str(&cookie) {
            resp.headers_mut().insert(header::SET_COOKIE, val);
        }
        return resp;
    }

    if !is_authorized(req.headers(), q_tok.as_deref(), &st.token) {
        return (
            StatusCode::UNAUTHORIZED,
            Json(serde_json::json!({
                "ok": false,
                "error_code": "UNAUTHORIZED",
                "message": "Missing or invalid X-Kain-Token / Bearer / session cookie"
            })),
        )
            .into_response();
    }

    next.run(req).await
}

fn core_err_resp(e: CoreError) -> Response {
    let status = match e.code {
        ErrorCode::NotFound => StatusCode::NOT_FOUND,
        ErrorCode::PathTraversal => StatusCode::FORBIDDEN,
        ErrorCode::AuthRequired => StatusCode::UNAUTHORIZED,
        ErrorCode::AlreadyExists => StatusCode::CONFLICT,
        ErrorCode::InvalidInput => StatusCode::BAD_REQUEST,
        ErrorCode::CorruptOrUnsupported => StatusCode::OK,
        ErrorCode::IoError => StatusCode::INTERNAL_SERVER_ERROR,
    };
    (
        status,
        Json(serde_json::json!({
            "ok": false,
            "error_code": e.code,
            "message": e.message
        })),
    )
        .into_response()
}

fn emit_ws_event(st: &ServerState, kind: &str, path: &str) {
    let msg = serde_json::json!({ "event": kind, "path": path }).to_string();
    let _ = st.events_tx.send(msg);
}

async fn handle_index(State(st): State<ServerState>) -> impl IntoResponse {
    let boot_json = serde_json::json!({
        "initialPath": st.boot.initial_path,
        "initialTab": st.boot.initial_tab,
        "chooser": st.boot.chooser,
        "chooserMultiple": st.boot.chooser_multiple,
        "chooserSave": st.boot.chooser_save,
        "chooserTitle": st.boot.chooser_title,
        "chooserAccept": st.boot.chooser_accept,
        "darkMode": st.boot.dark_mode,
    })
    .to_string();
    let html = INDEX_HTML.replace("__KAIN_BOOT_JSON__", &boot_json);
    Html(html)
}

async fn handle_css() -> impl IntoResponse {
    (
        [(header::CONTENT_TYPE, "text/css; charset=utf-8")],
        STYLES_CSS,
    )
}

async fn handle_js() -> impl IntoResponse {
    (
        [(
            header::CONTENT_TYPE,
            "application/javascript; charset=utf-8",
        )],
        APP_JS,
    )
}

async fn api_health(State(st): State<ServerState>) -> impl IntoResponse {
    Json(st.core.health())
}

async fn api_list(
    State(st): State<ServerState>,
    Query(q): Query<ListQuery>,
) -> Response {
    match st.core.list(&q) {
        Ok(res) => Json(serde_json::json!({
            "ok": true,
            "path": res.path,
            "rel_path": res.rel_path,
            "entries": res.entries,
            "total": res.total,
            "offset": res.offset,
            "limit": res.limit,
            "storage": res.storage,
            "breadcrumbs": res.breadcrumbs,
        }))
        .into_response(),
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct SearchQ {
    q: Option<String>,
    limit: Option<usize>,
}

async fn api_search(State(st): State<ServerState>, Query(sq): Query<SearchQ>) -> Response {
    let q = sq.q.unwrap_or_default();
    let limit = sq.limit.unwrap_or(100);
    match st.core.search(&q, limit) {
        Ok(res) => Json(serde_json::json!({
            "ok": true,
            "query": res.query,
            "hits": res.hits,
            "elapsed_ms": res.elapsed_ms,
            "total_indexed": res.total_indexed,
        }))
        .into_response(),
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct PathBody {
    path: String,
}

async fn api_mkdir(State(st): State<ServerState>, Json(b): Json<PathBody>) -> Response {
    match st.core.mkdir(&b.path) {
        Ok(ent) => {
            emit_ws_event(&st, "mkdir", &ent.path);
            Json(serde_json::json!({ "ok": true, "entry": ent })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct PairBody {
    from: String,
    to: String,
}

async fn api_rename(State(st): State<ServerState>, Json(b): Json<PairBody>) -> Response {
    match st.core.rename(&b.from, &b.to) {
        Ok(ent) => {
            emit_ws_event(&st, "rename", &ent.path);
            Json(serde_json::json!({ "ok": true, "entry": ent })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

async fn api_copy(State(st): State<ServerState>, Json(b): Json<PairBody>) -> Response {
    match st.core.copy(&b.from, &b.to) {
        Ok(ent) => {
            emit_ws_event(&st, "copy", &ent.path);
            Json(serde_json::json!({ "ok": true, "entry": ent })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

async fn api_move(State(st): State<ServerState>, Json(b): Json<PairBody>) -> Response {
    match st.core.move_item(&b.from, &b.to) {
        Ok(ent) => {
            emit_ws_event(&st, "move", &ent.path);
            Json(serde_json::json!({ "ok": true, "entry": ent })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct BatchRenameBody {
    paths: Vec<String>,
    #[serde(default)]
    pattern: String,
    #[serde(default)]
    replace: String,
    #[serde(default)]
    prefix: String,
    #[serde(default)]
    suffix: String,
}

async fn api_batch_rename(
    State(st): State<ServerState>,
    Json(b): Json<BatchRenameBody>,
) -> Response {
    match st
        .core
        .batch_rename(&b.paths, &b.pattern, &b.replace, &b.prefix, &b.suffix)
    {
        Ok(items) => {
            emit_ws_event(&st, "batch_rename", "");
            Json(serde_json::json!({ "ok": true, "renamed": items })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct DeleteBody {
    path: String,
    #[serde(default)]
    permanent: bool,
}

async fn api_delete(State(st): State<ServerState>, Json(b): Json<DeleteBody>) -> Response {
    match st.core.delete(&b.path, b.permanent) {
        Ok(trash) => {
            emit_ws_event(&st, "delete", &b.path);
            Json(serde_json::json!({ "ok": true, "trash_item": trash })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

async fn api_trash_list(State(st): State<ServerState>) -> Response {
    match st.core.trash_list() {
        Ok(items) => Json(serde_json::json!({ "ok": true, "items": items })).into_response(),
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct IdBody {
    id: String,
}

async fn api_trash_restore(State(st): State<ServerState>, Json(b): Json<IdBody>) -> Response {
    match st.core.trash_restore(&b.id) {
        Ok(restored) => {
            emit_ws_event(&st, "trash_restore", &restored);
            Json(serde_json::json!({ "ok": true, "restored_path": restored })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

async fn api_trash_empty(State(st): State<ServerState>) -> Response {
    match st.core.trash_empty() {
        Ok(removed) => {
            emit_ws_event(&st, "trash_empty", "");
            Json(serde_json::json!({ "ok": true, "removed": removed })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

async fn api_undo(State(st): State<ServerState>) -> Response {
    match st.core.undo() {
        Ok(res) => {
            emit_ws_event(&st, "undo", res.restored_path.as_deref().unwrap_or(""));
            Json(res).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct PathQuery {
    path: String,
}

async fn api_stat(State(st): State<ServerState>, Query(q): Query<PathQuery>) -> Response {
    match st.core.stat(&q.path) {
        Ok(info) => Json(serde_json::json!({ "ok": true, "stat": info })).into_response(),
        Err(e) => core_err_resp(e),
    }
}

async fn api_checksum(State(st): State<ServerState>, Query(q): Query<PathQuery>) -> Response {
    match st.core.checksum(&q.path) {
        Ok(ck) => Json(serde_json::json!({ "ok": true, "checksum": ck })).into_response(),
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct ViewQ {
    path: String,
    offset: Option<u64>,
    chunk_bytes: Option<usize>,
}

async fn api_view(State(st): State<ServerState>, Query(q): Query<ViewQ>) -> Response {
    match st
        .core
        .view(&q.path, q.offset.unwrap_or(0), q.chunk_bytes.unwrap_or(131_072))
    {
        Ok(vp) => Json(vp).into_response(),
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct SaveBody {
    path: String,
    content: String,
}

async fn api_save(State(st): State<ServerState>, Json(b): Json<SaveBody>) -> Response {
    match st.core.save(&b.path, b.content.as_bytes()) {
        Ok(ent) => {
            emit_ws_event(&st, "save", &ent.path);
            Json(serde_json::json!({ "ok": true, "entry": ent })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct DocxSaveBody {
    path: String,
    body_text: String,
}

async fn api_docx_save(State(st): State<ServerState>, Json(b): Json<DocxSaveBody>) -> Response {
    match st.core.save_docx(&b.path, &b.body_text) {
        Ok(()) => {
            emit_ws_event(&st, "save", &b.path);
            Json(serde_json::json!({ "ok": true })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct XlsxSaveBody {
    path: String,
    #[serde(default)]
    sheet_name: String,
    rows: Vec<Vec<String>>,
}

async fn api_xlsx_save(State(st): State<ServerState>, Json(b): Json<XlsxSaveBody>) -> Response {
    match st.core.save_xlsx(&b.path, &b.sheet_name, &b.rows) {
        Ok(()) => {
            emit_ws_event(&st, "save", &b.path);
            Json(serde_json::json!({ "ok": true })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct PdfOpBody {
    inputs: Vec<String>,
    out_path: String,
    #[serde(default = "default_rot")]
    rotate_deg: i32,
}
fn default_rot() -> i32 {
    90
}

async fn api_pdf_op(st: ServerState, op: &str, b: PdfOpBody) -> Response {
    match st.core.pdf_op(op, &b.inputs, &b.out_path, b.rotate_deg) {
        Ok(outputs) => {
            emit_ws_event(&st, "pdf", &b.out_path);
            Json(serde_json::json!({ "ok": true, "outputs": outputs })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

async fn api_pdf_merge(State(st): State<ServerState>, Json(b): Json<PdfOpBody>) -> Response {
    api_pdf_op(st, "merge", b).await
}
async fn api_pdf_split(State(st): State<ServerState>, Json(b): Json<PdfOpBody>) -> Response {
    api_pdf_op(st, "split", b).await
}
async fn api_pdf_rotate(State(st): State<ServerState>, Json(b): Json<PdfOpBody>) -> Response {
    api_pdf_op(st, "rotate", b).await
}
async fn api_pdf_compress(State(st): State<ServerState>, Json(b): Json<PdfOpBody>) -> Response {
    api_pdf_op(st, "compress", b).await
}

#[derive(Deserialize)]
struct ThumbQ {
    path: String,
    size: Option<u32>,
}

async fn api_thumb(State(st): State<ServerState>, Query(q): Query<ThumbQ>) -> Response {
    match st.core.thumbnail(&q.path, q.size.unwrap_or(240)) {
        Ok((bytes, mime)) => Response::builder()
            .status(StatusCode::OK)
            .header(header::CONTENT_TYPE, mime)
            .body(Body::from(bytes))
            .unwrap_or_else(|_| StatusCode::INTERNAL_SERVER_ERROR.into_response()),
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct ImageEditBody {
    path: String,
    #[serde(default)]
    rotate_deg: i32,
    crop: Option<(u32, u32, u32, u32)>,
    #[serde(default)]
    exposure: f32,
    #[serde(default = "default_true")]
    scrub_exif: bool,
    out_path: Option<String>,
}
fn default_true() -> bool {
    true
}

async fn api_image_edit(State(st): State<ServerState>, Json(b): Json<ImageEditBody>) -> Response {
    match st.core.edit_image(
        &b.path,
        b.rotate_deg,
        b.crop,
        b.exposure,
        b.scrub_exif,
        b.out_path.as_deref(),
    ) {
        Ok(out) => {
            emit_ws_event(&st, "image_edit", &out);
            Json(serde_json::json!({ "ok": true, "out_path": out })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

/// HTTP 206 Partial Content Range streaming for audio, video, PDFs, and raw images/fonts.
async fn api_stream(
    State(st): State<ServerState>,
    headers: HeaderMap,
    Query(q): Query<PathQuery>,
) -> Response {
    let resolved = match st.core.resolve_stream_path(&q.path) {
        Ok(p) => p,
        Err(e) => return core_err_resp(e),
    };
    let Ok(mut f) = std::fs::File::open(&resolved) else {
        return StatusCode::NOT_FOUND.into_response();
    };
    let Ok(meta) = f.metadata() else {
        return StatusCode::INTERNAL_SERVER_ERROR.into_response();
    };
    let total = meta.len();
    let ext = resolved
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();
    let (_, mime) = classify_ext(&ext, false);

    if let Some(range_hdr) = headers.get(header::RANGE).and_then(|v| v.to_str().ok()) {
        if let Some(spec) = range_hdr.strip_prefix("bytes=") {
            let (s_str, e_str) = spec.split_once('-').unwrap_or((spec, ""));
            let start = s_str.trim().parse::<u64>().unwrap_or(0);
            let mut end = if e_str.trim().is_empty() {
                (start + 1024 * 1024 - 1).min(total.saturating_sub(1))
            } else {
                e_str.trim().parse::<u64>().unwrap_or(total.saturating_sub(1))
            };
            if total == 0 || start >= total {
                return Response::builder()
                    .status(StatusCode::RANGE_NOT_SATISFIABLE)
                    .header(header::CONTENT_RANGE, format!("bytes */{}", total))
                    .body(Body::empty())
                    .unwrap();
            }
            end = end.min(total - 1);
            let len = (end - start + 1).min(4 * 1024 * 1024);
            let mut buf = vec![0u8; len as usize];
            if f.seek(SeekFrom::Start(start)).is_err() {
                return StatusCode::INTERNAL_SERVER_ERROR.into_response();
            }
            let n = f.read(&mut buf).unwrap_or(0);
            buf.truncate(n);
            let actual_end = start + (n as u64).saturating_sub(1);
            return Response::builder()
                .status(StatusCode::PARTIAL_CONTENT)
                .header(header::CONTENT_TYPE, mime)
                .header(header::ACCEPT_RANGES, "bytes")
                .header(
                    header::CONTENT_RANGE,
                    format!("bytes {}-{}/{}", start, actual_end, total),
                )
                .header(header::CONTENT_LENGTH, n)
                .body(Body::from(buf))
                .unwrap();
        }
    }

    let mut all = Vec::new();
    if f.read_to_end(&mut all).is_err() {
        return StatusCode::INTERNAL_SERVER_ERROR.into_response();
    }
    Response::builder()
        .status(StatusCode::OK)
        .header(header::CONTENT_TYPE, mime)
        .header(header::ACCEPT_RANGES, "bytes")
        .header(header::CONTENT_LENGTH, all.len())
        .body(Body::from(all))
        .unwrap()
}

#[derive(Deserialize)]
struct ExtractBody {
    path: String,
    dest: String,
}

async fn api_archive_extract(State(st): State<ServerState>, Json(b): Json<ExtractBody>) -> Response {
    match st.core.extract_zip(&b.path, &b.dest) {
        Ok(files) => {
            emit_ws_event(&st, "extract", &b.dest);
            Json(serde_json::json!({ "ok": true, "extracted": files })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

async fn api_notes_list(State(st): State<ServerState>) -> Response {
    match st.core.notes_list() {
        Ok(notes) => Json(serde_json::json!({ "ok": true, "notes": notes })).into_response(),
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct NoteSaveBody {
    name: String,
    content: String,
}

async fn api_notes_save(State(st): State<ServerState>, Json(b): Json<NoteSaveBody>) -> Response {
    match st.core.notes_save(&b.name, &b.content) {
        Ok(note) => {
            emit_ws_event(&st, "notes_save", &note.path);
            Json(serde_json::json!({ "ok": true, "note": note })).into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

async fn api_storage_analyze(State(st): State<ServerState>) -> Response {
    match st.core.storage_analyze() {
        Ok(a) => Json(serde_json::json!({ "ok": true, "analysis": a })).into_response(),
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct CleanBody {
    #[serde(default = "default_true")]
    remove_junk: bool,
    #[serde(default)]
    dedup_paths: Vec<String>,
}

async fn api_storage_clean(State(st): State<ServerState>, Json(b): Json<CleanBody>) -> Response {
    match st.core.storage_clean(b.remove_junk, &b.dedup_paths) {
        Ok((removed, freed)) => {
            emit_ws_event(&st, "clean", "");
            Json(serde_json::json!({ "ok": true, "removed": removed, "freed_bytes": freed }))
                .into_response()
        }
        Err(e) => core_err_resp(e),
    }
}

async fn api_mounts(State(st): State<ServerState>) -> Response {
    Json(serde_json::json!({ "ok": true, "mounts": st.core.mounts() })).into_response()
}

#[derive(Deserialize)]
struct UnlockBody {
    passphrase: String,
}

async fn api_safe_unlock(State(st): State<ServerState>, Json(b): Json<UnlockBody>) -> Response {
    match st.core.safe_unlock(&b.passphrase) {
        Ok(entries) => Json(serde_json::json!({ "ok": true, "entries": entries })).into_response(),
        Err(e) => core_err_resp(e),
    }
}

async fn api_safe_lock(State(st): State<ServerState>) -> Response {
    st.core.safe_lock();
    Json(serde_json::json!({ "ok": true })).into_response()
}

#[derive(Deserialize)]
struct SealBody {
    path: Option<String>,
    name: Option<String>,
    content: Option<String>,
}

async fn api_safe_seal(State(st): State<ServerState>, Json(b): Json<SealBody>) -> Response {
    let res = if let Some(p) = &b.path {
        st.core.safe_seal_file(p)
    } else if let (Some(n), Some(c)) = (&b.name, &b.content) {
        st.core.safe_seal_bytes(n, c.as_bytes())
    } else {
        Err(CoreError::invalid("Provide path or name+content"))
    };
    match res {
        Ok(entry) => Json(serde_json::json!({ "ok": true, "entry": entry })).into_response(),
        Err(e) => core_err_resp(e),
    }
}

async fn api_safe_list(State(st): State<ServerState>) -> Response {
    match st.core.safe_list() {
        Ok(entries) => Json(serde_json::json!({ "ok": true, "entries": entries })).into_response(),
        Err(e) => core_err_resp(e),
    }
}

async fn api_safe_open(State(st): State<ServerState>, Query(q): Query<IdBody>) -> Response {
    match st.core.safe_open(&q.id) {
        Ok((entry, pt)) => Json(serde_json::json!({
            "ok": true,
            "entry": entry,
            "text": String::from_utf8_lossy(&pt),
        }))
        .into_response(),
        Err(e) => core_err_resp(e),
    }
}

async fn api_share_start(State(st): State<ServerState>) -> Response {
    match st.core.share_start() {
        Ok(sess) => Json(serde_json::json!({ "ok": true, "session": sess })).into_response(),
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct ShareSendBody {
    #[serde(default = "default_host")]
    host: String,
    port: u16,
    peer_pub_hex: String,
    path: String,
}
fn default_host() -> String {
    "127.0.0.1".into()
}

async fn api_share_send(State(st): State<ServerState>, Json(b): Json<ShareSendBody>) -> Response {
    match st
        .core
        .share_send(&b.host, b.port, &b.peer_pub_hex, &b.path)
    {
        Ok(name) => Json(serde_json::json!({ "ok": true, "sent_name": name })).into_response(),
        Err(e) => core_err_resp(e),
    }
}

#[derive(Deserialize)]
struct ShareStatQ {
    session_id: String,
}

async fn api_share_status(
    State(st): State<ServerState>,
    Query(q): Query<ShareStatQ>,
) -> Response {
    match st.core.share_status(&q.session_id) {
        Some(sess) => Json(serde_json::json!({ "ok": true, "session": sess })).into_response(),
        None => (
            StatusCode::NOT_FOUND,
            Json(serde_json::json!({ "ok": false, "message": "Unknown share session" })),
        )
            .into_response(),
    }
}

#[derive(Deserialize, Serialize)]
struct ChooserBody {
    #[serde(default)]
    selected: Vec<String>,
    #[serde(default)]
    cancelled: bool,
}

async fn api_chooser_complete(
    State(st): State<ServerState>,
    Json(b): Json<ChooserBody>,
) -> Response {
    if b.cancelled {
        *st.chooser_result.lock().unwrap() = Some(Err(()));
        return Json(serde_json::json!({ "ok": true, "cancelled": true })).into_response();
    }
    let mut canonical = Vec::new();
    for raw in b.selected {
        if let Ok(p) = st.core.resolve_stream_path(&raw) {
            let s = p.to_string_lossy().into_owned();
            notify_kain_portal_open(&s);
            canonical.push(s);
        }
    }
    *st.chooser_result.lock().unwrap() = Some(Ok(canonical.clone()));
    Json(serde_json::json!({ "ok": true, "selected": canonical })).into_response()
}

fn notify_kain_portal_open(path: &str) {
    #[cfg(unix)]
    {
        use std::io::Write;
        use std::os::unix::net::UnixStream;
        let sock_path = std::env::var("KAIN_PORTAL_SOCK")
            .unwrap_or_else(|_| "/run/kain/portal.sock".to_string());
        if let Ok(mut stream) = UnixStream::connect(sock_path) {
            let app = std::env::var("KAIN_PORTAL_CALLER")
                .unwrap_or_else(|_| "org.kainos.files".to_string());
            let _ = writeln!(stream, "CONTENT_OPEN {} {}", app, path);
        }
    }
    #[cfg(not(unix))]
    {
        let _ = path;
    }
}

async fn api_ws(State(st): State<ServerState>, ws: WebSocketUpgrade) -> Response {
    ws.on_upgrade(move |socket| handle_ws_conn(socket, st))
}

async fn handle_ws_conn(socket: WebSocket, st: ServerState) {
    let (mut sender, mut receiver) = socket.split();
    let mut rx = st.events_tx.subscribe();

    let hello = serde_json::json!({
        "event": "connected",
        "index_count": *st.core.engine.last_index_count.lock().unwrap(),
    })
    .to_string();
    let _ = sender.send(Message::Text(hello)).await;

    let send_task = tokio::spawn(async move {
        while let Ok(msg) = rx.recv().await {
            if sender.send(Message::Text(msg)).await.is_err() {
                break;
            }
        }
    });

    while let Some(Ok(msg)) = receiver.next().await {
        if let Message::Close(_) = msg {
            break;
        }
    }
    send_task.abort();
}

pub fn build_router(state: ServerState) -> Router {
    Router::new()
        .route("/", get(handle_index))
        .route("/styles.css", get(handle_css))
        .route("/app.js", get(handle_js))
        .route("/api/v1/health", get(api_health))
        .route("/api/v1/list", get(api_list))
        .route("/api/v1/search", get(api_search))
        .route("/api/v1/mkdir", post(api_mkdir))
        .route("/api/v1/rename", post(api_rename))
        .route("/api/v1/copy", post(api_copy))
        .route("/api/v1/move", post(api_move))
        .route("/api/v1/batch-rename", post(api_batch_rename))
        .route("/api/v1/delete", post(api_delete))
        .route("/api/v1/trash", get(api_trash_list))
        .route("/api/v1/trash/restore", post(api_trash_restore))
        .route("/api/v1/trash/empty", post(api_trash_empty))
        .route("/api/v1/undo", post(api_undo))
        .route("/api/v1/stat", get(api_stat))
        .route("/api/v1/checksum", get(api_checksum))
        .route("/api/v1/view", get(api_view))
        .route("/api/v1/save", post(api_save))
        .route("/api/v1/docx/save", post(api_docx_save))
        .route("/api/v1/xlsx/save", post(api_xlsx_save))
        .route("/api/v1/pdf/merge", post(api_pdf_merge))
        .route("/api/v1/pdf/split", post(api_pdf_split))
        .route("/api/v1/pdf/rotate", post(api_pdf_rotate))
        .route("/api/v1/pdf/compress", post(api_pdf_compress))
        .route("/api/v1/thumb", get(api_thumb))
        .route("/api/v1/image/edit", post(api_image_edit))
        .route("/api/v1/stream", get(api_stream))
        .route("/api/v1/archive/extract", post(api_archive_extract))
        .route("/api/v1/notes", get(api_notes_list))
        .route("/api/v1/notes/save", post(api_notes_save))
        .route("/api/v1/storage/analyze", get(api_storage_analyze))
        .route("/api/v1/storage/clean", post(api_storage_clean))
        .route("/api/v1/mounts", get(api_mounts))
        .route("/api/v1/safe/unlock", post(api_safe_unlock))
        .route("/api/v1/safe/lock", post(api_safe_lock))
        .route("/api/v1/safe/seal", post(api_safe_seal))
        .route("/api/v1/safe/list", get(api_safe_list))
        .route("/api/v1/safe/open", get(api_safe_open))
        .route("/api/v1/share/start", post(api_share_start))
        .route("/api/v1/share/send", post(api_share_send))
        .route("/api/v1/share/status", get(api_share_status))
        .route("/api/v1/chooser/complete", post(api_chooser_complete))
        .route("/api/v1/ws", get(api_ws))
        .layer(middleware::from_fn_with_state(
            state.clone(),
            auth_middleware,
        ))
        .with_state(state)
}

pub async fn start_loopback_server(
    core: Arc<KainFilesCore>,
    token: String,
    requested_port: u16,
    boot: BootOptions,
) -> Result<(u16, ServerState, tokio::task::JoinHandle<()>), std::io::Error> {
    let addr = SocketAddr::from(([127, 0, 0, 1], requested_port));
    let listener = tokio::net::TcpListener::bind(addr).await?;
    let port = listener.local_addr()?.port();
    let (events_tx, _) = broadcast::channel(64);
    let state = ServerState {
        core,
        token,
        port,
        boot,
        events_tx,
        chooser_result: Arc::new(Mutex::new(None)),
    };
    let app = build_router(state.clone());
    let handle = tokio::spawn(async move {
        let _ = axum::serve(listener, app).await;
    });
    Ok((port, state, handle))
}
