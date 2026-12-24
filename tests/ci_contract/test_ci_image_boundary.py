"""Built-image env and runtime path boundary at the inert Docker witness.

Authority: normative. Cites no baked app/provider/credential env values and
runtime application-root exclusion of private/credential/test/host-venv
artifacts. Official-base PATH and public GPG_KEY are not credentials.
Contaminated synthetic env or forbidden path probes must fail closed before
qualification success, clean owned resources, and never print secret values.
These mocks are not Linux OCI proof.
"""

from __future__ import annotations

import pytest

from harness import QualificationHarness, combined_output, docker_calls
from image_boundary import CONTAMINATED_VALUE, secret_values

pytestmark = pytest.mark.ci_contract


def _run(**kwargs):
    harness = QualificationHarness(**kwargs)
    try:
        return harness.run()
    finally:
        harness.close()


def _assert_cleanup(result) -> None:
    calls = docker_calls(result)
    created = [
        argv
        for argv in calls
        if argv and (
            argv[0] in {"run", "create"}
            or argv[:2] in (["container", "run"], ["container", "create"], ["network", "create"])
        )
    ]
    removals = [
        argv
        for argv in calls
        if argv and (
            argv[0] in {"rm", "rmi"}
            or argv[:2] == ["container", "rm"]
            or (argv[0] == "network" and "rm" in argv)
        )
    ]
    if created:
        assert removals
    assert result.docker_state.get("containers", {}) == {}
    assert result.docker_state.get("networks", {}) == {}
    assert not any("prune" in argv for argv in calls)


def _assert_values_unprinted(result) -> None:
    blob = combined_output(result)
    for value in secret_values():
        assert value not in blob
    assert CONTAMINATED_VALUE not in blob
    for argv in docker_calls(result):
        rendered = " ".join(argv)
        for value in secret_values():
            assert value not in rendered


def test_qualification_accepts_official_base_env_without_treating_it_as_credentials() -> None:
    result = _run()
    assert result.returncode == 0
    _assert_values_unprinted(result)
    inspected = [
        argv
        for argv in docker_calls(result)
        if argv and (argv[0] in {"inspect", "image"} or argv[:2] == ["image", "inspect"])
    ]
    assert inspected, "qualification must inspect built image metadata"
    probes = [argv[-1] for argv in docker_calls(result) if argv[-4:-1] == ["sh", "-eu", "-s"]]
    assert sorted(probes) == ["api", "web"], "both governed roots must be checked"


def test_qualification_refuses_baked_app_secret_env_without_printing_values() -> None:
    result = _run(docker_image_env="contaminated")
    assert result.returncode != 0
    _assert_values_unprinted(result)
    _assert_cleanup(result)


def test_qualification_refuses_forbidden_runtime_paths_and_cleans_owned_resources() -> None:
    for mode, families in (
        ("forbidden", ["api"]),
        ("forbidden-api", ["api"]),
        ("forbidden-web", ["api", "web"]),
    ):
        result = _run(docker_image_paths=mode)
        assert result.returncode != 0
        probes = [argv[-1] for argv in docker_calls(result) if argv[-4:-1] == ["sh", "-eu", "-s"]]
        assert probes == families
        _assert_values_unprinted(result)
        _assert_cleanup(result)
