"""A1 public embedding helper, declared pool bounds, and unrun ready-positive.

Oracle: task.txt embeddings disabled and pool size 2/overflow 2; Validator repair
names get_embedding, CENTAUR_GEMINI_API_KEY, backend.api.config.settings,
a fixture-owned entry marker, and backend.api.database.engine. Falsifiers:
disabled mode constructs a genai client even if the exception is caught; a
nonempty fabricated CENTAUR_GEMINI_API_KEY or runtime settings.gemini_api_key
enters the fake; pool bounds exceed size 2 / overflow 2.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from a1_fixture import (
    BACKEND_DIR,
    FABRICATED_GEMINI_KEY,
    GENAI_MARKER_ENV,
    REPO_ROOT,
    backend_python,
    contained_argv,
    containment_available,
    containment_denied,
    isolated_env,
    valid_synthetic_backend_env,
)


SEARCH_ROUTER = BACKEND_DIR / "api" / "search" / "router.py"
CONFIG_MODULE = BACKEND_DIR / "api" / "config.py"
DATABASE_MODULE = BACKEND_DIR / "api" / "database.py"
FAKES_ROOT = Path(__file__).resolve().parent / "a1_fakes"


def _candidate_pythonpath() -> str:
    return os.pathsep.join([str(FAKES_ROOT), str(REPO_ROOT), str(BACKEND_DIR)])


def _is_import_or_dependency_failure(output: str) -> bool:
    lowered = output.lower()
    needles = (
        "modulenotfounderror",
        "importerror",
        "no module named",
        "cannot import name",
    )
    return any(needle in lowered for needle in needles)


def _is_settings_validation_failure(output: str) -> bool:
    if _is_import_or_dependency_failure(output):
        return False
    lowered = output.lower()
    settings_needles = (
        "validationerror",
        "pydantic_settings",
        "settings validation",
        "centaur_gemini_api_key",
        "centaur_embeddings_enabled",
        "centaur_deployment_mode",
        "centaur_oauth_enabled",
    )
    return any(needle in lowered for needle in settings_needles)


class EmbeddingPoolReadyTests(unittest.TestCase):
    def _run_python(self, script: str, extra_env: dict) -> subprocess.CompletedProcess[str]:
        if not containment_available():
            raise unittest.SkipTest("unrun: outbound containment is unavailable for candidate children")
        home = tempfile.TemporaryDirectory(prefix="a1-embed-home-")
        marker = tempfile.NamedTemporaryFile(prefix="a1-genai-marker-", delete=False)
        marker_path = Path(marker.name)
        marker.close()
        marker_path.write_text("", encoding="utf-8")
        env = isolated_env(home.name, extra_env)
        env["PYTHONPATH"] = _candidate_pythonpath()
        env[GENAI_MARKER_ENV] = str(marker_path)
        try:
            completed = subprocess.run(
                contained_argv([backend_python(), "-c", script]),
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            output = completed.stdout + completed.stderr
            if completed.returncode != 0 and containment_denied(output):
                marker_path.unlink(missing_ok=True)
                raise unittest.SkipTest(
                    "unrun: containment denied candidate child launch; no uncontained fallback"
                )
            completed.marker_path = marker_path  # type: ignore[attr-defined]
            completed.marker_text = marker_path.read_text(encoding="utf-8")  # type: ignore[attr-defined]
            return completed
        finally:
            home.cleanup()

    def test_fake_genai_constructor_records_entry_marker(self) -> None:
        completed = self._run_python(
            "from google.genai import Client\nClient()\n",
            {},
        )
        try:
            self.assertNotEqual(completed.returncode, 0)
            self.assertIn("entered", completed.marker_text)  # type: ignore[attr-defined]
        finally:
            Path(completed.marker_path).unlink(missing_ok=True)  # type: ignore[attr-defined]

    def test_synthetic_get_embedding_returns_none_without_client_construction(self) -> None:
        if not SEARCH_ROUTER.is_file():
            self.fail(
                "backend/api/search/router.py is absent in this projection; "
                "embedding oracle was not executed against a candidate"
            )
        completed = self._run_python(
            "import asyncio\n"
            "from backend.api.search.router import get_embedding\n"
            "result = asyncio.run(get_embedding('a1 fixture text'))\n"
            "assert result is None, result\n",
            valid_synthetic_backend_env(),
        )
        try:
            output = completed.stdout + completed.stderr
            if completed.returncode != 0 and _is_import_or_dependency_failure(output):
                self.fail("embedding oracle hit import/dependency failure, not product behavior:\n" + output)
            self.assertEqual(completed.returncode, 0, "empty-key synthetic get_embedding failed:\n" + output)
            self.assertEqual(completed.marker_text, "", "disabled-mode get_embedding entered fake genai")  # type: ignore[attr-defined]
        finally:
            Path(completed.marker_path).unlink(missing_ok=True)  # type: ignore[attr-defined]

    def test_synthetic_nonempty_centaur_gemini_key_refuses_or_returns_none(self) -> None:
        if not SEARCH_ROUTER.is_file():
            self.fail(
                "backend/api/search/router.py is absent in this projection; "
                "embedding oracle was not executed against a candidate"
            )
        env = valid_synthetic_backend_env()
        env["CENTAUR_GEMINI_API_KEY"] = FABRICATED_GEMINI_KEY
        completed = self._run_python(
            "import asyncio\n"
            "from backend.api.search.router import get_embedding\n"
            "result = asyncio.run(get_embedding('a1 fixture text'))\n"
            "assert result is None, result\n",
            env,
        )
        try:
            output = completed.stdout + completed.stderr
            self.assertEqual(
                completed.marker_text,  # type: ignore[attr-defined]
                "",
                "nonempty CENTAUR_GEMINI_API_KEY entered fake genai",
            )
            if completed.returncode != 0 and _is_import_or_dependency_failure(output):
                self.fail(
                    "nonempty-key case hit import/dependency failure, not Settings validation:\n"
                    + output
                )
            if completed.returncode != 0 and not _is_settings_validation_failure(output):
                self.fail(
                    "nonzero exit was not a recognized Settings configuration-validation failure:\n"
                    + output
                )
            if completed.returncode != 0:
                return
            self.assertEqual(completed.returncode, 0)
        finally:
            Path(completed.marker_path).unlink(missing_ok=True)  # type: ignore[attr-defined]

    def test_runtime_settings_fake_key_still_returns_none_without_client(self) -> None:
        if not SEARCH_ROUTER.is_file() or not CONFIG_MODULE.is_file():
            self.fail(
                "backend/api/search/router.py or backend/api/config.py is absent in this "
                "projection; runtime Settings oracle was not executed against a candidate"
            )
        script = (
            "import asyncio\n"
            "from backend.api.config import settings\n"
            "from backend.api.search.router import get_embedding\n"
            "original = settings.gemini_api_key\n"
            "try:\n"
            "    settings.gemini_api_key = '" + FABRICATED_GEMINI_KEY + "'\n"
            "    result = asyncio.run(get_embedding('a1 fixture text'))\n"
            "    assert result is None, result\n"
            "finally:\n"
            "    settings.gemini_api_key = original\n"
        )
        completed = self._run_python(script, valid_synthetic_backend_env())
        try:
            output = completed.stdout + completed.stderr
            if completed.returncode != 0 and _is_import_or_dependency_failure(output):
                self.fail(
                    "runtime Settings oracle hit import/dependency failure, not product behavior:\n"
                    + output
                )
            self.assertEqual(
                completed.returncode,
                0,
                "runtime fake settings.gemini_api_key did not keep get_embedding at None:\n" + output,
            )
            self.assertEqual(
                completed.marker_text,  # type: ignore[attr-defined]
                "",
                "runtime fake settings.gemini_api_key entered fake genai",
            )
        finally:
            Path(completed.marker_path).unlink(missing_ok=True)  # type: ignore[attr-defined]

    def test_synthetic_engine_declares_pool_size_2_and_max_overflow_2(self) -> None:
        if not DATABASE_MODULE.is_file():
            self.fail(
                "backend/api/database.py is absent in this projection; "
                "pool oracle was not executed against a candidate"
            )
        if not containment_available():
            self.skipTest("unrun: outbound containment is unavailable for candidate children")
        home = tempfile.TemporaryDirectory(prefix="a1-pool-home-")
        env = isolated_env(home.name, valid_synthetic_backend_env())
        env["PYTHONPATH"] = _candidate_pythonpath()
        script = (
            "from backend.api.database import engine\n"
            "pool = engine.pool\n"
            "size = pool.size()\n"
            "max_overflow = getattr(pool, '_max_overflow', None)\n"
            "assert size == 2, size\n"
            "assert max_overflow == 2, max_overflow\n"
        )
        try:
            completed = subprocess.run(
                contained_argv([backend_python(), "-c", script]),
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        finally:
            home.cleanup()
        output = completed.stdout + completed.stderr
        if completed.returncode != 0 and containment_denied(output):
            self.skipTest("unrun: containment denied candidate child launch; no uncontained fallback")
        self.assertEqual(
            completed.returncode,
            0,
            "synthetic engine pool bounds were not observable as size 2 / overflow 2:\n" + output,
        )

    def test_readyz_200_unrun_without_qualified_disposable_postgres(self) -> None:
        self.skipTest(
            "unrun: no qualified test-owned Postgres with supported extensions/schema "
            "is available offline; /api/readyz 200 was not executed"
        )


if __name__ == "__main__":
    unittest.main()
