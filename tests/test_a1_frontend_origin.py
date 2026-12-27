"""A1 frontend synthetic origin and API URL contract.

Oracle: task.txt frontend synthetic requirements; canonical start is npm start after build.
Falsifiers: frontend serves with unknown mode, missing origin, or any CENTAUR_API_URL
other than exactly http://127.0.0.1:8000.
"""

from __future__ import annotations

import tempfile
import unittest
from typing import Dict

from a1_fixture import (
    FRONTEND_ENTRY,
    FRONTEND_HOST,
    PortLock,
    SYNTHETIC_API_URL,
    allocate_loopback_port,
    containment_available,
    frontend_npm,
    port_open,
    start_frontend,
    valid_synthetic_frontend_env,
    wait_exited,
    wait_listening,
)


INVALID_API_URLS = (
    "",
    "http://127.0.0.1:8000/",
    "https://127.0.0.1:8000",
    "http://localhost:8000",
    "http://127.0.0.1:8001",
    "http://127.0.0.1:8000/api",
    "http://127.0.0.1:8000?x=1",
    "http://user@127.0.0.1:8000",
    "http://centaur-tools.flycast:8000",
    "http://[::1]:8000",
)


class FrontendOriginTests(unittest.TestCase):
    def setUp(self) -> None:
        self._lock = PortLock()
        self._lock.__enter__()
        self._home = tempfile.TemporaryDirectory(prefix="a1-frontend-home-")
        self._proc = None
        self._port = allocate_loopback_port()

    def tearDown(self) -> None:
        if self._proc is not None:
            self._proc.stop()
        self._home.cleanup()
        self._lock.__exit__(None, None, None)

    def _require_frontend_build(self) -> None:
        if not FRONTEND_ENTRY.is_file():
            self.fail(
                "dist/server/entry.mjs is absent; qualified frontend build was not run "
                "and the frontend oracle was not executed"
            )
        if frontend_npm() is None:
            self.skipTest("unrun: npm is unavailable for canonical frontend start")

    def _start(self, env: Dict[str, str]):
        self._require_frontend_build()
        if not containment_available():
            self.skipTest("unrun: outbound containment is unavailable for candidate children")
        self._proc = start_frontend(env, self._home.name)
        return self._proc

    def _assert_refused_before_serving(self, env: Dict[str, str], reason: str) -> None:
        proc = self._start(env)
        exited = wait_exited(proc)
        listening = port_open(FRONTEND_HOST, self._port)
        self.assertTrue(exited, reason + "; process stayed alive. logs:\n" + proc.logs())
        self.assertNotEqual(proc.poll(), 0, reason + "; process exited 0")
        self.assertFalse(listening, reason + "; frontend bound its fixture port")

    def test_unknown_frontend_mode_refuses_before_serving(self) -> None:
        env = valid_synthetic_frontend_env(self._port)
        env["CENTAUR_DEPLOYMENT_MODE"] = "production"
        self._assert_refused_before_serving(env, "frontend unknown mode was accepted")

    def test_missing_frontend_origin_refuses_before_serving(self) -> None:
        env = valid_synthetic_frontend_env(self._port)
        del env["CENTAUR_FRONTEND_URL"]
        self._assert_refused_before_serving(env, "missing CENTAUR_FRONTEND_URL was accepted")

    def test_invalid_frontend_origin_refuses_before_serving(self) -> None:
        env = valid_synthetic_frontend_env(self._port)
        env["CENTAUR_FRONTEND_URL"] = "http://example.invalid:8080"
        self._assert_refused_before_serving(env, "non-loopback HTTP frontend origin was accepted")

    def test_missing_api_url_refuses_before_serving(self) -> None:
        env = valid_synthetic_frontend_env(self._port)
        del env["CENTAUR_API_URL"]
        self._assert_refused_before_serving(env, "missing CENTAUR_API_URL was accepted")

    def test_inexact_api_urls_refuse_before_serving(self) -> None:
        for api_url in INVALID_API_URLS:
            with self.subTest(api_url=api_url):
                if self._proc is not None:
                    self._proc.stop()
                    self._proc = None
                env = valid_synthetic_frontend_env(self._port)
                env["CENTAUR_API_URL"] = api_url
                self._assert_refused_before_serving(
                    env, "inexact CENTAUR_API_URL was accepted: " + api_url
                )

    def test_exact_api_url_and_loopback_origin_serve(self) -> None:
        env = valid_synthetic_frontend_env(self._port)
        self.assertEqual(env["CENTAUR_API_URL"], SYNTHETIC_API_URL)
        proc = self._start(env)
        self.assertTrue(
            wait_listening(proc, FRONTEND_HOST, self._port),
            "valid synthetic frontend did not serve. logs:\n" + proc.logs(),
        )


if __name__ == "__main__":
    unittest.main()
