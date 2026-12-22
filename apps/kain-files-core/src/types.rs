use serde::{Deserialize, Serialize};
use std::fmt;
use std::path::PathBuf;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum ErrorCode {
    CorruptOrUnsupported,
    NotFound,
    PathTraversal,
    AlreadyExists,
    AuthRequired,
    InvalidInput,
    IoError,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CoreError {
    pub code: ErrorCode,
    pub message: String,
}

impl CoreError {
    pub fn new(code: ErrorCode, msg: impl Into<String>) -> Self {
        Self {
            code,
            message: msg.into(),
        }
    }

    pub fn corrupt(msg: impl Into<String>) -> Self {
        Self::new(ErrorCode::CorruptOrUnsupported, msg)
    }

    pub fn not_found(msg: impl Into<String>) -> Self {
        Self::new(ErrorCode::NotFound, msg)
    }

    pub fn traversal(msg: impl Into<String>) -> Self {
        Self::new(ErrorCode::PathTraversal, msg)
    }

    pub fn invalid(msg: impl Into<String>) -> Self {
        Self::new(ErrorCode::InvalidInput, msg)
    }

    pub fn auth(msg: impl Into<String>) -> Self {
        Self::new(ErrorCode::AuthRequired, msg)
    }

    pub fn io(msg: impl Into<String>) -> Self {
        Self::new(ErrorCode::IoError, msg)
    }
}

impl fmt::Display for CoreError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{:?}: {}", self.code, self.message)
    }
}

impl std::error::Error for CoreError {}

impl From<std::io::Error> for CoreError {
    fn from(e: std::io::Error) -> Self {
        match e.kind() {
            std::io::ErrorKind::NotFound => CoreError::not_found(e.to_string()),
            std::io::ErrorKind::AlreadyExists => {
                CoreError::new(ErrorCode::AlreadyExists, e.to_string())
            }
            std::io::ErrorKind::PermissionDenied => CoreError::auth(e.to_string()),
            _ => CoreError::io(e.to_string()),
        }
    }
}

#[derive(Debug, Clone)]
pub struct FilesConfig {
    pub roots: Vec<PathBuf>,
    pub data_dir: PathBuf,
    pub notes_dir: PathBuf,
    pub strict_roots: bool,
}

