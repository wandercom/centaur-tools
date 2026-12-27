"""Bounded positive controls for Content-Length and chunked 12-byte payloads.

Oracle: Validator repair observed valid streaming HTTP delivered exactly the
expected 12 bytes when correctly decoded. Falsifier: chunked framing is treated
as raw bytes or truncated, so payload assertions compare the wrong body.
"""

from __future__ import annotations

import unittest

from a1_http_body import decode_http_body_bytes


TWELVE = b"fixed-target"


class HttpFramingControls(unittest.TestCase):
    def test_content_length_twelve_byte_payload(self) -> None:
        self.assertEqual(len(TWELVE), 12)
        decoded = decode_http_body_bytes({"Content-Length": "12"}, TWELVE)
        self.assertEqual(decoded, TWELVE)
        self.assertEqual(len(decoded), 12)

    def test_chunked_twelve_byte_payload(self) -> None:
        framed = b"c\r\nfixed-target\r\n0\r\n\r\n"
        decoded = decode_http_body_bytes({"Transfer-Encoding": "chunked"}, framed)
        self.assertEqual(decoded, TWELVE)
        self.assertEqual(len(decoded), 12)

    def test_chunked_and_content_length_agree_on_same_twelve_bytes(self) -> None:
        by_length = decode_http_body_bytes({"Content-Length": "12"}, TWELVE)
        by_chunk = decode_http_body_bytes(
            {"Transfer-Encoding": "chunked"},
            b"c\r\nfixed-target\r\n0\r\n\r\n",
        )
        self.assertEqual(by_length, by_chunk)
        self.assertEqual(by_length, TWELVE)


if __name__ == "__main__":
    unittest.main()
