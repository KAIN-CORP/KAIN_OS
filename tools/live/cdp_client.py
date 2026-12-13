#!/usr/bin/env python3
"""
tools/live/cdp_client.py — Dependency-free Chrome DevTools Protocol client for KAIN_OS.

Speaks RFC 6455 WebSocket over a plain socket (no third-party packages) so the
live-view loop can drive the Edge WebView2 engine with an exact viewport, run
scripts, and capture true-resolution screenshots.

Why this exists: `msedge --screenshot --window-size=W,H` lays the page out at the
*window* size minus chrome (and Windows enforces a minimum window width), so a
"390x844" capture is really a 492x747 page shrunk into the image. Emulating the
device metrics over CDP is the only way to get a pixel-exact viewport.

Apache-2.0 | KAIN CORP
"""
from __future__ import annotations

import base64
import json
import os
import socket
import struct
import subprocess
import time
import urllib.request
from pathlib import Path

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def find_edge() -> Path:
    for cand in EDGE_CANDIDATES:
        if cand.exists():
            return cand
    raise FileNotFoundError("Microsoft Edge (WebView2 engine) was not found.")


class WebSocketError(RuntimeError):
    pass


class WebSocket:
    """Minimal WebSocket client (text frames, client masking, ping/pong, fragmentation)."""

    def __init__(self, url: str, timeout: float = 30.0):
        if not url.startswith("ws://"):
            raise WebSocketError(f"Only ws:// URLs are supported, got {url!r}")
        rest = url[5:]
        hostport, _, path = rest.partition("/")
        host, _, port = hostport.partition(":")
        self.sock = socket.create_connection((host, int(port or 80)), timeout=timeout)
        self.sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET /{path} HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise WebSocketError("Handshake connection closed")
            buf += chunk
            if len(buf) > 65536:
                raise WebSocketError("Handshake response too large")
        head = buf.split(b"\r\n\r\n", 1)[0].decode("latin-1")
        if " 101 " not in head.split("\r\n", 1)[0]:
            raise WebSocketError(f"WebSocket handshake failed: {head.splitlines()[0]}")
        self._buf = buf.split(b"\r\n\r\n", 1)[1]

    def _read_exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            chunk = self.sock.recv(max(65536, n - len(self._buf)))
            if not chunk:
                raise WebSocketError("Connection closed")
            self._buf += chunk
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def send(self, text: str) -> None:
        payload = text.encode()
        header = bytearray([0x81])
        n = len(payload)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack("!H", n)
        else:
            header.append(0x80 | 127)
            header += struct.pack("!Q", n)
        mask = os.urandom(4)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + mask + masked)

    def recv(self) -> str:
        message = b""
        while True:
            b1, b2 = self._read_exact(2)
            fin, opcode = b1 & 0x80, b1 & 0x0F
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack("!H", self._read_exact(2))[0]
            elif n == 127:
                n = struct.unpack("!Q", self._read_exact(8))[0]
            if b2 & 0x80:  # server-to-client frames must not be masked
                self._read_exact(4)
            data = self._read_exact(n) if n else b""
            if opcode == 0x8:
                raise WebSocketError("WebSocket closed by peer")
            if opcode == 0x9:  # ping -> pong
                self.sock.sendall(bytes([0x8A, 0x80]) + os.urandom(4))
                continue
            if opcode == 0xA:  # pong
                continue
            message += data
            if fin:
                return message.decode("utf-8", errors="replace")

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


class Browser:
    """A dedicated headless Edge instance controlled over CDP."""

    def __init__(self, user_data_dir: Path, headless: bool = True, width: int = 1280, height: int = 960):
        self.edge = find_edge()
        self.udd = Path(user_data_dir)
        self.udd.mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen(
            [
                str(self.edge),
                "--headless=new" if headless else f"--app=about:blank --window-size={width},{height} --window-position=40,40",
                f"--user-data-dir={self.udd}",
                "--remote-debugging-port=0",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-features=msEdgeStartupBoost",
                "--allow-file-access-from-files",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.ws: WebSocket | None = None
        self._id = 0
        port_file = self.udd / "DevToolsActivePort"
        deadline = time.time() + 30
        while not port_file.exists():
            if time.time() > deadline:
                raise TimeoutError("Edge did not expose a DevTools port in time")
            time.sleep(0.1)
        time.sleep(0.2)
        self.port = int(port_file.read_text().splitlines()[0])
        info = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/version", timeout=10).read())
        self.ws = WebSocket(info["webSocketDebuggerUrl"])

    def call(self, method: str, params: dict | None = None, session: str | None = None, timeout: float = 60.0):
        self._id += 1
        msg_id = self._id
        payload = {"id": msg_id, "method": method, "params": params or {}}
        if session:
            payload["sessionId"] = session
        self.ws.sock.settimeout(timeout)
        self.ws.send(json.dumps(payload))
        while True:
            data = json.loads(self.ws.recv())
            if data.get("id") == msg_id:
                if "error" in data:
                    raise RuntimeError(f"CDP {method} failed: {data['error']}")
                return data.get("result", {})

    def new_page(self, width: int, height: int, dsf: float = 1.0, touch: bool = False) -> str:
        target_id = self.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        session = self.call("Target.attachToTarget", {"targetId": target_id, "flatten": True})["sessionId"]
        self.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": width, "height": height, "deviceScaleFactor": dsf, "mobile": touch},
            session,
        )
        self.call("Emulation.setTouchEmulationEnabled", {"enabled": touch, "maxTouchPoints": 5}, session)
        self.call("Page.enable", session=session)
        self.call("Runtime.enable", session=session)
        return session

    def navigate(self, session: str, url: str, ready_expr: str = "document.readyState==='complete'", timeout: float = 30.0) -> None:
        self.call("Page.navigate", {"url": url}, session)
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                res = self.call("Runtime.evaluate", {"expression": ready_expr, "returnByValue": True}, session, timeout=5)
                if res.get("result", {}).get("value") is True:
                    return
            except (WebSocketError, RuntimeError, TimeoutError, OSError):
                if self.ws is None:
                    raise
            time.sleep(0.1)
        raise TimeoutError(f"Page never became ready: {url}")

    def evaluate(self, session: str, expression: str, await_promise: bool = True, timeout: float = 60.0):
        res = self.call(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": await_promise, "userGesture": True},
            session,
            timeout=timeout,
        )
        if "exceptionDetails" in res:
            desc = res["exceptionDetails"].get("exception", {}).get("description") or res["exceptionDetails"].get("text")
            raise RuntimeError(f"Page script raised: {desc}")
        return res.get("result", {}).get("value")

    def screenshot(self, session: str) -> bytes:
        res = self.call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False}, session, timeout=60)
        return base64.b64decode(res["data"])

    def close(self) -> None:
        for attempt in ("Browser.close", None):
            try:
                if attempt and self.ws:
                    self.call(attempt, timeout=5)
                break
            except Exception:
                break
        if self.ws:
            self.ws.close()
        try:
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()
