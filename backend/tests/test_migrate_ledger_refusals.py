"""Ledger integrity, unledgered databases, and target-below-applied refusal.

Authority: normative. Cites A2 receipt rules and fail-closed historical adoption.
Falsifiers: trusting a mutated digest, applying across a gap or unknown version,
adopting an unledgered schema, or downgrading when --through is below applied.
"""

from __future__ import annotations

import asyncpg
import pytest

from migrate_support import (
    apply_sql_file,
    assert_ledger_versions,
    assert_milestone,
    assert_refusal,
    assert_success,
    connect,
    drop_version_check_constraints,
    fetch_ledger,
    ledger_check_constraints,
    ledger_has_primary_key,
    receipts_equal,
    run_async,
    run_migrate,
    table_exists,
)

UNKNOWN_VERSION = "005"
UNKNOWN_DIGEST = "a" * 64

pytestmark = pytest.mark.a2_migration


def test_unledgered_existing_schema_is_refused_and_left_unchanged(pg) -> None:
    async def fabricate() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await apply_sql_file(conn, "001_initial.sql")
            assert await table_exists(conn, "tool_comments")
            assert await fetch_ledger(conn) == []
        finally:
            await conn.close()

    run_async(fabricate())
    result = run_migrate(pg, through="004")
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            assert await fetch_ledger(conn) == []
            assert await table_exists(conn, "tool_comments")
            assert await table_exists(conn, "users")
            assert not await table_exists(conn, "thread_votes")
        finally:
            await conn.close()

    run_async(check())


def test_mutated_recorded_digest_is_refused(pg) -> None:
    assert_success(run_migrate(pg, through="004"), pg)

    async def tamper() -> list:
        conn = await connect(pg.admin_db_dsn)
        try:
            before = [dict(row) for row in await fetch_ledger(conn)]
            await conn.execute(
                "UPDATE centaur_schema_migrations SET sha256 = $1 WHERE version = '002'",
                "0" * 64,
            )
            return before
        finally:
            await conn.close()

    run_async(tamper())
    result = run_migrate(pg, through="004")
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            rows = await fetch_ledger(conn)
            digest = next(row["sha256"] for row in rows if row["version"] == "002")
            assert digest == "0" * 64
            await assert_milestone(conn, "004")
        finally:
            await conn.close()

    run_async(check())


def test_ledger_gap_is_refused(pg) -> None:
    assert_success(run_migrate(pg, through="004"), pg)

    async def punch_gap() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await conn.execute("DELETE FROM centaur_schema_migrations WHERE version = '002'")
        finally:
            await conn.close()

    run_async(punch_gap())
    result = run_migrate(pg, through="004")
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            versions = [row["version"] for row in await fetch_ledger(conn)]
            assert versions == ["001", "003", "004"]
            await assert_milestone(conn, "004")
        finally:
            await conn.close()

    run_async(check())


def test_unknown_ledger_version_is_refused(pg) -> None:
    assert_success(run_migrate(pg, through="002"), pg)

    async def insert_unknown_row(conn: asyncpg.Connection) -> None:
        await conn.execute(
            """
            INSERT INTO centaur_schema_migrations (version, sha256, applied_at)
            VALUES ($1, $2, NOW())
            """,
            UNKNOWN_VERSION,
            UNKNOWN_DIGEST,
        )

    async def prepare_unknown() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            storage_rejected = False
            try:
                await insert_unknown_row(conn)
            except asyncpg.CheckViolationError:
                storage_rejected = True

            if storage_rejected:
                versions = [row["version"] for row in await fetch_ledger(conn)]
                assert versions == ["001", "002"]
                checks_before = await ledger_check_constraints(conn)
                digest_before = [
                    row["conname"]
                    for row in checks_before
                    if "sha256" in row["definition"].lower()
                ]
                assert await ledger_has_primary_key(conn)
                dropped = await drop_version_check_constraints(conn)
                assert dropped
                checks_after = await ledger_check_constraints(conn)
                digest_after = [
                    row["conname"]
                    for row in checks_after
                    if "sha256" in row["definition"].lower()
                ]
                assert digest_after == digest_before
                assert await ledger_has_primary_key(conn)
                await insert_unknown_row(conn)

            row = await conn.fetchrow(
                """
                SELECT version, sha256, applied_at
                FROM centaur_schema_migrations
                WHERE version = $1
                """,
                UNKNOWN_VERSION,
            )
            assert row is not None
            assert row["version"] == UNKNOWN_VERSION
            assert row["sha256"] == UNKNOWN_DIGEST
            assert row["applied_at"] is not None
        finally:
            await conn.close()

    run_async(prepare_unknown())
    result = run_migrate(pg, through="004")
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            rows = await fetch_ledger(conn)
            versions = [row["version"] for row in rows]
            assert versions == ["001", "002", "005"]
            unknown = next(row for row in rows if row["version"] == UNKNOWN_VERSION)
            assert unknown["sha256"] == UNKNOWN_DIGEST
            await assert_milestone(conn, "002")
            assert not await table_exists(conn, "thread_votes")
            assert not await table_exists(conn, "api_tokens")
        finally:
            await conn.close()

    run_async(check())


def test_target_below_already_applied_is_refused_without_downgrade(pg) -> None:
    assert_success(run_migrate(pg, through="004"), pg)

    async def before() -> list:
        conn = await connect(pg.admin_db_dsn)
        try:
            return [dict(row) for row in await fetch_ledger(conn)]
        finally:
            await conn.close()

    receipts = run_async(before())
    result = run_migrate(pg, through="002")
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            after = [dict(row) for row in await fetch_ledger(conn)]
            assert receipts_equal(receipts, after)
            await assert_ledger_versions(conn, ["001", "002", "003", "004"])
            await assert_milestone(conn, "004")
        finally:
            await conn.close()

    run_async(check())


def test_ledger_ahead_of_missing_schema_milestone_is_refused(pg) -> None:
    assert_success(run_migrate(pg, through="002"), pg)

    async def drop_milestone() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await conn.execute("ALTER TABLE forum_threads DROP COLUMN tool_id")
        finally:
            await conn.close()

    run_async(drop_milestone())
    result = run_migrate(pg, through="004")
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(conn, ["001", "002"])
            assert not await table_exists(conn, "thread_votes")
            assert not await table_exists(conn, "api_tokens")
        finally:
            await conn.close()

    run_async(check())
