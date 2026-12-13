#!/usr/bin/env python3
"""
test_tv_profile.py — Verify TV 10-foot UI profile integration across compositor,
Slint shell, Buildroot post-build/release scripts, QEMU bench, Makefile, and
captured on-disk QEMU verification artifacts.
"""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[2]


def test_compositor_tv_profile_and_precedence():
    src = (ROOT_DIR / "compositor" / "src" / "main.c").read_text(encoding="utf-8")

    # Validates all four supported profiles including "tv"
    m = re.search(r"is_valid_profile\([^)]*\)\s*\{([^}]+)\}", src, re.DOTALL)
    assert m is not None, "is_valid_profile helper missing in compositor/src/main.c"
    body = m.group(1)
    for prof in ('"desktop"', '"phone"', '"tablet"', '"tv"'):
        assert prof in body, f"Missing profile {prof} in is_valid_profile()"

    # Precedence: valid KAIN_PROFILE env var overrides --profile=<name> CLI
    env_pos = src.find('getenv("KAIN_PROFILE")')
    cli_pos = src.find('"--profile="')
    if_env_pos = src.find("if (is_valid_profile(env_profile))")
    else_cli_pos = src.find("else if (is_valid_profile(cli_profile))")
    assert -1 not in (env_pos, cli_pos, if_env_pos, else_cli_pos)
    assert if_env_pos < else_cli_pos, "KAIN_PROFILE env var must take precedence over CLI --profile"

    # Propagates resolved profile to kain-shell child environment
    assert 'setenv("KAIN_PROFILE", profile, 1)' in src
    assert 'execl("/usr/bin/kain-shell"' in src


def test_slint_shell_rs_tv_profile_and_layout_timer():
    src = (ROOT_DIR / "apps" / "slint" / "crates" / "kain-apps" / "src" / "shell.rs").read_text(
        encoding="utf-8"
    )

    assert '4 => ("TV_10FT", 5)' in src
    assert '"tv" => ui.set_mode_override(4)' in src
    # Both env var KAIN_PROFILE and --profile= CLI map "tv" -> 4
    assert src.count('"tv" => ui.set_mode_override(4)') >= 2
    # layout_timer tracks (width, height, mode_override) so mode switches refresh layout report
    assert "let mode = app.get_mode_override();" in src
    assert "(sz.width, sz.height, mode)" in src
    assert "/tmp/kain-shell-layout.report" in src


def test_slint_shell_ui_tv_10ft_layout_and_focus():
    src = (ROOT_DIR / "apps" / "slint" / "crates" / "kain-apps" / "ui" / "shell.slint").read_text(
        encoding="utf-8"
    )

    assert "property <bool> is-tv: root.mode-override == 4;" in src
    assert "!root.is-phone && !root.is-tablet && !root.is-tv" in src

    # Unconditional root FocusScope with forward-focus for immediate D-pad arrow/Enter nav
    assert "forward-focus: root-focus;" in src
    assert "root-focus := FocusScope" in src
    for key_tok in ("Key.LeftArrow", "Key.RightArrow", "Key.UpArrow", "Key.DownArrow", "Key.Return"):
        assert key_tok in src, f"Missing D-pad key handling for {key_tok}"

    # Non-TV top/bottom bars are gated by `if !root.is-tv`
    assert src.count("if !root.is-tv :") >= 2

    # Dedicated 10-foot card grid and honest TV capability badges
    assert "component TvAppCard" in src
    assert "border-width: root.focused ? 4px : 1px;" in src
    assert "KAIN TV 10-FOOT" in src
    assert "HDMI-CEC: N/A (QEMU virtio)" in src
    assert "4K@120Hz/VRR: Software Pixman (VM)" in src


def test_post_build_tv_branch_precedes_aarch64():
    src = (ROOT_DIR / "build" / "board" / "post-build.sh").read_text(encoding="utf-8")

    assert 'if [ "$KAIN_VARIANT" = "tv" ]' in src or 'elif [ "$KAIN_VARIANT" = "tv" ]' in src
    assert 'HOSTNAME_STR="kain-tv"' in src

    tv_branch_idx = src.find('elif [ "$KAIN_VARIANT" = "tv" ]')
    arm_branch_idx = src.find('elif [ "$KAIN_ARCH" = "aarch64" ]')
    assert tv_branch_idx != -1 and arm_branch_idx != -1
    assert tv_branch_idx < arm_branch_idx, (
        "TV variant branch must come before aarch64 branch in post-build.sh"
    )
    assert "--profile=tv" in src
    assert 'KAIN_PROFILE = "tv"' in src


def test_build_tv_qemu_script_and_makefile_targets():
    build_tv = (ROOT_DIR / "tools" / "release" / "build_tv_qemu.sh").read_text(encoding="utf-8")
    assert 'KAIN_PROFILE_VARIANT="tv"' in build_tv
    assert "images/kain-tv/x86_64/bzImage" in build_tv
    assert "images/kain-tv/x86_64/rootfs.ext4" in build_tv
    # Restores default desktop rootfs after staging TV image
    assert 'KAIN_PROFILE_VARIANT="default"' in build_tv
    assert "images/kain-desktop/rootfs.ext4" in build_tv

    makefile = (ROOT_DIR / "Makefile").read_text(encoding="utf-8")
    assert "vm-tv:" in makefile
    assert "--profile kain-tv" in makefile
    assert "image-tv:" in makefile
    assert "build_tv_qemu.sh" in makefile


def test_qemu_bench_tv_profile_and_7_case_matrix():
    qb = (ROOT_DIR / "tools" / "qemu" / "qemu_bench.py").read_text(encoding="utf-8")
    assert '"kain-tv"' in qb
    assert "def boot_kain_tv(" in qb
    assert '"TV_10FT"' in qb

    m = re.search(r"def verify_shell_matrix\(.*?\n\s+cases\s*=\s*\[(.*?)\]", qb, re.DOTALL)
    assert m is not None, "verify_shell_matrix cases list not found in qemu_bench.py"
    cases_block = m.group(1)
    assert cases_block.count("KAIN_PROFILE=") == 7
    assert "KAIN_PROFILE=tv" in cases_block
    assert "shell_verify_tv_1920x1080" in cases_block


def test_on_disk_tv_qemu_screenshot_and_serial_log():
    shot = ROOT_DIR / "images" / "screenshots" / "kain_tv_x86_64_1920x1080_qemu.png"
    log = ROOT_DIR / "evidence" / "phase1" / "kain_tv_x86_64_serial.log"

    assert shot.is_file() and shot.stat().st_size > 10_000, f"Missing or tiny TV screenshot: {shot}"
    with Image.open(shot) as im:
        assert im.size == (1920, 1080), f"Expected 1920x1080 TV screenshot, got {im.size}"

    assert log.is_file() and log.stat().st_size > 1_000, f"Missing TV serial log: {log}"
    txt = log.read_text(encoding="utf-8", errors="ignore")
    assert "KAIN_SHELL_LAYOUT profile=TV_10FT size=1920x1080" in txt
    assert "clips=0 overlaps=0" in txt
    assert "===STEP5_DONE===" in txt
