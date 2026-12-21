"""Regression checks using the guest frames that exposed the scan-out bug."""
from pathlib import Path

import pytest
from PIL import Image
from tools.qemu.qemu_bench import _parse_and_check_layout

EVIDENCE = Path(__file__).resolve().parents[2] / "evidence/baseline21"


@pytest.mark.parametrize("folder,stem", [
    ("live-uefi-iso","kain_live_uefi_iso"),
    ("matrix","shell_verify_1180x820"),
    ("matrix","shell_verify_1366x768"),
    ("matrix","shell_verify_1920x1080"),
])
def test_blank_frame_rejected_despite_valid_layout(folder,stem):
    group = EVIDENCE / folder
    frame = next(group.glob(stem + "*.png"))
    serial = (group / (stem + "_serial.log")).read_text(errors="replace")
    with Image.open(frame) as image, pytest.raises(RuntimeError, match="Blank shell frame"):
        _parse_and_check_layout(serial, *image.size, frame)


def test_real_phone_layout_accepted():
    group = EVIDENCE / "matrix"
    serial = (group / "shell_verify_390x844_serial.log").read_text(errors="replace")
    layout = _parse_and_check_layout(serial, 390, 844, group / "shell_verify_390x844.png")
    assert layout["profile"] == "PHONE_PULSE"
