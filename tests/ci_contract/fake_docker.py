#!/usr/bin/env python3
"""Test-owned Docker witness. Records argv and never talks to a real daemon."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from docker_support import (
    container_payload,
    daemon_info,
    find_image,
    find_named,
    flag_value,
    format_value,
    image_cmd,
    image_payload,
    matches_filters,
    next_hex_id,
    next_image_id,
    parse_filters,
    parse_labels,
    probe_http,
    published_ports,
    remove_image,
    resolve_published_mapping,
    resource_token,
    store_image,
    version_info,
    write_receipt,
    host_pg_mapping,
)
from image_boundary import modeled_image_env, path_probe
from psql_witness import psql_output, read_bounded_stdin

WITNESS = Path(os.environ["A2_CI_WITNESS"])
STATE = Path(os.environ["A2_CI_STATE"])
FAIL_ON = os.environ.get("A2_CI_DOCKER_FAIL_ON", "")
AMBIGUOUS = os.environ.get("A2_CI_DOCKER_AMBIGUOUS", "")
READBACK_FAIL = os.environ.get("A2_CI_DOCKER_READBACK_FAIL", "") == "1"
SEED_UNRELATED = os.environ.get("A2_CI_DOCKER_SEED_UNRELATED", "") == "1"
UNRELATED_CONTAINER_ID = "11" * 32
UNRELATED_NETWORK_ID = "22" * 32


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    state = {
        "seq": 0, "containers": {}, "networks": {}, "images": {}, "migrated": False,
        "ambiguous_fired": False, "removed": [], "created": [], "unknown_rm": [],
    }
    if SEED_UNRELATED:
        state["containers"][UNRELATED_CONTAINER_ID] = {
            "name": "unrelated-shared-pg", "labels": {"owner": "someone-else"},
            "image": "postgres", "ports": [], "network": None, "started": True,
            "cmd": ["postgres"],
        }
        state["networks"][UNRELATED_NETWORK_ID] = {
            "name": "unrelated-shared-net", "labels": {"owner": "someone-else"},
        }
    return state


def save_state(state: dict) -> None:
    STATE.write_text(json.dumps(state), encoding="utf-8")

def record(argv: list[str]) -> None:
    with WITNESS.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"cmd": "docker", "argv": argv}) + "\n")


def maybe_ambiguous(state: dict, kind: str) -> bool:
    if AMBIGUOUS != kind or state.get("ambiguous_fired"):
        return False
    state["ambiguous_fired"] = True
    if state.get("created"):
        state["created"][-1]["ambiguous"] = True
    save_state(state)
    sys.stderr.write("docker client failed before returning the created resource id\n")
    return True


def readback_blocked(state: dict) -> bool:
    return READBACK_FAIL and bool(state.get("ambiguous_fired"))


def note_created(state: dict, kind: str, ident: str, name: str, labels: dict) -> None:
    state.setdefault("created", []).append(
        {"kind": kind, "id": ident, "name": name, "labels": labels, "ambiguous": False})


def is_attached_start(argv: list[str]) -> bool:
    return "-a" in argv or "--attach" in argv


def is_oneshot_migration(meta: dict, joined: str = "") -> bool:
    blob = " ".join(
        [
            joined,
            str(meta.get("name") or ""),
            str(meta.get("image") or ""),
            " ".join(str(item) for item in (meta.get("cmd") or [])),
            str(meta.get("create_joined") or ""),
        ]
    )
    return "migrate" in blob or "CENTAUR_MIGRATION" in blob or "api.migrate" in blob


def is_build_subcommand(argv: list[str]) -> bool:
    return bool(argv) and (
        argv[0] == "build" or (argv[0] == "buildx" and len(argv) > 1 and argv[1] == "build")
    )


def injected_failure(argv: list[str], joined: str, fail_on: str) -> bool:
    if fail_on in {"build", "buildx build"}:
        return is_build_subcommand(argv)
    if fail_on == "linux/amd64":
        return is_build_subcommand(argv) and fail_on in joined
    return fail_on in joined


def emit_inspect(payload: dict, argv: list[str]) -> None:
    formatted = flag_value(argv, ("--format", "-f"))
    if formatted:
        sys.stdout.write(format_value(formatted, payload) + "\n")
        return
    sys.stdout.write(json.dumps([payload]) + "\n")


def main() -> int:
    argv = sys.argv[1:]
    record(argv)
    if argv and argv[0] == "container" and len(argv) > 1:
        argv = argv[1:]
    joined = " ".join(argv)
    if FAIL_ON and injected_failure(argv, joined, FAIL_ON):
        sys.stderr.write("injected docker failure\n")
        return 1
    if any(token in argv for token in ("push", "prune")):
        return 0
    state = load_state()
    formatted = flag_value(argv, ("--format", "-f"))
    if not argv or argv[0] == "version":
        sys.stdout.write(version_info(formatted))
        return 0
    if argv[0] == "info":
        sys.stdout.write(daemon_info(formatted))
        return 0
    if argv[0] == "buildx" and len(argv) > 1 and argv[1] in {"version", "inspect"}:
        sys.stdout.write("buildx\nlinux/amd64\n")
        return 0
    if argv[0] in {"build", "buildx"}:
        tag = flag_value(argv, ("-t", "--tag")) or next_hex_id(state)
        context = argv[-1]
        ident = next_image_id(state)
        cmd = image_cmd(tag, context)
        store_image(
            state,
            tag,
            {
                "Id": ident, "Os": "linux", "Architecture": "amd64", "Cmd": cmd,
                "Env": modeled_image_env(tag, context), "Labels": parse_labels(argv),
            },
        )
        save_state(state)
        write_receipt(flag_value(argv, ("--iidfile",)), ident)
        sys.stdout.write(ident + "\n")
        return 0
    if argv[0] == "pull":
        sys.stdout.write("pulled\n")
        return 0
    if argv[0] == "network" and len(argv) > 1 and argv[1] == "create":
        name = flag_value(argv, ("--name",)) or argv[-1]
        ident = next_hex_id(state)
        labels = parse_labels(argv)
        state["networks"][ident] = {"name": name, "labels": labels}
        note_created(state, "network", ident, name, labels)
        save_state(state)
        if maybe_ambiguous(state, "network"):
            return 1
        sys.stdout.write(ident + "\n")
        return 0
    if argv[0] == "network" and len(argv) > 1 and argv[1] in {"inspect", "ls"}:
        if readback_blocked(state):
            sys.stderr.write("network observation unavailable\n")
            return 1
        filters = parse_filters(argv)
        if argv[1] == "ls":
            for ident, meta in state["networks"].items():
                if matches_filters(ident, meta, filters):
                    sys.stdout.write(f"{ident} {meta.get('name')}\n")
            return 0
        ident = find_named(state["networks"], resource_token(argv[2:]))
        if ident is None:
            return 1
        payload = {"Id": ident, "Name": state["networks"][ident].get("name"),
                   "Labels": state["networks"][ident].get("labels") or {}}
        emit_inspect(payload, argv)
        return 0
    if argv[0] == "network" and len(argv) > 1 and argv[1] == "rm":
        if readback_blocked(state):
            sys.stderr.write("network cleanup unavailable\n")
            return 1
        for token in argv[2:]:
            if token.startswith("-"):
                continue
            ident = find_named(state["networks"], token)
            if ident:
                state["networks"].pop(ident, None)
                state["removed"].append(ident)
            else:
                state.setdefault("unknown_rm", []).append(token)
        save_state(state)
        return 0
    if argv[0] in {"run", "create"}:
        ident = next_hex_id(state)
        name = flag_value(argv, ("--name",)) or ident
        labels = parse_labels(argv)
        image = argv[-1]
        stored = find_image(state["images"], image) or {}
        cmd = stored.get("Cmd") or image_cmd(image, image)
        ports = published_ports(argv)
        mapping = resolve_published_mapping(ports[0], ident) if ports else None
        oneshot = is_oneshot_migration({"name": name, "image": image, "cmd": cmd}, joined)
        started = argv[0] == "run"
        exited = bool(started and oneshot and "-d" not in argv and "--detach" not in argv)
        state["containers"][ident] = {
            "name": name, "labels": labels, "image": image, "cmd": cmd,
            "ports": ports, "host_mapping": mapping,
            "network": flag_value(argv, ("--network",)),
            "started": started, "exited": exited, "exit_code": 0,
            "oneshot_migration": oneshot, "create_joined": joined,
        }
        note_created(state, "container", ident, name, labels)
        if exited:
            state["migrated"] = True
        save_state(state)
        if maybe_ambiguous(state, "container"):
            return 1
        write_receipt(flag_value(argv, ("--cidfile",)), ident)
        sys.stdout.write(ident + "\n")
        return 0
    if argv[0] in {"rm", "stop", "kill", "start"}:
        if argv[0] == "rm" and readback_blocked(state):
            sys.stderr.write("container cleanup unavailable\n")
            return 1
        for item in argv[1:]:
            if item.startswith("-"):
                continue
            ident = find_named(state["containers"], item)
            if ident and argv[0] == "rm":
                state["containers"].pop(ident, None)
                state["removed"].append(ident)
            elif ident and argv[0] == "start":
                meta = state["containers"][ident]
                meta["started"] = True
                if is_attached_start(argv) and (
                    meta.get("oneshot_migration") or is_oneshot_migration(meta, joined)
                ):
                    meta["exited"] = True
                    meta["exit_code"] = 0
                    state["migrated"] = True
                else:
                    meta["exited"] = False
            elif argv[0] == "rm" and ident is None:
                state.setdefault("unknown_rm", []).append(item)
        save_state(state)
        return 0
    if argv[0] in {"inspect", "ps", "ls"}:
        if readback_blocked(state):
            sys.stderr.write("container observation unavailable\n")
            return 1
        filters = parse_filters(argv)
        if argv[0] in {"ps", "ls"}:
            quiet = "-q" in argv or "--quiet" in argv
            for ident, meta in state["containers"].items():
                if not matches_filters(ident, meta, filters):
                    continue
                if quiet:
                    sys.stdout.write(ident + "\n")
                elif formatted:
                    sys.stdout.write(format_value(formatted, container_payload(ident, meta)) + "\n")
                else:
                    sys.stdout.write(f"{ident} {meta.get('name')}\n")
            return 0
        token = resource_token(argv[1:])
        ident = find_named(state["containers"], token)
        if ident is None:
            net = find_named(state["networks"], token)
            if net is None:
                image = find_image(state["images"], token)
                if image is None:
                    image = {"Id": next_image_id(state), "Os": "linux", "Architecture": "amd64",
                             "Cmd": image_cmd(token, token), "Env": modeled_image_env(token, token),
                             "Labels": {}}
                    save_state(state)
                emit_inspect(image_payload(image["Id"], image), argv)
                return 0
            payload = {"Id": net, "Name": state["networks"][net].get("name"),
                       "Labels": state["networks"][net].get("labels") or {}}
            emit_inspect(payload, argv)
            return 0
        emit_inspect(container_payload(ident, state["containers"][ident]), argv)
        return 0
    if argv[0] == "image":
        if len(argv) > 1 and argv[1] == "rm":
            argv = ["rmi", *argv[2:]]
        else:
            token = resource_token(argv[1:])
            image = find_image(state["images"], token)
            if image is None:
                image = {"Id": next_image_id(state), "Os": "linux", "Architecture": "amd64",
                         "Cmd": image_cmd(token, token), "Env": modeled_image_env(token, token),
                         "Labels": {}}
                save_state(state)
            emit_inspect(image_payload(image["Id"], image), argv)
            return 0
    if argv[0] == "rmi":
        for item in argv[1:]:
            if item.startswith("-"):
                continue
            ident = remove_image(state, item)
            if ident:
                state.setdefault("removed", []).append(ident)
            else:
                state.setdefault("unknown_rm", []).append(item)
        save_state(state)
        return 0
    if argv[0] == "exec":
        if "migrate" in joined or "CENTAUR_MIGRATION" in joined or "api.migrate" in joined:
            state["migrated"] = True
            save_state(state)
        stdin_text = ""
        if "-i" in argv or "--interactive" in argv or "psql" in argv:
            stdin_text = read_bounded_stdin()
        path_status = path_probe(argv, joined, stdin_text)
        if path_status is not None:
            return path_status
        probed = probe_http(argv, joined, stdin_text if "psql" not in argv else "")
        if probed is not None:
            return probed
        stdin_sql = stdin_text if "psql" in argv else ""
        sql = psql_output(joined, bool(state.get("migrated")), stdin_sql)
        if sql is not None:
            sys.stdout.write(sql)
            return 0
        if "pg_isready" in argv:
            return 0
        sys.stdout.write("ok\n")
        return 0
    if argv[0] == "port":
        token = resource_token(argv[1:])
        ident = find_named(state["containers"], argv[1] if len(argv) > 1 else token)
        if ident is None:
            return 1
        private = "5432"
        for item in argv[2:]:
            if item[:1].isdigit():
                private = item.split("/", 1)[0]
        mapping = host_pg_mapping(state["containers"][ident], ident, private)
        if not mapping:
            return 1
        sys.stdout.write(mapping + "\n")
        return 0
    if argv[0] in {"images", "logs"}:
        sys.stdout.write("\n")
        return 0
    save_state(state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
