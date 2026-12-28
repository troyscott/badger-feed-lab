import http.client
import json
import threading
import unittest
from server import Server


class IntegrationTest(unittest.TestCase):
    def setUp(self):
        self.server = Server(0)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()

    def tearDown(self):
        self.server.shutdown()
        self.worker.join()
        self.server.server_close()

    def request(self, method, path, body=None):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=2)
        try:
            client.request(method, path, None if body is None else json.dumps(body),
                           {"Content-Type": "application/json"})
            response = client.getresponse()
            raw = response.read()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return response.status, raw
        finally:
            client.close()

    def feed(self):
        status, body = self.request("GET", "/api/snapshot")
        return status, json.loads(body)

    def set_scenario(self, mode):
        return self.request("POST", "/api/scenario", {"scenario": mode})[0]

    def test_first_card_and_replay(self):
        self.assertIn(b"Grid Card Sim", self.request("GET", "/")[1])
        status, first = self.feed()
        self.assertEqual((status, first["mode"], first["state"]), (200, "PAPER", "current"))
        self.assertEqual(self.set_scenario("replay"), 200)
        self.assertEqual(self.feed(), (200, first))

    def test_offline_and_recovery(self):
        _, first = self.feed()
        self.assertEqual(self.set_scenario("offline"), 200)
        self.assertEqual(self.feed()[0], 503)
        self.assertEqual(self.set_scenario("overdue"), 200)
        status, next_ = self.feed()
        self.assertEqual((status, next_["state"]), (200, "overdue"))
        self.assertGreater(next_["revision"], first["revision"])

    def test_reject_invalid_scenario_and_routes(self):
        self.assertEqual(self.set_scenario("live"), 400)
        self.assertEqual(self.set_scenario([]), 400)
        self.assertEqual(self.request("GET", "/../server.py")[0], 404)
        self.assertEqual(self.feed()[1]["state"], "current")
