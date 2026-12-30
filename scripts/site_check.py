#!/usr/bin/env python3.12
"""Consistency checker for a site's source files.

    python3.12 scripts/site_check.py --root DIR [--config FILE]

Reads source files only. No network, no writes, no subprocess. Every fact about
a site (names, directories, tools, stages, hosts) comes from the config file.
"""
from __future__ import annotations

import bisect
import json
import os
import posixpath
import re
import sys
from dataclasses import dataclass, field
from typing import Any, Callable

sys.dont_write_bytecode = True

CONFIG_SCHEMA = "site-check-config/1"
OUTPUT_SCHEMA = "site-check/1"
# The ten check ids, in output order. The last one is produced by the waiver step.
CHECK_IDS = ("link", "anchor", "shell", "shell-parts", "nav", "title",
             "description", "status", "outside-asset", "waiver")
WAIVABLE = CHECK_IDS[:9]
SHELL_PARTS = (("header", "<header"), ("nav", "<nav"), ("main", "<main"),
               ("footer", "<footer"), ("title", "<title"),
               ("description", 'name="description"'))
ASSET_RELS = ("stylesheet", "preconnect", "preload", "modulepreload",
              "dns-prefetch", "icon")
SCAN_EXTS = (".astro", ".tsx", ".jsx", ".ts", ".js")
EXTERNAL_PREFIXES = ("http://", "https://", "//", "mailto:", "tel:")
LIMITS = [
    "Sources were read and nothing was rendered: no page was built, served or opened in a browser.",
    "Links built at run time (href={...}) and external links were counted but not checked or fetched.",
    "Only the text of the files was matched; comments, strings and markup are not told apart.",
]

Failure = dict[str, Any]


class CheckError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


# ---------------------------------------------------------------- config

def parse_args(argv: list[str]) -> tuple[str, str | None]:
    values: dict[str, str] = {}
    i = 0
    while i < len(argv):
        name = argv[i]
        if name not in ("--root", "--config"):
            raise CheckError("usage", f"unknown argument: {name}")
        # The next word is the value, unless it is itself one of the two options.
        if i + 1 >= len(argv) or argv[i + 1] in ("--root", "--config"):
            raise CheckError("usage", f"argument {name} has no value")
        if name in values:
            raise CheckError("usage", f"argument {name} is given more than once")
        values[name] = argv[i + 1]
        i += 2
    if "--root" not in values:
        raise CheckError("usage", "--root is required")
    return values["--root"], values.get("--config")


def _bad(message: str) -> CheckError:
    return CheckError("bad-config", message)


def _check_rel(root: str, key: str, value: Any, want_dir: bool) -> str:
    if not isinstance(value, str):
        raise _bad(f"{key}: must be a string path")
    if value.startswith("/") or os.path.isabs(value) or ".." in value.split("/"):
        raise _bad(f"{key}: must be relative to the root with no '..': {value!r}")
    full = os.path.join(root, value)
    if want_dir and not os.path.isdir(full):
        raise _bad(f"{key}: no such directory under the root: {value!r}")
    if not want_dir and not os.path.isfile(full):
        raise _bad(f"{key}: no such file under the root: {value!r}")
    return posixpath.normpath(value)


def _check_strings(key: str, value: Any) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise _bad(f"{key}: must be a list of strings")
    return list(value)


