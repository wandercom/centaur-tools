"""Atomic rollback, lock serialization, and concurrent apply.

Authority: normative. Cites A2 transaction and lock rules.
Falsifiers: committing a partial prefix, double-applying under concurrency,
or leaving 002 effects after a later SQL failure.
"""

from __future__ import annotations

import pytest

from migrate_support import (
    assert_ledger_versions,
    assert_milestone,
    assert_no_secret_or_sql_leak,
    assert_refusal,
    assert_success,
    connect,
    fetch_ledger,
    run_async,
    run_migrate,
    start_migrate,
    table_exists,
    wait_until_lock_wait,
)
from legacy_fixtures import COMMENT, seed_flat_legacy_upgrade

pytestmark = pytest.mark.a2_migration


def test_failed_later_sql_rolls_back_entire_new_prefix(pg) -> None:
    async def arm_failure() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await conn.execute(
                """
                CREATE OR REPLACE FUNCTION a2_fail_api_tokens() RETURNS event_trigger AS $$
                BEGIN
                    IF EXISTS (
                        SELECT 1 FROM pg_event_trigger_ddl_commands()
                        WHERE object_identity LIKE '%api_tokens%'
                    ) THEN
                        RAISE EXCEPTION 'a2 injected api_tokens ddl failure';
                    END IF;
                END;
                $$ LANGUAGE plpgsql
                """
            )
            await conn.execute(
                """
                CREATE EVENT TRIGGER a2_fail_api_tokens
                ON ddl_command_end
                EXECUTE FUNCTION a2_fail_api_tokens()
                """
            )
        finally:
            await conn.close()

    run_async(arm_failure())
    result = run_migrate(pg, through="004")
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            assert await fetch_ledger(conn) == []
            assert not await table_exists(conn, "users")
            assert not await table_exists(conn, "forum_replies")
            assert not await table_exists(conn, "api_tokens")
            assert not await table_exists(conn, "centaur_schema_migrations")
        finally:
            await conn.close()

    run_async(check())


def test_002_insert_failure_keeps_committed_001_prefix(pg) -> None:
    assert_success(run_migrate(pg, through="001"), pg)

    async def seed_and_arm() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await seed_flat_legacy_upgrade(conn)
            await conn.execute(
                """
                CREATE OR REPLACE FUNCTION a2_fail_reply_insert() RETURNS trigger AS $$
                BEGIN
                    RAISE EXCEPTION 'a2 injected reply insert failure';
                END;
                $$ LANGUAGE plpgsql
                """
            )
            await conn.execute(
                """
                CREATE TRIGGER a2_fail_reply_insert
                BEFORE INSERT ON forum_replies
                FOR EACH ROW EXECUTE FUNCTION a2_fail_reply_insert()
                """
            )
        finally:
            await conn.close()

    run_async(seed_and_arm())
    result = run_migrate(pg, through="004")
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(conn, ["001"])
            await assert_milestone(conn, "001")
            comment = await conn.fetchrow("SELECT id, body FROM tool_comments WHERE id = $1", COMMENT)
            assert comment["body"] == "flat comment body"
            replies = await conn.fetchval("SELECT COUNT(*) FROM forum_replies WHERE id = $1", COMMENT)
            assert replies == 0
        finally:
            await conn.close()

    run_async(check())


def test_later_ddl_failure_rolls_back_003_and_004_keeping_002(pg) -> None:
    assert_success(run_migrate(pg, through="002"), pg)

    async def arm() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await conn.execute(
                """
                CREATE OR REPLACE FUNCTION a2_fail_api_tokens() RETURNS event_trigger AS $$
                BEGIN
                    IF EXISTS (
                        SELECT 1 FROM pg_event_trigger_ddl_commands()
                        WHERE object_identity LIKE '%api_tokens%'
                    ) THEN
                        RAISE EXCEPTION 'a2 injected api_tokens ddl failure';
                    END IF;
                END;
                $$ LANGUAGE plpgsql
                """
            )
            await conn.execute(
                """
                CREATE EVENT TRIGGER a2_fail_api_tokens
                ON ddl_command_end
                EXECUTE FUNCTION a2_fail_api_tokens()
                """
            )
        finally:
            await conn.close()

    run_async(arm())
    result = run_migrate(pg, through="004")
    assert_refusal(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(conn, ["001", "002"])
            await assert_milestone(conn, "002")
            assert not await table_exists(conn, "thread_votes")
            assert not await table_exists(conn, "api_tokens")
        finally:
            await conn.close()

    run_async(check())


def test_concurrent_invocations_serialize_without_double_apply(pg) -> None:
    assert_success(run_migrate(pg, through="001"), pg)

    async def race() -> None:
        holder = await connect(pg.admin_db_dsn)
        first = second = None
        try:
            tx = holder.transaction()
            await tx.start()
            await holder.execute(
                "LOCK TABLE centaur_schema_migrations IN ACCESS EXCLUSIVE MODE"
            )
            first = start_migrate(pg, through="004")
            second = start_migrate(pg, through="004")
            await wait_until_lock_wait(pg.admin_db_dsn, [first, second], minimum_waiters=2)
            await tx.rollback()
            out1 = first.communicate(timeout=60)
            out2 = second.communicate(timeout=60)
            assert_no_secret_or_sql_leak(out1[0], out1[1], pg)
            assert_no_secret_or_sql_leak(out2[0], out2[1], pg)
            assert first.returncode == 0, out1[1]
            assert second.returncode == 0, out2[1]
        finally:
            for proc in (first, second):
                if proc is not None and proc.poll() is None:
                    proc.kill()
                    proc.communicate()
            await holder.close()

    run_async(race())

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(conn, ["001", "002", "003", "004"])
            await assert_milestone(conn, "004")
            count = await conn.fetchval("SELECT COUNT(*) FROM centaur_schema_migrations")
            assert count == 4
        finally:
            await conn.close()

    run_async(check())


def test_migrate_waits_for_ledger_lock_then_applies_once(pg) -> None:
    assert_success(run_migrate(pg, through="001"), pg)

    async def hold_and_run() -> None:
        holder = await connect(pg.admin_db_dsn)
        proc = None
        try:
            tx = holder.transaction()
            await tx.start()
            await holder.execute(
                "LOCK TABLE centaur_schema_migrations IN ACCESS EXCLUSIVE MODE"
            )
            proc = start_migrate(pg, through="002")
            await wait_until_lock_wait(pg.admin_db_dsn, proc)
            await tx.rollback()
            stdout, stderr = proc.communicate(timeout=60)
            assert proc.returncode == 0, stderr
        finally:
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.communicate()
            await holder.close()

    run_async(hold_and_run())

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(conn, ["001", "002"])
            await assert_milestone(conn, "002")
        finally:
            await conn.close()

    run_async(check())
