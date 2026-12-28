import importlib.util
import io
from pathlib import Path
import runpy
import shutil
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from bench_feed import Activity, Bench

spec = importlib.util.spec_from_file_location("transport", "badge/grid_card/transport.py")
transport = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transport)


class PortabilityTests(unittest.TestCase):
    def test_relocated_feed_uses_its_own_scenario_file(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory).resolve() / "bench_feed.py"
            shutil.copyfile(Path(__file__).with_name(script.name), script)
            feed = runpy.run_path(str(script))
            self.assertEqual(feed["CONTROL"], script.parent / ".bench-state")


class BenchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.control = Path(self.tmp.name) / "state"
        self.output = io.StringIO()
        self.server = Bench(("127.0.0.1", 0), self.control, Activity(output=self.output))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.tmp.cleanup()

    def poll(self, nonce="ab", budget=1):
        client = transport.Probe("127.0.0.1", self.server.server_port, nonce)
        try:
            until = time.monotonic() + budget
            while time.monotonic() < until:
                item = client.update()
                if item is not None:
                    return item, bytes(client.wire)
                time.sleep(0.003)
            raise TimeoutError()
        finally:
            client.close()

    def test_default_reports_transitions_once(self):
        self.poll()
        self.poll()
        self.control.write_text("offline")
        for _ in range(2):
            with self.assertRaises(ValueError):
                self.poll()
        self.control.write_text("current")
        self.poll()
        lines = self.output.getvalue()
        self.assertEqual(lines.count("First feed request"), 1)
        self.assertEqual(lines.count("First heartbeat served"), 1)
        self.assertEqual(lines.count("HTTP 503"), 1)
        self.assertIn("Heartbeat served (current)", lines)
        self.assertNotIn("DEBUG", lines)
        self.assertNotIn("\033", lines)

    def test_reads_actual_http_and_rejects_replayed_nonce(self):
        row, wire = self.poll()
        self.assertEqual((row["mode"], row["state"]), ("PAPER", "current"))
        with self.assertRaises(ValueError):
            transport.snapshot(wire, "ac")

    def test_separate_runner_state_outage_and_recovery(self):
        self.control.write_text("overdue")
        self.assertEqual(self.poll()[0]["state"], "overdue")
        self.control.write_text("offline")
        with self.assertRaises(ValueError):
            self.poll()
        self.control.unlink()
        self.assertEqual(self.poll("ac")[0]["state"], "current")

    def test_delayed_response_does_not_block_poll_loop(self):
        self.control.write_text("delay")
        client = transport.Probe("127.0.0.1", self.server.server_port, "ab")
        try:
            start = time.monotonic()
            for _ in range(30):
                self.assertIsNone(client.update())
                time.sleep(0.003)
            self.assertLess(time.monotonic() - start, 0.8)
        finally:
            client.close()

    def test_studio_controls_both_displays_and_standalone_is_independent(self):
        import http.client
        import json
        from server import Server

        def request(server, mode=None, origin=None):
            host = "127.0.0.1:%d" % server.server_port
            conn = http.client.HTTPConnection(host, timeout=2)
            try:
                if mode is None:
                    conn.request("GET", "/api/snapshot")
                else:
                    conn.request("POST", "/api/scenario", json.dumps({"scenario": mode}),
                                 {"Origin": origin or "http://" + host,
                                  "Content-Type": "application/json"})
                response = conn.getresponse()
                return response.status, json.loads(response.read())
            finally:
                conn.close()

        self.control.write_text("offline")
        with Server(0, self.server) as studio, Server(0) as standalone:
            workers = [threading.Thread(target=s.serve_forever, daemon=True)
                       for s in (studio, standalone)]
            for worker in workers:
                worker.start()
            try:
                self.assertEqual(request(studio, "offline", "https://example.org")[0], 403)
                self.assertEqual(request(studio, "invalid")[0], 400)
                self.assertEqual(self.poll()[0]["state"], "current")
                self.assertEqual(request(standalone, "stopped")[0], 200)
                for mode in ("starting", "stopped", "overdue"):
                    self.assertEqual(request(studio, mode)[0], 200)
                    _, previous = request(studio)
                    self.assertEqual(previous["state"], mode)
                    self.assertEqual(self.poll()[0]["state"], mode)
                self.assertEqual(request(studio, "replay")[0], 200)
                self.server.message = "queued"
                self.assertEqual(request(studio), (200, previous))
                with self.assertRaisesRegex(ValueError, "replayed"):
                    self.poll("cd")
                self.assertTrue(self.server.activity.message_pending)
                self.assertIn("Repeated previous sample", self.output.getvalue())
                self.assertEqual(request(studio, "offline")[0], 200)
                self.assertEqual(request(studio)[0], 503)
                with self.assertRaisesRegex(ValueError, "HTTP response invalid"):
                    self.poll("ef")
                self.assertEqual(request(studio, "current")[0], 200)
                self.assertEqual(request(studio)[1]["state"], "current")
                recovered = self.poll("ff")[0]
                self.assertEqual((recovered["state"], recovered["message"]), ("current", "queued"))
                self.assertEqual(request(standalone)[1]["state"], "stopped")
                self.assertEqual(self.control.read_text(), "offline")
            finally:
                for server in (studio, standalone):
                    server.shutdown()
                for worker in workers:
                    worker.join()

    def test_studio_message_reaches_badge_and_clears(self):
        import http.client
        import json
        from server import Server
        with Server(0, self.server) as local:
            worker = threading.Thread(target=local.serve_forever, daemon=True)
            worker.start()

            def post(message, origin=None):
                host = "127.0.0.1:%d" % local.server_port
                conn = http.client.HTTPConnection(host, timeout=2)
                try:
                    conn.request("POST", "/api/message", json.dumps({"message": message}),
                                 {"Origin": origin or "http://" + host,
                                  "Content-Type": "application/json"})
                    return conn.getresponse().status
                finally:
                    conn.close()

            try:
                self.server.activity.verbose = True
                self.assertEqual(post("Hello, Badger!"), 200)
                self.assertNotIn("First feed request", self.output.getvalue())
                self.poll("cafefeed")
                self.poll("beef")
                lines = self.output.getvalue()
                self.assertIn("Message updated (14 characters)", lines)
                self.assertEqual(lines.count("HTTP 200"), 2)
                self.assertEqual(lines.count("Heartbeat served with updated message"), 1)
                self.assertNotIn("Hello, Badger!", lines)
                self.assertNotIn("cafefeed", lines)
                self.assertEqual(self.poll()[0]["message"], "Hello, Badger!")
                self.assertEqual(post("no", "https://example.org"), 403)
                for value in ["a" * 25, "line\nbreak", "☕", 42]:
                    self.assertEqual(post(value), 400)
                    self.server.message = value
                    with self.assertRaises(ValueError):
                        self.poll()
                self.assertEqual(post(""), 200)
                self.assertIn("Message cleared", self.output.getvalue())
                self.assertEqual(self.poll()[0]["message"], "")
            finally:
                local.shutdown()
                worker.join()

