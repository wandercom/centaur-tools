"""Review 42 regressions for incomplete scans and ambiguous invocations."""

import json
import stat

from test_site_check_cli import SiteCase, waiver


class IncompleteScan(SiteCase):
    # Findings 1–2, ruling 22. A partial report or traceback loses the
    # distinction between a site violation and a scan that could not finish.
    def assert_unreadable(self, name):
        result = self.run_cli("--root", self.root)
        self.assertEqual(result.returncode, 2, (result.stdout, result.stderr))
        self.assertEqual(result.stdout, b"")
        body = json.loads(result.stderr)
        self.assertEqual(set(body), {"error", "message"})
        self.assertEqual(body["error"], "unreadable")
        self.nonempty(body["message"])
        self.assertIn(name, body["message"])

    def deny_read(self, name):
        path = self.root / name
        mode = path.stat().st_mode
        self.addCleanup(path.chmod, stat.S_IMODE(mode))
        path.chmod(0)
        try:
            if stat.S_ISDIR(mode):
                list(path.iterdir())
            else:
                path.read_bytes()
        except PermissionError:
            return
        self.skipTest(f"Process can still list or read {name} with mode 000")

    def test_unlistable_directory_cannot_hide_bad_page(self):
        self.write("routes/hidden/bad.astro", 'href="/lost"')
        self.deny_read("routes/hidden")
        self.assert_unreadable("routes/hidden")

    def test_unlistable_scan_directory_cannot_hide_bad_link(self):
        self.write("data/hidden/bad.js", 'href="/lost"')
        self.deny_read("data/hidden")
        self.assert_unreadable("data/hidden")

    def test_unlistable_public_directory_cannot_hide_asset(self):
        self.write("static/hidden/icon.svg", "<svg/>")
        self.write("data/icon.ts", 'href="/hidden/icon.svg"')
        self.deny_read("static/hidden")
        self.assert_unreadable("static/hidden")

    def test_unopenable_source_cannot_hide_bad_link(self):
        name = "data/blocked.ts"
        self.write(name, 'href="/lost"')
        self.deny_read(name)
        self.assert_unreadable(name)

    def test_dangling_page_and_scanned_file(self):
        for name in ("routes/gone.astro", "data/gone.js"):
            with self.subTest(name=name):
                path = self.root / name
                path.symlink_to("absent")
                try:
                    self.assert_unreadable(name)
                finally:
                    path.unlink()

    def test_dangling_config_file_precedes_scan_error(self):
        name = "data/gone.ts"
        (self.root / name).symlink_to("absent")
        for change in [dict(nav=name), dict(shell=name), dict(waivers=[waiver(file=name)])]:
            with self.subTest(change=change):
                self.configure(**change)
                self.error("bad-config", "--root", self.root)

    def test_skipped_dependencies_need_no_reads(self):
        self.write("data/node_modules/pkg/bad.js", 'href="/lost"')
        self.deny_read("data/node_modules/pkg")
        self.report()


class Arguments(SiteCase):
    # Finding 11, ruling 31. Neither consuming another flag as a path
    # nor silently choosing one of two values may reach the filesystem.
    def test_option_in_value_position(self):
        for args in [("--root", "--config"),
                     ("--root", "--config", "absent"),
                     ("--config", "--root", self.root),
                     ("--root", self.root, "--config", "--root")]:
            with self.subTest(args=args):
                self.error("usage", *args)

    def test_repeated_options_even_with_valid_values(self):
        config = self.root / "site-check.json"
        for args in [("--root", "absent", "--root", self.root),
                     ("--root", self.root, "--root", self.root),
                     ("--root", self.root, "--config", config, "--config", config)]:
            with self.subTest(args=args):
                self.error("usage", *args)
