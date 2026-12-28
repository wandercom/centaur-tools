"""Site-check table examples. Each report includes all expected findings."""

from test_site_check_cli import (
    FRAME, HOME, IMPORT, META, NAV, SHELL, STATUS, TOOL, SiteCase, finding, waiver,
)


class Links(SiteCase):
    def test_scan_union_extensions_and_node_modules(self):
        # What is read: overlapping roots must not multiply files or links.
        self.configure(scan=["data", "data/sub", "routes", "views"])
        for ext in ["astro", "tsx", "jsx", "ts", "js"]:
            self.write("data/sub/item." + ext, 'href="/"')
        self.write("data/sub/item.css", 'href="bad"')
        self.write("data/node_modules/bad.ts", 'href="bad"')
        self.write("routes/node_modules/bad.astro", 'href="bad"')
        self.write("elsewhere/file.ts", 'href="bad"')
        self.report(scanned=9, internal=6)

    def test_link_kinds_and_literal_occurrences(self):
        # Ruling 7: repeated, empty and case-mismatched relative links all fail.
        self.write(HOME, """---
import Box from '../views/Frame.astro'
const data = {href  :  '/x', href:'/bad', href: {a: 1}}
---
<Box title="Home" description="Welcome">
href="http://a" href='https://b' href="//c" href="mailto:d" href="tel:e"
href={target} href="#" HREF="ignored" href="" href="HTTPS://f"
prefixhref = 'next' href="next"
</Box>""")
        self.report(
            finding("link", HOME, 3, "/bad", "no-such-path"),
            finding("link", HOME, 7, "", "relative"),
            finding("link", HOME, 7, "HTTPS://f", "relative"),
            finding("link", HOME, 8, "next", "relative"),
            finding("link", HOME, 8, "next", "relative"),
            internal=3, external=5, dynamic=2,
        )

    def test_routes_endpoints_public_and_proxy_boundaries(self):
        # Rulings 8–9: dynamic consumes exactly one segment. Non-page
        # destinations and unresolved paths never require an anchor.
        for path, name in [("a/index", "A"), ("t/[slug]/edit", "Edit")]:
            depth = "../" * (path.count("/") + 1)
            self.write(f"routes/{path}.astro",
                       f"---\nimport L from '{depth}views/Frame.astro'\n---\n"
                       f"<L title='{name}' description='{name}'/>")
        self.write("routes/llms.txt.ts", "")
        self.write("routes/feed.js", "")
        self.write("data/links.js", """href="/" href="/a" href="/x/?v=1"
href="/t/one/edit#skip" href="/t/edit" href="/t/one/two/edit"
href="/llms.txt/#skip" href="/feed?v=2#skip" href="/llms.txt.ts"
href="/img/logo.svg/#skip" href="/logo.svg"
href="/api/sub#skip" href="/api" href="/apiary"
href="/a/index" href="/x.astro"
""")
        file = "data/links.js"
        self.report(
            *(finding("link", file, line, path, "no-such-path") for line, path in [
                (2, "/t/edit"), (2, "/t/one/two/edit"), (3, "/llms.txt.ts"),
                (4, "/logo.svg"), (5, "/api"), (5, "/apiary"),
                (6, "/a/index"), (6, "/x.astro"),
            ]),
            pages=4, scanned=7, internal=17,
        )

    def test_fragment_scope_and_static_precedence(self):
        self.write("routes/[name].astro", IMPORT + "<Box title='N' description='N'/>")
        self.write(TOOL, IMPORT + "<Box title='X' description='Try X'>"
                   + STATUS + "<h2 id='target'>Details</h2></Box>")
        self.write(HOME, IMPORT + f"""<Box {META}>
<h1 id='local'>Home</h1>
href="#local" href="#main" href="#" href="#Local"
href="/#local" href="/x#main" href="/x#" href="/x#local" href="/x#target"
href="/?a=1#local" href="/#local#more" href="/other#absent"
</Box>""")
        self.report(
            finding("anchor", HOME, 6, "#Local", "no-such-id"),
            finding("anchor", HOME, 7, "/x#local", "no-such-id"),
            finding("anchor", HOME, 8, "/#local#more", "no-such-id"),
            pages=3, scanned=5, internal=9,
        )


class Layout(SiteCase):
    def test_first_eligible_default_import_decides_shell(self):
        self.write("views/Old.astro", "")
        self.write("data/Widget.astro", "<span/>")
        self.write(HOME, """---
import Widget from '../data/Widget.astro'
import Missing from '../views/Absent.astro'
import {Frame} from '../views/Frame.astro'
import Old from "../views/Old.astro"
import Box from '../views/Frame.astro'
---
<Old title="Home" description="Welcome"/>""")
        self.report(finding("shell", HOME, 0, "/", "other-layout"), scanned=5)

    def test_no_frontmatter_means_no_layout_or_metadata(self):
        self.write(HOME, "---\nimport Box from '../views/Frame.astro'\n"
                   + f"--- extra\n<Box {META}/>")
        self.report(
            finding("description", HOME, 0, "/", "missing"),
            finding("shell", HOME, 0, "/", "no-layout"),
            finding("title", HOME, 0, "/", "missing"),
        )

    def test_import_without_matching_template_tag(self):
        self.write(HOME, IMPORT.replace("';", f"';\nconst tag = <Box {META}/>;")
                   + f"<Boxed {META}/>")
        self.report(
            finding("description", HOME, 0, "/", "missing"),
            finding("title", HOME, 0, "/", "missing"),
        )

    def test_only_first_tag_and_actual_attributes_supply_metadata(self):
        self.write(HOME, IMPORT + f"""<Box
  label='title="fake" > description="fake"'
  other={{{{title: value, description: value}}}} />
<Box {META}/>""")
        self.report(
            finding("description", HOME, 4, "/", "missing"),
            finding("title", HOME, 4, "/", "missing"),
        )

    def test_duplicate_fixed_values_mark_every_participant(self):
        self.write(HOME, IMPORT + '<Box\n title="X" description="Try X"/>')
        self.report(
            finding("description", HOME, 4, "Try X", "duplicate"),
            finding("title", HOME, 4, "X", "duplicate"),
            finding("description", TOOL, 4, "Try X", "duplicate"),
            finding("title", TOOL, 4, "X", "duplicate"),
        )

    def test_identical_runtime_values_are_present_and_never_duplicate(self):
        # Ruling 12: neither the arrow nor a quoted > closes the layout tag.
        tag = """<Box label="a > b" items={xs.map(x => ({x}))}
 shown={xs.filter(x => ({a: {b: 1}}).a.b > 0)}
 title={`${category} — Forum`} description={summary}>"""
        self.write(HOME, IMPORT + tag + "</Box>")
        self.write(TOOL, IMPORT + tag + STATUS + "</Box>")
        self.report()

    def test_each_required_shell_part(self):
        for part in ["header", "nav", "main", "footer", "title", "description"]:
            with self.subTest(part=part):
                token = 'name="description"' if part == "description" else "<" + part
                self.write(SHELL, FRAME.replace(token, "absent"))
                self.report(finding("shell-parts", SHELL, 0, part, "missing"))


