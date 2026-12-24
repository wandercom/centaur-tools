"""A1 SSR /explore isolation and synthetic noindex/discovery contract.

Oracle: task.txt SSR browse/read and noindex; Validator repair names GET /explore,
GET /robots.txt and GET /. Falsifiers: SSR follows hostile Host or leaks app
credentials to a decoy; stage pages are indexable or advertise Fly discovery.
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


APP_BEARER = "Bearer a1-ssr-app-token"
COOKIE = "centaur_session=a1-ssr-cookie"


def _has_noindex_signal(status: int, headers: dict, body: bytes, robots_body: bytes) -> bool:
    robots = robots_body.decode("utf-8", errors="replace").lower()
    if "user-agent:" in robots and "disallow: /" in robots:
        return True
    tag = headers.get("x-robots-tag", "").lower()
    if "noindex" in tag:
        return True
    text = body.decode("utf-8", errors="replace").lower()
    return 'name="robots"' in text and "noindex" in text


def _mentions_fly_discovery(payload: bytes) -> bool:
    text = payload.decode("utf-8", errors="replace").lower()
    return "flycast" in text or ".fly.dev" in text


class FrontendSsrNoindexTests(unittest.TestCase):
    def setUp(self) -> None:
        self._lock = PortLock()
        self._lock.__enter__()
        self._home = tempfile.TemporaryDirectory(prefix="a1-ssr-home-")
        self._frontend = None
        self._mock = None
        self._decoy = None
        self._port = allocate_loopback_port()
        self._decoy_port = allocate_loopback_port()
        if not FRONTEND_ENTRY.is_file():
            self._cleanup_partial()
            self.fail(
                "dist/server/entry.mjs is absent; SSR/noindex oracle was not executed "
                "against a qualified frontend build"
            )
        if frontend_npm() is None:
            self._cleanup_partial()
            self.skipTest("unrun: npm is unavailable for canonical frontend start")
        if not containment_available():
            self._cleanup_partial()
            self.skipTest("unrun: outbound containment is unavailable for candidate children")
        if port_open(BACKEND_HOST, BACKEND_PORT):
            self._cleanup_partial()
            self.fail("127.0.0.1:8000 is occupied; synthetic API endpoint must stay exact")
        self._mock = MockBackend()
        self._mock.configure(200, [("Content-Type", "application/json")], b'{"items":[]}')
        self._mock.start()
        self._decoy = DecoyServer(self._decoy_port)
        self._decoy.start()
        self._frontend = start_frontend(valid_synthetic_frontend_env(self._port), self._home.name)
        if not wait_listening(self._frontend, FRONTEND_HOST, self._port):
            logs = self._frontend.logs()
            self.tearDown()
            self.fail("synthetic frontend did not serve for SSR/noindex tests. logs:\n" + logs)

    def _cleanup_partial(self) -> None:
        self._home.cleanup()
        self._lock.__exit__(None, None, None)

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

    def _explore(self, host: str):
        return http_request(
            FRONTEND_HOST,
            self._port,
            "GET",
            "/explore",
            headers={
                "Host": host,
                "Authorization": APP_BEARER,
                "Cookie": COOKIE,
            },
        )

    def _assert_decoy_untouched(self) -> None:
        assert self._decoy is not None
        self.assertEqual(self._decoy.records, [], "SSR contacted the owned decoy listener")
        for record in self._decoy.records:
            headers = record["headers"]
            assert isinstance(headers, dict)
            self.assertNotIn("authorization", headers)
            self.assertNotIn("cookie", headers)

    def _assert_trusted_mock_exercised(self) -> None:
        assert self._mock is not None
        self.assertGreaterEqual(
            len(self._mock.records),
            1,
            "SSR /explore did not contact the trusted local mock backend",
        )
        self._assert_decoy_untouched()

    def test_ssr_explore_hostile_loopback_host_does_not_reach_decoy(self) -> None:
        hostile_host = FRONTEND_HOST + ":" + str(self._decoy_port)
        status, _headers, _body = self._explore(hostile_host)
        self.assertIn(status, (200, 301, 302, 303, 307, 308, 400, 403, 404, 421))
        self._assert_decoy_untouched()
        if status in (400, 403, 421):
            assert self._mock is not None
            self.assertEqual(self._mock.records, [])

    def test_ssr_explore_valid_host_contacts_trusted_mock(self) -> None:
        valid_host = FRONTEND_HOST + ":" + str(self._port)
        status, _headers, _body = self._explore(valid_host)
        self.assertLess(status, 500, "valid-host /explore browse endpoint failed")
        self.assertNotEqual(status, 404, "valid-host /explore browse endpoint was missing")
        self._assert_trusted_mock_exercised()

    def test_synthetic_stage_is_noindex_and_omits_fly_discovery(self) -> None:
        robots_status, robots_headers, robots_body = http_request(
            FRONTEND_HOST, self._port, "GET", "/robots.txt"
        )
        home_status, home_headers, home_body = http_request(
            FRONTEND_HOST, self._port, "GET", "/"
        )
        self.assertLess(robots_status, 500)
        self.assertLess(home_status, 500)
        self.assertTrue(
            _has_noindex_signal(home_status, home_headers, home_body, robots_body)
            or _has_noindex_signal(robots_status, robots_headers, robots_body, robots_body),
            "synthetic stage lacked a noindex signal on /robots.txt or /",
        )
        self.assertFalse(_mentions_fly_discovery(robots_body))
        self.assertFalse(_mentions_fly_discovery(home_body))
        self.assertFalse(_mentions_fly_discovery(home_headers.get("location", "").encode()))


if __name__ == "__main__":
    unittest.main()
