"""Composition tests for the public A2 qualification script.

Authority: normative. Cites A2-CI public entry, fail-closed platform/Docker,
JUnit 27/no-skip rule, loopback publish, no push, owned cleanup, and public
HTTP paths. Fixture start may be run or create followed by start; publication
is observed on either create form. HTTP evidence is the loopback path and
status, not one client executable. Falsifiers: skip on unsupported host,
reaching a real Docker daemon, accepting bad JUnit, publishing beyond
127.0.0.1, pushing images, leaking secrets, or leaving owned resources.
These mocks are not Linux OCI proof.
"""

from __future__ import annotations

import pytest

from harness import (
    QualificationHarness,
    combined_output,
    docker_calls,
    http_exchanges,
    pytest_calls,
    pytest_completed,
)

pytestmark = pytest.mark.ci_contract

PROVIDER_MARKERS = (
    "GITHUB_TOKEN",
    "AWS_SECRET_ACCESS_KEY",
    "FLY_API_TOKEN",
    "BEGIN PRIVATE KEY",
)


def _run(**kwargs):
    harness = QualificationHarness(**kwargs)
    try:
        return harness.run()
    finally:
        harness.close()


def _statuses(exchanges: list[dict], path: str) -> list[int]:
    return [int(row["status"]) for row in exchanges if row.get("path") == path]


def _is_container_create(argv: list[str]) -> bool:
    return bool(argv) and (
        argv[0] in {"run", "create"} or argv[:2] in (["container", "run"], ["container", "create"])
    )


def _is_container_start(argv: list[str]) -> bool:
    return bool(argv) and (argv[0] == "start" or argv[:2] == ["container", "start"])


def _created_name(argv: list[str]) -> str | None:
    for index, item in enumerate(argv):
        if item == "--name" and index + 1 < len(argv):
            return argv[index + 1]
        if item.startswith("--name="):
            return item.split("=", 1)[1]
    return None


def _publish_flags(argv: list[str]) -> list[str]:
    published: list[str] = []
    for index, item in enumerate(argv):
        if item in {"-p", "--publish"} and index + 1 < len(argv):
            published.append(argv[index + 1])
        elif item.startswith("-p") and item != "-p":
            published.append(item[2:])
        elif item.startswith("--publish="):
            published.append(item.split("=", 1)[1])
    return published


def _pgvector_creates(calls: list[list[str]]) -> list[tuple[int, list[str]]]:
    return [
        (index, argv)
        for index, argv in enumerate(calls)
        if _is_container_create(argv) and any("pgvector" in item for item in argv)
    ]


def _created_fixture_record(state: dict, argv: list[str]) -> dict | None:
    name = _created_name(argv)
    matches = [
        row
        for row in state.get("created", [])
        if row.get("kind") == "container" and (name is None or row.get("name") == name)
    ]
    return matches[0] if matches else None


def _fixture_started(
    calls: list[list[str]], index: int, argv: list[str], state: dict | None = None
) -> bool:
    if argv[0] == "run" or argv[:2] == ["container", "run"]:
        return True
    tokens = set()
    name = _created_name(argv)
    if name:
        tokens.add(name)
    record = _created_fixture_record(state or {}, argv)
    if record:
        if record.get("id"):
            tokens.add(str(record["id"]))
        if record.get("name"):
            tokens.add(str(record["name"]))
    if not tokens:
        return False
    for later in calls[index + 1 :]:
        if _is_container_start(later) and any(token in later for token in tokens):
            return True
    return False


def test_qualification_refuses_non_linux_x86_64_without_skipping() -> None:
    result = _run(uname_s="Darwin", uname_m="arm64")
    assert result.returncode != 0
    assert "skip" not in combined_output(result).lower()
    assert result.path.count(":") == 0


def test_qualification_refuses_unavailable_docker_daemon_without_skipping() -> None:
    result = _run(docker_mode="unavailable")
    assert result.returncode != 0
    assert "skip" not in combined_output(result).lower()
    docker_rows = [row for row in result.witness if row.get("cmd") == "docker"]
    assert docker_rows
    assert all(row.get("unavailable") is True for row in docker_rows)
    assert result.path.count(":") == 0


