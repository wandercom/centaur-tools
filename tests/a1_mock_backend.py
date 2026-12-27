"""Local mock backend for A1 proxy tests. Not a product oracle."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, Iterable, List, Tuple

from a1_fixture import BACKEND_HOST, BACKEND_PORT, port_open, wait_until
from a1_http_body import read_http_body


class RecordingHandler(BaseHTTPRequestHandler):
    records: List[Dict[str, object]] = []
    response_status = 200
    response_headers: List[Tuple[str, str]] = [("Content-Type", "text/plain")]
    response_body = b"mock-ok"

    def log_message(self, format: str, *args: object) -> None:
        return

    def _record_and_reply(self) -> None:
        body = read_http_body(self.headers, self.rfile)
        self.records.append(
            {
                "method": self.command,
                "path": self.path,
                "headers": {key.lower(): value for key, value in self.headers.items()},
                "body": body,
            }
        )
        self.send_response(self.response_status)
        for key, value in self.response_headers:
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(self.response_body)

    def do_GET(self) -> None:
        self._record_and_reply()

    def do_POST(self) -> None:
        self._record_and_reply()

    def do_PUT(self) -> None:
        self._record_and_reply()

    def do_PATCH(self) -> None:
        self._record_and_reply()

    def do_DELETE(self) -> None:
        self._record_and_reply()

    def do_HEAD(self) -> None:
        self._record_and_reply()


class MockBackend:
    def __init__(self) -> None:
        self.records: List[Dict[str, object]] = []
        handler = type(
            "BoundRecordingHandler",
            (RecordingHandler,),
            {
                "records": self.records,
                "response_status": 200,
                "response_headers": [("Content-Type", "text/plain")],
                "response_body": b"mock-ok",
            },
        )
        self.handler = handler
        self.server = ThreadingHTTPServer((BACKEND_HOST, BACKEND_PORT), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def configure(
        self,
        status: int,
        headers: Iterable[Tuple[str, str]],
        body: bytes,
    ) -> None:
        self.handler.response_status = status
        self.handler.response_headers = list(headers)
        self.handler.response_body = body

    def start(self) -> None:
        self.thread.start()
        if not wait_until(lambda: port_open(BACKEND_HOST, BACKEND_PORT)):
            raise RuntimeError("mock backend did not bind 127.0.0.1:8000")

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        wait_until(lambda: not port_open(BACKEND_HOST, BACKEND_PORT), 2.0)
