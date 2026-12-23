#!/usr/bin/env python3
"""
kain_bridge.py — KAIN_OS local service bridge (HTTP + Server-Sent Events).

The WebView2 shell (ui/web) talks to the real system through this bridge. It
sits on top of the existing services (boot manager, SQLite settings store,
permission-checked IPC bus, notification manager, hardware probe) and exposes
them as JSON methods plus a live event stream.

  GET  /api/health          readiness probe (no token)
  GET  /api/events          SSE stream of system events
  POST /api/call            {"method": "domain.action", "args": {}, "app": "id"}
  GET  /media/*, /boot/*    read-only mounts for sounds and boot themes
  GET  /*                   static shell from ui/web (SPA fallback)

Trust model: the bridge binds to 127.0.0.1 only and every mutating call must
carry the per-launch token that is injected into index.html. This stops other
local processes and cross-origin pages from driving the backend; it is not a
security boundary against code already running as the same user.

Apache-2.0 | KAIN CORP
"""
from __future__ import annotations

import json
import mimetypes
import queue
import secrets
import socket
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

WEB_DIR = ROOT_DIR / "ui" / "web"
STATIC_MOUNTS = {"/media": ROOT_DIR / "media", "/boot": ROOT_DIR / "boot"}
APP_DATA_DIR = ROOT_DIR / "services" / "app_data"

MAX_BODY = 32 * 1024 * 1024


def is_local_request(host: str, origin: str | None, port: int) -> bool:
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    host = host.lower()
    return host in hosts and (origin is None or origin.lower() == f"http://{host}")


class BridgeError(Exception):
    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


class Handler:
    """One callable exposed over the bridge. `permission` is enforced per app."""

    __slots__ = ("fn", "permission", "app", "pending")

    def __init__(self, fn, permission: str | None, app: str | None = None):
        self.fn, self.permission, self.app, self.pending = fn, permission, app, False


METHODS: dict[str, Handler] = {}


def method(name: str, permission: str | None = None, app: str | None = None):
    """Register a function as bridge method `domain.action`."""

    def deco(fn):
        METHODS[name] = Handler(fn, permission, app)
        return fn

    return deco


class BootProgress:
    """Real boot progress. Every stage runs actual work; the UI never fakes this."""

    def __init__(self):
        self.fraction = 0.0
        self.label = "Starting"
        self.stage = "starting"          # starting | ready | failed
        self.log: list[dict] = []
        self.failed: list[str] = []
        self.t0 = time.perf_counter()
        self.duration_ms = 0
        self._lock = threading.Lock()

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "fraction": round(self.fraction, 4),
                "label": self.label,
                "stage": self.stage,
                "log": list(self.log),
                "failed": list(self.failed),
                "duration_ms": self.duration_ms,
            }


