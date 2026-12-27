#!/usr/bin/env python3
"""Loopback HTTP witness invoked as curl. Records path and status only."""

from __future__ import annotations

import sys

from http_witness import classify, record_http


def main() -> int:
    argv = sys.argv[1:]
    urls = [item for item in argv if item.startswith("http://") or item.startswith("https://")]
    url = urls[-1] if urls else "http://127.0.0.1/"
    code, body, headers = classify(url)
    record_http(url, code, "curl")
    write_code = any(item in {"-w", "--write-out"} for item in argv)
    if "-I" in argv or "--head" in argv:
        sys.stdout.write(f"HTTP/1.1 {code}\r\n")
        for key, value in headers.items():
            sys.stdout.write(f"{key}: {value}\r\n")
        sys.stdout.write("\r\n")
    else:
        sys.stdout.write(body)
    if write_code:
        sys.stdout.write(str(code))
    if "-f" in argv or "--fail" in argv:
        return 0 if code < 400 else 22
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
