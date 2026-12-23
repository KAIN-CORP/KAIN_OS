"""Check the account policy inside both laptop root filesystem formats."""

from pathlib import Path
import argparse
import subprocess


def validate_accounts(records: bytes) -> None:
    users = [row.split(b":") for row in records.splitlines()]
    roots = [row for row in users if row[0] == b"root"]
    if len(roots) != 1 or len(roots[0]) != 9 or not roots[0][1].startswith((b"!", b"*")):
        raise ValueError("Expected exactly one locked root account")
    if any(len(row) != 9 or not row[1] for row in users):
        raise ValueError("Malformed account or empty password field")


def verify(path: Path) -> None:
    if not path.is_file() or path.is_symlink():
        raise ValueError("Expected a regular filesystem image")
    if path.suffix == ".ext4":
        command = ["debugfs", "-R", "cat /etc/shadow", str(path)]
    elif path.suffix == ".squashfs":
        command = ["unsquashfs", "-cat", str(path), "etc/shadow"]
    else:
        raise ValueError("Unsupported filesystem")
    validate_accounts(subprocess.check_output(command))
    if path.suffix == ".ext4":
        command[2] = "cat /etc/pam.d/login"
    else:
        command[-1] = "etc/pam.d/login"
    policy = Path(__file__).resolve().parents[2] / "build/board/login.pam"
    if subprocess.check_output(command) != policy.read_bytes():
        raise ValueError("Console policy missing or different from reviewed PAM rules")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path, nargs="+")
    failed = False
    for image in parser.parse_args().images:
        try:
            verify(image)
        except (OSError, subprocess.CalledProcessError, ValueError) as error:
            failed = True
            print(f"FAIL {image.name} {error}")
        else:
            print(f"PASS {image.name} locked root, no empty password fields, console PAM matches")
    raise SystemExit(int(failed))
