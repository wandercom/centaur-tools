#!/usr/bin/env python3
"""Fixture timeout substitute. Parses GNU options, then runs an owned command.

This adapter does not enforce a real deadline and makes no timeout claim.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

BINDIR = Path(__file__).resolve().parent
FLAG_ONLY = {
    "--foreground",
    "--preserve-status",
    "-v",
    "--verbose",
}
FLAG_WITH_VALUE = {
    "-k",
    "--kill-after",
    "-s",
    "--signal",
}


def owned_command(command: str) -> str | None:
    candidate = Path(command)
    if candidate.is_absolute() or os.sep in command:
        resolved = candidate.resolve()
        if resolved == BINDIR or BINDIR in resolved.parents:
            return str(resolved)
        return None
    found = shutil.which(command, path=str(BINDIR))
    if not found:
        return None
    resolved = Path(found).resolve()
    if resolved == BINDIR or BINDIR in resolved.parents or Path(found).parent == BINDIR:
        return found
    return None


def parse(argv: list[str]) -> list[str]:
    index = 0
    while index < len(argv):
        item = argv[index]
        if item == "--":
            index += 1
            break
        if item in FLAG_ONLY:
            index += 1
            continue
        if item in FLAG_WITH_VALUE:
            index += 2
            continue
        if item.startswith("--kill-after=") or item.startswith("--signal="):
            index += 1
            continue
        if item.startswith("-k") and item != "-k":
            index += 1
            continue
        if item.startswith("-s") and item != "-s" and not item.startswith("--"):
            index += 1
            continue
        break
    if index >= len(argv):
        raise SystemExit(125)
    # Duration is accepted and ignored; this fake makes no deadline claim.
    index += 1
    command = argv[index:]
    if not command:
        raise SystemExit(125)
    return command


def main() -> int:
    command = parse(sys.argv[1:])
    owned = owned_command(command[0])
    if owned is None:
        sys.stderr.write("timeout fixture refused an unowned command\n")
        return 126
    os.execv(owned, command)
    return 127


if __name__ == "__main__":
    raise SystemExit(main())
