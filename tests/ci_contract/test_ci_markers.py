"""Public pytest marker partition for A2 migration cases.

Authority: normative. Cites A2-CI contract: exact 27 a2_migration cases,
including the pinned SQL hash case, and legacy importlib collection without
a PG URL. Falsifier: collecting more or fewer than 27 a2_migration cases,
import-mode collection failure, or requiring CENTAUR_TEST_PG_ADMIN_URL
before marker filtering.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.ci_contract

REPO_ROOT = Path(__file__).resolve().parents[2]


def _collect_env() -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": "/tmp",
        "LANG": "C",
        "LC_ALL": "C",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def _collect(marker: str, target: str, import_mode: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            f"--import-mode={import_mode}",
            "-m",
            marker,
            target,
        ],
        cwd=str(REPO_ROOT),
        env=_collect_env(),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _names(completed: subprocess.CompletedProcess[str]) -> list[str]:
    names = []
    for line in completed.stdout.splitlines():
        stripped = line.strip()
        if "::" in stripped:
            names.append(stripped)
    return names


@pytest.mark.parametrize("import_mode", ["prepend", "importlib"])
def test_exactly_27_existing_a2_cases_carry_a2_migration_marker(import_mode: str) -> None:
    collected = _collect("a2_migration", "backend/tests", import_mode)
    assert collected.returncode == 0, collected.stderr
    names = _names(collected)
    assert len(names) == 27
    assert any(name.endswith("test_pinned_sql_files_keep_original_raw_byte_digests") for name in names)
    ci_collected = _collect("ci_contract", "tests/ci_contract", import_mode)
    assert ci_collected.returncode == 0, ci_collected.stderr
    ci_names = _names(ci_collected)
    assert ci_names
    overlap = set(names) & set(ci_names)
    assert overlap == set()
    unmarked = _collect("not a2_migration and not ci_contract", "backend/tests", import_mode)
    assert unmarked.returncode == 0, unmarked.stderr
    assert "CENTAUR_TEST_PG_ADMIN_URL" not in (unmarked.stderr + unmarked.stdout)
    assert not any(
        item.endswith("test_pinned_sql_files_keep_original_raw_byte_digests")
        for item in _names(unmarked)
    )


@pytest.mark.parametrize("import_mode", ["prepend", "importlib"])
def test_legacy_selection_collects_from_repo_root_without_pg_url(import_mode: str) -> None:
    completed = _collect("not a2_migration and not ci_contract", "backend/tests", import_mode)
    blob = completed.stdout + completed.stderr
    assert completed.returncode == 0, blob
    assert "CENTAUR_TEST_PG_ADMIN_URL" not in blob
