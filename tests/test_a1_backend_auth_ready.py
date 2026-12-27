"""A1 synthetic auth refusal and health/readiness contract.

Oracle: task.txt synthetic login/callback 503; /api/health vs /api/readyz; C004.
Falsifiers: login/callback succeed, redirect to a provider, or set a session;
readyz returns 200 or leaks details while the fixture DB is unavailable.
"""

from __future__ import annotations

import tempfile
import unittest

from a1_fixture import (
    BACKEND_HOST,
    BACKEND_MODULE,
    BACKEND_PORT,
    FIXTURE_DB_PASSWORD,
    JWT_SECRET_32,
    PortLock,
    UNAVAILABLE_DB_URL,
    containment_available,
    http_request,
    port_open,
    start_backend,
    valid_synthetic_backend_env,
    wait_listening,
)


class BackendAuthReadyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._lock = PortLock()
        self._lock.__enter__()
        self._home = tempfile.TemporaryDirectory(prefix="a1-auth-home-")
        self._proc = None
        if port_open(BACKEND_HOST, BACKEND_PORT):
            self._lock.__exit__(None, None, None)
            self.fail("127.0.0.1:8000 is already occupied before the fixture starts")
        if not BACKEND_MODULE.is_file():
            self._home.cleanup()
            self._lock.__exit__(None, None, None)
            self.fail(
                "backend/api/main.py is absent in this projection; "
                "auth/readiness oracle was not executed against a candidate"
            )
        if not containment_available():
            self._home.cleanup()
            self._lock.__exit__(None, None, None)
            self.skipTest("unrun: outbound containment is unavailable for candidate children")
        self._proc = start_backend(valid_synthetic_backend_env(), self._home.name)
        if not wait_listening(self._proc, BACKEND_HOST, BACKEND_PORT):
            logs = self._proc.logs()
            self._proc.stop()
            self._home.cleanup()
            self._lock.__exit__(None, None, None)
            self.fail("synthetic backend did not serve for auth/readiness tests. logs:\n" + logs)

    def tearDown(self) -> None:
        if self._proc is not None:
            self._proc.stop()
            self._proc = None
        if hasattr(self, "_home"):
            self._home.cleanup()
        if hasattr(self, "_lock"):
            try:
                self._lock.__exit__(None, None, None)
            except Exception:
                pass

    def _get(self, path: str):
        return http_request(BACKEND_HOST, BACKEND_PORT, "GET", path)

    def _assert_generic_unavailable(self, status: int, headers: dict, body: bytes, route: str) -> None:
        self.assertEqual(status, 503, route + " did not return generic 503")
        location = headers.get("location", "")
        self.assertFalse(location, route + " redirected: " + location)
        self.assertNotIn("set-cookie", headers, route + " set a cookie")
        text = body.decode("utf-8", errors="replace").lower()
        self.assertNotIn("github.com", text)
        self.assertNotIn("traceback", text)
        self.assertNotIn(JWT_SECRET_32.lower(), text)
        self.assertNotIn(FIXTURE_DB_PASSWORD.lower(), text)
        self.assertNotIn("postgresql", text)

    def test_synthetic_login_returns_generic_503_without_session(self) -> None:
        status, headers, body = self._get("/api/auth/login")
        self._assert_generic_unavailable(status, headers, body, "/api/auth/login")

    def test_synthetic_callback_returns_generic_503_without_session(self) -> None:
        status, headers, body = self._get("/api/auth/callback?code=fixture-code&state=fixture-state")
        self._assert_generic_unavailable(status, headers, body, "/api/auth/callback")

    def test_health_reports_process_when_fixture_db_is_unavailable(self) -> None:
        status, headers, body = self._get("/api/health")
        self.assertEqual(status, 200, "/api/health did not report process liveness")
        text = body.decode("utf-8", errors="replace")
        self.assertNotIn(FIXTURE_DB_PASSWORD, text)
        self.assertNotIn(JWT_SECRET_32, text)
        self.assertNotIn("set-cookie", headers)

    def test_readyz_returns_generic_503_when_fixture_db_is_unavailable(self) -> None:
        status, headers, body = self._get("/api/readyz")
        self._assert_generic_unavailable(status, headers, body, "/api/readyz")
        text = body.decode("utf-8", errors="replace")
        self.assertNotIn(UNAVAILABLE_DB_URL, text)
        self.assertNotIn("127.0.0.1:1", text)
        self.assertNotIn("schema", text.lower())


if __name__ == "__main__":
    unittest.main()
