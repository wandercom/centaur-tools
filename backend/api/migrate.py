"""One-shot migration of a dedicated local synthetic PostgreSQL database."""

import argparse
import asyncio
import hashlib
import os
from pathlib import Path
import sys
from typing import TYPE_CHECKING, NoReturn

if TYPE_CHECKING:
    from asyncpg import Connection

DIRECTORY = Path(__file__).resolve().parents[1] / "migrations"
MANIFEST = (
    ("001_initial.sql", "706010bea367fc249ecfbd1ac58551ab73fac7b9d0a6b29cb12a5f194c0979f4"),
    ("002_merge_comments.sql", "1733af1e6285c52611533f57352b11c4cc413db556841472699c63e8f303bfd2"),
    ("003_thread_votes.sql", "8cead6bda40b5831d256c1383b6cb0beda71e1ed920859ee24ac2533885868b0"),
    ("004_api_tokens.sql", "9a587e1255627e6922f374ff72a39ede07fb5e3d743d4578b4296b02ddc2a022"),
)
VERSIONS = tuple(name[:3] for name, _ in MANIFEST)
LEDGER = "centaur_schema_migrations"


def scripts() -> list[str]:
    if DIRECTORY.is_symlink() or set(DIRECTORY.iterdir()) != {
        DIRECTORY / name for name, _ in MANIFEST
    }:
        raise ValueError
    result = []
    for name, digest in MANIFEST:
        path = DIRECTORY / name
        if path.is_symlink() or not path.is_file():
            raise ValueError
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError
        result.append(data.decode("utf-8"))
    return result


async def relations(db: "Connection") -> dict[str, list[str]]:
    # Ignore extension-owned objects, but reject unexpected public relations.
    rows = await db.fetch("""
        SELECT c.relname, c.relkind::text AS kind,
               ARRAY(SELECT a.attname::text FROM pg_attribute a
                     WHERE a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
                     ORDER BY a.attnum) AS cols
        FROM pg_class c
        WHERE c.relnamespace = 'public'::regnamespace
          AND c.relkind NOT IN ('i', 'I')
          AND NOT EXISTS (SELECT FROM pg_depend d
                          WHERE d.classid = 'pg_class'::regclass
                            AND d.objid = c.oid AND d.deptype = 'e')
    """)
    if any(row["kind"] != "r" for row in rows):
        raise ValueError
    return {row["relname"]: row["cols"] for row in rows}


def check_schema(tables: dict[str, list[str]], version: int) -> None:
    expected = {
        LEDGER: "version sha256 applied_at",
        "users": "id github_id username display_name email avatar_url bio created_at updated_at",
        "tools": ("id slug name description problem_statement repo_url license language "
                  "author_id is_active created_at updated_at search_vector"),
        "tool_tags": "tool_id tag",
        "tool_embeddings": "tool_id embedding model_version created_at",
        "proximity_links": "tool_a_id tool_b_id similarity created_at",
        "fork_links": "parent_id child_id created_at",
        "tool_votes": "tool_id user_id created_at",
        "prior_art_nominations": ("id tool_id platform_feature platform evidence nominated_by "
                                  "created_at confirmed confirmed_at"),
        "prior_art_votes": "nomination_id user_id created_at",
        "forum_categories": "id name slug description sort_order",
        "forum_threads": ("id category_id author_id title body is_pinned is_locked reply_count "
                          "last_activity_at created_at"),
        "forum_replies": "id thread_id author_id body created_at updated_at",
        "notifications": "id user_id type title body data read created_at",
        "moderation_actions": "id moderator_id target_type target_id action reason created_at",
    }
    if version == 1:
        expected["tool_comments"] = "id tool_id author_id body parent_id created_at updated_at"
    else:
        expected["forum_threads"] += " tool_id"
    if version >= 3:
        expected["thread_votes"] = "thread_id user_id created_at"
    if version >= 4:
        expected["api_tokens"] = (
            "id user_id name token_hash prefix created_at expires_at revoked_at last_used_at"
        )
    if tables != {name: columns.split() for name, columns in expected.items()}:
        raise ValueError


