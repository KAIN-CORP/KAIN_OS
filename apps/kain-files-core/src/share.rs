use crate::ops::atomic_write;
use crate::types::{CoreError, ShareSessionInfo};
use chacha20poly1305::{
    aead::{Aead, KeyInit, OsRng},
    ChaCha20Poly1305, Nonce,
};
use rand::RngCore;
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use x25519_dalek::{PublicKey, StaticSecret};

struct SessionState {
    info: ShareSessionInfo,
}

pub struct ShareManager {
    inbox_dir: PathBuf,
    sessions: Arc<Mutex<HashMap<String, SessionState>>>,
}

impl ShareManager {
    pub fn new(data_dir: &PathBuf) -> Self {
        Self {
            inbox_dir: data_dir.join("share_inbox"),
            sessions: Arc::new(Mutex::new(HashMap::new())),
        }
    }

    pub fn start_receiver(&self) -> Result<ShareSessionInfo, CoreError> {
        std::fs::create_dir_all(&self.inbox_dir)?;
        let secret = StaticSecret::random_from_rng(OsRng);
        let pub_key = PublicKey::from(&secret);
        let listener = TcpListener::bind("127.0.0.1:0")?;
        let port = listener.local_addr()?.port();

        let mut sid_bytes = [0u8; 8];
        OsRng.fill_bytes(&mut sid_bytes);
        let session_id = hex::encode(sid_bytes);
        let info = ShareSessionInfo {
            session_id: session_id.clone(),
            port,
            public_key_hex: hex::encode(pub_key.as_bytes()),
            received_files: Vec::new(),
        };

        self.sessions.lock().unwrap().insert(
            session_id.clone(),
            SessionState { info: info.clone() },
        );

        let sessions_arc = self.sessions.clone();
        let inbox = self.inbox_dir.clone();
        let sid_clone = session_id.clone();

        std::thread::spawn(move || {
            // Accept up to 8 transfers for this session
            for stream_res in listener.incoming().take(8) {
                let Ok(mut stream) = stream_res else {
                    break;
                };
                if let Ok(saved_name) = handle_incoming(&mut stream, &secret, &inbox) {
                    if let Ok(mut map) = sessions_arc.lock() {
                        if let Some(st) = map.get_mut(&sid_clone) {
                            st.info.received_files.push(saved_name);
                        }
                    }
                }
            }
        });

        Ok(info)
    }

    pub fn send_file(
        &self,
        host: &str,
        port: u16,
        peer_pub_hex: &str,
        file_name: &str,
        bytes: &[u8],
    ) -> Result<String, CoreError> {
        let peer_bytes = hex::decode(peer_pub_hex.trim())
            .map_err(|e| CoreError::invalid(format!("Invalid peer public key hex: {}", e)))?;
        if peer_bytes.len() != 32 {
            return Err(CoreError::invalid("Peer public key must be 32 bytes"));
        }
        let mut pk_arr = [0u8; 32];
        pk_arr.copy_from_slice(&peer_bytes);
        let peer_pk = PublicKey::from(pk_arr);

        let eph_sec = StaticSecret::random_from_rng(OsRng);
        let eph_pk = PublicKey::from(&eph_sec);
        let shared = eph_sec.diffie_hellman(&peer_pk);

        let mut kdf = Sha256::new();
        kdf.update(b"KAIN-NEARBY-SHARE-V1");
        kdf.update(shared.as_bytes());
        let key_bytes: [u8; 32] = kdf.finalize().into();

        let cipher = ChaCha20Poly1305::new_from_slice(&key_bytes)
            .map_err(|e| CoreError::auth(e.to_string()))?;
        let mut nonce_bytes = [0u8; 12];
        OsRng.fill_bytes(&mut nonce_bytes);

        let clean_name = std::path::Path::new(file_name)
            .file_name()
            .and_then(|s| s.to_str())
            .unwrap_or("shared.bin");
        let name_b = clean_name.as_bytes();
        let mut payload = Vec::with_capacity(4 + name_b.len() + bytes.len());
        payload.extend_from_slice(&(name_b.len() as u32).to_be_bytes());
        payload.extend_from_slice(name_b);
        payload.extend_from_slice(bytes);

        let ct = cipher
            .encrypt(Nonce::from_slice(&nonce_bytes), payload.as_slice())
            .map_err(|e| CoreError::auth(e.to_string()))?;

        let mut stream = TcpStream::connect((host, port))?;
        stream.write_all(eph_pk.as_bytes())?;
        stream.write_all(&nonce_bytes)?;
        stream.write_all(&(ct.len() as u64).to_be_bytes())?;
        stream.write_all(&ct)?;
        stream.flush()?;

        let mut ack = [0u8; 2];
        let _ = stream.read_exact(&mut ack);
        if &ack != b"OK" {
            return Err(CoreError::io("Peer did not acknowledge transfer"));
        }
        Ok(clean_name.to_string())
    }

    pub fn session_status(&self, session_id: &str) -> Option<ShareSessionInfo> {
        self.sessions
            .lock()
            .ok()
            .and_then(|m| m.get(session_id).map(|s| s.info.clone()))
    }
}

fn handle_incoming(
    stream: &mut TcpStream,
    secret: &StaticSecret,
    inbox: &PathBuf,
) -> Result<String, CoreError> {
    let mut peer_pk_b = [0u8; 32];
    stream.read_exact(&mut peer_pk_b)?;
    let mut nonce_b = [0u8; 12];
    stream.read_exact(&mut nonce_b)?;
    let mut len_b = [0u8; 8];
    stream.read_exact(&mut len_b)?;
    let ct_len = u64::from_be_bytes(len_b) as usize;
    if ct_len > 64 * 1024 * 1024 {
        return Err(CoreError::invalid("Transfer too large"));
    }
    let mut ct = vec![0u8; ct_len];
    stream.read_exact(&mut ct)?;

    let shared = secret.diffie_hellman(&PublicKey::from(peer_pk_b));
    let mut kdf = Sha256::new();
    kdf.update(b"KAIN-NEARBY-SHARE-V1");
    kdf.update(shared.as_bytes());
    let key_bytes: [u8; 32] = kdf.finalize().into();

    let cipher = ChaCha20Poly1305::new_from_slice(&key_bytes)
        .map_err(|e| CoreError::auth(e.to_string()))?;
    let pt = cipher
        .decrypt(Nonce::from_slice(&nonce_b), ct.as_slice())
        .map_err(|_| CoreError::auth("Share AEAD verify failed"))?;

    if pt.len() < 4 {
        return Err(CoreError::corrupt("Malformed share frame"));
    }
    let nlen = u32::from_be_bytes([pt[0], pt[1], pt[2], pt[3]]) as usize;
    if 4 + nlen > pt.len() {
        return Err(CoreError::corrupt("Invalid filename frame"));
    }
    let raw_name = String::from_utf8_lossy(&pt[4..4 + nlen]).into_owned();
    let safe_name = std::path::Path::new(&raw_name)
        .file_name()
        .and_then(|s| s.to_str())
        .unwrap_or("shared.bin")
        .to_string();
    let dst = inbox.join(&safe_name);
    atomic_write(&dst, &pt[4 + nlen..])?;
    let _ = stream.write_all(b"OK");
    Ok(safe_name)
}
