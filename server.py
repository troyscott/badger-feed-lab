"""Local-only fictional Crypto Grid feed and badge-sized preview."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parent
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/card.js": ("card.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
SCENARIOS = frozenset(("current", "starting", "overdue", "stopped", "offline", "replay"))


class Feed:
    def __init__(self):
        self.lock = threading.Lock()
        self.mode = "current"
        self.stream = uuid.uuid4().hex
        self.revision = 0
        self.last = None

    def change(self, mode):
        if not isinstance(mode, str) or mode not in SCENARIOS:
            raise ValueError("unknown scenario")
        with self.lock:
            self.mode = mode

    def scenario(self):
        with self.lock:
            return self.mode

    def read(self):
        with self.lock:
            if self.mode == "offline":
                return 503, {"error": "simulated outage"}, self.mode
            if self.mode == "replay" and self.last is not None:
                return 200, self.last, self.mode
            self.revision += 1
            self.last = {
                "version": 1, "simulated": True, "mode": "PAPER",
                "run_id": "DEMO-017", "state": "current" if self.mode == "replay" else self.mode,
                "stream": self.stream, "revision": self.revision,
                "observed_at": int(time.time() * 1000),
            }
            return 200, self.last, self.mode


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, content_type, scenario=None):
        self.send_response(status)
        if scenario is not None:
            self.send_header("X-Grid-Scenario", scenario)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, value, scenario=None):
        self.respond(status, json.dumps(value).encode(), "application/json", scenario)

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        if self.path in STATIC:
            name, kind = STATIC[self.path]
            self.respond(200, (ROOT / name).read_bytes(), kind)
        elif self.path == "/api/message":
            bench = self.server.bench
            self.send_json(200, {"enabled": bench is not None, "shared": bench is not None,
                                 "message": bench.message if bench else ""})
        elif self.path == "/api/snapshot":
            self.send_json(*self.server.feed.read())
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.server.bench is not None and self.path in ("/api/message", "/api/scenario"):
            host = "127.0.0.1:%d" % self.server.server_port
            if self.headers.get("Host") != host or self.headers.get("Origin") != "http://" + host:
                return self.send_json(403, {"error": "local page required"})
        elif self.path != "/api/scenario":
            self.send_json(404, {"error": "not found"})
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "expected application/json"})
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 128:
                raise ValueError("bad body length")
            body = json.loads(self.rfile.read(n))
            if self.path == "/api/message":
                message = body["message"]
                if (not isinstance(message, str) or len(message) > 24 or
                        any(not 32 <= ord(c) <= 126 for c in message)):
                    return self.send_json(400, {"error": "Use up to 24 printable ASCII characters."})
                self.server.bench.message = message.strip()
                return self.send_json(200, {"message": self.server.bench.message})
            self.server.feed.change(body["scenario"])
            if self.server.bench is not None:
                self.server.bench.activity.log("INFO", "Studio scenario set to " + body["scenario"])
        except (ValueError, TypeError, KeyError, UnicodeError):
            self.send_json(400, {"error": "invalid scenario"})
        else:
            self.send_json(200, {"scenario": body["scenario"]})


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, bench=None):
        self.bench = bench
        self.feed = Feed()
        super().__init__(("127.0.0.1", port), Handler)
        if bench is not None:
            bench.studio_feed = self.feed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8767)
    args = parser.parse_args()
    with Server(args.port) as server:
        print(f"Grid Card Sim: http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()
