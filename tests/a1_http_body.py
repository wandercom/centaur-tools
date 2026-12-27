"""Bounded HTTP body reader for Content-Length and chunked framing."""

from __future__ import annotations

from typing import BinaryIO, Mapping, Union

MAX_BODY_BYTES = 1024 * 1024
HeaderMap = Mapping[str, str]


def _header(headers: HeaderMap, name: str) -> str:
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return value
    return ""


def read_chunked_body(rfile: BinaryIO, limit: int = MAX_BODY_BYTES) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        line = rfile.readline()
        if not line:
            raise ValueError("truncated chunked body")
        size_token = line.split(b";", 1)[0].strip()
        size = int(size_token, 16)
        if size < 0:
            raise ValueError("negative chunk size")
        if size == 0:
            while True:
                trailer = rfile.readline()
                if trailer in (b"", b"\n", b"\r\n"):
                    break
            break
        if total + size > limit:
            raise ValueError("chunked body exceeds bound")
        data = rfile.read(size)
        if len(data) != size:
            raise ValueError("truncated chunk data")
        ending = rfile.read(2)
        if ending not in (b"\r\n", b"\n"):
            raise ValueError("missing chunk terminator")
        chunks.append(data)
        total += size
    return b"".join(chunks)


def read_http_body(headers: HeaderMap, rfile: BinaryIO, limit: int = MAX_BODY_BYTES) -> bytes:
    transfer = _header(headers, "Transfer-Encoding").lower()
    if "chunked" in transfer:
        return read_chunked_body(rfile, limit)
    raw_length = _header(headers, "Content-Length") or "0"
    length = int(raw_length)
    if length < 0 or length > limit:
        raise ValueError("Content-Length body exceeds bound")
    if length == 0:
        return b""
    data = rfile.read(length)
    if len(data) != length:
        raise ValueError("truncated Content-Length body")
    return data


def decode_http_body_bytes(
    headers: HeaderMap,
    raw_body: Union[bytes, bytearray],
    limit: int = MAX_BODY_BYTES,
) -> bytes:
    from io import BytesIO

    return read_http_body(headers, BytesIO(bytes(raw_body)), limit)
