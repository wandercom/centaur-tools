#!/usr/bin/env python3
"""Inert Docker stub: daemon unavailable. Never talks to a real engine."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

WITNESS = Path(os.environ["A2_CI_WITNESS"])


def main() -> int:
    argv = sys.argv[1:]
    with WITNESS.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps({"cmd": "docker", "argv": argv, "unavailable": True}) + "\n"
        )
    sys.stderr.write("Cannot connect to the Docker daemon\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
