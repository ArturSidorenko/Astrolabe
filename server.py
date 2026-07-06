#!/usr/bin/env python3
"""Астролябия / ResearchOS 2 — stdlib-only local server. 127.0.0.1 only.

Run: python3 astrolabe/server.py   (or via launchd, Phase 3)
"""
from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import lib

PORT = int(lib.CONFIG.get("port", 4816))
HTML = (Path(__file__).parent / "static" / "app.html").read_bytes()

POST_ROUTES = {
    "/api/inbox": lambda b: {"line": lib.add_inbox(b.get("text", ""))},
    "/api/inbox/toggle": lambda b: lib.toggle_inbox(int(b.get("index", -1))) or {},
    "/api/wager": lambda b: lib.add_wager(b.get("wager", ""), str(b.get("conf", ""))) or {},
    "/api/wager/resolve": lambda b: lib.resolve_wager(
        int(b.get("index", -1)), b.get("actual", ""), b.get("delta", "")) or {},
    "/api/deadline": lambda b: lib.add_deadline(b.get("text", ""), b.get("date", "")) or {},
    "/api/constellation/star": lambda b: lib.toggle_star(
        b.get("project", ""), int(b.get("star", -1)), bool(b.get("done", True))) or {},
}


class H(BaseHTTPRequestHandler):
    server_version = "Astrolabe/1.0"

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(HTML)))
            self.end_headers()
            self.wfile.write(HTML)
        elif p == "/api/state":
            self._json(200, lib.state())
        elif p == "/api/summary":
            self._json(200, lib.summary())
        elif p == "/orbit":
            orbit = Path(lib.CONFIG["orbit_html"])
            if orbit.exists():
                b = orbit.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
            else:
                self._json(404, {"error": "orbit2.html not found"})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        p = self.path.split("?")[0]
        fn = POST_ROUTES.get(p)
        if not fn:
            self._json(404, {"error": "not found"})
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except Exception:
            self._json(400, {"error": "bad json"})
            return
        try:
            self._json(200, {"ok": True, **(fn(body) or {})})
        except lib.WriteError as e:
            self._json(e.code, {"error": e.msg})
        except Exception as e:
            self._json(500, {"error": str(e)[:200]})

    def log_message(self, fmt, *args):
        pass  # quiet; launchd captures stderr if needed


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"Астролябия на http://127.0.0.1:{PORT}", flush=True)
    srv.serve_forever()
