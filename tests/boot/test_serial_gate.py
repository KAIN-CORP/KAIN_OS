"""Serial tests must never submit a diagnostic command as a password."""
from unittest.mock import Mock

import pytest

from tools.qemu import qemu_bench as bench


@pytest.mark.parametrize("chunks", [
    [b"root\r\nPass", b"word: "],
    [b"root\r\nPassword: \r\n# "],
    [b"Login incorrect\r\n", b""],
    [b"noise # ", b""],
    [b""],
])
def test_stop_before_probes(chunks):
    sock = Mock()
    sock.recv.side_effect = chunks
    with pytest.raises(RuntimeError):
        bench._enter_test_shell(sock)
    sock.sendall.assert_called_once_with(b"root\n")


@pytest.mark.parametrize("chunks", [
    [b"root\r\n", b"# "],
    [b"login[129]: root log", b"in on 'ttyS0'\r\n"],
    [TimeoutError(), b"\r\n/ # "],
])
def test_debug_console_requires_positive_confirmation(chunks):
    sock = Mock()
    sock.recv.side_effect = chunks
    bench._enter_test_shell(sock)
    sock.sendall.assert_called_once_with(b"root\n")