impl FilesConfig {
    pub fn for_root(root: PathBuf, data_dir: PathBuf) -> Self {
        let notes_dir = if root.join("notes").is_dir() {
            root.join("notes")
        } else {
            data_dir.join("notes")
        };
        Self {
            roots: vec![root],
            data_dir,
            notes_dir,
            strict_roots: true,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FileEntry {
    pub path: String,
    pub rel_path: String,
    pub name: String,
    pub is_dir: bool,
    pub size: u64,
    pub mtime_ms: i64,
    pub ext: String,
    pub category: String,
    pub mime: String,
    pub readonly: bool,
    pub hidden: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Breadcrumb {
    pub name: String,
    pub path: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StorageSummary {
    pub total_bytes: u64,
    pub avail_bytes: u64,
    pub used_bytes: u64,
    pub label: String,
}

#[derive(Debug, Clone, Default, Deserialize)]
pub struct ListQuery {
    pub path: Option<String>,
    pub offset: Option<usize>,
    pub limit: Option<usize>,
    pub sort: Option<String>,
    pub order: Option<String>,
    pub filter: Option<String>,
    pub category: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ListResponse {
    pub path: String,
    pub rel_path: String,
    pub entries: Vec<FileEntry>,
    pub total: usize,
    pub offset: usize,
    pub limit: usize,
    pub storage: StorageSummary,
    pub breadcrumbs: Vec<Breadcrumb>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchHit {
    pub path: String,
    pub rel_path: String,
    pub name: String,
    pub is_dir: bool,
    pub size: u64,
    pub mtime_ms: i64,
    pub category: String,
    pub snippet: String,
    pub score: f32,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchResponse {
    pub query: String,
    pub hits: Vec<SearchHit>,
    pub elapsed_ms: u64,
    pub total_indexed: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StatInfo {
    pub path: String,
    pub rel_path: String,
    pub name: String,
    pub is_dir: bool,
    pub is_symlink: bool,
    pub size: u64,
    pub mtime_ms: i64,
    pub created_ms: i64,
    pub ext: String,
    pub category: String,
    pub mime: String,
    pub readonly: bool,
    pub mode_octal: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ChecksumInfo {
    pub path: String,
    pub size: u64,
    pub sha256: String,
    pub blake3: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TrashItem {
    pub id: String,
    pub name: String,
    pub original_path: String,
    pub deleted_at: String,
    pub expires_at: String,
    pub size: u64,
    pub is_dir: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct UndoResult {
    pub ok: bool,
    pub op: String,
    pub summary: String,
    pub restored_path: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BatchRenameItem {
    pub from: String,
    pub to: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TextChunkView {
    pub content: String,
    pub byte_offset: u64,
    pub chunk_bytes: usize,
    pub total_bytes: u64,
    pub has_more: bool,
    pub truncated: bool,
    pub rendered_html: Option<String>,
    pub language: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CsvView {
    pub headers: Vec<String>,
    pub rows: Vec<Vec<String>>,
    pub total_rows_estimated: Option<usize>,
    pub chunk_offset: u64,
    pub has_more: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DocxParagraph {
    pub style: String,
    pub text: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DocxView {
    pub paragraphs: Vec<DocxParagraph>,
    pub tables: Vec<Vec<Vec<String>>>,
    pub raw_text: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct XlsxSheet {
    pub name: String,
    pub rows: Vec<Vec<String>>,
    pub total_rows: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct XlsxView {
    pub sheets: Vec<XlsxSheet>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PptxSlide {
    pub index: usize,
    pub title: String,
    pub body: Vec<String>,
    pub notes: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PptxView {
    pub slides: Vec<PptxSlide>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EpubChapter {
    pub title: String,
    pub href: String,
    pub html: String,
    pub text: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EpubView {
    pub title: String,
    pub chapters: Vec<EpubChapter>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PdfView {
    pub page_count: usize,
    pub title: String,
    pub text_preview: String,
    pub tools_available: Vec<String>,
    pub stream_url: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ImageExif {
    pub make: Option<String>,
    pub model: Option<String>,
    pub datetime: Option<String>,
    pub software: Option<String>,
    pub artist: Option<String>,
    pub description: Option<String>,
    pub gps_lat: Option<String>,
    pub gps_lon: Option<String>,
    pub exposure: Option<String>,
    pub f_number: Option<String>,
    pub iso: Option<String>,
    pub raw_tags: Vec<(String, String)>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ImageView {
    pub width: u32,
    pub height: u32,
    pub format: String,
    pub has_alpha: bool,
    pub exif: ImageExif,
    pub stream_url: String,
    pub thumb_url: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MediaView {
    pub media_type: String,
    pub format: String,
    pub duration_sec: Option<f64>,
    pub codec: Option<String>,
    pub sample_rate: Option<u32>,
    pub channels: Option<u16>,
    pub stream_url: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ArchiveEntry {
    pub name: String,
    pub size: u64,
    pub compressed_size: u64,
    pub is_dir: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ArchiveView {
    pub format: String,
    pub entries: Vec<ArchiveEntry>,
    pub total_uncompressed: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ViewPayload {
    pub ok: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub error_code: Option<ErrorCode>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub message: Option<String>,
    pub path: String,
    pub rel_path: String,
    pub name: String,
    pub kind: String,
    pub mime: String,
    pub size: u64,
    pub editable: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub fidelity_banner: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub text: Option<TextChunkView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub csv: Option<CsvView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub docx: Option<DocxView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub xlsx: Option<XlsxView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pptx: Option<PptxView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub epub: Option<EpubView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pdf: Option<PdfView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub image: Option<ImageView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub media: Option<MediaView>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub archive: Option<ArchiveView>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CategoryBreakdown {
    pub category: String,
    pub count: usize,
    pub bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DuplicateGroup {
    pub sha256: String,
    pub size: u64,
    pub paths: Vec<String>,
    pub reclaimable_bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StorageAnalysis {
    pub storage: StorageSummary,
    pub scanned_files: usize,
    pub scanned_bytes: u64,
    pub categories: Vec<CategoryBreakdown>,
    pub largest_files: Vec<FileEntry>,
    pub duplicates: Vec<DuplicateGroup>,
    pub junk_files: Vec<String>,
    pub junk_bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MountInfo {
    pub device: String,
    pub mountpoint: String,
    pub fstype: String,
    pub options: String,
    pub removable: bool,
    pub total_bytes: u64,
    pub avail_bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct NoteEntry {
    pub name: String,
    pub path: String,
    pub title: String,
    pub mtime_ms: i64,
    pub size: u64,
    pub content: String,
    pub rendered_html: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SafeEntry {
    pub id: String,
    pub name: String,
    pub size: u64,
    pub sealed_at_ms: i64,
    pub mime: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ShareSessionInfo {
    pub session_id: String,
    pub port: u16,
    pub public_key_hex: String,
    pub received_files: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HealthInfo {
    pub ok: bool,
    pub version: String,
    pub roots: Vec<String>,
    pub notes_dir: String,
    pub index_count: usize,
    pub index_ms: u64,
    pub authd_present: bool,
    pub safe_unlocked: bool,
}
