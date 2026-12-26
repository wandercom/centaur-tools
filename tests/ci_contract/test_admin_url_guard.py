"""Loopback admin URL guard for the A2 migration fixture.

Authority: normative. Cites hosted fixture safety: canonical postgresql scheme,
numeric 127.0.0.1, explicit positive port, explicit username, database postgres,
no query/fragment/whitespace/control. Falsifier: accepting a remote host,
default port, alias scheme, or echoing the rejected URL. These cases do not
connect.
"""

from __future__ import annotations

import pytest

from migrate_contract import ADMIN_URL_REFUSAL, validate_admin_url

pytestmark = pytest.mark.ci_contract

VALID = "postgresql://a2admin:s3cret@127.0.0.1:55432/postgres"

REJECTED = (
    "",
    "postgres://a2admin:s3cret@127.0.0.1:55432/postgres",
    "postgresql+asyncpg://a2admin:s3cret@127.0.0.1:55432/postgres",
    "postgresql://a2admin:s3cret@localhost:55432/postgres",
    "postgresql://a2admin:s3cret@127.0.0.1/postgres",
    "postgresql://a2admin:s3cret@127.0.0.1:0/postgres",
    "postgresql://a2admin:s3cret@127.0.0.1:65536/postgres",
    "postgresql://127.0.0.1:55432/postgres",
    "postgresql://a2admin:s3cret@127.0.0.1:55432/a2t_deadbeef",
    "postgresql://a2admin:s3cret@127.0.0.1:55432/postgres?sslmode=disable",
    "postgresql://a2admin:s3cret@127.0.0.1:55432/postgres#frag",
    "postgresql://a2admin:s3cret@127.0.0.1:55432/postgres ",
    " postgresql://a2admin:s3cret@127.0.0.1:55432/postgres",
    "postgresql://a2admin:s3cret@127.0.0.1:55432/postgres\n",
    "postgresql://a2admin:s3cret@db.example:55432/postgres",
    "postgresql://a2admin:s3cret@[::1]:55432/postgres",
)


def test_canonical_loopback_admin_url_is_accepted_without_connecting() -> None:
    assert validate_admin_url(VALID) == VALID
    no_password = "postgresql://a2admin@127.0.0.1:55432/postgres"
    assert validate_admin_url(no_password) == no_password


@pytest.mark.parametrize("url", REJECTED)
def test_admin_url_guard_refuses_unsafe_or_noncanonical_urls(url: str) -> None:
    with pytest.raises(RuntimeError) as caught:
        validate_admin_url(url)
    message = str(caught.value)
    assert message == ADMIN_URL_REFUSAL
    if url:
        assert url not in message
        assert "s3cret" not in message
        assert "a2admin" not in message
