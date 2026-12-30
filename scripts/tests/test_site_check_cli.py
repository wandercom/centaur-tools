"""Normative CLI tests from the site-check task and its numbered rulings."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "site_check.py"
CHECKS = ("link", "anchor", "shell", "shell-parts", "nav", "title",
          "description", "status", "outside-asset", "waiver")
SHELL = "views/Frame.astro"
NAV = "data/menu.ts"
HOME = "routes/index.astro"
TOOL = "routes/x.astro"
FRAME = """<title>{title}</title>
<meta name="description" content={description}/>
<header><nav>{items.map(item => <a href={item.href}/>)}</nav></header>
<main id="main"><slot/></main>
<footer></footer>
"""
IMPORT = "---\nimport Box from '../views/Frame.astro';\n---\n"
META = 'title="Home" description="Welcome"'
STATUS = '<p data-status="ready">Ready</p>'


def finding(check, file, line, what, why):
    return dict(check=check, file=file, line=line, what=what, why=why)


def waiver(check="link", file=NAV, reason="Pending migration"):
    return dict(check=check, file=file, reason=reason)


class SiteCase(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT.is_file(), f"Missing checker script: {SCRIPT}")
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.root = self.work / "test site"
        self.config = dict(schema="site-check-config/1", site="Café", pages="routes",
                           public="static", scan=["data"], shell=SHELL, nav=NAV,
                           tools=["/x/"], stages=["ready"], proxied=["/api/"],
                           allowed_hosts=[], waivers=[])
        self.write("static/img/logo.svg", "<svg/>")
        self.write(SHELL, FRAME)
        self.write(NAV, "export const items = [{href:'/x/', label:'X'}];")
        self.write(HOME, IMPORT + f"<Box {META}/>")
        self.write(TOOL, IMPORT + "<Box title='X' description='Try X'>\n"
                   + STATUS + "\n</Box>")
        self.configure()

    def write(self, name, body):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    def configure(self, **changes):
        self.write("site-check.json", json.dumps(self.config | changes))

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", SCRIPT, *args], cwd=self.work,
            env={"HOME": str(self.work), "TMPDIR": str(self.work)},
            capture_output=True, timeout=10,
        )

    def nonempty(self, value):
        self.assertIsInstance(value, str)
        self.assertTrue(value.strip())

    def error(self, code, *args):
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, b"")
        body = json.loads(result.stderr)
        self.assertEqual(set(body), {"error", "message"})
        self.assertEqual(body["error"], code)
        self.nonempty(body["message"])

    def report(self, *failures, waived=(), pages=2, scanned=4,
               internal=1, external=0, dynamic=1, options=()):
        # Output and rulings 3–5. Expected rows are supplied in contract order.
        result = self.run_cli(*options, "--root", self.root)
        self.assertEqual(result.returncode, int(bool(failures)),
                         (result.stdout, result.stderr))
        self.assertTrue(result.stdout.endswith(b"\n"))
        self.assertFalse(result.stdout.endswith(b"\n\n"))
        body = json.loads(result.stdout)
        limits = body.pop("limits")
        self.assertIsInstance(limits, list)
        self.assertTrue(limits)
        for sentence in limits:
            self.nonempty(sentence)
        checks = [
            dict(id=name, failures=sum(f["check"] == name for f in failures),
                 waived=sum(f["check"] == name for f in waived))
            for name in CHECKS
        ]
        counts = dict(pages=pages, scanned=scanned, internal=internal,
                      external=external, dynamic=dynamic,
                      failures=len(failures), waived=len(waived))
        self.maxDiff = None
        self.assertEqual(body, {
            "schema": "site-check/1", "site": "Café", "ok": not failures,
            "counts": counts, "checks": checks,
            "failures": list(failures), "waived": list(waived),
        })
        self.assertIsInstance(body["ok"], bool)
        for row in [body["counts"], *body["checks"]]:
            for field, number in row.items():
                if field != "id":
                    self.assertIs(type(number), int)
        for item in body["failures"] + body["waived"]:
            self.assertIs(type(item["line"]), int)
        return result.stdout


class Command(SiteCase):
    def test_clean_site_is_repeatable_and_read_only(self):
        # Rulings 18–19. Include the working directory, synthetic home and temp.
        def snapshot():
            return {p: (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
                    for p in self.work.rglob("*")}

        before = snapshot()
        first = self.report()
        self.assertEqual(snapshot(), before)
        self.assertEqual(self.report(), first)
        self.assertEqual(snapshot(), before)

    def test_config_relative_to_working_directory_overrides_default(self):
        (self.root / "site-check.json").rename(self.work / "alternate.json")
        self.write("site-check.json", "invalid")
        self.report(options=("--config", "alternate.json"))

    def test_usage_precedes_filesystem_errors(self):
        for args in [(), ("--root",), ("--root", "absent", "--config"),
                     ("--root", self.root, "--unknown"), ("--config", "absent")]:
            with self.subTest(args=args):
                self.error("usage", *args)

    def test_no_root_precedes_missing_config(self):
        for root in ["absent", self.root / NAV]:
            with self.subTest(root=root):
                self.error("no-root", "--root", root, "--config", "absent")

    def test_no_config(self):
        self.error("no-config", "--root", self.root, "--config", self.work / "absent")
        (self.root / "site-check.json").unlink()
        self.error("no-config", "--root", self.root)

    def test_bad_json_or_non_object(self):
        for raw in ["{", "null", "[]", '"site"']:
            with self.subTest(raw=raw):
                self.write("site-check.json", raw)
                self.error("bad-config", "--root", self.root)

    def test_required_keys_and_types(self):
        for key, value in self.config.items():
            incomplete = self.config.copy()
            del incomplete[key]
            invalid = [incomplete, self.config | {key: 42}]
            if isinstance(value, list):
                invalid.extend(self.config | {key: x} for x in ["text", [False]])
            for config in invalid:
                with self.subTest(key=key, value=config.get(key)):
                    self.write("site-check.json", json.dumps(config))
                    self.error("bad-config", "--root", self.root)

    def test_bad_schema_and_tool_paths(self):
        for change in [dict(schema="site-check-config/2"), dict(tools=["x/"]),
                       dict(tools=["/x"])]:
            with self.subTest(change=change):
                self.configure(**change)
                self.error("bad-config", "--root", self.root)

    def test_paths_must_exist_have_right_kind_and_be_root_relative(self):
        for key in ["pages", "public", "scan", "shell", "nav", "waivers"]:
            directory = key in ("pages", "public", "scan")
            valid = "data" if directory else NAV
            for path in ["absent", NAV if directory else "data",
                         str(self.root / valid), "routes/../" + valid]:
                with self.subTest(key=key, path=path):
                    value = path
                    if key == "scan":
                        value = [path]
                    if key == "waivers":
                        value = [waiver(file=path)]
                    self.configure(**{key: value})
                    self.error("bad-config", "--root", self.root)

    def test_invalid_waivers(self):
        cases = [[waiver(check="waiver")], [waiver(check="unknown")],
                 [waiver(reason="")], [waiver(), waiver(reason="different")]]
        for key in waiver():
            missing = waiver()
            del missing[key]
            cases.extend([[missing], [waiver() | {key: 1}]])
        for entries in cases:
            with self.subTest(entries=entries):
                self.configure(waivers=entries)
                self.error("bad-config", "--root", self.root)