class KainBridge:
    def __init__(self, port: int = 0, safe_mode: bool = False, recovery: bool = False, headless: bool = False):
        from services.init.kain_boot_manager import KainBootManager
        from services.ipc.kain_bus import KainBus, PermissionDeniedError
        from services.notifications.kain_notification_manager import NotificationManager
        from services.settings.settings_store import SettingsStore

        APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.token = secrets.token_urlsafe(24)
        self.safe_mode = safe_mode
        self.recovery = recovery
        self.headless = headless
        self.PermissionDeniedError = PermissionDeniedError
        self.boot = BootProgress()
        self.boot_mgr = KainBootManager()
        self.boot_state = self.boot_mgr.begin_boot(safe_mode=safe_mode, recovery=recovery)
        self.settings = SettingsStore()
        self.bus = KainBus()
        self.notifications = NotificationManager()
        self._listeners: list[queue.Queue] = []
        self._listeners_lock = threading.Lock()
        self._store_lock = threading.RLock()
        self._settings_lock = threading.RLock()
        self._server: ThreadingHTTPServer | None = None
        self._stopping = threading.Event()
        self.hw: dict = {"live": {}, "system": {}, "cpu": {}, "gpus": [], "network": [], "disks": [], "audio": [], "battery": {}, "input": {}}
        self.capabilities: dict = {}
        self.online: bool | None = None
        self.profile_log: list[dict] = []

        import services.bridge.handlers_core as core
        import services.bridge.handlers_files as files
        for module in (core, files):
            if hasattr(module, "register_extra"):
                module.register_extra(self)
        try:
            import services.bridge.handlers_comms as comms
            comms.register_extra(self)
        except ImportError:
            pass
        try:
            import services.bridge.handlers_media as media
            media.register_extra(self)
        except ImportError:
            pass
        try:
            import services.bridge.handlers_tools as tools
            tools.register_extra(self)
        except ImportError:
            pass
        self._load_permission_grants()

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> tuple[str, int]:
        bridge = self

        class _Router(BaseHTTPRequestHandler):
            server_version = "KainBridge/2.0"
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def _send(self, status: int, body: bytes, ctype: str = "application/json; charset=utf-8", cache: str = "no-store"):
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", cache)
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def _json(self, status: int, obj):
                self._send(status, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"))

            def _token_ok(self, query: dict) -> bool:
                supplied = self.headers.get("X-Kain-Token") or (query.get("token", [""])[0])
                return bool(supplied) and secrets.compare_digest(supplied, bridge.token)

            def _local_request_ok(self) -> bool:
                return is_local_request(self.headers.get("Host", ""), self.headers.get("Origin"), self.server.server_address[1])

            def do_HEAD(self):
                self.do_GET()

            def do_GET(self):
                try:
                    if not self._local_request_ok():
                        return self._json(403, {"ok": False, "error": {"code": "forbidden"}})
                    parsed = urllib.parse.urlsplit(self.path)
                    path = urllib.parse.unquote(parsed.path)
                    query = urllib.parse.parse_qs(parsed.query)
                    if path == "/api/health":
                        return self._json(200, {"ok": True, "boot": bridge.boot.snapshot(), "port": self.server.server_address[1]})
                    if path == "/api/events":
                        if not self._token_ok(query):
                            return self._json(403, {"ok": False, "error": {"code": "forbidden", "message": "Bad token"}})
                        return self._sse()
                    if path.startswith("/api/"):
                        return self._json(404, {"ok": False, "error": {"code": "not_found", "message": f"Unknown endpoint {path}"}})
                    for prefix, folder in STATIC_MOUNTS.items():
                        if path == prefix or path.startswith(prefix + "/"):
                            return self._static(folder, path[len(prefix):] or "/", index=False)
                    return self._static(WEB_DIR, path or "/", index=True)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
                except Exception as exc:  # keep the server alive; report to the caller
                    traceback.print_exc()
                    try:
                        self._json(500, {"ok": False, "error": {"code": "server_error", "message": str(exc)}})
                    except OSError:
                        pass

            def do_POST(self):
                try:
                    if not self._local_request_ok():
                        return self._json(403, {"ok": False, "error": {"code": "forbidden"}})
                    parsed = urllib.parse.urlsplit(self.path)
                    path = urllib.parse.unquote(parsed.path)
                    query = urllib.parse.parse_qs(parsed.query)
                    if path != "/api/call":
                        return self._json(404, {"ok": False, "error": {"code": "not_found", "message": f"Unknown endpoint {path}"}})
                    if not self._token_ok({}):
                        return self._json(403, {"ok": False, "error": {"code": "forbidden", "message": "Bad or missing token"}})
                    try:
                        length = int(self.headers.get("Content-Length") or 0)
                    except ValueError:
                        return self._json(400, {"ok": False, "error": {"code": "bad_length"}})
                    if length < 0:
                        return self._json(400, {"ok": False, "error": {"code": "bad_length"}})
                    if length > MAX_BODY:
                        return self._json(413, {"ok": False, "error": {"code": "too_large", "message": "Request body too large"}})
                    raw = self.rfile.read(length) if length else b"{}"
                    try:
                        req = json.loads(raw.decode("utf-8") or "{}")
                    except ValueError:
                        return self._json(400, {"ok": False, "error": {"code": "bad_json", "message": "Request body is not valid JSON"}})
                    try:
                        data = bridge.call(req.get("method", ""), req.get("args") or {}, req.get("app") or "system")
                        self._json(200, {"ok": True, "data": data})
                    except bridge.PermissionDeniedError as exc:
                        self._json(403, {"ok": False, "error": {"code": "permission_denied", "message": str(exc)}})
                    except BridgeError as exc:
                        self._json(200, {"ok": False, "error": {"code": exc.code, "message": exc.message, "details": exc.details}})
                    except Exception as exc:
                        traceback.print_exc()
                        self._json(200, {"ok": False, "error": {"code": "exception", "message": f"{type(exc).__name__}: {exc}"}})
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass

            def _sse(self):
                q: queue.Queue = queue.Queue()
                with bridge._listeners_lock:
                    bridge._listeners.append(q)
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "keep-alive")
                    self.end_headers()
                    self.wfile.write(b": connected\n\n")
                    self.wfile.flush()
                    self.wfile.write(b"event: boot.state\ndata: " + json.dumps(bridge.boot.snapshot()).encode() + b"\n\n")
                    self.wfile.flush()
                    while not bridge._stopping.is_set():
                        try:
                            topic, payload = q.get(timeout=15.0)
                            self.wfile.write(b"event: " + topic.encode() + b"\ndata: " + json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8") + b"\n\n")
                        except queue.Empty:
                            self.wfile.write(b": keep-alive\n\n")
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                finally:
                    with bridge._listeners_lock:
                        if q in bridge._listeners:
                            bridge._listeners.remove(q)

            def _static(self, folder: Path, rel: str, index: bool):
                base = folder.resolve()
                target = (base / rel.lstrip("/\\")).resolve()
                if base != target and base not in target.parents:
                    return self._json(403, {"ok": False, "error": {"code": "forbidden", "message": "Path escapes the sandbox"}})
                if target.is_dir():
                    target = target / "index.html"
                if not target.exists():
                    if index and base == WEB_DIR.resolve():
                        target = WEB_DIR / "index.html"
                    else:
                        return self._send(404, b"Not found", "text/plain; charset=utf-8")
                ctype, _ = mimetypes.guess_type(str(target))
                if target.suffix == ".js" or target.suffix == ".mjs":
                    ctype = "text/javascript; charset=utf-8"
                elif target.suffix == ".svg":
                    ctype = "image/svg+xml"
                elif target.suffix == ".wav":
                    ctype = "audio/wav"
                body = target.read_bytes()
                if target.name == "index.html" and base == WEB_DIR.resolve():
                    body = body.replace(b"__KAIN_TOKEN__", bridge.token.encode())
                self._send(200, body, ctype or "application/octet-stream", cache="no-store")

        self._server = ThreadingHTTPServer(("127.0.0.1", port), _Router)
        self._server.daemon_threads = True
        self._server.bridge = self
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True, name="kain-bridge-http").start()
        threading.Thread(target=self.run_boot, daemon=True, name="kain-boot").start()
        self.tick_metrics()
        return self._server.server_address

    def stop(self):
        self._stopping.set()
        if self._server:
            self._server.shutdown()
            self._server.server_close()
        try:
            self.settings.close()
        except Exception:
            pass

    @property
    def url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}/"

    # ------------------------------------------------------------------ events
    def emit(self, topic: str, payload: dict):
        with self._listeners_lock:
            targets = list(self._listeners)
        for q in targets:
            try:
                q.put_nowait((topic, payload))
            except queue.Full:
                pass

    def _boot_step(self, index: int, total: int, label: str, stage: str):
        self.boot.label = label
        self.boot.fraction = index / max(1, total)
        entry = {"t": round((time.perf_counter() - self.boot.t0) * 1000), "stage": stage, "label": label, "level": "info"}
        self.boot.log.append(entry)
        self.boot_mgr.log_event(stage, label)
        self.emit("boot.progress", self.boot.snapshot())
        return entry

    def _boot_done(self, stage_ok: bool):
        self.boot.duration_ms = round((time.perf_counter() - self.boot.t0) * 1000)
        self.boot.stage = "ready" if stage_ok else "failed"
        self.boot.fraction = 1.0
        self.boot.label = "Ready" if stage_ok else "Started with errors"
        self.boot_mgr.log_event("READY", f"Services ready in {self.boot.duration_ms} ms; failed units: {self.boot.failed or 'none'}")
        self.emit("boot.ready", self.boot.snapshot())

    def run_boot(self):
        """Run the real init units in dependency order. A failing unit is recorded, not hidden."""
        try:
            import services.bridge.handlers_core as core
            units = core.boot_units(self)
            total = len(units)
            for i, (stage, label, fn) in enumerate(units):
                entry = self._boot_step(i, total, label, stage)
                t0 = time.perf_counter()
                try:
                    fn()
                    entry["ms"] = round((time.perf_counter() - t0) * 1000)
                except Exception as exc:
                    entry["level"] = "error"
                    entry["error"] = f"{type(exc).__name__}: {exc}"
                    self.boot.failed.append(label)
                    self.boot_mgr.log_event("UNIT-FAIL", f"{label}: {exc}")
                self.emit("boot.progress", self.boot.snapshot())
            self._boot_step(total, total, "Starting apps", "SHELL")
            if self.safe_mode:
                self.boot_mgr.log_event("SAFE-MODE", "Safe mode boot: third-party units skipped")
            self._boot_done(not self.recovery)
        except Exception as exc:
            traceback.print_exc()
            self.boot_mgr.record_boot_failure(reason=str(exc))
            self._boot_done(False)

    def tick_metrics(self):
        self.hw["live"] = _live_metrics()

    # ------------------------------------------------------------------ dispatch
    def _load_permission_grants(self):
        grants = self.settings.get("permissions.grants", {}) or {}
        for app_id, perms in grants.items():
            for perm in perms:
                self.bus.grant(app_id, perm)

    def call(self, method_name: str, args: dict, app: str):
        handler = METHODS.get(method_name)
        if handler is None:
            raise BridgeError("unknown_method", f"No bridge method named '{method_name}'")
        if handler.app and handler.app != app:
            raise self.PermissionDeniedError(f"'{method_name}' is reserved for the '{handler.app}' app")
        if handler.permission and not self.bus.has_permission(app, handler.permission):
            raise self.PermissionDeniedError(f"App '{app}' lacks permission '{handler.permission}' (needed for '{method_name}')")
        if not isinstance(args, dict):
            raise BridgeError("bad_args", "args must be an object")
        return handler.fn(self, args)

    # ------------------------------------------------------------------ app KV storage
    def _kv(self):
        import sqlite3

        if not hasattr(self, "_kv_conn"):
            self._kv_conn = sqlite3.connect(str(APP_DATA_DIR / "kain_store.db"), check_same_thread=False)
            self._kv_conn.execute(
                "CREATE TABLE IF NOT EXISTS kv (app TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, updated REAL NOT NULL, PRIMARY KEY(app, key))"
            )
            self._kv_conn.execute("CREATE TABLE IF NOT EXISTS files_recent (path TEXT PRIMARY KEY, ts REAL)")
            self._kv_conn.execute("CREATE TABLE IF NOT EXISTS trash (path TEXT PRIMARY KEY, ts REAL)")
            self._kv_conn.commit()
        return self._kv_conn

    def store_get(self, app: str, key: str, default=None):
        with self._store_lock:
            row = self._kv().execute("SELECT value FROM kv WHERE app=? AND key=?", (app, key)).fetchone()
            return json.loads(row[0]) if row else default

    def store_put(self, app: str, key: str, value):
        with self._store_lock:
            self._kv().execute(
                "INSERT OR REPLACE INTO kv(app, key, value, updated) VALUES (?, ?, ?, ?)", (app, key, json.dumps(value, ensure_ascii=False, default=str), time.time())
            )
            self._kv().commit()
        self.emit("store.changed", {"app": app, "key": key})
        return value

    def store_delete(self, app: str, key: str) -> bool:
        with self._store_lock:
            cur = self._kv().execute("DELETE FROM kv WHERE app=? AND key=?", (app, key))
            self._kv().commit()
            return cur.rowcount > 0

    def store_keys(self, app: str, prefix: str = "") -> list[dict]:
        with self._store_lock:
            rows = self._kv().execute("SELECT key, value, updated FROM kv WHERE app=? AND key LIKE ? ORDER BY updated DESC", (app, prefix + "%")).fetchall()
        return [{"key": k, "value": json.loads(v), "updated": u} for k, v, u in rows]

    def setting_get(self, key: str, default=None):
        with self._settings_lock:
            return self.settings.get(key, default)

    def setting_set(self, key: str, value):
        with self._settings_lock:
            self.settings.set(key, value)
        self.emit("settings.changed", {"key": key, "value": value})
        return value


