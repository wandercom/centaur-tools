"""Disposable PostgreSQL databases and migrate CLI subprocess helpers."""

from __future__ import annotations

import asyncio
import os
import secrets
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import asyncpg

from migrate_contract import (
    ADMIN_URL_ENV,
    BACKEND_ROOT,
    SUBPROCESS_TIMEOUT_S,
    migrator_sqlalchemy_url,
    replace_db,
    to_asyncpg_dsn,
)


def require_admin_url() -> str:
    url = os.environ.get(ADMIN_URL_ENV)
    if not url:
        raise RuntimeError(
            f"{ADMIN_URL_ENV} must be set by the Validator to the disposable "
            "PostgreSQL 17 admin URL; tests do not read application database env"
        )
    return url


def run_async(coro: Any) -> Any:
    return asyncio.run(coro)


async def connect(dsn: str) -> asyncpg.Connection:
    return await asyncpg.connect(dsn)


@dataclass
class Roles:
    migrator: str
    migrator_password: str
    app: str
    app_password: str


@dataclass
class Cluster:
    admin_dsn: str
    database: str
    admin_db_dsn: str
    migrator_dsn: str
    migrator_url: str
    app_dsn: str
    roles: Roles
    home: str


class DisposablePostgres:
    def __init__(self, admin_url: str) -> None:
        self.admin_url = admin_url
        self.admin_dsn = to_asyncpg_dsn(admin_url)
        self._created: Cluster | None = None
        self._home: tempfile.TemporaryDirectory[str] | None = None

    def open(self) -> Cluster:
        suffix = secrets.token_hex(6)
        database = f"a2t_{suffix}"
        roles = Roles(
            migrator=f"a2m_{suffix}",
            migrator_password=f"mig_{secrets.token_hex(8)}",
            app=f"a2a_{suffix}",
            app_password=f"app_{secrets.token_hex(8)}",
        )
        self._home = tempfile.TemporaryDirectory(prefix="a2-home-")
        run_async(self._provision(database, roles))
        admin_db_dsn = replace_db(self.admin_dsn, database)
        migrator_dsn = replace_db(
            self.admin_dsn, database, roles.migrator, roles.migrator_password
        )
        app_dsn = replace_db(self.admin_dsn, database, roles.app, roles.app_password)
        self._created = Cluster(
            admin_dsn=self.admin_dsn,
            database=database,
            admin_db_dsn=admin_db_dsn,
            migrator_dsn=migrator_dsn,
            migrator_url=migrator_sqlalchemy_url(migrator_dsn),
            app_dsn=app_dsn,
            roles=roles,
            home=self._home.name,
        )
        return self._created

    def close(self) -> None:
        if self._created is not None:
            run_async(self._teardown(self._created))
            self._created = None
        if self._home is not None:
            self._home.cleanup()
            self._home = None

    async def _provision(self, database: str, roles: Roles) -> None:
        conn = await connect(self.admin_dsn)
        try:
            await conn.execute(
                f"CREATE ROLE {roles.migrator} LOGIN PASSWORD '{roles.migrator_password}' "
                "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION"
            )
            await conn.execute(
                f"CREATE ROLE {roles.app} LOGIN PASSWORD '{roles.app_password}' "
                "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION"
            )
            await conn.execute(f"CREATE DATABASE {database} OWNER {roles.migrator}")
        finally:
            await conn.close()
        db = await connect(replace_db(self.admin_dsn, database))
        try:
            await db.execute("CREATE EXTENSION IF NOT EXISTS vector")
            await db.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
            await db.execute(f"GRANT CONNECT ON DATABASE {database} TO {roles.app}")
            await db.execute(f"GRANT USAGE ON SCHEMA public TO {roles.app}")
            await db.execute(f"GRANT USAGE, CREATE ON SCHEMA public TO {roles.migrator}")
        finally:
            await db.close()

    async def _teardown(self, cluster: Cluster) -> None:
        conn = await connect(self.admin_dsn)
        try:
            await conn.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = $1 AND pid <> pg_backend_pid()",
                cluster.database,
            )
            await conn.execute(f"DROP DATABASE IF EXISTS {cluster.database}")
            await conn.execute(f"DROP ROLE IF EXISTS {cluster.roles.migrator}")
            await conn.execute(f"DROP ROLE IF EXISTS {cluster.roles.app}")
        finally:
            await conn.close()


def migrate_env(cluster: Cluster, extra: Mapping[str, str] | None = None) -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": cluster.home,
        "TMPDIR": cluster.home,
        "LANG": "C",
        "LC_ALL": "C",
        "PYTHONPATH": str(BACKEND_ROOT),
        "CENTAUR_DEPLOYMENT_MODE": "synthetic",
        "CENTAUR_MIGRATION_DATABASE_URL": cluster.migrator_url,
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if extra:
        env.update(extra)
    return env


def run_migrate(
    cluster: Cluster,
    through: str | None = "004",
    *,
    extra_env: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    timeout: float = SUBPROCESS_TIMEOUT_S,
    drop_env: Sequence[str] = (),
) -> subprocess.CompletedProcess[str]:
    argv = [sys.executable, "-m", "api.migrate"]
    if through is not None:
        argv.extend(["--through", through])
    env = migrate_env(cluster, extra_env)
    for key in drop_env:
        env.pop(key, None)
    return subprocess.run(
        argv,
        cwd=str(cwd or BACKEND_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def start_migrate(
    cluster: Cluster,
    through: str | None = "004",
    *,
    extra_env: Mapping[str, str] | None = None,
) -> subprocess.Popen[str]:
    argv = [sys.executable, "-m", "api.migrate"]
    if through is not None:
        argv.extend(["--through", through])
    return subprocess.Popen(
        argv,
        cwd=str(BACKEND_ROOT),
        env=migrate_env(cluster, extra_env),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
