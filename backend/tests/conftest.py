"""Shared fixtures for A2 migration tests.

Oracle: task A2 public contract. Tests never read application source and never
copy ambient credentials. The Validator supplies CENTAUR_TEST_PG_ADMIN_URL.
"""

from __future__ import annotations

import pytest

from migrate_support import Cluster, DisposablePostgres, require_admin_url


@pytest.fixture
def pg() -> Cluster:
    manager = DisposablePostgres(require_admin_url())
    cluster = manager.open()
    try:
        yield cluster
    finally:
        manager.close()