def test_qualification_runs_marked_tests_then_amd64_build_without_push() -> None:
    result = _run()
    calls = docker_calls(result)
    pytest_argv = pytest_calls(result)
    exchanges = http_exchanges(result)
    assert pytest_argv, "qualification must invoke the independent a2_migration pytest run"
    joined_pytest = " ".join(pytest_argv[0])
    assert "a2_migration" in joined_pytest
    assert result.returncode == 0
    assert result.path.count(":") == 0
    build_indexes = [
        index
        for index, argv in enumerate(calls)
        if "build" in argv and "linux/amd64" in argv
    ]
    assert build_indexes, "qualification must build linux/amd64 images"
    assert all("--load" in argv for argv in (calls[i] for i in build_indexes))
    assert not any("push" in argv for argv in calls)
    assert not any("prune" in argv for argv in calls)
    pg_creates = _pgvector_creates(calls)
    assert pg_creates, "qualification must create the pinned pgvector fixture"
    fixture_index, fixture_argv = pg_creates[0]
    assert _fixture_started(calls, fixture_index, fixture_argv, result.docker_state), (
        "qualification must start the pinned pgvector fixture"
    )
    assert fixture_index < build_indexes[0]
    paths = [row.get("path") for row in exchanges]
    assert "/explore" in paths
    assert "/browse" not in paths
    assert 200 in _statuses(exchanges, "/api/health")
    ready = _statuses(exchanges, "/api/readyz")
    assert 503 in ready and 200 in ready
    assert ready.index(503) < ready.index(200)
    assert 200 in _statuses(exchanges, "/explore")
    assert 503 in _statuses(exchanges, "/api/auth/login")
    assert 401 in _statuses(exchanges, "/api/auth/tokens")


def test_qualification_publishes_host_fixture_on_loopback_only() -> None:
    result = _run()
    published = []
    for argv in docker_calls(result):
        if not _is_container_create(argv):
            continue
        published.extend(_publish_flags(argv))
    host_fixture = [item for item in published if item.endswith(":5432") or ":5432" in item]
    assert host_fixture
    for mapping in host_fixture:
        assert mapping.startswith("127.0.0.1:")
        assert "0.0.0.0" not in mapping


def _is_build_subcommand(argv: list[str]) -> bool:
    return bool(argv) and (
        argv[0] == "build" or argv[:2] == ["buildx", "build"]
    )


def test_qualification_cleans_owned_resources_after_injected_build_failure() -> None:
    result = _run(docker_fail_on="build")
    assert result.returncode != 0
    calls = docker_calls(result)
    pg_creates = _pgvector_creates(calls)
    assert pg_creates, "build-failure control requires the PG fixture to be created"
    fixture_index, fixture_argv = pg_creates[0]
    record = _created_fixture_record(result.docker_state, fixture_argv)
    assert record and record.get("id"), (
        "build-failure control requires the fake-daemon created fixture ID record"
    )
    assert _fixture_started(calls, fixture_index, fixture_argv, result.docker_state), (
        "build-failure control requires the PG fixture to be started by name or immutable ID"
    )
    pytest_argv = pytest_calls(result)
    assert pytest_argv, "build-failure control requires the migration pytest witness"
    assert "a2_migration" in " ".join(pytest_argv[0])
    assert pytest_completed(result), "migration witness must complete before build failure"
    build_indexes = [index for index, argv in enumerate(calls) if _is_build_subcommand(argv)]
    assert build_indexes, "build-failure control requires an actual build/buildx build attempt"
    assert fixture_index < build_indexes[0]
    witness_kinds = [row.get("cmd") for row in result.witness]
    assert "pytest" in witness_kinds
    pytest_at = witness_kinds.index("pytest")
    build_at = next(
        index
        for index, row in enumerate(result.witness)
        if row.get("cmd") == "docker" and _is_build_subcommand(row.get("argv") or [])
    )
    assert pytest_at < build_at
    removals = [
        argv
        for argv in calls
        if argv and (
            argv[0] in {"rm", "rmi"}
            or argv[:2] == ["container", "rm"]
            or (argv[0] == "network" and "rm" in argv)
        )
    ]
    assert removals
    remaining = result.docker_state.get("containers", {})
    owned_ids = [
        row["id"]
        for row in result.docker_state.get("created", [])
        if row.get("kind") == "container"
    ]
    assert owned_ids
    assert all(ident not in remaining for ident in owned_ids)
    assert not any("prune" in argv for argv in calls)


@pytest.mark.parametrize("mode", ["skip", "short", "malformed", "missing", "duplicate"])
def test_qualification_refuses_bad_junit_reports(mode: str) -> None:
    result = _run(junit_mode=mode)
    assert pytest_calls(result), "JUnit refusal must occur after the migration pytest run"
    assert result.returncode != 0


def test_qualification_output_contains_no_provider_secrets() -> None:
    result = _run()
    blob = combined_output(result)
    for marker in PROVIDER_MARKERS:
        assert marker not in blob
    for argv in docker_calls(result):
        rendered = " ".join(argv)
        for marker in PROVIDER_MARKERS:
            assert marker not in rendered
