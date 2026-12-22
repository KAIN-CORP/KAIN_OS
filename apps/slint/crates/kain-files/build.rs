fn main() {
    slint_build::compile("ui/files.slint").expect("compile files.slint");
    println!("cargo:rustc-check-cfg=cfg(has_webkitgtk)");
    println!("cargo:rerun-if-changed=src/webkit_host.c");

    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux") {
        let gtk_probe = pkg_config::Config::new()
            .cargo_metadata(false)
            .probe("gtk+-3.0");
        let wk_probe = pkg_config::Config::new()
            .cargo_metadata(false)
            .probe("webkit2gtk-4.1");

        if let (Ok(gtk), Ok(wk)) = (gtk_probe, wk_probe) {
            // Compile static C bridge BEFORE emitting pkg-config link flags so GNU ld
            // resolves libkain_files_webkit_host symbols against -lwebkit2gtk-4.1 -lgtk-3.
            let mut build = cc::Build::new();
            build.file("src/webkit_host.c");
            for p in gtk.include_paths.iter().chain(wk.include_paths.iter()) {
                build.include(p);
            }
            build.warnings(false);
            build.compile("kain_files_webkit_host");

            let _ = pkg_config::Config::new().probe("webkit2gtk-4.1");
            let _ = pkg_config::Config::new().probe("gtk+-3.0");
            println!("cargo:rustc-cfg=has_webkitgtk");
        }
    }
}
