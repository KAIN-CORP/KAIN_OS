pub mod index;
pub mod ops;
pub mod safe;
pub mod security;
pub mod share;
pub mod storage;
pub mod types;
pub mod viewers;

use index::SearchEngine;
use safe::SafeVault;
use share::ShareManager;
use std::path::PathBuf;
use types::{
    BatchRenameItem, ChecksumInfo, CoreError, FileEntry, FilesConfig, HealthInfo, ListQuery,
    ListResponse, MountInfo, NoteEntry, SafeEntry, SearchResponse, ShareSessionInfo, StatInfo,
    StorageAnalysis, TrashItem, UndoResult, ViewPayload,
};

pub struct KainFilesCore {
    pub cfg: FilesConfig,
    pub engine: SearchEngine,
    pub vault: SafeVault,
    pub share: ShareManager,
}

impl KainFilesCore {
    pub fn open(cfg: FilesConfig) -> Result<Self, CoreError> {
        let engine = SearchEngine::open(&cfg.data_dir)?;
        let _ = engine.reindex_all(&cfg);
        let vault = SafeVault::new(&cfg.data_dir);
        let share = ShareManager::new(&cfg.data_dir);
        Ok(Self {
            cfg,
            engine,
            vault,
            share,
        })
    }

    pub fn health(&self) -> HealthInfo {
        let index_count = *self.engine.last_index_count.lock().unwrap();
        let index_ms = *self.engine.last_index_ms.lock().unwrap();
        HealthInfo {
            ok: true,
            version: env!("CARGO_PKG_VERSION").to_string(),
            roots: self
                .cfg
                .roots
                .iter()
                .map(|r| r.to_string_lossy().into_owned())
                .collect(),
            notes_dir: self.cfg.notes_dir.to_string_lossy().into_owned(),
            index_count,
            index_ms,
            authd_present: SafeVault::authd_present(),
            safe_unlocked: self.vault.is_unlocked(),
        }
    }

    pub fn reindex(&self) -> Result<(usize, u64), CoreError> {
        self.engine.reindex_all(&self.cfg)
    }

    pub fn list(&self, query: &ListQuery) -> Result<ListResponse, CoreError> {
        ops::list_dir(&self.cfg, &self.engine, query)
    }

    pub fn search(&self, q: &str, limit: usize) -> Result<SearchResponse, CoreError> {
        self.engine.search(q, limit)
    }

    pub fn mkdir(&self, path: &str) -> Result<FileEntry, CoreError> {
        ops::mkdir_op(&self.cfg, &self.engine, path)
    }

    pub fn save(&self, path: &str, content: &[u8]) -> Result<FileEntry, CoreError> {
        ops::save_text_op(&self.cfg, &self.engine, path, content)
    }

    pub fn rename(&self, from: &str, to: &str) -> Result<FileEntry, CoreError> {
        ops::rename_op(&self.cfg, &self.engine, from, to)
    }

    pub fn copy(&self, from: &str, to: &str) -> Result<FileEntry, CoreError> {
        ops::copy_op(&self.cfg, &self.engine, from, to)
    }

    pub fn move_item(&self, from: &str, to: &str) -> Result<FileEntry, CoreError> {
        ops::move_op(&self.cfg, &self.engine, from, to)
    }

    pub fn batch_rename(
        &self,
        paths: &[String],
        pattern: &str,
        replace: &str,
        prefix: &str,
        suffix: &str,
    ) -> Result<Vec<BatchRenameItem>, CoreError> {
        ops::batch_rename_op(&self.cfg, &self.engine, paths, pattern, replace, prefix, suffix)
    }

    pub fn delete(&self, path: &str, permanent: bool) -> Result<Option<TrashItem>, CoreError> {
        ops::delete_op(&self.cfg, &self.engine, path, permanent)
    }

    pub fn trash_list(&self) -> Result<Vec<TrashItem>, CoreError> {
        ops::trash_list(&self.cfg)
    }

    pub fn trash_restore(&self, id: &str) -> Result<String, CoreError> {
        ops::trash_restore(&self.cfg, &self.engine, id)
    }

    pub fn trash_empty(&self) -> Result<usize, CoreError> {
        ops::trash_empty(&self.cfg)
    }

    pub fn undo(&self) -> Result<UndoResult, CoreError> {
        ops::undo_last(&self.cfg, &self.engine)
    }

    pub fn stat(&self, path: &str) -> Result<StatInfo, CoreError> {
        ops::stat_op(&self.cfg, path)
    }

    pub fn checksum(&self, path: &str) -> Result<ChecksumInfo, CoreError> {
        ops::checksum_op(&self.cfg, path)
    }

