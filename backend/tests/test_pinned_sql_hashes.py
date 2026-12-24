"""Pinned historical SQL bytes are the A2 migration inputs.

Authority: normative. Cites task 'original four immutable SQL scripts' and
ledger sha256 of exact raw bytes. Falsifier: any of the four files is edited
or replaced.
"""

from __future__ import annotations

import hashlib

import pytest

from migrate_support import MIGRATIONS_DIR, PINNED_SQL_SHA256

pytestmark = pytest.mark.a2_migration


def test_pinned_sql_files_keep_original_raw_byte_digests() -> None:
    observed = {
        name: hashlib.sha256((MIGRATIONS_DIR / name).read_bytes()).hexdigest()
        for name in PINNED_SQL_SHA256
    }
    assert observed == PINNED_SQL_SHA256
    assert sorted(p.name for p in MIGRATIONS_DIR.glob("*.sql")) == sorted(PINNED_SQL_SHA256)
