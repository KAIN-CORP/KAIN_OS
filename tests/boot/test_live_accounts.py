from unittest.mock import Mock

import pytest

from tools.release.check_live_accounts import validate_accounts
from tools.qemu import qemu_bench


@pytest.mark.parametrize("value", [b"*", b"!", b"!!"])
def test_disabled_root(value):
    validate_accounts(b"root:" + value + b":1:0:99999:7:::\n")


@pytest.mark.parametrize("records", [
    b"", b"root::1:0:99999:7:::", b"root:active:1:0:99999:7:::",
    b"root:*:1:0:99999:7:::\nroot:*:1:0:99999:7:::",
    b"root:*:1:0:99999:7:::\nkain::1:0:99999:7:::",
    b"root:*",
])
def test_invalid_account_policy(records):
    with pytest.raises(ValueError):
        validate_accounts(records)


def test_challenge_accepts_only_password_prompt():
    sock = Mock()
    sock.recv.side_effect = [b"root\r\nPass", b"word: "]
    qemu_bench._require_password_prompt(sock)
    sock.sendall.assert_called_once_with(b"root\n")


@pytest.mark.parametrize("reply", [b"root\r\n# ", b"", b"login[1]: root login on 'ttyS0'\r\n"])
def test_challenge_rejects_unconfirmed_or_unlocked_guest(reply):
    sock = Mock()
    sock.recv.side_effect = [reply, b""]
    with pytest.raises(RuntimeError):
        qemu_bench._require_password_prompt(sock)
    sock.sendall.assert_called_once_with(b"root\n")
