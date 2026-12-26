"""Assertions and re-exports for A2 migration tests."""

from __future__ import annotations

import asyncio
import hashlib
import subprocess
import time
from typing import Any, Iterable, Mapping, Sequence

import asyncpg

from migrate_contract import (
    ADMIN_URL_ENV,
    APP_TABLES_001,
    BACKEND_ROOT,
    LEDGER,
    LOCK_POLL_S,
    MIGRATIONS_DIR,
    PINNED_SQL_SHA256,
    REPO_ROOT,
    VERSION_FILES,
    secret_needles,
    sql_leak_needles,
)
from migrate_fixture import (
    Cluster,
    DisposablePostgres,
    connect,
    require_admin_url,
    run_async,
    run_migrate,
    start_migrate,
)

__all__ = [
    "ADMIN_URL_ENV",
    "BACKEND_ROOT",
    "Cluster",
    "DisposablePostgres",
    "MIGRATIONS_DIR",
    "PINNED_SQL_SHA256",
    "REPO_ROOT",
    "assert_ledger_versions",
    "assert_milestone",
    "assert_refusal",
    "assert_success",
    "column_exists",
    "connect",
    "fetch_ledger",
    "list_roles",
    "receipts_equal",
    "require_admin_url",
    "run_async",
    "run_migrate",
    "snapshot_table",
    "start_migrate",
    "table_exists",
    "wait_until_lock_wait",
    "apply_sql_file",
    "drop_version_check_constraints",
    "ledger_check_constraints",
    "ledger_has_primary_key",
]


def assert_no_secret_or_sql_leak(
    stdout: str, stderr: str, cluster: Cluster
) -> None:
    blob = f"{stdout}\n{stderr}"
    for needle in secret_needles(
        cluster.migrator_url,
        cluster.migrator_dsn,
        cluster.app_dsn,
        cluster.admin_db_dsn,
        cluster.admin_dsn,
    ):
        assert needle not in blob
    for needle in sql_leak_needles():
        assert needle not in blob
    assert cluster.roles.migrator_password not in blob
    assert cluster.roles.app_password not in blob


def assert_success(result: subprocess.CompletedProcess[str], cluster: Cluster) -> None:
    assert_no_secret_or_sql_leak(result.stdout or "", result.stderr or "", cluster)
    assert result.returncode == 0, result.stderr


def assert_refusal(result: subprocess.CompletedProcess[str], cluster: Cluster) -> None:
    assert_no_secret_or_sql_leak(result.stdout or "", result.stderr or "", cluster)
    assert result.returncode != 0
    diagnostic = (result.stdout or "") + (result.stderr or "")
    assert diagnostic.strip()


async def fetch_ledger(conn: asyncpg.Connection) -> list[asyncpg.Record]:
    exists = await conn.fetchval("SELECT to_regclass($1)", f"public.{LEDGER}")
    if exists is None:
        return []
    return await conn.fetch(
        f"SELECT version, sha256, applied_at FROM {LEDGER} ORDER BY version"
    )


async def table_exists(conn: asyncpg.Connection, name: str) -> bool:
    return await conn.fetchval("SELECT to_regclass($1) IS NOT NULL", f"public.{name}")


async def column_exists(conn: asyncpg.Connection, table: str, column: str) -> bool:
    return bool(
        await conn.fetchval(
            """
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = $1 AND column_name = $2
            """,
            table,
            column,
        )
    )


async def assert_ledger_versions(conn: asyncpg.Connection, versions: Sequence[str]) -> None:
    rows = await fetch_ledger(conn)
    assert [row["version"] for row in rows] == list(versions)
    for row in rows:
        expected = PINNED_SQL_SHA256[VERSION_FILES[row["version"]]]
        digest = hashlib.sha256(
            (MIGRATIONS_DIR / VERSION_FILES[row["version"]]).read_bytes()
        ).hexdigest()
        assert digest == expected
        assert row["sha256"] == expected
        assert row["sha256"] == row["sha256"].lower()
        assert len(row["sha256"]) == 64
        assert row["applied_at"] is not None


