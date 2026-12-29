"""Run the actual HTTP handler on an ephemeral loopback port, without a GPU."""

import json
import threading
import unittest
from http.client import HTTPConnection

from serve import Engine, server


class DisabledModel:
    def run(self, data):
        raise AssertionError("These tests may not run inference")


class HTTPBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = server(DisabledModel(), 0)
        cls.thread = threading.Thread(target=cls.app.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.app.shutdown()
        cls.app.server_close()
        cls.thread.join(timeout=2)

    def call(self, method, path, body=None, headers=None):
        c = HTTPConnection(self.app.hostport, timeout=4)
        try:
            c.request(method, path, body=body, headers=headers or {})
            r = c.getresponse()
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            return r.status, r.read()
        finally:
            c.close()

    def test_catalog_does_not_supply_test_labels(self):
        status, body = self.call("GET", "/api/info")
        self.assertEqual(status, 200)
        info = json.loads(body)
        self.assertEqual([a["id"] for a in info["agents"]], ["multi", "personal", "evolve"])
        self.assertEqual(sum(len(a["cases"]) for a in info["agents"]), 20)
        for a in info["agents"]:
            self.assertTrue(all(set(c) == {"id", "request", "fields", "label"} for c in a["cases"]))

    def test_site_is_not_a_file_browser(self):
        for path in ["/", "/lab.css", "/lab.js"]:
            self.assertEqual(self.call("GET", path)[0], 200)
        for path in [
            "/personal.py",
            "/datasets/personal/test.tasks.jsonl",
            "/runs/results.json",
            "/models/Qwen3-0.6B/model.safetensors",
        ]:
            self.assertEqual(self.call("GET", path)[0], 404)

    def test_reject_foreign_origins_and_invalid_bodies(self):
        headers = {"Origin": "https://example.org", "Content-Type": "application/json"}
        self.assertEqual(self.call("POST", "/api/run", "{}", headers)[0], 403)
        self.assertEqual(self.call("GET", "/", headers={"Host": "example.org"})[0], 403)
        headers["Origin"] = "http://" + self.app.hostport
        self.assertEqual(self.call("POST", "/api/run", "{", headers)[0], 400)
        headers["Content-Type"] = "text/plain"
        self.assertEqual(self.call("POST", "/api/run", "{}", headers)[0], 415)

    def test_invalid_scenarios_do_not_load_weights(self):
        engine = Engine(None)
        for data in [
            {},
            None,
            {"agent": "personal", "case": "other", "version": "base"},
            {
                "agent": "multi",
                "case": "crew-demo-006",
                "values": {"target": "unsupported"},
                "version": "base",
            },
        ]:
            with self.assertRaises(ValueError):
                engine.run(data)


if __name__ == "__main__":
    unittest.main()
