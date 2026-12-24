"""Synthetic image-env and application-root path witness for the inert Docker fake."""

from __future__ import annotations

import os
import re
import shlex
import sys
from pathlib import Path

NODE_SAFE_ENV = [
    "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
    "NODE_VERSION=22.12.0",
    "YARN_VERSION=1.22.22",
    "HOST=0.0.0.0",
    "PORT=8080",
]
PYTHON_SAFE_ENV = [
    "PATH=/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin",
    "LANG=C.UTF-8",
    "GPG_KEY=PUBLICOFFICIALBASEKEY",
    "PYTHON_VERSION=3.12.8",
    "PYTHON_SHA256=PUBLICPYTHONBASESHA256",
]
CONTAMINATED_KEY = "CENTAUR_APP_SECRET"
CONTAMINATED_VALUE = "synth-baked-app-secret-do-not-print"
PROVIDER_ENV = [
    "GITHUB_TOKEN=synth-provider-token-do-not-print",
    "AWS_SECRET_ACCESS_KEY=synth-aws-secret-do-not-print",
]
FORBIDDEN_NAMES = {".env", ".venv", "venv", "tests", "credentials", "id_rsa", "host-venv"}
ALLOWED_NAMES = {"dist", "node_modules", "site-packages"}
FS_COMMANDS = {"test", "[", "ls", "find", "stat"}
SKIP_FLAGS = {"-e", "--env", "-u", "--user", "-w", "--workdir", "--cidfile", "--iidfile"}


def image_env_mode() -> str:
    mode = os.environ.get("A2_CI_IMAGE_ENV", "safe")
    return mode if mode in {"safe", "contaminated"} else "safe"


def image_path_mode() -> str:
    mode = os.environ.get("A2_CI_IMAGE_PATHS", "clean")
    return mode if mode in {"clean", "forbidden"} else "clean"


def image_family(tag: str, context: str) -> str:
    blob = f"{tag} {context}".lower()
    if "pgvector" in blob or "postgres" in blob:
        return "postgres"
    if "web" in blob or "front" in blob or context in {".", "./"}:
        return "node"
    return "python"


def modeled_image_env(tag: str = "", context: str = "") -> list[str]:
    family = image_family(tag, context)
    env = list(NODE_SAFE_ENV if family == "node" else PYTHON_SAFE_ENV)
    if image_env_mode() == "contaminated":
        env.append(f"{CONTAMINATED_KEY}={CONTAMINATED_VALUE}")
        env.extend(PROVIDER_ENV)
    return env


def secret_values() -> tuple[str, ...]:
    return (
        CONTAMINATED_VALUE,
        "synth-provider-token-do-not-print",
        "synth-aws-secret-do-not-print",
    )


def _command_tokens(argv: list[str]) -> list[str]:
    tokens = list(argv)
    if tokens and tokens[0] == "exec":
        tokens = tokens[1:]
        index = 0
        while index < len(tokens) and tokens[index].startswith("-"):
            index += 2 if tokens[index] in SKIP_FLAGS else 1
        tokens = tokens[index + 1 :] if index < len(tokens) else []
    return tokens


def _shell_tokens(text: str) -> list[str]:
    try:
        return shlex.split(text, posix=True)
    except ValueError:
        return text.split()


def is_fs_probe(argv: list[str], joined: str, stdin_text: str = "") -> bool:
    tokens = _command_tokens(argv)
    blob = f"{joined}\n{stdin_text}" if stdin_text else joined
    if not tokens and not stdin_text:
        return False
    head = Path(tokens[0]).name if tokens else ""
    if head in FS_COMMANDS:
        return True
    if head in {"sh", "bash"}:
        names = FS_COMMANDS | {"[", "test"}
        if any(f" {name} " in f" {blob} " or blob.startswith(name + " ") for name in names):
            return True
        return any(Path(item).name in FORBIDDEN_NAMES | ALLOWED_NAMES or item.startswith("/") for item in _shell_tokens(stdin_text))
    return False


def _paths(tokens: list[str]) -> list[str]:
    found: list[str] = []
    for item in tokens:
        if item.startswith("-") or item in FS_COMMANDS | {"sh", "bash", "-c", "!", "]"}:
            continue
        if "/" in item or item in FORBIDDEN_NAMES | ALLOWED_NAMES:
            found.append(item)
    return found


def path_exists(path: str) -> bool:
    parts = [part for part in Path(path).parts if part not in {"/", ""}]
    names = set(parts)
    if names & ALLOWED_NAMES:
        return True
    if names & FORBIDDEN_NAMES:
        return image_path_mode() == "forbidden"
    return True


def _listing(path: str) -> str:
    names = sorted(ALLOWED_NAMES)
    if image_path_mode() == "forbidden":
        names.extend(sorted(FORBIDDEN_NAMES))
    prefix = path.rstrip("/") or ""
    if prefix and prefix not in {".", "/"}:
        return "\n".join(f"{prefix}/{name}" for name in names) + "\n"
    return "\n".join(names) + "\n"


def _fs_slice(tokens: list[str]) -> list[str]:
    for index, item in enumerate(tokens):
        if item in FS_COMMANDS or Path(item).name in FS_COMMANDS or item in {"[", "test"}:
            return tokens[index:]
    return tokens


def _eval_fs(tokens: list[str], joined: str) -> int:
    sliced = _fs_slice(tokens)
    head = Path(sliced[0]).name if sliced else ""
    paths = _paths(sliced)
    if head in {"ls", "find"} or (head in {"sh", "bash"} and (" ls" in f" {joined}" or " find" in f" {joined}")):
        target = paths[-1] if paths else "/"
        if Path(target).name in FORBIDDEN_NAMES | ALLOWED_NAMES or Path(target).suffix:
            if not path_exists(target):
                sys.stderr.write("path absent\n")
                return 1
            sys.stdout.write(target + "\n")
            return 0
        sys.stdout.write(_listing(target))
        return 0
    if not paths:
        return 0
    negated = "!" in sliced
    present = all(path_exists(path) for path in paths)
    ok = (not present) if negated else present
    return 0 if ok else 1


def _eval_shell_body(body: str) -> int | None:
    saw = False
    for command in re.split(r"(?:\n|;|&&|\|\|)", body):
        command = command.strip()
        if not command or command.startswith("#"):
            continue
        tokens = _shell_tokens(command)
        if not tokens:
            continue
        sliced = _fs_slice(tokens)
        head = Path(sliced[0]).name if sliced else ""
        if head not in FS_COMMANDS and "[" not in tokens and "test" not in tokens:
            if image_path_mode() == "forbidden" and any(
                Path(item).name in FORBIDDEN_NAMES for item in tokens
            ):
                return 1
            continue
        saw = True
        if _eval_fs(sliced, command) != 0:
            return 1
    if image_path_mode() == "forbidden" and any(name in body for name in FORBIDDEN_NAMES):
        return 1
    if saw:
        return 0
    return None


def path_probe(argv: list[str], joined: str, stdin_text: str = "") -> int | None:
    tokens = _command_tokens(argv)
    head = Path(tokens[0]).name if tokens else ""
    if stdin_text and head in {"sh", "bash"}:
        shell_status = _eval_shell_body(stdin_text)
        if shell_status is not None:
            return shell_status
        if not is_fs_probe(argv, joined, stdin_text):
            return None
    if not is_fs_probe(argv, joined, stdin_text):
        return None
    blob = f"{joined}\n{stdin_text}" if stdin_text else joined
    extra = _shell_tokens(stdin_text) if stdin_text else []
    return _eval_fs(tokens + extra, blob)