class Tools(SiteCase):
    def test_dynamic_match_is_not_a_tool_page(self):
        self.write("routes/[name].astro", IMPORT + "<Box title='N' description='N'/>")
        self.configure(tools=["/x/", "/y/", "/z/"])
        self.write(NAV, "export const items = [{href:'/x?tab=1'}, {href:'/y/'}];")
        self.report(
            finding("nav", NAV, 0, "/y/", "no-such-page"),
            finding("nav", NAV, 0, "/z/", "no-such-page"),
            pages=3, scanned=5, internal=2,
        )

    def test_nav_must_link_existing_tool_itself(self):
        self.write(NAV, "export const items = [{href:'/'}];")
        self.write("data/other.ts", "const item = {href:'/x/'}")
        self.report(finding("nav", NAV, 0, "/x/", "not-in-nav"),
                    scanned=5, internal=2)

    def test_status_cardinality_precedes_stage_validation(self):
        # Ruling 13: only fixed occurrences count, repeated points to second.
        for body, line, what, why in [
            ("<p data-status={stage}/>", 0, "/x/", "missing"),
            ("<p data-status='Ready'/>", 5, "Ready", "unknown-stage"),
            ("<p data-status='bad'/>\n\n" + STATUS + "\n" + STATUS, 7, "/x/", "repeated"),
        ]:
            with self.subTest(why=why):
                self.write(TOOL, IMPORT + "<Box title='X' description='Try X'>\n"
                           + body + "\n</Box>")
                self.report(finding("status", TOOL, line, what, why))


class AssetsAndWaivers(SiteCase):
    def test_fixed_external_assets_and_exact_host_exceptions(self):
        # Ruling 15: rel uses substring matching, src never adds a link.
        file = "data/head.jsx"
        self.write(file, """<script run={xs.map(x => x)}
 src="https://CDN.test/app.js"></script>
<link href='//cdn.test?x' rel='preconnect'/>
<link rel="shortcut icon" href="http://cdn.test#i"/>
<link rel="stylesheet" href="//cdn.test.extra"/>
<link rel="dns-prefetch" href="//other"/>
<link rel="modulepreload" href="//other/m"/>
<link rel="preload-more" href="//other/p"/>
<link rel="canonical" href="//other/c"/>
<linked rel="icon" href="//other/i"/>
<scripted src="//other/s"/>
<script label='src="//other/s"' src="/local.js"/>
<link rel="icon" href={icon}/>
""")
        rows = [finding("outside-asset", file, line, url, "host-not-allowed")
                for line, url in [(1, "https://CDN.test/app.js"), (3, "//cdn.test?x"),
                                  (4, "http://cdn.test#i"), (5, "//cdn.test.extra"),
                                  (6, "//other"), (7, "//other/m"), (8, "//other/p")]]
        self.report(*rows, scanned=5, external=8, dynamic=2)
        self.configure(allowed_hosts=["cdn.test"])
        self.report(*rows[3:], scanned=5, external=8, dynamic=2)

    def test_waivers_partition_and_sort_by_file_numeric_line_check_then_text(self):
        self.write(NAV, "href:'/x/'\nhref:'z' href:'A' href:'#bad'" +
                   "\n" * 8 + "href:'/lost'")
        self.write(HOME, IMPORT + f"<Box {META}>href='z'</Box>")
        moved = [
            finding("link", NAV, 2, "A", "relative"),
            finding("link", NAV, 2, "z", "relative"),
            finding("link", NAV, 10, "/lost", "no-such-path"),
        ]
        anchor = finding("anchor", NAV, 2, "#bad", "no-such-id")
        local = finding("link", HOME, 4, "z", "relative")
        self.report(anchor, *moved, local, internal=2)

        self.configure(waivers=[waiver(), waiver("title", HOME)])
        waived = [row | {"reason": "Pending migration"} for row in moved]
        self.report(anchor, finding("waiver", HOME, 0, "title", "matches-nothing"),
                    local, waived=waived, internal=2)

        self.configure(waivers=[waiver(file=HOME, reason="Local"), waiver(),
                                waiver("anchor", reason="Fragment")])
        self.report(waived=[anchor | {"reason": "Fragment"}, *waived,
                            local | {"reason": "Local"}], internal=2)
