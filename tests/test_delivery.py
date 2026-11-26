import hashlib
import http.client
import json
import socket
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from execution_lab.__main__ import reproduce
from execution_lab.engine import replay
from execution_lab.market import simulate
from execution_lab.report import DEMO_SEEDS, DEMO_SIZES, load_release
from execution_lab.service import create_app


class Payload(HTMLParser):
    def __init__(self):
        super().__init__()
        self.collect = False
        self.data = []
        self.ids = []
        self.remote_scripts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "script":
            self.collect = attrs.get("id") == "experiment"
            if attrs.get("src"):
                self.remote_scripts.append(attrs["src"])

    def handle_endtag(self, tag):
        if tag == "script":
            self.collect = False

    def handle_data(self, data):
        if self.collect:
            self.data.append(data)


class QuietHandler(WSGIRequestHandler):
    def log_message(self, fmt, *args):
        pass


class DeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = staticmethod(create_app())
        cls.policy, cls.report = load_release()

    def request(self, path, query="", method="GET"):
        env = {}
        setup_testing_defaults(env)
        env.update(PATH_INFO=path, QUERY_STRING=query, REQUEST_METHOD=method)
        captured = {}

        def start(status, headers, exc_info=None):
            captured.update(status=status, headers=dict(headers))
        it = validator(self.app)(env, start)
        try:
            data = b"".join(it)
        finally:
            it.close()
        return int(captured["status"][:3]), captured["headers"], data

    def test_replay_api_matches_research_engine(self):
        code, headers, data = self.request("/api/v1/replay", "regime=shock&side=sell&shares=6500&seed=88")
        self.assertEqual(code, 200)
        self.assertEqual(int(headers["Content-Length"]), len(data))
        self.assertEqual(json.loads(data), replay(simulate(88, "shock"), 6500, "sell", self.policy))

    def test_api_errors_and_head(self):
        for query in ("shares=501", "seed=-5", "side=x", "seed=1&seed=2", "regime=unknown",
                      "random=1", "seed=", "side=buy&shares=500&seed=1&regime=typical&extra=x", "x" * 300):
            status, _, body = self.request("/api/v1/replay", query)
            self.assertEqual(status, 400)
            self.assertTrue(json.loads(body)["error"])
        self.assertEqual(self.request("/oops")[0], 404)
        self.assertEqual(self.request("/healthz", method="POST")[0], 405)
        a = self.request("/api/v1/benchmark")
        b = self.request("/api/v1/benchmark", method="HEAD")
        self.assertEqual(a[:2], b[:2])
        self.assertEqual(b[2], b"")
        self.assertEqual(json.loads(a[2]), self.report)

    def test_concurrent_same_request_is_repeatable(self):
        with ThreadPoolExecutor(6) as pool:
            rows = list(pool.map(lambda _: self.request("/api/v1/replay", "seed=1002")[2], range(12)))
        self.assertTrue(all(result == rows[0] for result in rows))

    def test_http_wire_request_through_wsgi_request_handler(self):
        # A connected socket pair exercises real HTTP parsing without reserving a TCP port.
        with WSGIServer(("127.0.0.1", 0), QuietHandler, bind_and_activate=False) as server:
            server.server_name, server.server_port = "localhost", 8000
            server.setup_environ()
            server.set_app(self.app)
            client, worker = socket.socketpair()
            with client, worker:
                client.settimeout(4)
                thread = threading.Thread(target=QuietHandler, args=(worker, ("127.0.0.1", 50000), server))
                thread.start()
                conn = http.client.HTTPConnection("localhost")
                conn.sock = client
                try:
                    conn.request("GET", "/api/v1/replay?regime=thin&shares=500&side=sell&seed=0")
                    response = conn.getresponse()
                    self.assertEqual(response.status, 200)
                    data = json.loads(response.read())
                    self.assertEqual(data["source"], "synthetic/thin/0")
                    self.assertEqual(data["strategies"]["learned"]["fills"][-1]["remaining"], 0)
                finally:
                    conn.close()
                    thread.join(4)
                self.assertFalse(thread.is_alive())

    def test_entire_offline_dashboard_matches_independent_engine_calls(self):
        status, _, body = self.request("/")
        self.assertEqual(status, 200)
        html = body.decode()
        parser = Payload()
        parser.feed(html)
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertFalse(parser.remote_scripts)
        self.assertNotIn("__EXPERIMENT_DATA__", html)
        dataset = json.loads("".join(parser.data))
        self.assertEqual(len(dataset["cases"]), 3 * 2 * len(DEMO_SIZES) * len(DEMO_SEEDS))
        for key, embedded in dataset["cases"].items():
            regime, seed, side, size = key.split("/")
            self.assertEqual(embedded, replay(simulate(int(seed), regime), int(size), side, self.policy))

    def test_exported_manifest_matches_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            manifest = reproduce(dest)
            self.assertEqual(manifest, json.loads((dest / "SHA256.json").read_text()))
            for name, digest in manifest.items():
                self.assertEqual(hashlib.sha256((dest / name).read_bytes()).hexdigest(), digest)
            self.assertEqual(json.loads((dest / "benchmark.json").read_text())["regimes"]["thin"]["paired"],
                             self.report["regimes"]["thin"]["paired"])
