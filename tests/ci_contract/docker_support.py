"""Helpers for the inert Docker witness: IDs, receipts, inspect, psql, probes."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from http_witness import classify, record_http

STABLE_APPLIED_AT = "2026-01-01T00:00:00+00:00"
PINNED_SQL_SHA256 = {
    "001": "706010bea367fc249ecfbd1ac58551ab73fac7b9d0a6b29cb12a5f194c0979f4",
    "002": "1733af1e6285c52611533f57352b11c4cc413db556841472699c63e8f303bfd2",
    "003": "8cead6bda40b5831d256c1383b6cb0beda71e1ed920859ee24ac2533885868b0",
    "004": "9a587e1255627e6922f374ff72a39ede07fb5e3d743d4578b4296b02ddc2a022",
}
FRONTEND_CMD = ["node", "start.mjs"]
BACKEND_CMD = ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
PG_CMD = ["postgres"]
LOOPBACK_URL = re.compile(r"https?://(?:127\.0\.0\.1|localhost)(?::\d+)?[^\s'\"]*")


def next_hex_id(state: dict) -> str:
    state["seq"] += 1
    return f"{state['seq']:064x}"


def next_image_id(state: dict) -> str:
    return "sha256:" + next_hex_id(state)


def write_receipt(path: str | None, value: str) -> None:
    if not path:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(value + "\n", encoding="utf-8")


def image_cmd(tag: str, context: str) -> list[str]:
    blob = f"{tag} {context}".lower()
    if "pgvector" in blob or "postgres" in blob:
        return list(PG_CMD)
    if "web" in blob or "front" in blob or context in {".", "./"}:
        return list(FRONTEND_CMD)
    return list(BACKEND_CMD)

def daemon_info(formatted: str | None) -> str:
    payload = {
        "OSType": "linux",
        "Architecture": "x86_64",
        "OperatingSystem": "linux",
        "ServerVersion": "24.0.0",
        "Os": "linux",
        "Arch": "amd64",
    }
    if formatted:
        return format_value(formatted, payload) + "\n"
    return (
        "Server Version: 24.0.0\n"
        "OSType: linux\n"
        "Architecture: x86_64\n"
        "Operating System: linux\n"
        "OS/Arch: linux/amd64\n"
    )


def version_info(formatted: str | None) -> str:
    payload = {
        "Server": {"Version": "24.0.0", "Os": "linux", "Arch": "amd64"},
        "Client": {"Version": "24.0.0", "Os": "linux", "Arch": "amd64"},
        "Version": "24.0.0",
        "Os": "linux",
        "Arch": "amd64",
        "Architecture": "x86_64",
    }
    if formatted:
        return format_value(formatted, payload) + "\n"
    return "24.0.0\nlinux/amd64\n"

def compact_json(value: object) -> str:
    return json.dumps(value, separators=(",", ":"))


def format_value(fmt: str, payload: dict) -> str:
    text = fmt
    replacements = {
        "{{.ID}}": str(payload.get("Id") or payload.get("ID") or ""),
        "{{.Id}}": str(payload.get("Id") or payload.get("ID") or ""),
        "{{.Name}}": str(payload.get("Name") or payload.get("name") or ""),
        "{{.Names}}": str(payload.get("Name") or payload.get("name") or ""),
        "{{.Os}}": str(payload.get("Os") or payload.get("OSType") or "linux"),
        "{{.OSType}}": str(payload.get("OSType") or "linux"),
        "{{.Architecture}}": str(payload.get("Architecture") or payload.get("Arch") or "amd64"),
        "{{.Arch}}": str(payload.get("Arch") or "amd64"),
        "{{.Server.Os}}": "linux",
        "{{.Server.Arch}}": "amd64",
        "{{.Server.Version}}": "24.0.0",
        "{{.State.ExitCode}}": str(payload.get("ExitCode", 0)),
        "{{.State.Status}}": str(payload.get("Status") or "running"),
        "{{.State.Running}}": str((payload.get("State") or {}).get("Running", payload.get("Status") == "running")).lower(),
        "{{json .State}}": compact_json(payload.get("State") or {}),
        "{{.Config.Cmd}}": compact_json(payload.get("Cmd") or []),
        "{{json .Config.Cmd}}": compact_json(payload.get("Cmd") or []),
        "{{json .Config.Labels}}": compact_json(
            payload.get("Labels") or (payload.get("Config") or {}).get("Labels") or {}
        ),
        "{{json .Labels}}": compact_json(payload.get("Labels") or {}),
        "{{.Labels}}": compact_json(payload.get("Labels") or {}),
        "{{json .Config.Env}}": compact_json(
            payload.get("Env") or (payload.get("Config") or {}).get("Env") or []
        ),
        "{{range .Config.Env}}{{println .}}{{end}}": "\n".join(
            payload.get("Env") or (payload.get("Config") or {}).get("Env") or []
        ),
        "{{json .}}": compact_json(payload),
    }
    for needle, value in replacements.items():
        text = text.replace(needle, value)
    labels = payload.get("Labels") or (payload.get("Config") or {}).get("Labels") or {}
    for match in re.findall(r'\{\{\s*index\s+\.Config\.Labels\s+"([^"]+)"\s*\}\}', fmt):
        text = text.replace(
            '{{index .Config.Labels "' + match + '"}}',
            str(labels.get(match, "")),
        )
    for match in re.findall(r'\{\{\s*index\s+\.Labels\s+"([^"]+)"\s*\}\}', fmt):
        text = text.replace(
            '{{index .Labels "' + match + '"}}',
            str((payload.get("Labels") or {}).get(match, "")),
        )
    return text


def parse_filters(argv: list[str]) -> list[str]:
    values: list[str] = []
    for index, item in enumerate(argv):
        if item == "--filter" and index + 1 < len(argv):
            values.append(argv[index + 1])
        elif item.startswith("--filter="):
            values.append(item.split("=", 1)[1])
    return values


def matches_filters(ident: str, meta: dict, filters: list[str]) -> bool:
    for item in filters:
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        if key == "id" and not ident.startswith(value) and ident != value:
            return False
        if key == "name" and value not in str(meta.get("name") or ""):
            return False
        if key == "label":
            labels = meta.get("labels") or {}
            if "=" in value:
                label_key, label_value = value.split("=", 1)
                if labels.get(label_key) != label_value:
                    return False
            elif value not in labels:
                return False
    return True


def container_payload(ident: str, meta: dict) -> dict:
    started = bool(meta.get("started"))
    exited = bool(meta.get("exited"))
    status = "exited" if exited else ("running" if started else "created")
    exit_code = int(meta.get("exit_code", 0))
    cmd = meta.get("cmd") or BACKEND_CMD
    return {
        "Id": ident,
        "ID": ident,
        "Name": "/" + str(meta.get("name") or ident),
        "Os": "linux",
        "Architecture": "amd64",
        "Labels": meta.get("labels") or {},
        "Cmd": cmd,
        "ExitCode": exit_code,
        "Status": status,
        "State": {
            "Status": status,
            "Running": started and not exited,
            "ExitCode": exit_code,
        },
        "Config": {
            "Labels": meta.get("labels") or {},
            "Cmd": cmd,
            "Env": [],
        },
    }


def image_payload(ident: str, meta: dict) -> dict:
    cmd = meta.get("Cmd") or BACKEND_CMD
    env = meta.get("Env") or []
    labels = meta.get("Labels") or meta.get("labels") or {}
    return {"Id": ident, "Os": "linux", "Architecture": "amd64", "Cmd": cmd, "Env": env,
            "Labels": labels, "Config": {"Cmd": cmd, "Env": env, "Labels": labels},
            "RepoDigests": []}


def find_image(images: dict, token: str) -> dict | None:
    if not token:
        return None
    if token in images:
        return images[token]
    trimmed = token[7:] if token.startswith("sha256:") else token
    for meta in images.values():
        ident = str(meta.get("Id") or "")
        if ident == token or ident == f"sha256:{trimmed}" or ident.endswith(trimmed):
            return meta
        if token.startswith("sha256:") and ident.startswith(token):
            return meta
    return None


def store_image(state: dict, tag: str, meta: dict) -> None:
    ident = str(meta["Id"])
    state.setdefault("images", {})[tag] = meta
    state["images"][ident] = meta
    bare = ident[7:] if ident.startswith("sha256:") else ident
    state["images"][bare] = meta


def remove_image(state: dict, token: str) -> str | None:
    meta = find_image(state.get("images") or {}, token)
    if meta is None:
        return None
    ident = str(meta.get("Id") or "")
    for key in [key for key, value in (state.get("images") or {}).items() if value.get("Id") == ident]:
        state["images"].pop(key, None)
    return ident


def sql_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def pinned_hashes() -> dict[str, str]:
    root = Path.cwd() / "backend" / "migrations"
    observed = {}
    files = {
        "001": "001_initial.sql",
        "002": "002_merge_comments.sql",
        "003": "003_thread_votes.sql",
        "004": "004_api_tokens.sql",
    }
    for version, name in files.items():
        candidate = root / name
        observed[version] = sql_digest(candidate) if candidate.is_file() else PINNED_SQL_SHA256[version]
    return observed


def fabricated_host_port(ident: str) -> str:
    return str(20000 + (int(ident[:8], 16) % 20000))


def resolve_published_mapping(mapping: str, ident: str) -> str:
    parts = mapping.split(":")
    host = ""
    if len(parts) == 1:
        host = fabricated_host_port(ident)
    elif len(parts) == 2:
        host = parts[0] if parts[0] and not parts[0].count(".") else fabricated_host_port(ident)
        if parts[0] in {"", "0"}:
            host = fabricated_host_port(ident)
    else:
        host = parts[-2]
        if host in {"", "0"}:
            host = fabricated_host_port(ident)
    return f"127.0.0.1:{host}"


def host_pg_mapping(meta: dict, ident: str, private_port: str = "5432") -> str | None:
    stored = meta.get("host_mapping")
    if stored:
        return str(stored)
    for mapping in meta.get("ports") or []:
        if private_port in mapping or mapping.endswith(private_port):
            return resolve_published_mapping(mapping, ident)
    if meta.get("ports"):
        return resolve_published_mapping(str(meta["ports"][0]), ident)
    return None


VALUE_FLAGS = {"--format", "-f", "--filter", "--name", "--label", "-l", "--cidfile", "--iidfile"}


def flag_values(argv: list[str], names: tuple[str, ...]) -> list[str]:
    values: list[str] = []
    for index, item in enumerate(argv):
        if item in names and index + 1 < len(argv):
            values.append(argv[index + 1])
        for name in names:
            if item.startswith(name + "="):
                values.append(item.split("=", 1)[1])
    return values


def flag_value(argv: list[str], names: tuple[str, ...]) -> str | None:
    values = flag_values(argv, names)
    return values[0] if values else None


def parse_labels(argv: list[str]) -> dict[str, str]:
    labels: dict[str, str] = {}
    for item in flag_values(argv, ("--label", "-l")):
        if "=" in item:
            key, value = item.split("=", 1)
            labels[key] = value
    return labels


def published_ports(argv: list[str]) -> list[str]:
    ports: list[str] = []
    for index, item in enumerate(argv):
        if item in {"-p", "--publish"} and index + 1 < len(argv):
            ports.append(argv[index + 1])
        elif item.startswith("-p") and item != "-p":
            ports.append(item[2:])
        elif item.startswith("--publish="):
            ports.append(item.split("=", 1)[1])
    return ports


def resource_token(argv: list[str]) -> str:
    tokens: list[str] = []
    index = 0
    while index < len(argv):
        item = argv[index]
        if item in VALUE_FLAGS:
            index += 2
            continue
        if not item.startswith("-"):
            tokens.append(item)
        index += 1
    return tokens[-1] if tokens else ""

def find_named(bucket: dict, token: str) -> str | None:
    if token in bucket:
        return token
    trimmed = token[1:] if token.startswith("/") else token
    for ident, meta in bucket.items():
        if meta.get("name") in {token, trimmed} or ident.startswith(token):
            return ident
    return None

def probe_http(argv: list[str], joined: str, stdin_text: str = "") -> int | None:
    blob = f"{joined}\n{stdin_text}" if stdin_text else joined
    urls = LOOPBACK_URL.findall(blob)
    path = None
    expected = None
    port = None
    tokens = list(argv)
    if stdin_text:
        tokens.extend(stdin_text.split())
    for item in tokens:
        if item.startswith("/api/") or item == "/explore":
            path = item
        elif item.isdigit() and item in {"200", "401", "404", "503"}:
            expected = int(item)
        elif item.isdigit() and item in {"8000", "8080", "5432"}:
            port = item
    if urls:
        url = urls[-1]
    elif path:
        url = f"http://127.0.0.1:{port or '8000'}{path}"
    else:
        return None
    status, _body, _headers = classify(url)
    record_http(url, status, "docker-exec")
    if expected is not None and status != expected:
        return 1
    return 0
