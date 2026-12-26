"""Migration 002 preflight refusals and successful flat-comment upgrade.

Authority: normative. Cites A2 002 preflight rules and 002_merge_comments.sql
link/copy conditions. Falsifiers: silent flatten of nested comments, assigning a
comment with zero or many destinations, copying onto a colliding reply id,
LIKE-wildcard mis-link, or mutating rows when preflight refuses.
"""

from __future__ import annotations

import pytest

from migrate_support import (
    assert_ledger_versions,
    assert_milestone,
    assert_refusal,
    assert_success,
    column_exists,
    connect,
    fetch_ledger,
    run_async,
    run_migrate,
    snapshot_table,
    table_exists,
)
from legacy_fixtures import (
    AUTHOR,
    CHILD_COMMENT,
    COMMENT,
    EM_DASH,
    OTHER,
    REPLY,
    THREAD,
    THREAD_B,
    TOOL,
    TOOL_B,
    UNRELATED_THREAD,
    insert_comment,
    insert_reply,
    insert_thread,
    insert_tool,
    insert_user,
    seed_flat_legacy_upgrade,
)

pytestmark = pytest.mark.a2_migration


def _through_001(pg) -> None:
    assert_success(run_migrate(pg, through="001"), pg)


def _assert_001_unchanged_after_refusal(pg, before_comments, before_threads) -> None:
    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(conn, ["001"])
            await assert_milestone(conn, "001")
            assert await table_exists(conn, "tool_comments")
            assert not await column_exists(conn, "forum_threads", "tool_id")
            assert await snapshot_table(conn, "tool_comments", "id") == before_comments
            assert await snapshot_table(conn, "forum_threads", "id") == before_threads
        finally:
            await conn.close()

    run_async(check())


def test_flat_legacy_upgrade_preserves_ids_bodies_and_unrelated_rows(pg) -> None:
    _through_001(pg)

    async def seed():
        conn = await connect(pg.admin_db_dsn)
        try:
            return await seed_flat_legacy_upgrade(conn)
        finally:
            await conn.close()

    expected = run_async(seed())
    result = run_migrate(pg, through="004")
    assert_success(result, pg)

    async def check() -> None:
        conn = await connect(pg.admin_db_dsn)
        try:
            await assert_ledger_versions(conn, ["001", "002", "003", "004"])
            await assert_milestone(conn, "004")
            users = await conn.fetch("SELECT id, username, github_id FROM users ORDER BY username")
            tools = await conn.fetch("SELECT id, slug, name, author_id FROM tools ORDER BY slug")
            assert [dict(r) for r in users] == [dict(r) for r in expected["users"]]
            assert [dict(r) for r in tools] == [dict(r) for r in expected["tools"]]
            unrelated = dict(
                await conn.fetchrow(
                    "SELECT id, title, body, reply_count, author_id FROM forum_threads WHERE id = $1",
                    UNRELATED_THREAD,
                )
            )
            assert unrelated == expected["unrelated_thread"]
            reply = dict(
                await conn.fetchrow(
                    "SELECT id, thread_id, author_id, body, created_at, updated_at "
                    "FROM forum_replies WHERE id = $1",
                    REPLY,
                )
            )
            assert reply == expected["unrelated_reply"]
            migrated = dict(
                await conn.fetchrow(
                    "SELECT id, thread_id, author_id, body, created_at, updated_at "
                    "FROM forum_replies WHERE id = $1",
                    COMMENT,
                )
            )
            comment = expected["comment"]
            assert migrated["id"] == comment["id"]
            assert migrated["thread_id"] == THREAD
            assert migrated["author_id"] == comment["author_id"]
            assert migrated["body"] == comment["body"]
            assert migrated["created_at"] == comment["created_at"]
            assert migrated["updated_at"] == comment["updated_at"]
            thread = await conn.fetchrow(
                "SELECT tool_id, reply_count FROM forum_threads WHERE id = $1", THREAD
            )
            assert thread["tool_id"] == TOOL
            assert thread["reply_count"] == 1
        finally:
            await conn.close()

    run_async(check())


