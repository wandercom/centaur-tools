"""Shared loopback HTTP classification and witness recording."""

from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlparse

WITNESS = Path(os.environ["A2_CI_WITNESS"]) if os.environ.get("A2_CI_WITNESS") else None
STATE = Path(os.environ["A2_CI_STATE"]) if os.environ.get("A2_CI_STATE") else None


def migrated() -> bool:
    if STATE is None or not STATE.exists():
        return False
    return bool(json.loads(STATE.read_text(encoding="utf-8")).get("migrated"))


def classify(url: str) -> tuple[int, str, dict[str, str]]:
    path = urlparse(url).path or "/"
    headers = {"X-Robots-Tag": "noindex"}
    if path == "/api/health" or path.endswith("/api/health"):
        return 200, "ok", headers
    if path == "/api/readyz" or path.endswith("/api/readyz"):
        return (200 if migrated() else 503), "ready", headers
    if path == "/explore" or path.endswith("/explore"):
        return 200, "explore", headers
    if path == "/api/auth/login" or path.endswith("/api/auth/login"):
        return 503, "oauth-disabled", headers
    if path == "/api/auth/tokens" or path.endswith("/api/auth/tokens"):
        return 401, "unauthorized", headers
    return 404, "missing", headers


def record_http(url: str, status: int, via: str) -> None:
    if WITNESS is None:
        return
    path = urlparse(url).path or "/"
    with WITNESS.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "cmd": "http",
                    "via": via,
                    "url": url,
                    "path": path,
                    "status": status,
                }
            )
            + "\n"
        )