async def prefix(db: "Connection", target: int) -> int:
    tables = await relations(db)
    if not tables:
        await db.execute("""
            CREATE TABLE public.centaur_schema_migrations (
                version text PRIMARY KEY CHECK (version IN ('001','002','003','004')),
                sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
                applied_at timestamptz NOT NULL DEFAULT clock_timestamp()
            )
        """)
        return 0
    if LEDGER not in tables:
        raise ValueError
    await db.execute("LOCK TABLE public.centaur_schema_migrations IN SHARE ROW EXCLUSIVE MODE")
    if not await db.fetchval("""
        SELECT array_agg(atttypid::regtype ORDER BY attnum) =
                   ARRAY['text','text','timestamptz']::regtype[]
               AND bool_and(attnotnull)
               AND EXISTS (SELECT FROM pg_constraint
                           WHERE conrelid = 'public.centaur_schema_migrations'::regclass
                             AND contype = 'p' AND conkey = ARRAY[1]::smallint[])
        FROM pg_attribute
        WHERE attrelid = 'public.centaur_schema_migrations'::regclass
          AND attnum > 0 AND NOT attisdropped
    """):
        raise ValueError
    rows = await db.fetch("""
        SELECT version, sha256 FROM public.centaur_schema_migrations ORDER BY version LIMIT 5
    """)
    if not 0 < len(rows) <= target:
        raise ValueError
    for row, (name, digest) in zip(rows, MANIFEST):
        if tuple(row) != (name[:3], digest):
            raise ValueError
    check_schema(tables, len(rows))
    return len(rows)


async def check_comments(db: "Connection") -> None:
    # 002 adds a new nullable tool_id, so every thread starts unlinked.
    # Hold all inputs stable until the copy and DROP have committed.
    await db.execute("""
        LOCK TABLE public.tools, public.forum_threads, public.forum_replies,
                   public.tool_comments IN SHARE ROW EXCLUSIVE MODE
    """)
    unsafe = await db.fetchval("""
        WITH links AS (
            SELECT ft.id AS thread_id, t.id AS tool_id,
                   starts_with(ft.title, t.name || ' —') AS literal
            FROM forum_threads ft JOIN tools t ON ft.author_id = t.author_id
            WHERE ft.title LIKE t.name || ' —%'
        ), destinations AS (
            SELECT tool_id FROM links GROUP BY tool_id HAVING count(*) = 1
        )
        SELECT EXISTS (
            SELECT FROM links GROUP BY thread_id
            HAVING count(*) > 1 OR NOT bool_and(literal)
        ) OR EXISTS (
            SELECT FROM tool_comments c
            LEFT JOIN destinations d ON d.tool_id = c.tool_id
            LEFT JOIN forum_replies r ON r.id = c.id
            WHERE c.parent_id IS NOT NULL OR d.tool_id IS NULL OR r.id IS NOT NULL
        )
    """)
    if unsafe:
        raise ValueError


async def apply(db: "Connection", target: int, sql: list[str]) -> None:
    async with db.transaction(isolation="read_committed"):
        await db.execute("""
            SET LOCAL search_path = public, pg_temp;
            SET LOCAL lock_timeout = '10s';
            SET LOCAL statement_timeout = '30s';
            SET LOCAL row_security = off;
            SELECT pg_advisory_xact_lock(1128615508, 2)
        """)
        if not await db.fetchval("""
            SELECT count(*) = 2 FROM pg_extension
            WHERE extname IN ('vector', 'uuid-ossp') AND extnamespace = 'public'::regnamespace
        """):
            raise ValueError
        start = await prefix(db, target)
        for index in range(start, target):
            if VERSIONS[index] == "002":
                await check_comments(db)
            await db.execute(sql[index])
            await db.execute("""
                INSERT INTO public.centaur_schema_migrations (version, sha256)
                VALUES ($1, $2)
            """, VERSIONS[index], MANIFEST[index][1])
        if start != target and await prefix(db, target) != target:
            raise ValueError


async def migrate(target: int) -> None:
    if os.environ.get("CENTAUR_DEPLOYMENT_MODE") != "synthetic":
        raise ValueError
    raw = os.environ["CENTAUR_MIGRATION_DATABASE_URL"]
    from sqlalchemy.engine import make_url
    import asyncpg

    url = make_url(raw)
    if (url.drivername != "postgresql+asyncpg" or not url.username or not url.database
            or url.host not in {"localhost", "127.0.0.1", "::1"} or url.query
            or "#" in raw or any(c.isspace() for c in raw)
            or (url.port is not None and not 1 <= url.port <= 65535)):
        raise ValueError
    sql = scripts()
    db = await asyncpg.connect(
        host=url.host, port=url.port or 5432, database=url.database,
        user=url.username, password=url.password or (lambda: ""),
        ssl=False, timeout=10, command_timeout=60,
    )
    try:
        await apply(db, target, sql)
    finally:
        await db.close(timeout=5)


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.exit(2, "Invalid migration arguments.\n")


def main() -> int:
    parser = Parser(allow_abbrev=False)
    parser.add_argument("--through", choices=VERSIONS, default="004")
    args = parser.parse_args()
    try:
        asyncio.run(migrate(int(args.through)))
    except (Exception, KeyboardInterrupt):
        print("Migration refused or failed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