def _refusal_case(pg, seeder) -> None:
    _through_001(pg)

    async def setup():
        conn = await connect(pg.admin_db_dsn)
        try:
            await seeder(conn)
            comments = await snapshot_table(conn, "tool_comments", "id")
            threads = await snapshot_table(conn, "forum_threads", "id")
            return comments, threads
        finally:
            await conn.close()

    comments, threads = run_async(setup())
    result = run_migrate(pg, through="004")
    assert_refusal(result, pg)
    _assert_001_unchanged_after_refusal(pg, comments, threads)


def test_002_refuses_comment_with_no_destination_thread(pg) -> None:
    async def seed(conn) -> None:
        await insert_user(conn, AUTHOR, "author-one")
        await insert_tool(conn, TOOL, AUTHOR, "Needle", "needle")
        await insert_comment(conn, COMMENT, TOOL, AUTHOR, "orphan comment")

    _refusal_case(pg, seed)


def test_002_refuses_comment_with_multiple_destination_threads(pg) -> None:
    async def seed(conn) -> None:
        await insert_user(conn, AUTHOR, "author-one")
        await insert_tool(conn, TOOL, AUTHOR, "Needle", "needle")
        await insert_thread(conn, THREAD, AUTHOR, f"Needle {EM_DASH} one")
        await insert_thread(conn, THREAD_B, AUTHOR, f"Needle {EM_DASH} two")
        await insert_comment(conn, COMMENT, TOOL, AUTHOR, "ambiguous comment")

    _refusal_case(pg, seed)


def test_002_refuses_nested_comments(pg) -> None:
    async def seed(conn) -> None:
        await insert_user(conn, AUTHOR, "author-one")
        await insert_user(conn, OTHER, "other-user")
        await insert_tool(conn, TOOL, AUTHOR, "Needle", "needle")
        await insert_thread(conn, THREAD, AUTHOR, f"Needle {EM_DASH} launch")
        await insert_comment(conn, COMMENT, TOOL, OTHER, "parent")
        await insert_comment(conn, CHILD_COMMENT, TOOL, AUTHOR, "child", parent_id=COMMENT)

    _refusal_case(pg, seed)


def test_002_refuses_reply_id_collision(pg) -> None:
    async def seed(conn) -> None:
        await insert_user(conn, AUTHOR, "author-one")
        await insert_tool(conn, TOOL, AUTHOR, "Needle", "needle")
        await insert_thread(conn, THREAD, AUTHOR, f"Needle {EM_DASH} launch")
        await insert_reply(conn, COMMENT, THREAD, AUTHOR, "already occupies comment id")
        await insert_comment(conn, COMMENT, TOOL, AUTHOR, "colliding comment")

    _refusal_case(pg, seed)


def test_002_refuses_like_wildcard_title_ambiguity(pg) -> None:
    async def seed(conn) -> None:
        await insert_user(conn, AUTHOR, "author-one")
        await insert_tool(conn, TOOL, AUTHOR, "Alpha_Bot", "alpha-bot")
        await insert_thread(conn, THREAD, AUTHOR, f"AlphaXBot {EM_DASH} notes")
        await insert_comment(conn, COMMENT, TOOL, AUTHOR, "wildcard comment")

    _refusal_case(pg, seed)


def test_002_refuses_same_author_title_overlap_across_tools(pg) -> None:
    async def seed(conn) -> None:
        await insert_user(conn, AUTHOR, "author-one")
        await insert_tool(conn, TOOL, AUTHOR, "Need%", "need-pct")
        await insert_tool(conn, TOOL_B, AUTHOR, "Needle", "needle")
        await insert_thread(conn, THREAD, AUTHOR, f"Needle {EM_DASH} launch")
        await insert_comment(conn, COMMENT, TOOL_B, AUTHOR, "overlap comment")

    _refusal_case(pg, seed)
