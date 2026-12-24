"""Fresh apply, CLI opt-in, default target, cwd independence, and no-op repeat.

Authority: normative. Cites A2 public contract for `python -m api.migrate`.
Falsifiers: startup-only migrator, inherited DB URL, echoing secrets, applying
past --through, mutating receipts on repeat, depending on caller cwd.
"""

from __future__ import annotations

import pytest

from migrate_support import (
    assert_ledger_versions,
    assert_milestone,
    assert_refusal,
    assert_success,
    connect,
    fetch_ledger,
    receipts_equal,
    run_async,
    run_migrate,
    snapshot_table,
    BACKEND_ROOT,
    REPO_ROOT,
)

pytestmark = pytest.mark.a2_migration


def test_fresh_default_applies_all_four_with_pinned_receipts(pg) -> None:
    result = run_migrate(pg, through=None)
    assert_success(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(conn, ["001", "002", "003", "004"])
            await assert_milestone(conn, "004")
        finally:
            await conn.close()

    run_async(check())


def test_through_001_stops_at_initial_schema(pg) -> None:
    result = run_migrate(pg, through="001")
    assert_success(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(conn, ["001"])
            await assert_milestone(conn, "001")
        finally:
            await conn.close()

    run_async(check())


def test_repeat_same_target_is_noop_and_receipts_identical(pg) -> None:
    first = run_migrate(pg, through="004")
    assert_success(first, pg)

    async def before() -> tuple[list, list, list]:
        conn = await connect(pg.admin_db_dsn)
        try:
            ledger = [dict(row) for row in await fetch_ledger(conn)]
            users = await snapshot_table(conn, "users", "id")
            tokens = await snapshot_table(conn, "api_tokens", "id")
            return ledger, users, tokens
        finally:
            await conn.close()

    ledger_before, users_before, tokens_before = run_async(before())
    second = run_migrate(pg, through="004")
    assert_success(second, pg)

    async def after() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            ledger_after = [dict(row) for row in await fetch_ledger(conn)]
            assert receipts_equal(ledger_before, ledger_after)
            assert await snapshot_table(conn, "users", "id") == users_before
            assert await snapshot_table(conn, "api_tokens", "id") == tokens_before
            await assert_milestone(conn, "004")
        finally:
            await conn.close()

    run_async(after())


def test_missing_or_wrong_deployment_mode_refuses_without_schema(pg) -> None:
    missing = run_migrate(pg, drop_env=("CENTAUR_DEPLOYMENT_MODE",))
    assert_refusal(missing, pg)
    wrong = run_migrate(pg, extra_env={"CENTAUR_DEPLOYMENT_MODE": "production"})
    assert_refusal(wrong, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            assert await fetch_ledger(conn) == []
            await assert_no_app_schema(conn)
        finally:
            await conn.close()

    run_async(check())


def test_missing_migration_url_does_not_inherit_other_database_urls(pg) -> None:
    result = run_migrate(
        pg,
        extra_env={
            "DATABASE_URL": pg.migrator_url,
            "CENTAUR_DATABASE_URL": pg.migrator_url,
        },
        drop_env=("CENTAUR_MIGRATION_DATABASE_URL",),
    )
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            assert await fetch_ledger(conn) == []
            await assert_no_app_schema(conn)
        finally:
            await conn.close()

    run_async(check())


def test_non_asyncpg_migration_url_is_refused(pg) -> None:
    result = run_migrate(
        pg,
        extra_env={"CENTAUR_MIGRATION_DATABASE_URL": pg.migrator_dsn},
    )
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            assert await fetch_ledger(conn) == []
        finally:
            await conn.close()

    run_async(check())


def test_paths_are_anchored_to_module_not_caller_cwd(pg) -> None:
    result = run_migrate(pg, through="001", cwd=REPO_ROOT)
    assert_success(result, pg)
    other = run_migrate(pg, through="001", cwd=BACKEND_ROOT)
    assert_success(other, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(conn, ["001"])
        finally:
            await conn.close()

    run_async(check())


async def assert_no_app_schema(conn) -> None:
    from migrate_support import table_exists

    assert not await table_exists(conn, "users")
    assert not await table_exists(conn, "centaur_schema_migrations")