    pub fn view(
        &self,
        path: &str,
        offset: u64,
        chunk_bytes: usize,
    ) -> Result<ViewPayload, CoreError> {
        viewers::view_file(&self.cfg, path, offset, chunk_bytes)
    }

    pub fn thumbnail(&self, path: &str, max_px: u32) -> Result<(Vec<u8>, String), CoreError> {
        viewers::generate_thumbnail(&self.cfg, path, max_px)
    }

    pub fn edit_image(
        &self,
        path: &str,
        rotate_deg: i32,
        crop: Option<(u32, u32, u32, u32)>,
        exposure: f32,
        scrub_exif: bool,
        out_path: Option<&str>,
    ) -> Result<String, CoreError> {
        viewers::edit_image_export(
            &self.cfg,
            &self.engine,
            path,
            rotate_deg,
            crop,
            exposure,
            scrub_exif,
            out_path,
        )
    }

    pub fn extract_zip(&self, zip_path: &str, dest_dir: &str) -> Result<Vec<String>, CoreError> {
        viewers::extract_zip_safe(&self.cfg, &self.engine, zip_path, dest_dir)
    }

    pub fn save_docx(&self, path: &str, body_text: &str) -> Result<(), CoreError> {
        viewers::save_docx_v1(&self.cfg, &self.engine, path, body_text)
    }

    pub fn save_xlsx(
        &self,
        path: &str,
        sheet_name: &str,
        rows: &[Vec<String>],
    ) -> Result<(), CoreError> {
        viewers::save_xlsx_v1(&self.cfg, &self.engine, path, sheet_name, rows)
    }

    pub fn pdf_op(
        &self,
        op: &str,
        inputs: &[String],
        out_path: &str,
        rotate_deg: i32,
    ) -> Result<Vec<String>, CoreError> {
        viewers::pdf_qpdf_op(&self.cfg, &self.engine, op, inputs, out_path, rotate_deg)
    }

    pub fn notes_list(&self) -> Result<Vec<NoteEntry>, CoreError> {
        viewers::notes_list(&self.cfg)
    }

    pub fn notes_save(&self, name: &str, content: &str) -> Result<NoteEntry, CoreError> {
        viewers::notes_save(&self.cfg, &self.engine, name, content)
    }

    pub fn storage_analyze(&self) -> Result<StorageAnalysis, CoreError> {
        storage::analyze_storage(&self.cfg)
    }

    pub fn storage_clean(
        &self,
        remove_junk: bool,
        dedup_paths: &[String],
    ) -> Result<(usize, u64), CoreError> {
        let res = storage::clean_storage(&self.cfg, remove_junk, dedup_paths)?;
        let _ = self.reindex();
        Ok(res)
    }

    pub fn mounts(&self) -> Vec<MountInfo> {
        storage::list_mounts()
    }

    pub fn safe_unlock(&self, passphrase: &str) -> Result<Vec<SafeEntry>, CoreError> {
        self.vault.unlock(passphrase)
    }

    pub fn safe_lock(&self) {
        self.vault.lock();
    }

    pub fn safe_list(&self) -> Result<Vec<SafeEntry>, CoreError> {
        self.vault.list()
    }

    pub fn safe_seal_file(&self, path: &str) -> Result<SafeEntry, CoreError> {
        let p = security::resolve_path(&self.cfg, path, false)?;
        let bytes = std::fs::read(&p)?;
        let name = p
            .file_name()
            .and_then(|s| s.to_str())
            .unwrap_or("sealed.bin")
            .to_string();
        self.vault.seal_bytes(&name, &bytes)
    }

    pub fn safe_seal_bytes(&self, name: &str, bytes: &[u8]) -> Result<SafeEntry, CoreError> {
        self.vault.seal_bytes(name, bytes)
    }

    pub fn safe_open(&self, id: &str) -> Result<(SafeEntry, Vec<u8>), CoreError> {
        self.vault.open(id)
    }

    pub fn share_start(&self) -> Result<ShareSessionInfo, CoreError> {
        self.share.start_receiver()
    }

    pub fn share_send(
        &self,
        host: &str,
        port: u16,
        peer_pub_hex: &str,
        file_path: &str,
    ) -> Result<String, CoreError> {
        let p = security::resolve_path(&self.cfg, file_path, false)?;
        let bytes = std::fs::read(&p)?;
        let name = p
            .file_name()
            .and_then(|s| s.to_str())
            .unwrap_or("shared.bin")
            .to_string();
        self.share.send_file(host, port, peer_pub_hex, &name, &bytes)
    }

    pub fn share_status(&self, session_id: &str) -> Option<ShareSessionInfo> {
        self.share.session_status(session_id)
    }

    pub fn resolve_stream_path(&self, raw_path: &str) -> Result<PathBuf, CoreError> {
        security::resolve_path(&self.cfg, raw_path, false)
    }
}
