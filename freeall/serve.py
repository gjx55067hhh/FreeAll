"""`freeall serve`: a tiny local-only endpoint so the report's Settings panel can write back.

Binds 127.0.0.1 only. Writes require the per-install token (embedded only in the page this server renders)
and a same-origin request, so other websites cannot change your settings.
"""

from __future__ import annotations

import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from . import report
from .core import config as cfgmod
from .core import scheduler
from .core import state as st

MAX_BODY = 64 * 1024


def make_handler(port: int, reinstall: bool = True):
    class Handler(BaseHTTPRequestHandler):
        server_version = "FreeAll"

        def log_message(self, fmt: str, *args: Any) -> None:  # keep the terminal quiet
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: Any) -> None:
            self._send(code, json.dumps(obj).encode(), "application/json")

        def do_GET(self) -> None:  # noqa: N802
            cfg = cfgmod.load()
            if self.path in ("/", "/index.html"):
                ctx = report.build_context(cfg, st.load())
                ctx["serve"] = {"token": cfg["serve"]["token"], "endpoint": f"http://127.0.0.1:{port}/api/settings"}
                self._send(200, report.render(ctx).encode(), "text/html; charset=utf-8")
            elif self.path == "/api/health":
                self._json(200, {"ok": True})
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/api/settings":
                return self._json(404, {"error": "not found"})
            cfg = cfgmod.load()
            origin = self.headers.get("Origin")
            if origin and origin not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
                return self._json(403, {"error": "cross-origin write refused"})
            if not hmac.compare_digest(self.headers.get("X-FreeAll-Token", ""), cfg["serve"]["token"]):
                return self._json(403, {"error": "bad token"})
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX_BODY:
                return self._json(400, {"error": "bad body"})
            try:
                payload = json.loads(self.rfile.read(n))
                old_time = cfg["schedule"]["time"]
                cfgmod.apply_settings(cfg, payload)
            except (ValueError, json.JSONDecodeError) as e:
                return self._json(400, {"error": str(e)})
            cfgmod.save(cfg)
            note = f"daily {cfg['schedule']['time']}"
            if reinstall and cfg["schedule"].get("installed") and cfg["schedule"]["time"] != old_time:
                try:
                    note = scheduler.install(cfg, cfg["schedule"]["installed"])
                except Exception as e:  # report but keep the saved config
                    note = f"saved; scheduler update failed: {e}"
            self._json(200, {"ok": True, "schedule": note})

    return Handler


def serve(port: int = 8765) -> ThreadingHTTPServer:
    cfg = cfgmod.load()
    cfgmod.save(cfg)  # persist the token
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(port))
