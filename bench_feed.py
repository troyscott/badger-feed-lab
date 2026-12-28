"""Temporary read-only fictional feed for the physical Badge bench."""
import argparse
import ipaddress
import json
import os
import queue
import re
import socket
import sys
import threading
import tomllib
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic, sleep, strftime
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


class TerminalLog:
    """Keep terminal backpressure out of discovery, HTTP and session expiry."""

    def __init__(self, fd):
        self.fd = fd
        self.lines = queue.Queue(maxsize=64)
        self.worker = threading.Thread(target=self._drain, daemon=True)
        self.worker.start()

    def isatty(self):
        return os.isatty(self.fd)

    def write(self, line):
        try:
            self.lines.put_nowait(line)
        except queue.Full:
            # Prefer losing diagnostics to blocking a heartbeat.
            pass

    def _drain(self):
        # A stalled daemon must never hold Python's buffered stderr lock
        # during interpreter shutdown.
        while (line := self.lines.get()) is not None:
            data = line.encode("utf-8", errors="replace")
            try:
                while data:
                    count = os.write(self.fd, data)
                    if not count:
                        return
                    data = data[count:]
            except OSError:
                return

    def close(self):
        try:
            self.lines.put(None, timeout=0.1)
        except queue.Full:
            return
        self.worker.join(timeout=0.25)


class Activity:
    """Report aggregate feed activity across HTTP workers and the main loop."""

    COLORS = {"INFO": 36, "WAIT": 33, "OK": 32, "WARN": 33, "ERROR": 31, "DEBUG": 90}

    def __init__(self, *, verbose=False, quiet=False, output=None):
        self.verbose = verbose
        self.quiet = quiet
        self.output = output or sys.stderr
        self.color = (self.output.isatty() and "NO_COLOR" not in os.environ
                      and os.environ.get("TERM") != "dumb")
        self.lock = threading.RLock()
        self.last_request = None
        self.idle = False
        self.last_result = None
        self.expiry_warned = False
        self.served = False
        self.message_pending = False

    def log(self, level, text):
        if self.quiet and level not in ("WARN", "ERROR"):
            return
        if level == "DEBUG" and not self.verbose:
            return
        label = f"{level:<5}"
        if self.color:
            label = f"\033[{self.COLORS[level]}m{label}\033[0m"
        with self.lock:
            self.output.write(f"{strftime('%H:%M:%S')} {label} {text}\n")

    def request(self, host):
        with self.lock:
            if self.last_request is None:
                self.log("OK", f"First feed request from {host}")
            elif self.idle:
                self.log("OK", f"Feed requests resumed from {host}")
            self.last_request = monotonic()
            self.idle = False

    def tick(self, remaining):
        with self.lock:
            if self.last_request is not None and not self.idle and monotonic() - self.last_request >= 8:
                self.idle = True
                self.log("WARN", "No feed requests for 8 seconds. Check Grid Card and Wi-Fi.")
            if not self.expiry_warned and remaining <= 60:
                self.expiry_warned = True
                self.log("WARN", "Session expires in 60 seconds")

    def result(self, host, status, state, message_changed=False, *, replay=False):
        with self.lock:
            changed = self.last_result != (status, state)
            if status == 200 and not replay:
                if not self.served:
                    self.served = True
                    self.log("OK", f"First heartbeat served ({state})")
                elif changed:
                    self.log("OK", f"Heartbeat served ({state})")
                if message_changed:
                    self.log("OK", "Heartbeat served with updated message")
                self.log("DEBUG", f"{host}  HTTP 200  Heartbeat served ({state})")
            else:
                self.log("WARN" if changed else "DEBUG", f"{host}  {state}")
            self.last_result = (status, state)


