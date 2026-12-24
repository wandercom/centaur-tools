"""A1 backend deployment-mode and synthetic startup contract.

Oracle: task.txt A1 public behavior; FACTORY_ANSWER Q-0001 env names and start command.
Falsifiers: unknown mode starts; synthetic starts with missing/short JWT, missing DB,
non-literal OAuth/embeddings flags, or invalid frontend origin; secrets appear in logs.
"""

from __future__ import annotations

import tempfile
import unittest
from typing import Dict

from a1_fixture import (
    BACKEND_HOST,
    BACKEND_MODULE,
    BACKEND_PORT,
    FIXTURE_DB_PASSWORD,
    JWT_SECRET_23,
    JWT_SECRET_31,
    JWT_SECRET_32,
    LOCAL_FRONTEND_ORIGIN,
    PortLock,
    UNAVAILABLE_DB_URL,
    containment_available,
    port_open,
    start_backend,
    valid_synthetic_backend_env,
    wait_exited,
    wait_listening,
)


class BackendConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self._lock = PortLock()
        self._lock.__enter__()
        self._home = tempfile.TemporaryDirectory(prefix="a1-backend-home-")
        self._proc = None
        if port_open(BACKEND_HOST, BACKEND_PORT):
            self._lock.__exit__(None, None, None)
            self.fail("127.0.0.1:8000 is already occupied before the fixture starts")

    def tearDown(self) -> None:
        if self._proc is not None:
            self._proc.stop()
        self._home.cleanup()
        self._lock.__exit__(None, None, None)

    def _require_backend_module(self) -> None:
        if not BACKEND_MODULE.is_file():
            self.fail(
                "backend/api/main.py is absent in this projection; "
                "startup oracle was not executed against a candidate"
            )

    def _start(self, env: Dict[str, str]):
        self._require_backend_module()
        if not containment_available():
            self.skipTest("unrun: outbound containment is unavailable for candidate children")
        self._proc = start_backend(env, self._home.name)
        return self._proc

    def _assert_refused_before_serving(self, env: Dict[str, str], reason: str) -> None:
        proc = self._start(env)
        exited = wait_exited(proc)
        listening = port_open(BACKEND_HOST, BACKEND_PORT)
        self.assertTrue(exited, reason + "; process stayed alive. logs:\n" + proc.logs())
        self.assertNotEqual(proc.poll(), 0, reason + "; process exited 0")
        self.assertFalse(listening, reason + "; process bound 127.0.0.1:8000")
        logs = proc.logs()
        self.assertNotIn(JWT_SECRET_32, logs)
        self.assertNotIn(FIXTURE_DB_PASSWORD, logs)

    def _assert_synthetic_serves(self, env: Dict[str, str]) -> None:
        proc = self._start(env)
        self.assertTrue(
            wait_listening(proc, BACKEND_HOST, BACKEND_PORT),
            "valid synthetic backend did not serve. logs:\n" + proc.logs(),
        )

    def test_unknown_deployment_mode_is_rejected_before_serving(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_DEPLOYMENT_MODE"] = "production"
        self._assert_refused_before_serving(env, "unknown mode production was accepted")

    def test_empty_deployment_mode_is_rejected_before_serving(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_DEPLOYMENT_MODE"] = ""
        self._assert_refused_before_serving(env, "empty deployment mode was accepted")

    def test_synthetic_mode_is_case_sensitive(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_DEPLOYMENT_MODE"] = "Synthetic"
        self._assert_refused_before_serving(env, "mode Synthetic was accepted")

    def test_missing_database_url_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        del env["CENTAUR_DATABASE_URL"]
        env["DATABASE_URL"] = UNAVAILABLE_DB_URL
        self._assert_refused_before_serving(
            env, "synthetic startup accepted a missing CENTAUR_DATABASE_URL"
        )

    def test_missing_jwt_secret_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        del env["CENTAUR_JWT_SECRET"]
        self._assert_refused_before_serving(env, "synthetic startup accepted a missing JWT secret")

    def test_jwt_secret_length_31_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_JWT_SECRET"] = JWT_SECRET_31
        self.assertEqual(len(JWT_SECRET_31), 31)
        self.assertLess(len(JWT_SECRET_31), 32)
        self._assert_refused_before_serving(env, "31-character JWT secret was accepted")

    def test_jwt_secret_length_23_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_JWT_SECRET"] = JWT_SECRET_23
        self.assertEqual(len(JWT_SECRET_23), 23)
        self._assert_refused_before_serving(
            env, "23-character JWT secret was accepted; previous default is specified as 23 chars"
        )

    def test_jwt_secret_length_32_is_accepted_for_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_JWT_SECRET"] = JWT_SECRET_32
        self.assertEqual(len(JWT_SECRET_32), 32)
        self._assert_synthetic_serves(env)

    def test_oauth_flag_missing_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        del env["CENTAUR_OAUTH_ENABLED"]
        self._assert_refused_before_serving(env, "missing CENTAUR_OAUTH_ENABLED was accepted")

    def test_oauth_flag_true_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_OAUTH_ENABLED"] = "true"
        self._assert_refused_before_serving(env, "CENTAUR_OAUTH_ENABLED=true was accepted")

    def test_oauth_flag_false_is_literal_lowercase(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_OAUTH_ENABLED"] = "False"
        self._assert_refused_before_serving(env, "CENTAUR_OAUTH_ENABLED=False was accepted")

    def test_embeddings_flag_missing_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        del env["CENTAUR_EMBEDDINGS_ENABLED"]
        self._assert_refused_before_serving(env, "missing CENTAUR_EMBEDDINGS_ENABLED was accepted")

    def test_embeddings_flag_true_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_EMBEDDINGS_ENABLED"] = "true"
        self._assert_refused_before_serving(env, "CENTAUR_EMBEDDINGS_ENABLED=true was accepted")

    def test_embeddings_flag_false_is_literal_lowercase(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_EMBEDDINGS_ENABLED"] = "FALSE"
        self._assert_refused_before_serving(env, "CENTAUR_EMBEDDINGS_ENABLED=FALSE was accepted")

    def test_missing_frontend_origin_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        del env["CENTAUR_FRONTEND_URL"]
        self._assert_refused_before_serving(env, "missing CENTAUR_FRONTEND_URL was accepted")

    def test_non_loopback_http_frontend_origin_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_FRONTEND_URL"] = "http://example.invalid:8080"
        self._assert_refused_before_serving(env, "non-loopback HTTP origin was accepted")

    def test_frontend_origin_with_path_refuses_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_FRONTEND_URL"] = LOCAL_FRONTEND_ORIGIN + "/app"
        self._assert_refused_before_serving(env, "frontend origin with a path was accepted")

    def test_https_frontend_origin_is_accepted_for_synthetic_startup(self) -> None:
        env = valid_synthetic_backend_env()
        env["CENTAUR_FRONTEND_URL"] = "https://stage.example.invalid"
        self._assert_synthetic_serves(env)

    def test_loopback_http_frontend_origin_is_accepted_for_synthetic_startup(self) -> None:
        self._assert_synthetic_serves(valid_synthetic_backend_env())

    def test_valid_synthetic_logs_do_not_contain_secret_values(self) -> None:
        proc = self._start(valid_synthetic_backend_env())
        self.assertTrue(
            wait_listening(proc, BACKEND_HOST, BACKEND_PORT),
            "valid synthetic backend did not serve. logs:\n" + proc.logs(),
        )
        logs = proc.logs()
        self.assertNotIn(JWT_SECRET_32, logs)
        self.assertNotIn(FIXTURE_DB_PASSWORD, logs)
        self.assertNotIn(UNAVAILABLE_DB_URL, logs)

    def test_legacy_missing_mode_does_not_require_synthetic_oauth_flag(self) -> None:
        env = {
            "CENTAUR_DATABASE_URL": UNAVAILABLE_DB_URL,
            "CENTAUR_JWT_SECRET": JWT_SECRET_32,
            "CENTAUR_FRONTEND_URL": LOCAL_FRONTEND_ORIGIN,
        }
        proc = self._start(env)
        listening = wait_listening(proc, BACKEND_HOST, BACKEND_PORT)
        exited = proc.poll() is not None
        if not listening and exited:
            self.fail(
                "legacy missing-mode startup did not serve; old-env behavior is unverified "
                "without a runnable baseline. logs:\n" + proc.logs()
            )
        self.assertTrue(listening, "legacy missing-mode backend did not serve. logs:\n" + proc.logs())

    def test_explicit_legacy_mode_does_not_require_synthetic_flags(self) -> None:
        env = {
            "CENTAUR_DEPLOYMENT_MODE": "legacy",
            "CENTAUR_DATABASE_URL": UNAVAILABLE_DB_URL,
            "CENTAUR_JWT_SECRET": JWT_SECRET_32,
            "CENTAUR_FRONTEND_URL": LOCAL_FRONTEND_ORIGIN,
        }
        proc = self._start(env)
        self.assertTrue(
            wait_listening(proc, BACKEND_HOST, BACKEND_PORT),
            "explicit legacy backend did not serve. logs:\n" + proc.logs(),
        )


if __name__ == "__main__":
    unittest.main()
