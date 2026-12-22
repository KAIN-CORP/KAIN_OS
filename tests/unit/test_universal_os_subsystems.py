"""Unit tests for KAIN_OS Universal OS subsystems (BinderFS kernel flags, C daemons, Slint applets, A/B GRUB)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_kernel_configs_include_binderfs_and_cec_and_verity():
    for rel in ("kernel/configs/kain-kernel.config", "kernel/configs/kain-kernel-arm64.config"):
        txt = (ROOT / rel).read_text(encoding="utf-8")
        for flag in (
            "CONFIG_ANDROID_BINDER_IPC=y",
            "CONFIG_ANDROID_BINDERFS=y",
            "CONFIG_BRIDGE=y",
            "CONFIG_VETH=y",
            "CONFIG_MEDIA_CEC_SUPPORT=y",
            "CONFIG_CEC_CORE=y",
            "CONFIG_DM_VERITY=y",
            "CONFIG_SECURITY_LANDLOCK=y",
            "CONFIG_NF_TABLES_INET=y",
        ):
            assert flag in txt, f"{rel} missing {flag}"


def test_init_mounts_cgroup2_and_binderfs():
    init_rs = (ROOT / "services/init/src/main.rs").read_text(encoding="utf-8")
    assert "/sys/fs/cgroup" in init_rs
    assert "cgroup2" in init_rs
    assert "/dev/binderfs" in init_rs
    assert "binder" in init_rs


def test_universal_daemons_and_units_present():
    expected = [
        ("security/permissions/kain_portal.c", "services/init/units/kain-portal.toml"),
        ("services/accessibility/kain_accessd.c", "services/init/units/kain-access.toml"),
        ("tools/continuum/kain_continuumd.c", "services/init/units/kain-continuumd.toml"),
    ]
    for src, unit in expected:
        assert (ROOT / src).is_file(), f"Missing {src}"
        assert (ROOT / unit).is_file(), f"Missing {unit}"


def test_portal_and_continuum_security_guards():
    portal = (ROOT / "security/permissions/kain_portal.c").read_text(encoding="utf-8")
    assert "lockdown_active" in portal
    assert "path_traversal" in portal
    assert 'strstr(path, "..")' in portal

    cont = (ROOT / "tools/continuum/kain_continuumd.c").read_text(encoding="utf-8")
    assert "ct_eq" in cont
    assert "safe_basename" in cont
    assert "MAX_DROP_BYTES" in cont


def test_compositor_supports_touch_tablet_switch_and_hotkeys():
    comp = (ROOT / "compositor/src/main.c").read_text(encoding="utf-8")
    assert "WLR_INPUT_DEVICE_TOUCH" in comp
    assert "WLR_INPUT_DEVICE_SWITCH" in comp
    assert "WLR_SWITCH_TYPE_TABLET_MODE" in comp
    assert "handle_compositor_shortcut" in comp
    assert "HOME_SWIPE" in comp


def test_slint_universal_applets_and_sandbox_wrapping():
    all_slint = (ROOT / "apps/slint/crates/kain-apps/ui/all.slint").read_text(encoding="utf-8")
    assert "KainShieldApp" not in all_slint, "KainShieldApp folded into KainSettingsApp"
    for comp in ("KainSettingsApp", "PortalGrantRow", "KainFilesApp", "KainStoreApp", "KainContinuumApp", "KainInstallerApp"):
        assert comp in all_slint

    main_rs = (ROOT / "apps/slint/crates/kain-apps/src/main.rs").read_text(encoding="utf-8")
    for applet in ("kain-shield", "kain-notes", "kain-store", "kain-continuum", "kain-installer"):
        assert applet in main_rs
    assert "settings::run()" in main_rs
    assert "files::run()" in main_rs or "/usr/bin/kain-files" in main_rs

    settings_rs = (ROOT / "apps/slint/crates/kain-apps/src/settings.rs").read_text(encoding="utf-8")
    assert "load_portal_grants" in settings_rs
    assert "toggle_portal_grant" in settings_rs

    shell_rs = (ROOT / "apps/slint/crates/kain-apps/src/shell.rs").read_text(encoding="utf-8")
    assert "/usr/bin/kain-sandbox" in shell_rs
    assert "on_unlock_attempt" in shell_rs


def test_live_grub_cfg_contains_ab_grubenv_support():
    from boot.bootloader.desktop_grub2 import render_live_grub_cfg

    cfg = render_live_grub_cfg(timeout_sec=5)
    assert "load_env" in cfg
    assert "kain.slot=a" in cfg
    assert "kain.slot=b" in cfg


def test_notifications_and_ipc_units_run_as_root():
    for unit_name in (
        "kain-notifications.toml",
        "kain-power.toml",
        "kain-portal.toml",
        "kain-access.toml",
        "kain-continuumd.toml",
    ):
        txt = (ROOT / "services/init/units" / unit_name).read_text(encoding="utf-8")
        assert re.search(r'(?m)^user\s*=\s*"root"\s*$', txt), f"{unit_name} must run as user = \"root\""
    notif = (ROOT / "services/init/units/kain-notifications.toml").read_text(encoding="utf-8")
    assert 'user = "kain"' not in notif


def test_post_build_pam_login_scopes_passwordless_root_to_serial_ttys():
    pb = (ROOT / "build/board/post-build.sh").read_text(encoding="utf-8")

    m_login = re.search(
        r'cat\s*>\s*"\$TARGET_DIR/etc/pam\.d/login"\s*<<\'EOF\'\n(.*?)\nEOF',
        pb,
        re.DOTALL,
    )
    assert m_login is not None, "/etc/pam.d/login block missing in build/board/post-build.sh"
    login_pam = m_login.group(1)
    assert "pam_succeed_if.so" in login_pam
    assert "user = root" in login_pam
    assert "ttyS0" in login_pam and "ttyAMA0" in login_pam
    assert "tty1" not in login_pam
    assert "/usr/bin/kain-pam-helper" in login_pam
    assert "pam_unix.so try_first_pass" in login_pam

    m_kauth = re.search(
        r'cat\s*>\s*"\$TARGET_DIR/etc/pam\.d/kain-auth"\s*<<\'EOF\'\n(.*?)\nEOF',
        pb,
        re.DOTALL,
    )
    assert m_kauth is not None, "/etc/pam.d/kain-auth block missing"
    assert "pam_succeed_if.so" not in m_kauth.group(1)

    m_other = re.search(
        r'for svc in sudo polkit-1;\s*do\s*\n\s*cat\s*>\s*"\$TARGET_DIR/etc/pam\.d/\$svc"\s*<<\'EOF\'\n(.*?)\nEOF',
        pb,
        re.DOTALL,
    )
    assert m_other is not None, "sudo/polkit-1 PAM block missing"
    assert "pam_succeed_if.so" not in m_other.group(1)


def test_all_kain_sandbox_call_sites_pass_app_id():
    sandbox_c = (ROOT / "security/sandbox/kain-sandbox.c").read_text(encoding="utf-8")
    assert "!app_id" in sandbox_c, "kain-sandbox must require --app-id"

    call_sites = 0
    for rel in (
        "apps/slint/crates/kain-apps/src/shell.rs",
        "apps/slint/crates/kain-apps/src/universal.rs",
    ):
        src = (ROOT / rel).read_text(encoding="utf-8")
        invocations = re.findall(
            r'Command::new\([^)]*(?:kain-sandbox|sandbox_bin)[^)]*\).*?\.(?:spawn|output)\(\)',
            src,
            re.DOTALL,
        )
        assert invocations, f"Expected kain-sandbox invocation in {rel}"
        for inv in invocations:
            assert '"--app-id"' in inv, f"Missing --app-id in {rel} kain-sandbox call: {inv}"
            call_sites += 1
    assert call_sites >= 2


def test_shell_lockscreen_uses_kain_authctl_pin_unlock_and_strict_fallback():
    shell_rs = (ROOT / "apps/slint/crates/kain-apps/src/shell.rs").read_text(encoding="utf-8")
    m_fn = re.search(r"fn verify_pin_against_authd\(.*?\n\}", shell_rs, re.DOTALL)
    assert m_fn is not None, "verify_pin_against_authd helper missing in shell.rs"
    verify_body = m_fn.group(0)

    m_cb = re.search(r"ui\.on_unlock_attempt\(move \|pin\| \{(.*?)\n\s*\}\);", shell_rs, re.DOTALL)
    assert m_cb is not None, "on_unlock_attempt handler missing in shell.rs"
    unlock_body = m_cb.group(1)

    assert "verify_pin_against_authd(" in unlock_body
    assert "kain-pamtest" not in verify_body and "kain-pamtest" not in unlock_body
    assert "/usr/bin/kain-authctl" in verify_body
    assert "/run/kain/auth.sock" in verify_body
    assert "dev.kain.Auth1.Unlock" in verify_body
    assert '"--pin"' in verify_body and '"unlock"' in verify_body
    assert '"verify"' not in verify_body
    assert '"1234"' not in shell_rs, "Hardcoded PIN 1234 fallback must not exist in shell.rs"
    assert "!pin.is_empty()" not in unlock_body and "!pin.is_empty()" not in verify_body


def test_installer_gpt_ab_r4_guard_lib64_and_checked_status():
    univ_rs = (ROOT / "apps/slint/crates/kain-apps/src/universal.rs").read_text(encoding="utf-8")
    m = re.search(
        r"pub fn perform_gpt_ab_install\(.*?\n\}\s*\n\s*fn scan_target_disks",
        univ_rs,
        re.DOTALL,
    )
    assert m is not None, "perform_gpt_ab_install function not found"
    fn_body = m.group(0)

    # R4 pseudo-device and /proc/mounts guard must execute before OpenOptions opens dev
    open_pos = fn_body.find("OpenOptions::new()")
    mounts_pos = fn_body.find("/proc/mounts")
    assert -1 not in (open_pos, mounts_pos) and mounts_pos < open_pos
    for pseudo in ('"loop"', '"ram"', '"zram"', '"sr"'):
        pseudo_pos = fn_body.find(pseudo)
        assert -1 != pseudo_pos and pseudo_pos < open_pos, f"R4 guard missing {pseudo} before open"
    assert "is_dev_or_partition_mounted" in fn_body

    # Partition node wait loop, lib64 + home/root dirs, and checked error propagation
    assert "nodes_ready" in fn_body
    assert '"lib64"' in fn_body
    assert '"home"' in fn_body and '"root"' in fn_body
    assert "BOOTX64.EFI" in fn_body and "initramfs.cpio.gz" in fn_body
    assert "let _ = fs::copy" not in fn_body
    assert 'let _ = fs::write("/mnt/install_efi/boot/grub/grubenv"' not in fn_body
    assert 'let _ = Command::new("cp")' not in fn_body
    assert 'run_ok("cp"' in fn_body
    assert 'run_ok("umount"' in fn_body
    assert 'run_ok("sync"' in fn_body


def test_compositor_guards_wlr_use_unstable():
    comp = (ROOT / "compositor/src/main.c").read_text(encoding="utf-8")
    assert re.search(
        r"#ifndef\s+WLR_USE_UNSTABLE\s*\r?\n\s*#define\s+WLR_USE_UNSTABLE\s*\r?\n\s*#endif",
        comp,
    ), "compositor/src/main.c must wrap #define WLR_USE_UNSTABLE with #ifndef WLR_USE_UNSTABLE"


def test_build_tv_qemu_uses_cross_cc_and_verifies_images():
    tv_sh = (ROOT / "tools/release/build_tv_qemu.sh").read_text(encoding="utf-8")
    assert "security/sandbox" in tv_sh
    assert 'CC="$BR_CC"' in tv_sh
    assert "shell/wayland" in tv_sh and "apps/wayland" in tv_sh
    assert "copy_verified" in tv_sh
    assert "sha256sum" in tv_sh
