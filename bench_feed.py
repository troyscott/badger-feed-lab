"""Temporary read-only fictional feed for the physical Badge bench."""
import argparse
from contextlib import contextmanager
import threading
import ipaddress
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import socket
from time import monotonic, sleep
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

STATES = {"current", "overdue", "starting", "stopped", "offline", "delay"}
CONTROL = Path(__file__).resolve().with_name(".bench-state")
DESTINATION = ("255.255.255.255", 8769)


def default_address():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.connect(DESTINATION)
        return ipaddress.IPv4Address(sock.getsockname()[0])


def announce(sock, port):
    sock.sendto(b"GRID-CARD/1 PAPER %d" % port, DESTINATION)


class Bench(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, control):
        self.boot = monotonic()
        self.stream = uuid4().hex
        self.control = control
        self.message = ""
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, fmt, *args):
        pass

    def respond(self, status, body):
        raw = json.dumps(body, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/grid-card.json":
            return self.respond(404, {"error": "not found"})
        nonce = parse_qs(url.query).get("nonce", [""])[0]
        if not re.fullmatch(r"[0-9a-f]{1,32}", nonce):
            return self.respond(400, {"error": "missing request marker"})
        try:
            state = self.server.control.read_text().strip()
        except FileNotFoundError:
            state = "current"
        if state not in STATES:
            return self.respond(503, {"error": "unknown bench state"})
        if state == "offline":
            return self.respond(503, {"error": "simulated outage"})
        if state == "delay":
            sleep(4)
            state = "current"
        elapsed = monotonic() - self.server.boot
        self.respond(200, {
            "version": 1, "simulated": True, "mode": "PAPER",
            "run_id": "DEMO-017", "state": state, "marker": "HALCYON %02d" % (int(elapsed / 4) % 99 + 1),
            "message": self.server.message,
            "stream": self.server.stream, "nonce": nonce
        })


@contextmanager
def studio(bench, enabled):
    if not enabled:
        yield
        return
    from server import Server
    with Server(8770, bench) as local:
        worker = threading.Thread(target=local.serve_forever, daemon=True)
        worker.start()
        print("Message controls: http://127.0.0.1:8770/", flush=True)
        try:
            yield
        finally:
            local.shutdown()
            worker.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--studio", action="store_true", help="enable local message controls on port 8770")
    parser.add_argument("--bind", type=ipaddress.IPv4Address)
    parser.add_argument("--port", type=int, default=8768)
    parser.add_argument("--seconds", type=int, default=1500)
    args = parser.parse_args()
    if args.bind is None:
        try:
            args.bind = default_address()
        except OSError:
            parser.error("cannot select a LAN interface, specify --bind")
    private = any(args.bind in ipaddress.ip_network(n)
                  for n in ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"])
    if not private or not 1 <= args.seconds <= 1800:
        parser.error("use a specific private LAN IPv4 address and a 1–1800 second limit")
    with Bench((str(args.bind), args.port), CONTROL) as server, socket.socket(
            socket.AF_INET, socket.SOCK_DGRAM) as beacon, studio(server, args.studio):
        beacon.bind((str(args.bind), 0))
        beacon.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        next_ad = 0
        server.timeout = 0.25
        until = monotonic() + args.seconds
        print("Fictional, read-only feed: http://%s:%s/grid-card.json" % server.server_address, flush=True)
        while monotonic() < until:
            if monotonic() >= next_ad:
                announce(beacon, server.server_port)
                next_ad = monotonic() + 2
            server.handle_request()
