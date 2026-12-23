from security.boot.verified_boot import VerifiedBootValidator
import pytest


def test_boot_keys_are_unique_and_reject_legacy_material(tmp_path):
    first = VerifiedBootValidator(str(tmp_path / "first"))
    second = VerifiedBootValidator(str(tmp_path / "second"))
    with open(first.root_key_file, "rb") as f:
        first_key = f.read()
    with open(second.root_key_file, "rb") as f:
        second_key = f.read()
    assert len(first_key) == len(second_key) == 32
    assert first_key != second_key
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "platform_root_key.bin").write_bytes(b"invalid legacy key")
    with pytest.raises(RuntimeError, match="Invalid or legacy"):
        VerifiedBootValidator(str(legacy))
