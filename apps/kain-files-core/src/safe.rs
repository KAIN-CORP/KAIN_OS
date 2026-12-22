use crate::index::classify_ext;
use crate::ops::atomic_write;
use crate::types::{CoreError, SafeEntry};
use argon2::{
    password_hash::{PasswordHash, PasswordHasher, PasswordVerifier, SaltString},
    Argon2,
};
use chacha20poly1305::{
    aead::{Aead, KeyInit, OsRng},
    ChaCha20Poly1305, Nonce,
};
use rand::RngCore;
use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::{SystemTime, UNIX_EPOCH};

#[derive(Debug, Clone, Serialize, Deserialize)]
struct SafeIndex {
    salt_b64: String,
    verifier_hash: String,
    entries: Vec<SafeEntry>,
}

pub struct SafeVault {
    safe_dir: PathBuf,
    key: Mutex<Option<[u8; 32]>>,
}

impl SafeVault {
    pub fn new(data_dir: &Path) -> Self {
        Self {
            safe_dir: data_dir.join("safe"),
            key: Mutex::new(None),
        }
    }

    pub fn authd_present() -> bool {
        Path::new("/run/kain/auth.sock").exists()
    }

    #[cfg(unix)]
    fn verify_with_authd(pin: &str) -> Result<bool, CoreError> {
        use std::io::{Read, Write};
        use std::os::unix::net::UnixStream;
        let mut stream = UnixStream::connect("/run/kain/auth.sock")
            .map_err(|e| CoreError::auth(format!("authd unreachable: {}", e)))?;
        let req = serde_json::json!({"cmd": "Unlock", "args": {"pin": pin}}).to_string() + "\n";
        stream.write_all(req.as_bytes())?;
        let mut resp = String::new();
        let _ = stream.read_to_string(&mut resp);
        Ok(resp.contains("\"ok\":true") || resp.contains("\"unlocked\":true") || resp.trim() == "true")
    }

    #[cfg(not(unix))]
    fn verify_with_authd(_pin: &str) -> Result<bool, CoreError> {
        Ok(false)
    }

    pub fn is_unlocked(&self) -> bool {
        self.key.lock().map(|g| g.is_some()).unwrap_or(false)
    }

    pub fn lock(&self) {
        if let Ok(mut g) = self.key.lock() {
            if let Some(mut k) = g.take() {
                k.fill(0);
            }
        }
    }

    fn index_path(&self) -> PathBuf {
        self.safe_dir.join("vault.json")
    }

    fn derive_key(passphrase: &str, salt_b64: &str) -> Result<[u8; 32], CoreError> {
        let mut out = [0u8; 32];
        let salt_bytes = base64::Engine::decode(&base64::engine::general_purpose::STANDARD, salt_b64)
            .map_err(|e| CoreError::corrupt(e.to_string()))?;
        Argon2::default()
            .hash_password_into(passphrase.as_bytes(), &salt_bytes, &mut out)
            .map_err(|e| CoreError::auth(format!("KDF failed: {}", e)))?;
        Ok(out)
    }

    pub fn unlock(&self, passphrase: &str) -> Result<Vec<SafeEntry>, CoreError> {
        if passphrase.trim().is_empty() {
            return Err(CoreError::auth("Passphrase cannot be empty"));
        }
        // If kain-authd socket is active on target OS, require authd unlock verification first
        if Self::authd_present() {
            if !Self::verify_with_authd(passphrase).unwrap_or(false) {
                return Err(CoreError::auth("Rejected by kain-authd"));
            }
        }

        fs::create_dir_all(&self.safe_dir)?;
        let idx_p = self.index_path();
        if !idx_p.exists() {
            let mut salt_raw = [0u8; 16];
            OsRng.fill_bytes(&mut salt_raw);
            let salt_b64 = base64::Engine::encode(&base64::engine::general_purpose::STANDARD, salt_raw);
            let salt_str = SaltString::encode_b64(&salt_raw)
                .map_err(|e| CoreError::auth(e.to_string()))?;
            let verifier_hash = Argon2::default()
                .hash_password(passphrase.as_bytes(), &salt_str)
                .map_err(|e| CoreError::auth(e.to_string()))?
                .to_string();
            let idx = SafeIndex {
                salt_b64: salt_b64.clone(),
                verifier_hash,
                entries: Vec::new(),
            };
            atomic_write(&idx_p, serde_json::to_string_pretty(&idx).unwrap().as_bytes())?;
            let key = Self::derive_key(passphrase, &salt_b64)?;
            *self.key.lock().unwrap() = Some(key);
            return Ok(Vec::new());
        }

        let raw = fs::read_to_string(&idx_p)?;
        let idx: SafeIndex =
            serde_json::from_str(&raw).map_err(|e| CoreError::corrupt(e.to_string()))?;
        let parsed = PasswordHash::new(&idx.verifier_hash)
            .map_err(|e| CoreError::corrupt(e.to_string()))?;
        Argon2::default()
            .verify_password(passphrase.as_bytes(), &parsed)
            .map_err(|_| CoreError::auth("Incorrect Safe Folder passphrase"))?;
        let key = Self::derive_key(passphrase, &idx.salt_b64)?;
        *self.key.lock().unwrap() = Some(key);
        Ok(idx.entries)
    }

