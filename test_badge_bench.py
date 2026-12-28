import importlib.util
from pathlib import Path
import runpy
import shutil
import tempfile
import threading
import time
import unittest
from bench_feed import Bench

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
        self.server = Bench(("127.0.0.1", 0), self.control)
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
                self.assertEqual(post("Hello, Badger!"), 200)
                self.assertEqual(self.poll()[0]["message"], "Hello, Badger!")
                self.assertEqual(post("no", "https://example.org"), 403)
                for value in ["a" * 25, "line\nbreak", "☕", 42]:
                    self.assertEqual(post(value), 400)
                    self.server.message = value
                    with self.assertRaises(ValueError):
                        self.poll()
                self.assertEqual(post(""), 200)
                self.assertEqual(self.poll()[0]["message"], "")
            finally:
                local.shutdown()
                worker.join()