class ActivityTests(unittest.TestCase):
    @patch("bench_feed.monotonic")
    def test_idle_recovery_and_expiry(self, clock):
        output = io.StringIO()
        activity = Activity(output=output)
        clock.return_value = 100
        activity.tick(100)
        activity.request("client")
        clock.return_value = 107.99
        activity.tick(70)
        self.assertNotIn("WARN", output.getvalue())
        clock.return_value = 108
        activity.tick(60)
        activity.tick(59)
        activity.request("client")
        activity.request("client")
        self.assertEqual(output.getvalue().count("No feed requests"), 1)
        self.assertEqual(output.getvalue().count("requests resumed"), 1)
        self.assertEqual(output.getvalue().count("Session expires"), 1)

    def test_quiet_keeps_warnings_and_errors(self):
        output = io.StringIO()
        activity = Activity(output=output, quiet=True)
        activity.request("client")
        activity.result("client", 200, "current")
        activity.log("INFO", "startup")
        self.assertEqual(output.getvalue(), "")
        activity.tick(60)
        activity.log("ERROR", "failure")
        self.assertIn("WARN", output.getvalue())
        self.assertIn("ERROR", output.getvalue())


class TerminalLogTests(unittest.TestCase):
    def test_full_terminal_does_not_block_discovery_http_or_shutdown(self):
        import os
        import subprocess
        import sys
        # Keep stderr full and unread for the child's entire lifetime.
        read_fd, write_fd = os.pipe()
        try:
            os.set_blocking(write_fd, False)
            with self.assertRaises(BlockingIOError):
                while True:
                    os.write(write_fd, b"x" * 512)
            os.set_blocking(write_fd, True)
            child = """
import bench_feed as feed
import http.client, threading, time
from types import SimpleNamespace
from unittest.mock import patch
terminal = feed.TerminalLog(2)
activity = feed.Activity(output=terminal, verbose=True)
for _ in range(100):
    activity.log('DEBUG', 'saturate queue')
ports = []
def announce(sock, port):
    ports.append(port)
args = SimpleNamespace(bind='127.0.0.1', port=0, studio=False, seconds=1)
with patch.object(feed, 'announce', announce):
    worker = threading.Thread(target=feed.run, args=(args, activity))
    worker.start()
    while not ports and worker.is_alive():
        time.sleep(.005)
    conn = http.client.HTTPConnection('127.0.0.1', ports[0], timeout=1)
    conn.request('GET', '/grid-card.json?nonce=abc')
    print(conn.getresponse().status)
    conn.close()
    worker.join()
    terminal.close()
"""
            result = subprocess.run([sys.executable, "-c", child], stdout=subprocess.PIPE,
                                    stderr=write_fd, timeout=6, check=True)
            self.assertEqual(result.stdout.strip(), b"200")
        finally:
            os.close(write_fd)
            os.close(read_fd)
