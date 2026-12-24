"""Intercept Python loopback HTTP so composition evidence is transport-neutral."""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import urlparse


class _FakeResponse:
    def __init__(self, url: str, status: int, body: str, headers: dict[str, str]) -> None:
        self.url = url
        self.status = status
        self.code = status
        self.reason = "OK"
        self.headers = headers
        self._body = body.encode("utf-8")

    def read(self, _size: int = -1) -> bytes:
        return self._body

    def getcode(self) -> int:
        return self.status

    def geturl(self) -> str:
        return self.url

    def info(self) -> dict[str, str]:
        return self.headers

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *_args: Any) -> None:
        return None


def _is_loopback(url: str) -> bool:
    host = urlparse(url).hostname
    return host in {"127.0.0.1", "localhost"}


def _install() -> None:
    if not os.environ.get("A2_CI_WITNESS") or not os.environ.get("A2_CI_STATE"):
        return
    import http.client
    import urllib.request

    from http_witness import classify, record_http

    original = urllib.request.urlopen

    def urlopen(url: Any, *args: Any, **kwargs: Any) -> Any:
        target = url.full_url if hasattr(url, "full_url") else str(url)
        if _is_loopback(target):
            status, body, headers = classify(target)
            record_http(target, status, "python")
            return _FakeResponse(target, status, body, headers)
        raise RuntimeError("non-loopback HTTP is refused by the CI witness")

    urllib.request.urlopen = urlopen  # type: ignore[assignment]
    urllib.request._a2_original_urlopen = original  # type: ignore[attr-defined]

    original_request = http.client.HTTPConnection.request

    def request(self: Any, method: str, url: str, *args: Any, **kwargs: Any) -> Any:
        host = getattr(self, "host", "")
        port = getattr(self, "port", 80)
        target = url if url.startswith("http://") or url.startswith("https://") else f"http://{host}:{port}{url}"
        if _is_loopback(target):
            status, body, headers = classify(target)
            record_http(target, status, "python")
            self._a2_response = _FakeResponse(target, status, body, headers)
            return None
        raise RuntimeError("non-loopback HTTP is refused by the CI witness")

    def getresponse(self: Any) -> Any:
        response = getattr(self, "_a2_response", None)
        if response is not None:
            return response
        raise RuntimeError("HTTP response missing from the CI witness")

    http.client.HTTPConnection.request = request  # type: ignore[assignment]
    http.client.HTTPConnection.getresponse = getresponse  # type: ignore[assignment]
    http.client.HTTPConnection._a2_original_request = original_request  # type: ignore[attr-defined]


_install()