async def assert_milestone(conn: asyncpg.Connection, version: str) -> None:
    for table in APP_TABLES_001:
        if table == "tool_comments" and version >= "002":
            assert not await table_exists(conn, table)
        else:
            assert await table_exists(conn, table), table
    if version >= "002":
        assert await column_exists(conn, "forum_threads", "tool_id")
    else:
        assert not await column_exists(conn, "forum_threads", "tool_id")
    assert await table_exists(conn, "thread_votes") is (version >= "003")
    assert await table_exists(conn, "api_tokens") is (version >= "004")
    cats = await conn.fetch("SELECT slug FROM forum_categories ORDER BY sort_order")
    assert [row["slug"] for row in cats] == [
        "announcements",
        "help",
        "show-and-tell",
        "meta",
    ]


async def apply_sql_file(conn: asyncpg.Connection, filename: str) -> None:
    sql = (MIGRATIONS_DIR / filename).read_text(encoding="utf-8")
    await conn.execute(sql)


async def snapshot_table(
    conn: asyncpg.Connection, table: str, order_by: str
) -> list[dict[str, Any]]:
    rows = await conn.fetch(f"SELECT * FROM {table} ORDER BY {order_by}")
    return [dict(row) for row in rows]


async def list_roles(conn: asyncpg.Connection) -> set[str]:
    rows = await conn.fetch("SELECT rolname FROM pg_roles")
    return {row["rolname"] for row in rows}


async def wait_until_lock_wait(
    admin_db_dsn: str,
    procs: subprocess.Popen[str] | Sequence[subprocess.Popen[str]],
    minimum_waiters: int = 1,
) -> None:
    watched = [procs] if isinstance(procs, subprocess.Popen) else list(procs)
    deadline = time.monotonic() + LOCK_POLL_S
    conn = await connect(admin_db_dsn)
    try:
        while time.monotonic() < deadline:
            for proc in watched:
                if proc.poll() is not None:
                    _stdout, stderr = proc.communicate()
                    raise AssertionError(
                        "migrate exited before waiting on the held ledger lock: "
                        f"{proc.returncode} {stderr}"
                    )
            waiting = await conn.fetchval(
                """
                SELECT COUNT(*) FROM pg_stat_activity
                WHERE datname = current_database()
                  AND wait_event_type = 'Lock'
                  AND pid <> pg_backend_pid()
                """
            )
            if waiting >= minimum_waiters:
                return
            await asyncio.sleep(0.05)
    finally:
        await conn.close()
    for proc in watched:
        proc.kill()
        proc.communicate()
    raise AssertionError("migrate never waited on the held ledger lock")


def receipts_equal(
    before: Iterable[Mapping[str, Any]], after: Iterable[Mapping[str, Any]]
) -> bool:
    def freeze(rows: Iterable[Mapping[str, Any]]) -> list[tuple[Any, ...]]:
        return [(r["version"], r["sha256"], r["applied_at"]) for r in rows]

    return freeze(before) == freeze(after)


async def ledger_check_constraints(conn: asyncpg.Connection) -> list[asyncpg.Record]:
    return await conn.fetch(
        """
        SELECT c.conname,
               pg_get_constraintdef(c.oid) AS definition,
               quote_ident(c.conname) AS quoted_name
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE n.nspname = 'public'
          AND t.relname = $1
          AND c.contype = 'c'
        ORDER BY c.conname
        """,
        LEDGER,
    )


async def ledger_has_primary_key(conn: asyncpg.Connection) -> bool:
    return bool(
        await conn.fetchval(
            """
            SELECT 1
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = 'public'
              AND t.relname = $1
              AND c.contype = 'p'
            """,
            LEDGER,
        )
    )


def is_digest_check(definition: str) -> bool:
    return "sha256" in definition.lower()


def is_version_only_check(definition: str) -> bool:
    lowered = definition.lower()
    return "version" in lowered and not is_digest_check(definition)


async def drop_version_check_constraints(conn: asyncpg.Connection) -> list[str]:
    dropped: list[str] = []
    for row in await ledger_check_constraints(conn):
        if not is_version_only_check(row["definition"]):
            continue
        await conn.execute(
            f"ALTER TABLE {LEDGER} DROP CONSTRAINT {row['quoted_name']}"
        )
        dropped.append(row["conname"])
    return dropped
