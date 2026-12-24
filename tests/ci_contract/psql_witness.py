"""Bounded stdin/argv SQL intents for the inert psql witness."""

from __future__ import annotations

import sys

from docker_support import pinned_hashes

STABLE_APPLIED_AT = "2026-01-01T00:00:00+00:00"
STDIN_LIMIT = 65536
APP_TABLE_COUNT = "16"


def read_bounded_stdin() -> str:
    stdin = sys.stdin
    if stdin is None or stdin.closed:
        return ""
    try:
        if stdin.isatty():
            return ""
    except OSError:
        return ""
    data = stdin.read(STDIN_LIMIT)
    return data or ""


def psql_output(joined: str, migrated: bool, stdin_sql: str = "") -> str | None:
    argv_text = joined.lower()
    text = f"{joined}\n{stdin_sql}".lower()
    invoked = "psql" in argv_text or bool(stdin_sql.strip())
    if not invoked and "server_version" not in text and "pg_" not in text:
        if not any(
            token in text
            for token in ("vector", "uuid", "centaur_schema", "rolsuper", "information_schema")
        ):
            return None
    has_major = any(
        token in text for token in ("server_version", "current_setting", "version()", "major")
    )
    has_vector = "vector" in text
    has_uuid = "uuid" in text
    if sum((has_major, has_vector, has_uuid)) >= 2:
        return "17|0.8.7|t\n"
    if (
        "privilege" in text
        or "has_table_privilege" in text
        or "has_schema_privilege" in text
        or "pg_has_role" in text
    ):
        return "t\n"
    if "centaur_schema_migrations" in text or ("sha256" in text and "version" in text):
        if not migrated:
            return ""
        rows = [
            f"{version}|{digest}|{STABLE_APPLIED_AT}"
            for version, digest in pinned_hashes().items()
        ]
        return "\n".join(rows) + "\n"
    if "rolsuper" in text or "rolcreatedb" in text or "rolcreaterole" in text:
        return "f|f|f\n"
    if "count(" in text or "information_schema" in text or "pg_tables" in text:
        return "0\n" if not migrated else f"{APP_TABLE_COUNT}\n"
    if has_major:
        return "17\n"
    if has_vector:
        return "0.8.7\n"
    if has_uuid:
        return "t\n"
    if invoked:
        return ""
    return None
