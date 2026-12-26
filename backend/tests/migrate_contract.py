"""A2 contract constants derived from the task and pinned SQL files."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote, unquote, urlparse, urlunparse

BACKEND_ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = BACKEND_ROOT / "migrations"
REPO_ROOT = BACKEND_ROOT.parent

PINNED_SQL_SHA256 = {
    "001_initial.sql": "706010bea367fc249ecfbd1ac58551ab73fac7b9d0a6b29cb12a5f194c0979f4",
    "002_merge_comments.sql": "1733af1e6285c52611533f57352b11c4cc413db556841472699c63e8f303bfd2",
    "003_thread_votes.sql": "8cead6bda40b5831d256c1383b6cb0beda71e1ed920859ee24ac2533885868b0",
    "004_api_tokens.sql": "9a587e1255627e6922f374ff72a39ede07fb5e3d743d4578b4296b02ddc2a022",
}

VERSION_FILES = {
    "001": "001_initial.sql",
    "002": "002_merge_comments.sql",
    "003": "003_thread_votes.sql",
    "004": "004_api_tokens.sql",
}

APP_TABLES_001 = (
    "users",
    "tools",
    "tool_tags",
    "tool_embeddings",
    "proximity_links",
    "fork_links",
    "tool_votes",
    "prior_art_nominations",
    "prior_art_votes",
    "forum_categories",
    "forum_threads",
    "forum_replies",
    "tool_comments",
    "notifications",
    "moderation_actions",
)

LEDGER = "centaur_schema_migrations"
ADMIN_URL_ENV = "CENTAUR_TEST_PG_ADMIN_URL"
ADMIN_URL_REFUSAL = (
    f"{ADMIN_URL_ENV} is not a permitted loopback PostgreSQL admin URL"
)
SUBPROCESS_TIMEOUT_S = 60
LOCK_POLL_S = 15
_ADMIN_URL_RE = re.compile(
    r"^postgresql://"
    r"(?P<user>[^:/?#\[\]@\s]+)"
    r"(?::(?P<password>[^:/?#\[\]@\s]*))?"
    r"@127\.0\.0\.1:"
    r"(?P<port>[1-9][0-9]{0,4})"
    r"/postgres$"
)


def _contains_unsafe_url_chars(url: str) -> bool:
    return any(ord(char) <= 32 or ord(char) == 127 for char in url)


def validate_admin_url(url: str) -> str:
    if not url or _contains_unsafe_url_chars(url):
        raise RuntimeError(ADMIN_URL_REFUSAL)
    matched = _ADMIN_URL_RE.fullmatch(url)
    if matched is None:
        raise RuntimeError(ADMIN_URL_REFUSAL)
    port = int(matched.group("port"))
    if port < 1 or port > 65535:
        raise RuntimeError(ADMIN_URL_REFUSAL)
    return url


def to_asyncpg_dsn(url: str) -> str:
    if url.startswith("postgresql+asyncpg://"):
        return "postgresql://" + url[len("postgresql+asyncpg://") :]
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def replace_db(
    url: str, database: str, user: str | None = None, password: str | None = None
) -> str:
    parsed = urlparse(to_asyncpg_dsn(url))
    username = user if user is not None else unquote(parsed.username or "")
    secret = password if password is not None else unquote(parsed.password or "")
    host = parsed.hostname or "127.0.0.1"
    port = f":{parsed.port}" if parsed.port else ""
    auth = quote(username, safe="")
    if secret:
        auth = f"{auth}:{quote(secret, safe='')}"
    netloc = f"{auth}@{host}{port}" if auth else f"{host}{port}"
    return urlunparse(("postgresql", netloc, "/" + database, "", parsed.query, ""))


def migrator_sqlalchemy_url(asyncpg_dsn: str) -> str:
    parsed = urlparse(asyncpg_dsn)
    return urlunparse(
        ("postgresql+asyncpg", parsed.netloc, parsed.path, "", parsed.query, "")
    )


def secret_needles(*urls: str) -> list[str]:
    needles: list[str] = []
    for url in urls:
        if not url:
            continue
        needles.append(url)
        parsed = urlparse(to_asyncpg_dsn(url))
        if parsed.password:
            needles.append(parsed.password)
            needles.append(unquote(parsed.password))
    return [n for n in needles if n]


def sql_leak_needles() -> list[str]:
    needles = []
    for name in VERSION_FILES.values():
        text = (MIGRATIONS_DIR / name).read_text(encoding="utf-8")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("--") and len(stripped) >= 24:
                needles.append(stripped)
    return needles
