#!/usr/bin/env python3
"""PAM bridge: pam_exec.so expose_authtok ... /usr/bin/kain-pam-helper

Reads the password/PIN from stdin, asks kain-authd, exits 0 only on success.
Anything printed goes to syslog through pam_exec, not to the caller.
"""

import json
import os
import socket
import sys

SOCKET = os.environ.get("KAIN_AUTH_SOCKET", "/run/kain/auth.sock")
USER = os.environ.get("KAIN_AUTH_USER", "kain")


def main() -> int:
    secret = sys.stdin.read().strip("\r\n")
    if not secret:
        return 1
    payload = json.dumps(
        {"cmd": "authenticate", "args": {"user": USER, "secret": secret}}
    ).encode() + b"\n"
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(10)
            conn.connect(SOCKET)
            conn.sendall(payload)
            data = b""
            while not data.endswith(b"\n"):
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
        resp = json.loads(data.decode() or "{}")
    except (OSError, ValueError) as exc:
        print(f"kain-pam-helper: {exc}", file=sys.stderr)
        return 2
    result = resp.get("result") or {}
    if resp.get("ok") and result.get("ok"):
        print("kain-pam-helper: accepted", file=sys.stderr)
        return 0
    print(f"kain-pam-helper: refused ({resp.get('error') or result})", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
