#!/usr/bin/env python3
"""
kain-authctl.py — small client for the local KAIN authentication socket.

Usage:
  python services/auth/kain-authctl.py --demo
  python services/auth/kain-authctl.py --connect 127.0.0.1:7788 --token TOKEN status

The production client is expected to be a D-Bus proxy once kain-authd is
wired to the session bus. This client is for development and tests.
"""

import argparse
import json
import socket
import sys
import time


def request(host: str, port: int, token: str, cmd: str, args: dict) -> dict:
    payload = json.dumps({"cmd": cmd, "args": args, "token": token}).encode() + b"\n"
    with socket.create_connection((host, port), timeout=5) as conn:
        conn.sendall(payload)
        return json.loads(conn.makefile().readline())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--connect", default="127.0.0.1:7788")
    parser.add_argument("--token", default="")
    parser.add_argument("command", nargs="?", default="status")
    parser.add_argument("--user", default="kain")
    args = parser.parse_args()
    host, _, port = args.connect.partition(":")
    try:
        resp = request(host, int(port or 7788), args.token, args.command, {"user": args.user})
    except OSError as exc:
        print(f"cannot reach kain-authd: {exc}")
        return 1
    print(json.dumps(resp, indent=2))
    return 0 if resp.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
