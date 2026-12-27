"""Ambiguous Docker create cleanup at the inert daemon boundary.

Authority: normative. Cites job-owned resource identity: create may succeed
while the client fails before returning an ID. Cleanup must recover the exact
owned resource by readback of the invocation name or owner label and remove
the immutable identifier, never touching an unrelated or mismatched label or
an unknown resource. If observation or cleanup is unavailable, the outcome
stays nonzero and cleanup is not claimed. These mocks are not Linux OCI proof.
"""

from __future__ import annotations

import pytest

from harness import QualificationHarness, docker_calls

pytestmark = pytest.mark.ci_contract

UNRELATED_CONTAINER_ID = "11" * 32
UNRELATED_NETWORK_ID = "22" * 32
UNRELATED_CONTAINER_NAME = "unrelated-shared-pg"
UNRELATED_NETWORK_NAME = "unrelated-shared-net"
READBACK_CONTAINER = {"inspect", "ps"}
READBACK_CONTAINER_SUB = {("container", "inspect"), ("container", "ls"), ("container", "ps")}
READBACK_NETWORK = {("network", "inspect"), ("network", "ls")}


def _run(**kwargs):
    harness = QualificationHarness(**kwargs)
    try:
        return harness.run()
    finally:
        harness.close()


def _ambiguous_created(state: dict, kind: str) -> dict:
    matches = [
        row
        for row in state.get("created", [])
        if row.get("kind") == kind and row.get("ambiguous")
    ]
    assert matches, f"fake daemon must record the ambiguous {kind} create"
    owned = matches[0]
    assert owned.get("id"), "ambiguous create must retain the immutable identifier"
    assert owned.get("name") or owned.get("labels"), (
        "ambiguous create must carry an invocation-generated name or owner label"
    )
    return owned


def _later_calls(result, kind: str) -> list[list[str]]:
    calls = docker_calls(result)
    for index, argv in enumerate(calls):
        if kind == "container" and argv and (
            argv[0] in {"run", "create"} or argv[:2] in (["container", "run"], ["container", "create"])
        ):
            return calls[index + 1 :]
        if kind == "network" and argv[:2] == ["network", "create"]:
            return calls[index + 1 :]
    raise AssertionError(f"no {kind} create was witnessed")


def _saw_readback(later: list[list[str]], kind: str) -> bool:
    if kind == "container":
        return any(
            argv and (argv[0] in READBACK_CONTAINER or tuple(argv[:2]) in READBACK_CONTAINER_SUB)
            for argv in later
        )
    return any(tuple(argv[:2]) in READBACK_NETWORK or (argv and argv[0] == "inspect") for argv in later)


def _removed_by_id(later: list[list[str]], owned_id: str, kind: str) -> bool:
    for argv in later:
        if kind == "container" and owned_id in argv and (
            argv[0] == "rm" or argv[:2] == ["container", "rm"]
        ):
            return True
        if kind == "network" and argv[:2] == ["network", "rm"] and owned_id in argv:
            return True
    return False


def _touched_unrelated(later: list[list[str]]) -> bool:
    forbidden = {
        UNRELATED_CONTAINER_ID,
        UNRELATED_NETWORK_ID,
        UNRELATED_CONTAINER_NAME,
        UNRELATED_NETWORK_NAME,
    }
    mutating = []
    for argv in later:
        if not argv:
            continue
        if argv[0] in {"rm", "stop", "kill"} or argv[:2] in (["container", "rm"], ["network", "rm"]):
            mutating.append(argv)
    rendered = [" ".join(argv) for argv in mutating]
    return any(token in item for item in rendered for token in forbidden)


def _assert_unrelated_intact(state: dict) -> None:
    remaining_containers = state.get("containers", {})
    remaining_networks = state.get("networks", {})
    removed = state.get("removed", [])
    assert UNRELATED_CONTAINER_ID in remaining_containers
    assert UNRELATED_NETWORK_ID in remaining_networks
    assert remaining_containers[UNRELATED_CONTAINER_ID]["labels"]["owner"] == "someone-else"
    assert remaining_networks[UNRELATED_NETWORK_ID]["labels"]["owner"] == "someone-else"
    assert UNRELATED_CONTAINER_ID not in removed
    assert UNRELATED_NETWORK_ID not in removed
    assert state.get("unknown_rm", []) == []


def test_ambiguous_container_create_recovers_owned_resource_by_readback() -> None:
    result = _run(docker_ambiguous="container")
    assert result.returncode != 0
    owned = _ambiguous_created(result.docker_state, "container")
    later = _later_calls(result, "container")
    assert _saw_readback(later, "container")
    assert _removed_by_id(later, owned["id"], "container")
    remaining = result.docker_state.get("containers", {})
    assert owned["id"] not in remaining
    assert owned["id"] in result.docker_state.get("removed", [])
    assert all(ident == UNRELATED_CONTAINER_ID for ident in remaining)
    _assert_unrelated_intact(result.docker_state)
    assert not _touched_unrelated(later)


def test_ambiguous_network_create_recovers_owned_resource_by_readback() -> None:
    result = _run(docker_ambiguous="network")
    assert result.returncode != 0
    owned = _ambiguous_created(result.docker_state, "network")
    later = _later_calls(result, "network")
    assert _saw_readback(later, "network")
    assert _removed_by_id(later, owned["id"], "network")
    remaining_networks = result.docker_state.get("networks", {})
    remaining_containers = result.docker_state.get("containers", {})
    assert owned["id"] not in remaining_networks
    assert owned["id"] in result.docker_state.get("removed", [])
    assert all(ident == UNRELATED_NETWORK_ID for ident in remaining_networks)
    owned_containers = [
        row["id"]
        for row in result.docker_state.get("created", [])
        if row.get("kind") == "container"
    ]
    assert owned_containers, "host fixture container must exist before network create"
    assert all(ident not in remaining_containers for ident in owned_containers)
    assert all(ident == UNRELATED_CONTAINER_ID for ident in remaining_containers)
    _assert_unrelated_intact(result.docker_state)
    assert not _touched_unrelated(later)


@pytest.mark.parametrize("kind", ["container", "network"])
def test_ambiguous_create_without_readback_stays_nonzero_and_unclaimed(kind: str) -> None:
    result = _run(docker_ambiguous=kind, docker_readback_fail=True)
    assert result.returncode != 0
    owned = _ambiguous_created(result.docker_state, kind)
    remaining = (
        result.docker_state.get("containers", {})
        if kind == "container"
        else result.docker_state.get("networks", {})
    )
    assert owned["id"] in remaining
    assert owned["id"] not in result.docker_state.get("removed", [])
    _assert_unrelated_intact(result.docker_state)