def load_config(root: str, path: str) -> dict[str, Any]:
    try:
        with open(path, "rb") as fh:
            data = json.loads(fh.read().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise _bad(f"{path}: not readable JSON: {exc}")
    if not isinstance(data, dict):
        raise _bad(f"{path}: the config must be a JSON object")
    if data.get("schema") != CONFIG_SCHEMA:
        raise _bad(f"schema: must be {CONFIG_SCHEMA!r}")
    for key in ("site", "pages", "public", "scan", "shell", "nav", "tools",
                "stages", "proxied", "allowed_hosts", "waivers"):
        if key not in data:
            raise _bad(f"{key}: missing")
    if not isinstance(data["site"], str):
        raise _bad("site: must be a string")
    cfg: dict[str, Any] = {"site": data["site"]}
    for key in ("pages", "public"):
        cfg[key] = _check_rel(root, key, data[key], True)
    scan = _check_strings("scan", data["scan"])
    cfg["scan"] = [_check_rel(root, "scan", d, True) for d in scan]
    for key in ("shell", "nav"):
        cfg[key] = _check_rel(root, key, data[key], False)
    cfg["tools"] = _check_strings("tools", data["tools"])
    for tool in cfg["tools"]:
        if not (tool.startswith("/") and tool.endswith("/")):
            raise _bad(f"tools: path must start and end with '/': {tool!r}")
    for key in ("stages", "proxied", "allowed_hosts"):
        cfg[key] = _check_strings(key, data[key])
    if "" in cfg["proxied"]:  # every path starts with "": nothing would be left to check
        raise _bad("proxied: a prefix must not be empty")
    if not isinstance(data["waivers"], list):
        raise _bad("waivers: must be a list")
    seen: set[tuple[str, str]] = set()
    waivers = []
    for n, w in enumerate(data["waivers"]):
        where = f"waivers[{n}]"
        if not isinstance(w, dict):
            raise _bad(f"{where}: must be an object")
        for key in ("check", "file", "reason"):
            if not isinstance(w.get(key), str):
                raise _bad(f"{where}.{key}: must be a string")
        if w["check"] not in WAIVABLE:
            raise _bad(f"{where}.check: not a waivable check id: {w['check']!r}")
        if not w["reason"].strip():  # white space alone is no reason
            raise _bad(f"{where}.reason: must not be empty or only white space")
        rel = _check_rel(root, f"{where}.file", w["file"], False)
        if (w["check"], rel) in seen:
            raise _bad(f"{where}: repeats the check and file of an earlier waiver")
        seen.add((w["check"], rel))
        waivers.append({"check": w["check"], "file": rel, "reason": w["reason"]})
    cfg["waivers"] = waivers
    return cfg


# ---------------------------------------------------------------- reading the site

@dataclass
class Link:
    line: int
    text: str
    kind: str  # internal, external, fragment, relative, dynamic


@dataclass
class Tag:
    line: int
    attrs: list[tuple[str, str, str]]  # (name, "fixed" | "dynamic" | "none", value)

    def get(self, name: str) -> tuple[str, str] | None:
        for n, kind, value in self.attrs:
            if n == name:
                return kind, value
        return None


@dataclass
class SourceFile:
    path: str  # relative to the root, with '/'
    text: str
    links: list[Link] = field(default_factory=list)
    ids: set[str] = field(default_factory=set)


@dataclass
class Page:
    file: str
    route: str
    dynamic: bool
    layout_path: str | None  # normalized path of the layout import
    layout_tag: Tag | None


@dataclass
class Site:
    root: str
    cfg: dict[str, Any]
    pages: list[Page]
    endpoints: set[str]
    public: set[str]
    files: dict[str, SourceFile]  # scanned files by path


def _unreadable(path: str, exc: OSError) -> CheckError:
    return CheckError("unreadable", f"cannot read {path}: {exc.strerror or exc}")


def _walk(root: str, rel_dir: str, skip_modules: bool) -> list[str]:
    top = os.path.join(root, rel_dir)

    def stop(exc: OSError) -> None:
        # os.walk would leave out a directory it cannot list: no report is better than a short one.
        raise _unreadable(exc.filename or top, exc)

    found: list[str] = []
    for base, dirs, names in os.walk(top, onerror=stop):
        if skip_modules:
            dirs[:] = [d for d in dirs if d != "node_modules"]
        for name in names:
            full = os.path.join(base, name)
            found.append(os.path.relpath(full, root).replace(os.sep, "/"))
    return sorted(found)


def _read(root: str, rel: str) -> str:
    full = os.path.join(root, rel)
    try:
        with open(full, "rb") as fh:
            text = fh.read().decode("utf-8", errors="replace")
        # Carriage return + line feed reads as line feed; line numbers stay the same.
        return text.replace("\r\n", "\n")
    except OSError as exc:  # a link to nothing, no permission, ...
        raise _unreadable(full, exc)


LINK_RE = re.compile(r"""href *(?:[=:] *(?:"([^"]*)"|'([^']*)')|= *(\{))""")
# `id` must be a whole attribute name: not the tail of data-testid, valid, grid, xml:id, ...
ID_RES = (re.compile(r'(?<![\w:.-])id="([^"]*)"'), re.compile(r"(?<![\w:.-])id='([^']*)'"))


def link_kind(text: str) -> str:
    if text.startswith(EXTERNAL_PREFIXES):
        return "external"
    if text.startswith("#"):
        return "fragment"
    if text.startswith("/"):
        return "internal"
    return "relative"


def find_links(text: str) -> list[Link]:
    starts = [m.start() + 1 for m in re.finditer("\n", text)]
    links = []
    for m in LINK_RE.finditer(text):
        line = bisect.bisect_right(starts, m.start()) + 1
        if m.group(3):
            links.append(Link(line, "", "dynamic"))
            continue
        value = m.group(1) if m.group(1) is not None else m.group(2)
        links.append(Link(line, value, link_kind(value)))
    return links


def find_ids(text: str) -> set[str]:
    return {m.group(1) for rx in ID_RES for m in rx.finditer(text)}


def line_at(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _string_end(text: str, i: int) -> int:
    """Index after the string that the quote at text[i] opens inside braces.

    A backslash keeps the next character from ending the string. A quote that is
    never closed (before the line ends for " and ', before the text ends for `) is
    not a string: i + 1 is returned and the quote counts as plain text, so an
    apostrophe in text inside braces hides nothing after it.
    """
    quote, j = text[i], i + 1
    while j < len(text):
        c = text[j]
        if c == "\\":
            j += 2
        elif c == quote:
            return j + 1
        elif c == "\n" and quote != "`":
            break
        else:
            j += 1
    return i + 1


def brace_end(text: str, i: int) -> int:
    """Index after the '}' matching the '{' at text[i] (or the end of text).

    Braces nest. Inside a string they, '>' and the other quotes are plain text.
    The one scanner for a braced value: tag_end and _read_value both use it.
    """
    depth, j = 0, i
    while j < len(text):
        c = text[j]
        if c in "\"'`":
            j = _string_end(text, j)
            continue
        depth += (c == "{") - (c == "}")
        j += 1
        if depth == 0:
            break
    return j


def tag_end(text: str, i: int) -> int:
    """Index of the '>' ending the tag, outside quotes and braces (or the end of text)."""
    quote = ""
    while i < len(text):
        c = text[i]
        if quote:
            if c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c == "{":
            i = brace_end(text, i)
            continue
        elif c == ">":
            return i
        i += 1
    return len(text)


def _read_value(s: str, i: int) -> tuple[str, str, int]:
    if i < len(s) and s[i] in "\"'":
        end = s.find(s[i], i + 1)
        end = len(s) if end < 0 else end
        return "fixed", s[i + 1:end], end + 1
    if i < len(s) and s[i] == "{":
        return "dynamic", "", brace_end(s, i)
    j = i
    while j < len(s) and not s[j].isspace():
        j += 1
    return "fixed", s[i:j], j


def parse_attrs(body: str) -> list[tuple[str, str, str]]:
    attrs: list[tuple[str, str, str]] = []
    i = 0
    while i < len(body):
        if body[i].isspace() or body[i] == "/":
            i += 1
            continue
        if body[i] in "\"'{":
            i = _read_value(body, i)[2]
            continue
        j = i
        while j < len(body) and not body[j].isspace() and body[j] not in "=/":
            j += 1
        name = body[i:j]
        # Any white space (tabs and line breaks too) may stand around the '='.
        while j < len(body) and body[j].isspace():
            j += 1
        if j < len(body) and body[j] == "=":
            j += 1
            while j < len(body) and body[j].isspace():
                j += 1
            kind, value, j = _read_value(body, j)
            attrs.append((name, kind, value))
        else:
            attrs.append((name, "none", ""))
        i = max(j, i + 1)
    return attrs


def find_tags(text: str, name: str, base: int = 0) -> list[Tag]:
    """Every `<name` tag (followed by white space, '>' or '/'), in order."""
    tags = []
    for m in re.finditer("<" + re.escape(name) + r"(?=[\s>/])", text):
        end = tag_end(text, m.end())
        tags.append(Tag(line_at(text, m.start()) + base,
                        parse_attrs(text[m.end():end])))
    return tags


def split_page(text: str) -> tuple[str, str, int]:
    """(frontmatter, template, lines before the template) of a page's text."""
    lines = text.split("\n")
    marks = [n for n, line in enumerate(lines) if line == "---"][:2]
    if len(marks) < 2:
        return "", text, 0
    return ("\n".join(lines[marks[0] + 1:marks[1]]),
            "\n".join(lines[marks[1] + 1:]), marks[1] + 1)


IMPORT_RE = re.compile(r"""\bimport\s+([A-Za-z_$][\w$]*)\s+from\s+(?:"([^"]*)"|'([^']*)')""")


def read_page(root: str, cfg: dict[str, Any], rel: str, text: str) -> Page:
    inner = posixpath.relpath(rel, cfg["pages"])[:-len(".astro")].split("/")
    if inner[-1] == "index":
        inner.pop()
    route = "/" + "/".join(inner) + "/" if inner else "/"
    front, template, skipped = split_page(text)
    shell_dir = posixpath.dirname(cfg["shell"])
    name, layout = None, None
    for m in IMPORT_RE.finditer(front):
        target = m.group(2) if m.group(2) is not None else m.group(3)
        joined = posixpath.normpath(posixpath.join(posixpath.dirname(rel), target))
        if (not joined.startswith("..") and posixpath.dirname(joined) == shell_dir
                and os.path.isfile(os.path.join(root, joined))):
            name, layout = m.group(1), joined
            break
    tag = None
    if name is not None:
        tags = find_tags(template, name, skipped)
        tag = tags[0] if tags else None
    return Page(rel, route, "[" in route, layout, tag)


def load_site(root: str, cfg: dict[str, Any]) -> Site:
    pages_dir = cfg["pages"]
    page_paths, endpoints = [], set()
    for rel in _walk(root, pages_dir, True):
        under = posixpath.relpath(rel, pages_dir)
        if rel.endswith(".astro"):
            page_paths.append(rel)
        elif rel.endswith((".ts", ".js")):
            endpoints.add("/" + under.rsplit(".", 1)[0])
    public = {"/" + posixpath.relpath(rel, cfg["public"]) for rel in _walk(root, cfg["public"], False)}
    names = set(page_paths) | {cfg["shell"], cfg["nav"]}
    for d in cfg["scan"]:
        names.update(p for p in _walk(root, d, True) if p.endswith(SCAN_EXTS))
    files = {}
    for rel in sorted(names):
        f = SourceFile(rel, _read(root, rel))
        f.links, f.ids = find_links(f.text), find_ids(f.text)
        files[rel] = f
    pages = [read_page(root, cfg, rel, files[rel].text) for rel in page_paths]
    return Site(root, cfg, pages, endpoints, public, files)


# ---------------------------------------------------------------- resolving links

def link_path(link: str) -> str:
    return re.split(r"[?#]", link, maxsplit=1)[0]


def strip_slash(path: str) -> str:
    return path[:-1] if path.endswith("/") else path


def resolve(site: Site, path: str) -> tuple[bool, Page | None]:
    """(resolves, the page it resolves to, if any) for an internal path."""
    want = strip_slash(path)
    segs = want.split("/")
    dynamic_hit = None
    for page in site.pages:
        route = strip_slash(page.route)
        if route == want and not page.dynamic:
            return True, page
        rsegs = route.split("/")
        if (page.dynamic and len(rsegs) == len(segs) and dynamic_hit is None
                # a [name] segment stands for one segment that is not empty
                and all(r == s or (s != "" and r.startswith("[") and r.endswith("]"))
                        for r, s in zip(rsegs, segs))):
            dynamic_hit = page
    if dynamic_hit is not None:
        return True, dynamic_hit
    known = {strip_slash(p) for p in site.endpoints | site.public}
    if want in known or any(path.startswith(p) for p in site.cfg["proxied"]):
        return True, None
    return False, None


# ---------------------------------------------------------------- checks

def fail(check: str, file: str, line: int, what: str, why: str) -> Failure:
    return {"check": check, "file": file, "line": line, "what": what, "why": why}


def check_link(site: Site) -> list[Failure]:
    out = []
    for f in site.files.values():
        for ln in f.links:
            if ln.kind == "relative":
                out.append(fail("link", f.path, ln.line, ln.text, "relative"))
            elif ln.kind == "internal" and not resolve(site, link_path(ln.text))[0]:
                out.append(fail("link", f.path, ln.line, ln.text, "no-such-path"))
    return out


def check_anchor(site: Site) -> list[Failure]:
    out = []
    shell_ids = site.files[site.cfg["shell"]].ids
    for f in site.files.values():
        for ln in f.links:
            if ln.kind == "fragment":
                frag, ids = ln.text[1:], f.ids
            elif ln.kind == "internal" and "#" in ln.text:
                frag = ln.text.split("#", 1)[1]
                ok, page = resolve(site, link_path(ln.text))
                if not ok or page is None or page.dynamic:
                    continue
                ids = site.files[page.file].ids
            else:
                continue
            if frag and frag not in ids and frag not in shell_ids:
                out.append(fail("anchor", f.path, ln.line, ln.text, "no-such-id"))
    return out


def check_shell(site: Site) -> list[Failure]:
    out = []
    for page in site.pages:
        if page.layout_path is None:
            out.append(fail("shell", page.file, 0, page.route, "no-layout"))
        elif page.layout_path != site.cfg["shell"]:
            out.append(fail("shell", page.file, 0, page.route, "other-layout"))
    return out


def check_shell_parts(site: Site) -> list[Failure]:
    text = site.files[site.cfg["shell"]].text
    return [fail("shell-parts", site.cfg["shell"], 0, name, "missing")
            for name, needle in SHELL_PARTS if needle not in text]


def check_nav(site: Site) -> list[Failure]:
    nav = {strip_slash(link_path(ln.text)) for ln in site.files[site.cfg["nav"]].links
           if ln.kind == "internal"}
    static = {p.route for p in site.pages if not p.dynamic}
    out = []
    for tool in site.cfg["tools"]:
        if tool not in static:
            out.append(fail("nav", site.cfg["nav"], 0, tool, "no-such-page"))
        elif strip_slash(tool) not in nav:
            out.append(fail("nav", site.cfg["nav"], 0, tool, "not-in-nav"))
    return out


def attr_check(site: Site, check: str, attr: str) -> list[Failure]:
    out, fixed = [], {}
    for page in site.pages:
        tag = page.layout_tag
        got = tag.get(attr) if tag else None
        if got is None or got[0] == "none":  # absent, or a bare name with no value
            out.append(fail(check, page.file, tag.line if tag else 0, page.route, "missing"))
        elif got[0] == "fixed":
            fixed.setdefault(got[1], []).append(page)
    for value, pages in fixed.items():
        if len(pages) > 1:
            out += [fail(check, p.file, p.layout_tag.line, value, "duplicate")
                    for p in pages if p.layout_tag]
    return out


def check_title(site: Site) -> list[Failure]:
    return attr_check(site, "title", "title")


def check_description(site: Site) -> list[Failure]:
    return attr_check(site, "description", "description")


STATUS_RE = re.compile(r"""data-status=(?:"([^"]*)"|'([^']*)')""")


def check_status(site: Site) -> list[Failure]:
    out = []
    by_route = {p.route: p for p in site.pages if not p.dynamic}
    for tool in site.cfg["tools"]:
        page = by_route.get(tool)
        if page is None:
            continue
        text = site.files[page.file].text
        found = list(STATUS_RE.finditer(text))
        if not found:
            out.append(fail("status", page.file, 0, tool, "missing"))
        elif len(found) > 1:
            out.append(fail("status", page.file, line_at(text, found[1].start()),
                            tool, "repeated"))
        else:
            value = found[0].group(1) if found[0].group(1) is not None else found[0].group(2)
            if value not in site.cfg["stages"]:
                out.append(fail("status", page.file, line_at(text, found[0].start()),
                                value, "unknown-stage"))
    return out


def check_outside_asset(site: Site) -> list[Failure]:
    allowed = {h.lower() for h in site.cfg["allowed_hosts"]}
    out = []
    for f in site.files.values():
        for name, attr in (("script", "src"), ("link", "href")):
            for tag in find_tags(f.text, name):
                got = tag.get(attr)
                if got is None or got[0] != "fixed" or not got[1].startswith(("http://", "https://", "//")):
                    continue
                if name == "link":
                    rel = tag.get("rel")
                    if rel is None or rel[0] != "fixed" or not any(k in rel[1] for k in ASSET_RELS):
                        continue
                host = re.split(r"[/?#]", got[1].split("//", 1)[1], maxsplit=1)[0].lower()
                if host not in allowed:
                    out.append(fail("outside-asset", f.path, tag.line, got[1], "host-not-allowed"))
    return out


CHECKS: dict[str, Callable[[Site], list[Failure]]] = {
    "link": check_link, "anchor": check_anchor, "shell": check_shell,
    "shell-parts": check_shell_parts, "nav": check_nav, "title": check_title,
    "description": check_description, "status": check_status,
    "outside-asset": check_outside_asset,
}


# ---------------------------------------------------------------- run and report

def sort_key(f: Failure) -> tuple[str, int, str, str]:
    return f["file"], f["line"], f["check"], f["what"]


def run(root: str, cfg: dict[str, Any]) -> dict[str, Any]:
    site = load_site(root, cfg)
    raw = [f for cid in WAIVABLE for f in CHECKS[cid](site)]
    waivers = {(w["check"], w["file"]): w["reason"] for w in cfg["waivers"]}
    failures = [f for f in raw if (f["check"], f["file"]) not in waivers]
    waived = [dict(f, reason=waivers[(f["check"], f["file"])])
              for f in raw if (f["check"], f["file"]) in waivers]
    used = {(f["check"], f["file"]) for f in raw}
    failures += [fail("waiver", w["file"], 0, w["check"], "matches-nothing")
                 for w in cfg["waivers"] if (w["check"], w["file"]) not in used]
    failures.sort(key=sort_key)
    waived.sort(key=sort_key)
    links = [ln for f in site.files.values() for ln in f.links]
    count = lambda kind: sum(1 for ln in links if ln.kind == kind)
    return {
        "schema": OUTPUT_SCHEMA, "site": cfg["site"], "ok": not failures,
        "counts": {"pages": len(site.pages), "scanned": len(site.files),
                   "internal": count("internal"), "external": count("external"),
                   "dynamic": count("dynamic"), "failures": len(failures),
                   "waived": len(waived)},
        "checks": [{"id": cid,
                    "failures": sum(1 for f in failures if f["check"] == cid),
                    "waived": sum(1 for f in waived if f["check"] == cid)}
                   for cid in CHECK_IDS],
        "failures": failures, "waived": waived, "limits": LIMITS,
    }


def main(argv: list[str]) -> int:
    try:
        root, config = parse_args(argv)
        if not os.path.isdir(root):
            raise CheckError("no-root", f"--root is not a directory: {root}")
        config = config if config is not None else os.path.join(root, "site-check.json")
        if not os.path.isfile(config):
            raise CheckError("no-config", f"config file does not exist: {config}")
        report = run(root, load_config(root, config))
    except CheckError as err:
        print(json.dumps({"error": err.code, "message": err.message}), file=sys.stderr)
        return 2
    sys.stdout.write(json.dumps(report, indent=1) + "\n")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
