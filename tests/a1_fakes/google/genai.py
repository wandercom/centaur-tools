"""Fake google.genai that records constructor entry before failing."""

from __future__ import annotations

import os
from pathlib import Path


MARKER_ENV = "A1_GENAI_ENTRY_MARKER"


class Client:
    def __init__(self, *args: object, **kwargs: object) -> None:
        marker = os.environ.get(MARKER_ENV)
        if marker:
            Path(marker).write_text("entered\n", encoding="utf-8")
        raise RuntimeError("fixture genai Client constructor entered")
