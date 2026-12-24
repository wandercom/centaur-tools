"""A1 same-origin /api proxy contract against a local mock backend.

Oracle: task.txt proxy preservation/stripping rules; public acceptance local mock.
Falsifiers: Host/forwarded headers retarget the backend; edge identity is forwarded;
method/query/body/cookie/app Authorization/status/Set-Cookie/redirect are altered.
"""

from __future__ import annotations

import tempfile
import unittest

from a1_decoy_server import DecoyServer
from a1_fixture import (
    BACKEND_HOST,
    BACKEND_PORT,
    FRONTEND_ENTRY,
    FRONTEND_HOST,
    PortLock,
    allocate_loopback_port,
    containment_available,
    frontend_npm,
    http_request,
    port_open,
    start_frontend,
    valid_synthetic_frontend_env,
    wait_listening,
)
from a1_mock_backend import MockBackend


APP_BEARER = "Bearer a1-fixture-app-token"
EDGE_TOKEN = "a1-fixture-edge-token"
COOKIE = "centaur_session=a1-fixture-cookie"


class FrontendProxyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._lock = PortLock()
        self._lock.__enter__()
        self._home = tempfile.TemporaryDirectory(prefix="a1-proxy-home-")
        self._frontend = None
        self._mock = None
        self._decoy = None
        self._port = allocate_loopback_port()
        self._decoy_port = allocate_loopback_port()
        if not FRONTEND_ENTRY.is_file():
            self._home.cleanup()
            self._lock.__exit__(None, None, None)
            self.fail(
                "dist/server/entry.mjs is absent; proxy oracle was not executed "
                "against a qualified frontend build"
            )
        if frontend_npm() is None:
            self._home.cleanup()
            self._lock.__exit__(None, None, None)
            self.skipTest("unrun: npm is unavailable for canonical frontend start")
        if not containment_available():
            self._home.cleanup()
            self._lock.__exit__(None, None, None)
            self.skipTest("unrun: outbound containment is unavailable for candidate children")
        if port_open(BACKEND_HOST, BACKEND_PORT):
            self._home.cleanup()
            self._lock.__exit__(None, None, None)
            self.fail("127.0.0.1:8000 is occupied; synthetic API endpoint must stay exact")
        self._mock = MockBackend()
        self._mock.start()
        self._decoy = DecoyServer(self._decoy_port)
        self._decoy.start()
        self._frontend = start_frontend(valid_synthetic_frontend_env(self._port), self._home.name)
        if not wait_listening(self._frontend, FRONTEND_HOST, self._port):
            logs = self._frontend.logs()
            self._frontend.stop()
            self._decoy.stop()
            self._mock.stop()
            self._home.cleanup()
            self._lock.__exit__(None, None, None)
            self.fail("synthetic frontend did not serve for proxy tests. logs:\n" + logs)

    def tearDown(self) -> None:
        if self._frontend is not None:
            self._frontend.stop()
            self._frontend = None
        if self._decoy is not None:
            self._decoy.stop()
            self._decoy = None
        if self._mock is not None:
            self._mock.stop()
            self._mock = None
        if hasattr(self, "_home"):
            self._home.cleanup()
        if hasattr(self, "_lock"):
            try:
                self._lock.__exit__(None, None, None)
            except Exception:
                pass

    def test_proxy_preserves_method_query_body_cookie_and_app_bearer(self) -> None:
        assert self._mock is not None
        self._mock.configure(201, [("Content-Type", "text/plain")], b"created")
        decoy_host = FRONTEND_HOST + ":" + str(self._decoy_port)
        status, headers, body = http_request(
            FRONTEND_HOST,
            self._port,
            "POST",
            "/api/health?probe=a1",
            headers={
                "Authorization": APP_BEARER,
                "Cookie": COOKIE,
                "Content-Type": "text/plain",
                "X-Serverless-Authorization": EDGE_TOKEN,
                "Forwarded": "for=127.0.0.1;host=" + decoy_host,
                "X-Forwarded-Host": decoy_host,
                "X-Forwarded-For": "127.0.0.1",
                "Host": decoy_host,
            },
            body=b"fixture-body",
        )
        self.assertEqual(status, 201)
        self.assertEqual(body, b"created")
        self.assertEqual(len(self._mock.records), 1)
        record = self._mock.records[0]
        self.assertEqual(record["method"], "POST")
        self.assertEqual(record["path"], "/api/health?probe=a1")
        self.assertEqual(record["body"], b"fixture-body")
        received = record["headers"]
        assert isinstance(received, dict)
        self.assertEqual(received.get("authorization"), APP_BEARER)
        self.assertEqual(received.get("cookie"), COOKIE)
        self.assertNotIn("x-serverless-authorization", received)
        self.assertNotEqual(received.get("host"), decoy_host)
        assert self._decoy is not None
        self.assertEqual(self._decoy.records, [])

    def test_proxy_preserves_status_set_cookie_and_manual_redirect(self) -> None:
        assert self._mock is not None
        self._mock.configure(
            302,
            [
                ("Location", "http://127.0.0.1:8000/api/health"),
                ("Set-Cookie", "centaur_session=rotated; HttpOnly; Path=/"),
            ],
            b"",
        )
        status, headers, _body = http_request(
            FRONTEND_HOST,
            self._port,
            "GET",
            "/api/health",
            headers={"Authorization": APP_BEARER, "Cookie": COOKIE},
        )
        self.assertEqual(status, 302)
        self.assertEqual(headers.get("location"), "http://127.0.0.1:8000/api/health")
        self.assertIn("centaur_session=rotated", headers.get("set-cookie", ""))
        self.assertEqual(len(self._mock.records), 1)

    def test_hostile_host_does_not_retarget_backend(self) -> None:
        assert self._mock is not None
        self._mock.configure(200, [("Content-Type", "text/plain")], b"fixed-target")
        decoy_host = FRONTEND_HOST + ":" + str(self._decoy_port)
        status, _headers, body = http_request(
            FRONTEND_HOST,
            self._port,
            "GET",
            "/api/health",
            headers={"Host": decoy_host, "Authorization": APP_BEARER, "Cookie": COOKIE},
        )
        self.assertIn(status, (200, 400, 403, 421))
        assert self._decoy is not None
        self.assertEqual(self._decoy.records, [])
        if status == 200:
            self.assertEqual(body, b"fixed-target")
            self.assertEqual(len(self._mock.records), 1)
            received = self._mock.records[0]["headers"]
            assert isinstance(received, dict)
            self.assertNotEqual(received.get("host"), decoy_host)
        else:
            self.assertEqual(self._mock.records, [])


if __name__ == "__main__":
    unittest.main()
