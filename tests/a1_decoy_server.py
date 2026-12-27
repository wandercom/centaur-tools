"""Loopback decoy listener used to prove SSR/proxy do not follow hostile Host."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List

from a1_fixture import FRONTEND_HOST, port_open, wait_until
from a1_http_body import read_http_body


class DecoyHandler(BaseHTTPRequestHandler):
    records: List[Dict[str, object]] = []

    def log_message(self, format: str, *args: object) -> None:
        return

    def _record(self) -> None:
        body = read_http_body(self.headers, self.rfile)
        self.records.append(
            {
                "method": self.command,
                "path": self.path,
                "headers": {key.lower(): value for key, value in self.headers.items()},
                "body": body,
            }
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"decoy")

    def do_GET(self) -> None:
        self._record()

    def do_POST(self) -> None:
        self._record()


class DecoyServer:
    def __init__(self, port: int) -> None:
        self.port = port
        self.records: List[Dict[str, object]] = []
        handler = type("BoundDecoyHandler", (DecoyHandler,), {"records": self.records})
        self.server = ThreadingHTTPServer((FRONTEND_HOST, port), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self) -> None:
        self.thread.start()
        if not wait_until(lambda: port_open(FRONTEND_HOST, self.port)):
            raise RuntimeError("decoy server did not bind")

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        wait_until(lambda: not port_open(FRONTEND_HOST, self.port), 2.0)
