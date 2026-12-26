"""App DML versus migrator schema authority after a successful apply.

Authority: normative. Cites A2 privilege separation and no automatic role creation.
Falsifiers: migrate creating roles, granting the app role schema access, or
allowing the app role to CREATE/ALTER the ledger.
"""

from __future__ import annotations

import asyncpg
import pytest

from migrate_support import (
    assert_ledger_versions,
    assert_success,
    connect,
    list_roles,
    run_async,
    run_migrate,
    table_exists,
)

pytestmark = pytest.mark.a2_migration


def test_app_role_cannot_ddl_or_write_ledger_but_can_dml_after_grant(pg) -> None:
    async def roles_before() -> set[str]:
        conn = await connect(pg.admin_dsn)
        try:
            return await list_roles(conn)
        finally:
            await conn.close()

    before_roles = run_async(roles_before())
    assert_success(run_migrate(pg, through="004"), pg)

    async def check() -> None:
        admin = await connect(pg.admin_dsn)
        try:
            after_roles = await list_roles(admin)
            created = after_roles - before_roles
            unexpected = {
                name
                for name in created
                if not (name.startswith("a2m_") or name.startswith("a2a_"))
            }
            assert unexpected == set()
            flags = await admin.fetchrow(
                "SELECT rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname = $1",
                pg.roles.migrator,
            )
            assert flags["rolsuper"] is False
            assert flags["rolcreatedb"] is False
            assert flags["rolcreaterole"] is False
        finally:
            await admin.close()

        app = await connect(pg.app_dsn)
        try:
            denied = False
            try:
                await app.fetchval("SELECT COUNT(*) FROM users")
            except asyncpg.InsufficientPrivilegeError:
                denied = True
            assert denied
        finally:
            await app.close()

        admin_db = await connect(pg.admin_db_dsn)
        try:
            await admin_db.execute(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public "
                f"TO {pg.roles.app}"
            )
            await admin_db.execute(
                f"REVOKE ALL ON TABLE centaur_schema_migrations FROM {pg.roles.app}"
            )
        finally:
            await admin_db.close()

        app = await connect(pg.app_dsn)
        try:
            await app.execute(
                "INSERT INTO users (github_id, username) VALUES (4242, 'app-writer')"
            )
            writer = await app.fetchval(
                "SELECT username FROM users WHERE github_id = 4242"
            )
            assert writer == "app-writer"
            for statement in (
                "CREATE TABLE app_should_not_create (id int)",
                "ALTER TABLE users ADD COLUMN hacked int",
                "INSERT INTO centaur_schema_migrations (version, sha256, applied_at) "
                "VALUES ('006', '" + ("b" * 64) + "', NOW())",
                "ALTER TABLE centaur_schema_migrations ADD COLUMN extra int",
            ):
                failed = False
                try:
                    await app.execute(statement)
                except asyncpg.InsufficientPrivilegeError:
                    failed = True
                assert failed, statement
        finally:
            await app.close()

        admin_db = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(admin_db, ["001", "002", "003", "004"])
            assert not await table_exists(admin_db, "app_should_not_create")
        finally:
            await admin_db.close()

    run_async(check())