class Bench(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, control, activity=None):
        self.activity = activity or Activity(quiet=True)
        self.boot = monotonic()
        self.stream = uuid4().hex
        self.control = control
        self.studio_feed = None
        self.last_sample = None
        self._message = ""
        self.revision = 0
        super().__init__(address, Handler)

    @property
    def message(self):
        return self._message

    @message.setter
    def message(self, value):
        with self.activity.lock:
            self._message = value
            self.revision += 1
            self.activity.message_pending = bool(value)
            # Only the length belongs in a terminal log.
            if isinstance(value, str):
                self.activity.log("INFO", f"Message updated ({len(value)} characters)"
                                  if value else "Message cleared")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, fmt, *args):
        pass

    def respond(self, status, body, revision=None, *, replay=False):
        try:
            self.write_json(status, body)
        except OSError:
            if status in (200, 503):
                self.server.activity.result(self.client_address[0], 0, "Client disconnected during reply")
            return
        activity = self.server.activity
        if replay:
            activity.result(self.client_address[0], status, "HTTP 200  Repeated previous sample", replay=True)
        elif status == 200:
            with activity.lock:
                updated = activity.message_pending and revision == self.server.revision
                if updated:
                    activity.message_pending = False
                activity.result(self.client_address[0], status, body["state"], updated)
        elif status == 503:
            activity.result(self.client_address[0], status, "HTTP 503  " + body["error"])

    def write_json(self, status, body):
        raw = json.dumps(body, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/grid-card.json":
            return self.respond(404, {"error": "not found"})
        nonce = parse_qs(url.query).get("nonce", [""])[0]
        if not re.fullmatch(r"[0-9a-f]{1,32}", nonce):
            return self.respond(400, {"error": "missing request marker"})
        self.server.activity.request(self.client_address[0])
        if self.server.studio_feed is not None:
            state = self.server.studio_feed.scenario()
            if state == "replay":
                # Keep the original request ID. Grid Card rejects it on the next poll.
                sample = self.server.last_sample
                if sample is None:
                    return self.respond(503, {"error": "no sample to repeat"})
                if nonce == sample["nonce"]:
                    return self.respond(503, {"error": "repeated request marker"})
                return self.respond(200, sample, replay=True)
        else:
            try:
                state = self.server.control.read_text().strip()
            except FileNotFoundError:
                state = "current"
            except (OSError, UnicodeError):
                return self.respond(503, {"error": "cannot read .bench-state"})
            if state not in STATES:
                return self.respond(503, {"error": "unknown bench state"})
        if state == "offline":
            return self.respond(503, {"error": "simulated outage"})
        if state == "delay":
            self.server.activity.log("WARN", "Simulating a 4-second delay. Grid Card may time out.")
            sleep(4)
            state = "current"
        elapsed = monotonic() - self.server.boot
        with self.server.activity.lock:
            message, revision = self.server.message, self.server.revision
        sample = {
            "version": 1, "simulated": True, "mode": "PAPER",
            "run_id": "DEMO-017", "state": state, "marker": "HALCYON %02d" % (int(elapsed / 4) % 99 + 1),
            "message": message,
            "stream": self.server.stream, "nonce": nonce
        }
        if self.server.studio_feed is not None:
            self.server.last_sample = sample
        self.respond(200, sample, revision)


@contextmanager
def studio(bench, enabled):
    if not enabled:
        yield
        return
    from server import Server
    with Server(8770, bench) as local:
        worker = threading.Thread(target=local.serve_forever, daemon=True)
        worker.start()
        bench.activity.log("INFO", "Studio  http://127.0.0.1:8770/")
        try:
            yield
        finally:
            local.shutdown()
            worker.join()


def run(args, activity):
    config = Path(__file__).resolve().with_name("pyproject.toml")
    version = tomllib.loads(config.read_text())["project"]["version"] if config.exists() else "dev"
    activity.log("INFO", f"Badger Feed Lab v{version}")
    with Bench((str(args.bind), args.port), CONTROL, activity) as server, socket.socket(
            socket.AF_INET, socket.SOCK_DGRAM) as beacon, studio(server, args.studio):
        beacon.bind((str(args.bind), 0))
        beacon.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        next_ad = 0
        server.timeout = 0.25
        until = monotonic() + args.seconds
        activity.expiry_warned = args.seconds <= 60
        activity.log("INFO", "Read-only feed  http://%s:%s/grid-card.json" % server.server_address)
        activity.log("INFO", f"Discovery  UDP {DESTINATION[1]} every 2 seconds")
        count, unit = (args.seconds // 60, "minute") if args.seconds % 60 == 0 else (args.seconds, "second")
        duration = f"{count} {unit}" + ("s" if count != 1 else "")
        activity.log("INFO", f"Session  {duration}  (Ctrl+C to stop)")
        activity.log("WAIT", "Waiting for a feed request. Open Grid Card on your Badger.")
        while monotonic() < until:
            activity.tick(until - monotonic())
            if monotonic() >= next_ad:
                announce(beacon, server.server_port)
                activity.log("DEBUG", f"Discovery announcement sent on UDP {DESTINATION[1]}")
                next_ad = monotonic() + 2
            server.handle_request()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--studio", action="store_true", help="enable local message and scenario controls on port 8770")
    parser.add_argument("--bind", type=ipaddress.IPv4Address)
    parser.add_argument("--port", type=int, default=8768)
    parser.add_argument("--seconds", type=int, default=1500)
    levels = parser.add_mutually_exclusive_group()
    levels.add_argument("--verbose", action="store_true", help="include every heartbeat and discovery broadcast")
    levels.add_argument("--quiet", action="store_true", help="show only warnings and errors")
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
    terminal = TerminalLog(sys.stderr.fileno())
    activity = Activity(verbose=args.verbose, quiet=args.quiet, output=terminal)
    try:
        run(args, activity)
    except KeyboardInterrupt:
        activity.log("INFO", "Session stopped by user")
    except OSError as exc:
        activity.log("ERROR", f"Feed or Studio failed: {exc}")
        sys.exit(1)
    else:
        activity.log("INFO", "Session ended")
    finally:
        terminal.close()
