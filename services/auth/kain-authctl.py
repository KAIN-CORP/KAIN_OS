#!/usr/bin/env python3
"""kain-authctl — client for the KAIN authentication service.

Works over the production AF_UNIX socket or the development loopback TCP port.

  kain-authctl --pin 730415 unlock
  kain-authctl --finger right_index verify
  kain-authctl status
"""

import argparse
import json
import os
import socket
import sys


def call_unix(path: str, cmd: str, args: dict) -> dict:
    payload = json.dumps({"cmd": cmd, "args": args}).encode() + b"\n"
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(10)
        conn.connect(path)
        conn.sendall(payload)
        data = b""
        while not data.endswith(b"\n"):
            chunk = conn.recv(65536)
            if not chunk:
                break
            data += chunk
    return json.loads(data.decode() or "{}")


def call_tcp(host: str, port: int, token: str, cmd: str, args: dict) -> dict:
    payload = json.dumps({"cmd": cmd, "args": args, "token": token}).encode() + b"\n"
    with socket.create_connection((host, port), timeout=10) as conn:
        conn.sendall(payload)
        return json.loads(conn.makefile().readline())


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--socket", default=os.environ.get("KAIN_AUTH_SOCKET", "/run/kain/auth.sock"))
    p.add_argument("--connect", default="127.0.0.1:7788")
    p.add_argument("--token", default="")
    p.add_argument("--user", default="kain")
    p.add_argument("--pin", default="")
    p.add_argument("--finger", default="")
    p.add_argument("--arg", action="append", default=[], metavar="KEY=VALUE")
    p.add_argument("command", nargs="?", default="status")
    ns = p.parse_args()

    args = {"user": ns.user}
    for item in ns.arg:
        k, _, v = item.partition("=")
        args[k] = v
    if ns.pin:
        args["secret"] = ns.pin
        args["pin"] = ns.pin
    if ns.finger:
        args["finger_id"] = ns.finger
        args["name"] = ns.finger

    cmd = ns.command
    aliases = {
        "unlock": "authenticate",
        "lock": "lock",
        "status": "status",
        "verify": "verify_finger",
        "enroll": "enroll_finger",
        "enroll-begin": "begin_enrollment",
        "enroll-complete": "complete_enrollment",
        "list": "list_fingers",
        "reboot": "simulate_reboot",
        "audit": "audit_verify",
        "biometric": "biometric_status",
    }
    cmd = aliases.get(cmd, cmd)

    try:
        if ns.socket and os.path.exists(ns.socket):
            resp = call_unix(ns.socket, cmd, args)
        else:
            host, _, port = ns.connect.partition(":")
            resp = call_tcp(host, int(port or 7788), ns.token, cmd, args)
    except OSError as exc:
        print(f"cannot reach kain-authd: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(resp, indent=2, sort_keys=True))
    result = resp.get("result")
    if not resp.get("ok"):
        return 1
    if isinstance(result, dict) and result.get("ok") is False:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