def _live_metrics() -> dict:
    """Fast real telemetry. Prefers psutil; falls back to the ctypes probe."""
    try:
        import psutil

        vm = psutil.virtual_memory()
        cpu = psutil.cpu_percent(interval=None)
        sm = psutil.sensors_battery()
        swap = psutil.swap_memory()
        net = psutil.net_io_counters()
        disk = psutil.disk_io_counters()
        per_cpu = psutil.cpu_percent(interval=None, percpu=True)
        return {
            "cpu_pct": round(sum(per_cpu) / max(1, len(per_cpu)), 1) if per_cpu else cpu,
            "cpu_cores": per_cpu,
            "ram_total_gb": round(vm.total / 2**30, 2),
            "ram_used_gb": round((vm.total - vm.available) / 2**30, 2),
            "ram_avail_gb": round(vm.available / 2**30, 2),
            "ram_used_pct": vm.percent,
            "swap_used_gb": round(swap.used / 2**30, 2),
            "swap_total_gb": round(swap.total / 2**30, 2),
            "has_battery": sm is not None,
            "battery_pct": sm.percent if sm else 100,
            "battery_secs": sm.secsleft if sm and sm.secsleft not in (None, psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN) else None,
            "ac_connected": bool(sm.power_plugged) if sm else True,
            "net_sent_mb": round(net.bytes_sent / 2**20, 2),
            "net_recv_mb": round(net.bytes_recv / 2**20, 2),
            "disk_read_mb": round(disk.read_bytes / 2**20, 1) if disk else 0,
            "disk_write_mb": round(disk.write_bytes / 2**20, 1) if disk else 0,
            "ts": time.time(),
        }
    except Exception:
        from services.hardware.kain_hardware_probe import HardwareProbe

        return dict(HardwareProbe.get_live_metrics(), ts=time.time())


def main(argv: list[str] | None = None) -> int:
    """Run the bridge standalone (for the shell window or a headless capture)."""
    import argparse

    parser = argparse.ArgumentParser(description="KAIN_OS service bridge")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--safe-mode", action="store_true")
    parser.add_argument("--recovery", action="store_true")
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args(argv)
    bridge = KainBridge(port=args.port, safe_mode=args.safe_mode, recovery=args.recovery, headless=args.headless)
    host, port = bridge.start()
    print(json.dumps({"url": bridge.url, "port": port, "pid": __import__("os").getpid()}), flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        bridge.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
