"""0.9.5 ordinary-turn latency regressions. All test data is local and synthetic."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Event, Thread
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

from mia_mind import DEFAULT_MODEL, LocalModel
from mia_runtime import _local_json


@contextmanager
def loopback(status=200, payload=b'{"models":[]}'):
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "/api/tags")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever, args=(.01,), daemon=True)
        worker.start()
        try:
            yield server.server_port, hits
        finally:
            server.shutdown()
            worker.join()


class LocalProbes(TestCase):
    def test_three_fresh_checks_per_snapshot_without_tls_or_proxy_discovery(self):
        with loopback() as (port, hits), patch("urllib.request.HTTPSHandler.__init__",
                                             side_effect=AssertionError("unnecessary TLS setup")):
            for _ in range(2):
                for path in ("version", "ps", "tags"):
                    self.assertEqual(_local_json(path, port), {"models": []})
            self.assertEqual(hits, ["/api/version", "/api/ps", "/api/tags"] * 2)

    def test_cancel_capable_transport_constructs_no_unused_opener(self):
        model = LocalModel(DEFAULT_MODEL)
        model.cancel_event = Event()
        request = Request("http://127.0.0.1:11434/api/chat", data=b"{}")
        with patch("mia_mind.build_opener", side_effect=AssertionError("unused opener")), \
                patch("mia_mind.interruptible_chat") as connect:
            with model._connect(request, 9):
                pass
        connect.assert_called_once_with(11434, request, 9, model.cancel_event)

    def test_redirects_errors_bad_shapes_and_excess_data_are_rejected(self):
        for status, body, error in ((302, b"", HTTPError), (503, b"{}", HTTPError),
                                    (200, b"[]", ValueError), (200, b"{", ValueError),
                                    (200, b"{}" + b" " * (1024**2), ValueError)):
            with self.subTest(status=status, length=len(body)), loopback(status, body) as (port, hits):
                with self.assertRaises(error):
                    _local_json("ps", port)
                self.assertEqual(hits, ["/api/ps"])

    def test_only_fixed_endpoints_and_numeric_local_ports(self):
        with loopback() as (port, hits):
            for path, p in (("other", port), ("ps", True), ("tags", f"{port}/other?")):
                with self.assertRaises(ValueError):
                    _local_json(path, p)
            self.assertFalse(hits)
