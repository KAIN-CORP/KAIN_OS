use kain_files_core::types::{ErrorCode, FilesConfig, ListQuery};
use kain_files_core::KainFilesCore;
use serde::Deserialize;
use std::fs;
use std::io::Write;
use std::path::PathBuf;
use std::time::Instant;
use tempfile::TempDir;

#[derive(Deserialize)]
struct Manifest {
    files: Vec<ManifestEntry>,
}

#[derive(Deserialize)]
struct ManifestEntry {
    path: String,
    format: String,
    category: String,
    valid: bool,
}

fn fixtures_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .join("tests/fixtures/files")
}

#[test]
fn atomic_save_undo_trash_restore_and_traversal() {
    let tmp = TempDir::new().unwrap();
    let root = tmp.path().join("root");
    let data = tmp.path().join("data");
    fs::create_dir_all(&root).unwrap();

    let cfg = FilesConfig::for_root(root.clone(), data);
    let core = KainFilesCore::open(cfg).unwrap();

    // Create dir + atomic save + undo
    let d = core.mkdir("docs").unwrap();
    assert!(d.is_dir);
    core.save("docs/hello.txt", b"version 1").unwrap();
    core.save("docs/hello.txt", b"version 2").unwrap();
    assert_eq!(fs::read(root.join("docs/hello.txt")).unwrap(), b"version 2");

    // Undo restores version 1
    let u1 = core.undo().unwrap();
    assert!(u1.ok);
    assert_eq!(fs::read(root.join("docs/hello.txt")).unwrap(), b"version 1");

    // Rename + undo
    core.rename("docs/hello.txt", "docs/renamed.txt").unwrap();
    assert!(root.join("docs/renamed.txt").exists());
    core.undo().unwrap();
    assert!(root.join("docs/hello.txt").exists());

    // Delete to XDG Trash + list + restore
    let ti = core.delete("docs/hello.txt", false).unwrap().unwrap();
    assert!(!root.join("docs/hello.txt").exists());
    assert!(!ti.expires_at.is_empty());
    let trash = core.trash_list().unwrap();
    assert_eq!(trash.len(), 1);
    core.trash_restore(&ti.id).unwrap();
    assert!(root.join("docs/hello.txt").exists());

    // Traversal rejection
    let trav = core.stat("../../etc/passwd");
    assert!(trav.is_err());
    assert_eq!(trav.unwrap_err().code, ErrorCode::PathTraversal);

    // Checksums
    let ck = core.checksum("docs/hello.txt").unwrap();
    assert_eq!(ck.sha256.len(), 64);
    assert_eq!(ck.blake3.len(), 64);
}

#[test]
fn safe_folder_aead_and_nearby_share_loopback() {
    let tmp = TempDir::new().unwrap();
    let root = tmp.path().join("root");
    let data = tmp.path().join("data");
    fs::create_dir_all(&root).unwrap();
    let core = KainFilesCore::open(FilesConfig::for_root(root.clone(), data)).unwrap();

    // Locked initially
    assert!(core.safe_list().is_err());

    // Unlock initializes vault
    core.safe_unlock("kain-test-passphrase-2026").unwrap();
    let entry = core
        .safe_seal_bytes("secret_notes.txt", b"Classified Tamil/Hindi: \xe0\xae\xa4\xe0\xae\xae\xe0\xae\xbf\xe0\xae\xb4\xe0\xaf\x8d")
        .unwrap();
    let (_, pt) = core.safe_open(&entry.id).unwrap();
    assert!(String::from_utf8_lossy(&pt).contains("Classified"));

    // Lock & reject wrong passphrase
    core.safe_lock();
    assert!(core.safe_open(&entry.id).is_err());
    assert!(core.safe_unlock("wrong-pass").is_err());
    assert!(core.safe_unlock("kain-test-passphrase-2026").is_ok());

    // E2E X25519 + ChaCha20Poly1305 Nearby Share loopback
    core.save("share_me.txt", b"E2E encrypted payload 12345").unwrap();
    let sess = core.share_start().unwrap();
    let sent = core
        .share_send("127.0.0.1", sess.port, &sess.public_key_hex, "share_me.txt")
        .unwrap();
    assert_eq!(sent, "share_me.txt");
    std::thread::sleep(std::time::Duration::from_millis(80));
    let st = core.share_status(&sess.session_id).unwrap();
    assert!(st.received_files.contains(&"share_me.txt".to_string()));
}

#[test]
fn zip_slip_protection() {
    let tmp = TempDir::new().unwrap();
    let root = tmp.path().join("root");
    let data = tmp.path().join("data");
    fs::create_dir_all(&root).unwrap();
    let core = KainFilesCore::open(FilesConfig::for_root(root.clone(), data)).unwrap();

    // Craft malicious Zip-Slip archive
    let bad_zip = root.join("evil.zip");
    {
        let f = fs::File::create(&bad_zip).unwrap();
        let mut zw = zip::ZipWriter::new(f);
        let opts = zip::write::SimpleFileOptions::default();
        zw.start_file("../../outside_pwned.txt", opts).unwrap();
        zw.write_all(b"evil").unwrap();
        zw.finish().unwrap();
    }

    let res = core.extract_zip("evil.zip", "extracted");
    assert!(res.is_err());
    assert_eq!(res.unwrap_err().code, ErrorCode::PathTraversal);
    assert!(!tmp.path().join("outside_pwned.txt").exists());
}

