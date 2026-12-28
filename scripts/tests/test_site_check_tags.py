"""Review 42 regressions for source tags and line endings."""

import json

from test_site_check_cli import HOME, IMPORT, META, STATUS, TOOL, SiteCase, finding


class Tags(SiteCase):
    def test_expression_strings_cannot_hide_script_sources(self):
        # Finding 3, ruling 23. Only the real tag boundary excludes src.
        # Exercise each delimiter with an escaped quote and an unmatched brace.
        for quote in ['"', "'", "`"]:
            with self.subTest(quote=quote):
                others = ''.join(q for q in ['"', "'", "`"] if q != quote)
                literal = quote + others + "\\" + quote + "{>" + quote
                self.write(HOME, IMPORT + f"""<Box {META}>
<script data-x={{{literal}}} src="https://h/a.js"></script>
<script data-x={{{literal}}}>const src="//ignored"</script>
</Box>""")
                self.report(finding("outside-asset", HOME, 5, "https://h/a.js",
                                    "host-not-allowed"))

    def test_expression_close_brace_does_not_end_layout_value(self):
        # Finding 3, ruling 23. The comparison follows a nested object.
        # The quoted closing brace cannot expose its > as the tag end.
        self.write(HOME, IMPORT + """<Box label={({text: "}"}).text.length > 0}
 note={'>'} title="Home" description="Welcome"/>""")
        self.report()

    def test_multiline_asset_assignments_keep_tag_lines(self):
        # Finding 4, ruling 24. Keep href literal under ruling 7.
        self.write("data/head.jsx", """<script src=
"https://h/a.js"></script>
<script src
 =
 '//h/b.js'></script>
<link rel\t=
 "stylesheet" href="//h/c.css"/>""")
        self.report(
            *(finding("outside-asset", "data/head.jsx", line, url, "host-not-allowed")
              for line, url in [(1, "https://h/a.js"), (3, "//h/b.js"), (6, "//h/c.css")]),
            scanned=5, external=1,
        )

    def test_multiline_metadata_still_duplicates_fixed_values(self):
        # Finding 4, ruling 24. Presence alone would miss a lost fixed value.
        self.write(HOME, IMPORT + '<Box title =\t"X" description\n=\n"Try X"/>')
        self.report(
            finding("description", HOME, 4, "Try X", "duplicate"),
            finding("title", HOME, 4, "X", "duplicate"),
            finding("description", TOOL, 4, "Try X", "duplicate"),
            finding("title", TOOL, 4, "X", "duplicate"),
        )

    def test_crlf_preserves_report_and_line_numbers(self):
        # Finding 5, ruling 25. Both sites must recognize the import, id,
        # and multiline title. Only the final fragment lacks a target.
        self.write(HOME, IMPORT + """<Box title="Two
lines" description="Welcome">
<p id="here"/>
<a href="#here"/>
<a href="#gone"/>
</Box>
""")
        self.write(TOOL, IMPORT + '<Box title="Two\nlines" description="Try X">\n'
                   + STATUS + '\n</Box>\n')
        rows = [
            finding("title", HOME, 4, "Two\nlines", "duplicate"),
            finding("anchor", HOME, 8, "#gone", "no-such-id"),
            finding("title", TOOL, 4, "Two\nlines", "duplicate"),
        ]
        lf = self.report(*rows)
        for path in self.root.rglob("*"):
            if path.is_file():
                path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(json.loads(self.report(*rows)), json.loads(lf))

    def test_bare_metadata_is_missing_on_each_page(self):
        # Finding 8, ruling 28. Two bare attributes of the same name
        # cannot supply a shared fixed value or swallow the next attribute.
        for field, other in [("title", "description"), ("description", "title")]:
            with self.subTest(field=field):
                self.write(HOME, IMPORT + f'<Box {field} {other}="Home"/>')
                self.write(TOOL, IMPORT + f'<Box {other}="Tool"\n {field}>'
                           + STATUS + '</Box>')
                self.report(
                    finding(field, HOME, 4, "/", "missing"),
                    finding(field, TOOL, 4, "/x/", "missing"),
                )
