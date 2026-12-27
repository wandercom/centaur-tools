#!/usr/bin/env python3
"""Loopback HTTP witness invoked as wget. Records path and status only."""

from __future__ import annotations

import sys

from http_witness import classify, record_http


def main() -> int:
    argv = sys.argv[1:]
    urls = [item for item in argv if item.startswith("http://") or item.startswith("https://")]
    url = urls[-1] if urls else "http://127.0.0.1/"
    code, body, _headers = classify(url)
    record_http(url, code, "wget")
    sys.stdout.write(body)
    return 0 if code < 400 else 8


if __name__ == "__main__":
    raise SystemExit(main())
