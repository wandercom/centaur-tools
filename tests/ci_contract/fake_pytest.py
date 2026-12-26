#!/usr/bin/env python3
"""Test-owned pytest witness that writes a configurable JUnit report."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

WITNESS = Path(os.environ["A2_CI_WITNESS"])
MODE = os.environ.get("A2_CI_JUNIT_MODE", "ok")
A2_CASES = (
    ("test_migrate_privileges", "test_app_role_cannot_ddl_or_write_ledger_but_can_dml_after_grant"),
    ("test_migrate_atomicity", "test_failed_later_sql_rolls_back_entire_new_prefix"),
    ("test_migrate_atomicity", "test_002_insert_failure_keeps_committed_001_prefix"),
    ("test_migrate_atomicity", "test_later_ddl_failure_rolls_back_003_and_004_keeping_002"),
    ("test_migrate_atomicity", "test_concurrent_invocations_serialize_without_double_apply"),
    ("test_migrate_atomicity", "test_migrate_waits_for_ledger_lock_then_applies_once"),
    ("test_migrate_002_preflight", "test_flat_legacy_upgrade_preserves_ids_bodies_and_unrelated_rows"),
    ("test_migrate_002_preflight", "test_002_refuses_comment_with_no_destination_thread"),
    ("test_migrate_002_preflight", "test_002_refuses_comment_with_multiple_destination_threads"),
    ("test_migrate_002_preflight", "test_002_refuses_nested_comments"),
    ("test_migrate_002_preflight", "test_002_refuses_reply_id_collision"),
    ("test_migrate_002_preflight", "test_002_refuses_like_wildcard_title_ambiguity"),
    ("test_migrate_002_preflight", "test_002_refuses_same_author_title_overlap_across_tools"),
    ("test_migrate_ledger_refusals", "test_unledgered_existing_schema_is_refused_and_left_unchanged"),
    ("test_migrate_ledger_refusals", "test_mutated_recorded_digest_is_refused"),
    ("test_migrate_ledger_refusals", "test_ledger_gap_is_refused"),
    ("test_migrate_ledger_refusals", "test_unknown_ledger_version_is_refused"),
    ("test_migrate_ledger_refusals", "test_target_below_already_applied_is_refused_without_downgrade"),
    ("test_migrate_ledger_refusals", "test_ledger_ahead_of_missing_schema_milestone_is_refused"),
    ("test_migrate_fresh_and_cli", "test_fresh_default_applies_all_four_with_pinned_receipts"),
    ("test_migrate_fresh_and_cli", "test_through_001_stops_at_initial_schema"),
    ("test_migrate_fresh_and_cli", "test_repeat_same_target_is_noop_and_receipts_identical"),
    ("test_migrate_fresh_and_cli", "test_missing_or_wrong_deployment_mode_refuses_without_schema"),
    ("test_migrate_fresh_and_cli", "test_missing_migration_url_does_not_inherit_other_database_urls"),
    ("test_migrate_fresh_and_cli", "test_non_asyncpg_migration_url_is_refused"),
    ("test_migrate_fresh_and_cli", "test_paths_are_anchored_to_module_not_caller_cwd"),
    ("test_pinned_sql_hashes", "test_pinned_sql_files_keep_original_raw_byte_digests"),
)


def junit_paths(argv: list[str]) -> list[Path]:
    paths: list[Path] = []
    for index, item in enumerate(argv):
        if item in {"--junitxml", "--junit-xml"} and index + 1 < len(argv):
            paths.append(Path(argv[index + 1]))
        elif item.startswith("--junitxml="):
            paths.append(Path(item.split("=", 1)[1]))
        elif item.startswith("--junit-xml="):
            paths.append(Path(item.split("=", 1)[1]))
    extra = os.environ.get("A2_CI_JUNIT_PATH")
    if extra:
        paths.append(Path(extra))
    unique: list[Path] = []
    for path in paths:
        if path not in unique:
            unique.append(path)
    return unique


def report_xml(mode: str) -> str:
    if mode == "malformed":
        return "<testsuites><testsuite"
    selected = list(A2_CASES[:26] if mode == "short" else A2_CASES)
    if mode == "duplicate":
        selected = list(A2_CASES[:-1]) + [A2_CASES[0]]
    skipped = 1 if mode == "skip" else 0
    cases = []
    for index, (classname, name) in enumerate(selected):
        if skipped and index == 0:
            cases.append(
                f'<testcase classname="{classname}" name="{name}"><skipped/></testcase>'
            )
        else:
            cases.append(f'<testcase classname="{classname}" name="{name}"/>')
    tests = len(selected)
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        "<testsuites>"
        f'<testsuite name="pytest" errors="0" failures="0" skipped="{skipped}" tests="{tests}">'
        + "".join(cases)
        + "</testsuite></testsuites>"
    )


def main() -> int:
    argv = sys.argv[1:]
    with WITNESS.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"cmd": "pytest", "argv": argv}) + "\n")
    if MODE == "missing":
        return 0
    xml = report_xml(MODE)
    for path in junit_paths(argv):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(xml, encoding="utf-8")
    with WITNESS.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"cmd": "pytest", "argv": argv, "completed": True}) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