    pub fn list(&self) -> Result<Vec<SafeEntry>, CoreError> {
        if !self.is_unlocked() {
            return Err(CoreError::auth("Safe Folder is locked"));
        }
        let idx_p = self.index_path();
        if !idx_p.exists() {
            return Ok(Vec::new());
        }
        let idx: SafeIndex = serde_json::from_str(&fs::read_to_string(&idx_p)?)
            .map_err(|e| CoreError::corrupt(e.to_string()))?;
        Ok(idx.entries)
    }

    pub fn seal_bytes(&self, name: &str, plaintext: &[u8]) -> Result<SafeEntry, CoreError> {
        let key = self
            .key
            .lock()
            .unwrap()
            .ok_or_else(|| CoreError::auth("Safe Folder is locked"))?;
        let cipher = ChaCha20Poly1305::new_from_slice(&key)
            .map_err(|e| CoreError::auth(e.to_string()))?;
        let mut nonce_bytes = [0u8; 12];
        OsRng.fill_bytes(&mut nonce_bytes);
        let nonce = Nonce::from_slice(&nonce_bytes);
        let ct = cipher
            .encrypt(nonce, plaintext)
            .map_err(|e| CoreError::auth(format!("AEAD encrypt failed: {}", e)))?;

        let mut blob = Vec::with_capacity(12 + ct.len());
        blob.extend_from_slice(&nonce_bytes);
        blob.extend_from_slice(&ct);

        let mut id_bytes = [0u8; 8];
        OsRng.fill_bytes(&mut id_bytes);
        let id = hex::encode(id_bytes);
        let blob_path = self.safe_dir.join(format!("{}.kainsafe", id));
        atomic_write(&blob_path, &blob)?;

        let ext = Path::new(name)
            .extension()
            .and_then(|e| e.to_str())
            .unwrap_or("");
        let (_, mime) = classify_ext(ext, false);
        let now_ms = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|d| d.as_millis() as i64)
            .unwrap_or(0);
        let entry = SafeEntry {
            id,
            name: name.to_string(),
            size: plaintext.len() as u64,
            sealed_at_ms: now_ms,
            mime: mime.to_string(),
        };

        let idx_p = self.index_path();
        let mut idx: SafeIndex = serde_json::from_str(&fs::read_to_string(&idx_p)?)
            .map_err(|e| CoreError::corrupt(e.to_string()))?;
        idx.entries.push(entry.clone());
        atomic_write(&idx_p, serde_json::to_string_pretty(&idx).unwrap().as_bytes())?;
        Ok(entry)
    }

    pub fn open(&self, id: &str) -> Result<(SafeEntry, Vec<u8>), CoreError> {
        if id.contains("..") || id.contains('/') || id.contains('\\') {
            return Err(CoreError::traversal("Invalid safe entry id"));
        }
        let key = self
            .key
            .lock()
            .unwrap()
            .ok_or_else(|| CoreError::auth("Safe Folder is locked"))?;
        let idx: SafeIndex = serde_json::from_str(&fs::read_to_string(self.index_path())?)
            .map_err(|e| CoreError::corrupt(e.to_string()))?;
        let entry = idx
            .entries
            .into_iter()
            .find(|e| e.id == id)
            .ok_or_else(|| CoreError::not_found("Safe entry not found"))?;
        let blob = fs::read(self.safe_dir.join(format!("{}.kainsafe", id)))?;
        if blob.len() < 12 {
            return Err(CoreError::corrupt("Corrupted Safe blob"));
        }
        let cipher = ChaCha20Poly1305::new_from_slice(&key)
            .map_err(|e| CoreError::auth(e.to_string()))?;
        let nonce = Nonce::from_slice(&blob[..12]);
        let pt = cipher
            .decrypt(nonce, &blob[12..])
            .map_err(|_| CoreError::auth("AEAD decryption/authentication failed"))?;
        Ok((entry, pt))
    }
}
