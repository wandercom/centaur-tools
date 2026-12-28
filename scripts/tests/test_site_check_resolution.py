"""Review 42 regressions for false link matches and suppressed findings."""

from test_site_check_cli import HOME, IMPORT, META, NAV, SiteCase, finding, waiver


class Resolution(SiteCase):
    def test_id_requires_a_whole_name(self):
        # Finding 6, ruling 26. Suffixes cannot satisfy fragments. Start
        # of file, space, tab and newline all introduce genuine targets.
        file = "data/anchors.jsx"
        self.write(file, """id="first" id='space'\tid="tab"
id="next"
data-testid="section" valid="a" grid='b' 1id="c" _id="d" x:id="e" x.id="f"
href="#first" href="#space" href="#tab" href="#next"
href="#section" href="#a" href="#b" href="#c" href="#d" href="#e" href="#f"
""")
        self.report(
            *(finding("anchor", file, 5, "#" + target, "no-such-id")
              for target in ["a", "b", "c", "d", "e", "f", "section"]),
            scanned=5,
        )

    def test_dynamic_segment_requires_text_unless_proxied(self):
        # Finding 7, ruling 27. One character suffices. An empty segment
        # cannot match, but does not veto an independent proxy match.
        self.write("routes/t/[slug]/edit.astro",
                   "---\nimport Box from '../../../views/Frame.astro'\n---\n"
                   '<Box title="Edit" description="Editor"/>')
        self.write(HOME, IMPORT + f'<Box {META}>\n'
                   'href="/t//edit" href="/t/x/edit"\n</Box>')
        # Both links plus the original nav entry.
        self.report(finding("link", HOME, 5, "/t//edit", "no-such-path"),
                    pages=3, scanned=5, internal=3)
        self.configure(proxied=["/t/"])
        self.report(pages=3, scanned=5, internal=3)

    def test_empty_prefix_cannot_admit_every_path(self):
        # Finding 9, ruling 29. Even one empty entry invalidates the list.
        self.write(NAV, "href:'/x/' href:'/lost'")
        self.configure(proxied=["/api/", ""])
        self.error("bad-config", "--root", self.root)
        self.configure(proxied=[])
        self.report(finding("link", NAV, 1, "/lost", "no-such-path"), internal=2)

    def test_waiver_requires_text_and_preserves_spacing(self):
        # Finding 10, ruling 30. A matching waiver needs justification,
        # and validation must leave the submitted reason intact.
        self.write(NAV, "href:'/x/' href:'old'")
        for reason in ["   ", "\t\n", " \t\n "]:
            with self.subTest(reason=reason):
                self.configure(waivers=[waiver(reason=reason)])
                self.error("bad-config", "--root", self.root)
        reason = " \tMigration in progress\n "
        self.configure(waivers=[waiver(reason=reason)])
        moved = finding("link", NAV, 1, "old", "relative")
        self.report(waived=[moved | {"reason": reason}])