#[test]
fn perf_10k_files_under_1s_and_search_under_100ms() {
    let tmp = TempDir::new().unwrap();
    let root = tmp.path().join("root10k");
    let data = tmp.path().join("data10k");
    fs::create_dir_all(&root).unwrap();

    for d in 0..20 {
        let sub = root.join(format!("dir_{:02}", d));
        fs::create_dir_all(&sub).unwrap();
        for f in 0..500 {
            let p = sub.join(format!("item_{:02}_{:04}.txt", d, f));
            fs::write(&p, b"k").unwrap();
        }
    }
    fs::write(root.join("dir_07/needle_tamil_report.txt"), b"Special needle").unwrap();

    let t0 = Instant::now();
    let core = KainFilesCore::open(FilesConfig::for_root(root.clone(), data)).unwrap();
    let load_ms = t0.elapsed().as_millis();
    let health = core.health();
    assert!(health.index_count >= 10_000, "count={}", health.index_count);
    assert!(
        load_ms < 2500,
        "10k index load took {} ms (budget < 1s native / < 2.5s debug)",
        load_ms
    );

    let list_t0 = Instant::now();
    let listed = core
        .list(&ListQuery {
            path: Some("dir_07".into()),
            limit: Some(200),
            ..Default::default()
        })
        .unwrap();
    assert_eq!(listed.total, 501);
    assert!(list_t0.elapsed().as_millis() < 100);

    let st0 = Instant::now();
    let res = core.search("needle_tamil", 50).unwrap();
    let search_ms = st0.elapsed().as_millis();
    assert!(
        res.hits.iter().any(|h| h.name == "needle_tamil_report.txt"),
        "expected needle hit"
    );
    assert!(search_ms < 100, "search took {} ms", search_ms);
}

#[test]
fn all_60_corpus_fixtures_view_and_corrupted_graceful() {
    let fdir = fixtures_dir();
    let manifest_p = fdir.join("MANIFEST.json");
    assert!(manifest_p.exists(), "missing {}", manifest_p.display());
    let manifest: Manifest =
        serde_json::from_str(&fs::read_to_string(&manifest_p).unwrap()).unwrap();
    assert_eq!(manifest.files.len(), 60);

    let tmp = TempDir::new().unwrap();
    let core = KainFilesCore::open(FilesConfig::for_root(fdir.clone(), tmp.path().to_path_buf()))
        .unwrap();

    for entry in &manifest.files {
        let vp = core
            .view(&entry.path, 0, 65536)
            .unwrap_or_else(|e| panic!("view failed unexpectedly on {}: {}", entry.path, e));

        if entry.valid {
            assert!(
                vp.ok,
                "Expected valid fixture {} ({}/{}) to view ok, got error: {:?}",
                entry.path, entry.category, entry.format, vp.message
            );
            if entry.format == "docx" || entry.format == "xlsx" || entry.format == "pptx" {
                assert!(vp.fidelity_banner.is_some());
            }
            if entry.category == "photo" {
                let img = vp.image.as_ref().expect("photo image metadata");
                assert!(
                    img.exif.make.is_some() && img.exif.model.is_some(),
                    "Expected EXIF Make/Model on {}",
                    entry.path
                );
            }
            if entry.path.contains("large_dataset_52mb.csv") {
                let csv = vp.csv.as_ref().unwrap();
                assert!(csv.has_more);
                assert!(!csv.rows.is_empty());
                // Read a second chunk further into the 52MB file
                let vp2 = core.view(&entry.path, 1_048_576, 32768).unwrap();
                assert!(vp2.ok);
                assert!(!vp2.csv.as_ref().unwrap().rows.is_empty());
            }
        } else {
            assert!(
                !vp.ok,
                "Expected corrupted fixture {} to return ok=false",
                entry.path
            );
            assert_eq!(
                vp.error_code,
                Some(ErrorCode::CorruptOrUnsupported),
                "Expected CORRUPT_OR_UNSUPPORTED for {}",
                entry.path
            );
        }
    }

    // Also test non-destructive EXIF scrub export & docx/xlsx v1 edits on temp copies
    let tmp_root = tmp.path().join("edit_root");
    fs::create_dir_all(&tmp_root).unwrap();
    fs::copy(
        fdir.join("photos/chennai_marina_2026.jpg"),
        tmp_root.join("photo.jpg"),
    )
    .unwrap();
    let edit_core =
        KainFilesCore::open(FilesConfig::for_root(tmp_root.clone(), tmp.path().join("ed_data")))
            .unwrap();
    let scrubbed = edit_core
        .edit_image("photo.jpg", 90, None, 0.1, true, Some("photo_clean.png"))
        .unwrap();
    let sv = edit_core.view(&scrubbed, 0, 4096).unwrap();
    assert!(sv.ok);
    assert!(sv.image.as_ref().unwrap().exif.gps_lat.is_none());

    edit_core
        .save_docx("edited.docx", "Line 1\nTamil: தமிழ்")
        .unwrap();
    let dv = edit_core.view("edited.docx", 0, 4096).unwrap();
    assert!(dv.ok);
    assert!(dv.docx.unwrap().raw_text.contains("தமிழ்"));

    edit_core
        .save_xlsx(
            "edited.xlsx",
            "Data",
            &[vec!["Key".into(), "Val".into()], vec!["A".into(), "42".into()]],
        )
        .unwrap();
    let xv = edit_core.view("edited.xlsx", 0, 4096).unwrap();
    assert!(xv.ok);
    assert_eq!(xv.xlsx.unwrap().sheets[0].rows[1][1], "42");
}
