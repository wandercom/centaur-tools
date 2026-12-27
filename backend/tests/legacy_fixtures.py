"""Independently constructed 001-era rows for 002 preflight and upgrade tests.

Link titles use the historical SQL condition: author match and
`title LIKE tool.name || ' —%'`, where the dash is U+2014 from 002_merge_comments.sql.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import asyncpg

EM_DASH = "\u2014"
T0 = datetime(2024, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
T1 = datetime(2024, 1, 2, 4, 5, 6, tzinfo=timezone.utc)

AUTHOR = UUID("11111111-1111-4111-8111-111111111111")
OTHER = UUID("11111111-1111-4111-8111-111111111112")
TOOL = UUID("22222222-2222-4222-8222-222222222221")
TOOL_B = UUID("22222222-2222-4222-8222-222222222222")
THREAD = UUID("33333333-3333-4333-8333-333333333331")
THREAD_B = UUID("33333333-3333-4333-8333-333333333332")
UNRELATED_THREAD = UUID("33333333-3333-4333-8333-333333333339")
COMMENT = UUID("44444444-4444-4444-8444-444444444441")
CHILD_COMMENT = UUID("44444444-4444-4444-8444-444444444442")
REPLY = UUID("55555555-5555-4555-8555-555555555551")
CATEGORY_HELP = "help"


async def category_id(conn: asyncpg.Connection, slug: str = CATEGORY_HELP) -> UUID:
    value = await conn.fetchval("SELECT id FROM forum_categories WHERE slug = $1", slug)
    assert value is not None
    return value


async def insert_user(conn: asyncpg.Connection, user_id: UUID, username: str) -> None:
    github_id = 1000 + (user_id.int % 1_000_000)
    await conn.execute(
        """
        INSERT INTO users (id, github_id, username, display_name, created_at, updated_at)
        VALUES ($1, $2, $3, $4, $5, $5)
        """,
        user_id,
        github_id,
        username,
        username,
        T0,
    )


async def insert_tool(
    conn: asyncpg.Connection,
    tool_id: UUID,
    author_id: UUID,
    name: str,
    slug: str,
) -> None:
    await conn.execute(
        """
        INSERT INTO tools (
            id, slug, name, description, problem_statement, repo_url, author_id,
            created_at, updated_at
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $8)
        """,
        tool_id,
        slug,
        name,
        f"{name} description",
        f"{name} problem",
        f"https://example.test/{slug}",
        author_id,
        T0,
    )


async def insert_thread(
    conn: asyncpg.Connection,
    thread_id: UUID,
    author_id: UUID,
    title: str,
    *,
    reply_count: int = 0,
    tool_id: UUID | None = None,
    with_tool_id: bool = False,
) -> None:
    cat = await category_id(conn)
    if with_tool_id:
        await conn.execute(
            """
            INSERT INTO forum_threads (
                id, category_id, author_id, title, body, reply_count,
                last_activity_at, created_at, tool_id
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $7, $8)
            """,
            thread_id,
            cat,
            author_id,
            title,
            f"{title} body",
            reply_count,
            T0,
            tool_id,
        )
        return
    await conn.execute(
        """
        INSERT INTO forum_threads (
            id, category_id, author_id, title, body, reply_count,
            last_activity_at, created_at
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $7)
        """,
        thread_id,
        cat,
        author_id,
        title,
        f"{title} body",
        reply_count,
        T0,
    )


async def insert_comment(
    conn: asyncpg.Connection,
    comment_id: UUID,
    tool_id: UUID,
    author_id: UUID,
    body: str,
    parent_id: UUID | None = None,
) -> None:
    await conn.execute(
        """
        INSERT INTO tool_comments (
            id, tool_id, author_id, body, parent_id, created_at, updated_at
        ) VALUES ($1, $2, $3, $4, $5, $6, $7)
        """,
        comment_id,
        tool_id,
        author_id,
        body,
        parent_id,
        T0,
        T1,
    )


async def insert_reply(
    conn: asyncpg.Connection,
    reply_id: UUID,
    thread_id: UUID,
    author_id: UUID,
    body: str,
) -> None:
    await conn.execute(
        """
        INSERT INTO forum_replies (id, thread_id, author_id, body, created_at, updated_at)
        VALUES ($1, $2, $3, $4, $5, $5)
        """,
        reply_id,
        thread_id,
        author_id,
        body,
        T0,
    )


async def seed_flat_legacy_upgrade(conn: asyncpg.Connection) -> dict[str, Any]:
    await insert_user(conn, AUTHOR, "author-one")
    await insert_user(conn, OTHER, "other-user")
    await insert_tool(conn, TOOL, AUTHOR, "Needle", "needle")
    await insert_tool(conn, TOOL_B, OTHER, "Unrelated", "unrelated")
    await insert_thread(conn, THREAD, AUTHOR, f"Needle {EM_DASH} launch", reply_count=0)
    await insert_thread(
        conn, UNRELATED_THREAD, OTHER, "Community topic", reply_count=7
    )
    await insert_reply(conn, REPLY, UNRELATED_THREAD, OTHER, "keep this reply")
    await insert_comment(conn, COMMENT, TOOL, OTHER, "flat comment body")
    return {
        "users": await conn.fetch("SELECT id, username, github_id FROM users ORDER BY username"),
        "tools": await conn.fetch("SELECT id, slug, name, author_id FROM tools ORDER BY slug"),
        "unrelated_thread": dict(
            await conn.fetchrow(
                "SELECT id, title, body, reply_count, author_id FROM forum_threads WHERE id = $1",
                UNRELATED_THREAD,
            )
        ),
        "unrelated_reply": dict(
            await conn.fetchrow(
                "SELECT id, thread_id, author_id, body, created_at, updated_at "
                "FROM forum_replies WHERE id = $1",
                REPLY,
            )
        ),
        "comment": dict(
            await conn.fetchrow(
                "SELECT id, author_id, body, created_at, updated_at FROM tool_comments WHERE id = $1",
                COMMENT,
            )
        ),
    }
