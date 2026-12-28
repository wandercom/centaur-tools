# site_check.py

Checks that a site's pages follow the shared rules. It reads source files only: no
network, no writes, no subprocess, nothing built or rendered. Python 3.12, standard
library only. Every fact about a site comes from its config file.

## Run

    python3.12 scripts/site_check.py --root DIR [--config FILE]

`--root` is the site's repository. `--config` is a path, default `DIR/site-check.json`
(see the hub's `site-check.json` for every key). Each is given at most once. Stdout is
one JSON object; exit 0 when `ok`, 1 when not, 2 for an error (`{"error", "message"}` on
stderr, nothing on stdout: `usage`, `no-root`, `no-config`, `bad-config`, `unreadable`).
`unreadable` means a directory under `pages`, `public` or `scan` could not be listed, or
a page or other scanned file could not be read (no permission, a link to nothing);
`message` names the path and no report is printed, not even a partial one.

Tests: `python3.12 -B -m unittest discover -s scripts/tests -p 'test_site_check_*.py'`

## Checks

- `link`: every internal link resolves to a page, endpoint, public file or proxied prefix; no relative links.
- `anchor`: a `#id` link, or an internal link with a fragment, points at an id in the right file or the shell.
- `shell`: every page's layout import is the shell file (`other-layout`, `no-layout`); decided by the import alone.
- `shell-parts`: the shell has header, nav, main, footer, title and a description meta.
- `nav`: every tool path is a static page and is linked from the nav file.
- `title`: every page's layout tag has a `title` with a value (a bare `title` counts as missing), and no two fixed titles are equal.
- `description`: the same for `description`, which also needs a value.
- `status`: every tool page has exactly one `data-status="V"` with V in `stages`.
- `outside-asset`: no script, stylesheet, preconnect, preload, icon etc. from a host outside `allowed_hosts`.
- `waiver`: every waiver in the config matches at least one failure.

`node_modules` directories are skipped under `pages` and every `scan` directory.

## Real output

Run 1: commit `6861940` unpacked with
`git archive 6861940 | tar -x -C DIR`, checked with a config that has the hub's keys and
no waivers, kept outside DIR:

    python3.12 -B scripts/site_check.py --root DIR --config nowaiver.json

It found 27 failures, as the prototype did (`shell` 13, `status` 7, `description` 4,
`outside-asset` 3): the count does not differ. Exit code 1.

```json
{
 "schema": "site-check/1",
 "site": "centaur.tools",
 "ok": false,
 "counts": {
  "pages": 24,
  "scanned": 49,
  "internal": 82,
  "external": 52,
  "dynamic": 37,
  "failures": 27,
  "waived": 0
 },
 "checks": [
  {
   "id": "link",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "anchor",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "shell",
   "failures": 13,
   "waived": 0
  },
  {
   "id": "shell-parts",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "nav",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "title",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "description",
   "failures": 4,
   "waived": 0
  },
  {
   "id": "status",
   "failures": 7,
   "waived": 0
  },
  {
   "id": "outside-asset",
   "failures": 3,
   "waived": 0
  },
  {
   "id": "waiver",
   "failures": 0,
   "waived": 0
  }
 ],
 "failures": [
  {
   "check": "outside-asset",
   "file": "src/layouts/BaseLayout.astro",
   "line": 36,
   "what": "https://fonts.googleapis.com",
   "why": "host-not-allowed"
  },
  {
   "check": "outside-asset",
   "file": "src/layouts/BaseLayout.astro",
   "line": 37,
   "what": "https://fonts.gstatic.com",
   "why": "host-not-allowed"
  },
  {
   "check": "outside-asset",
   "file": "src/layouts/BaseLayout.astro",
   "line": 38,
   "what": "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap",
   "why": "host-not-allowed"
  },
  {
   "check": "status",
   "file": "src/pages/agora.astro",
   "line": 0,
   "what": "/agora/",
   "why": "missing"
  },
  {
   "check": "status",
   "file": "src/pages/bianor.astro",
   "line": 0,
   "what": "/bianor/",
   "why": "missing"
  },
  {
   "check": "status",
   "file": "src/pages/chiron.astro",
   "line": 0,
   "what": "/chiron/",
   "why": "missing"
  },
  {
   "check": "shell",
   "file": "src/pages/dashboard.astro",
   "line": 0,
   "what": "/dashboard/",
   "why": "other-layout"
  },
  {
   "check": "shell",
   "file": "src/pages/explore.astro",
   "line": 0,
   "what": "/explore/",
   "why": "other-layout"
  },
  {
   "check": "shell",
   "file": "src/pages/forum/[category].astro",
   "line": 0,
   "what": "/forum/[category]/",
   "why": "other-layout"
  },
  {
   "check": "description",
   "file": "src/pages/forum/[category].astro",
   "line": 40,
   "what": "/forum/[category]/",
   "why": "missing"
  },
  {
   "check": "shell",
   "file": "src/pages/forum/index.astro",
   "line": 0,
   "what": "/forum/",
   "why": "other-layout"
  },
  {
   "check": "shell",
   "file": "src/pages/forum/new.astro",
   "line": 0,
   "what": "/forum/new/",
   "why": "other-layout"
  },
  {
   "check": "description",
   "file": "src/pages/forum/new.astro",
   "line": 24,
   "what": "/forum/new/",
   "why": "missing"
  },
  {
   "check": "shell",
   "file": "src/pages/forum/thread/[id].astro",
   "line": 0,
   "what": "/forum/thread/[id]/",
   "why": "other-layout"
  },
  {
   "check": "shell",
   "file": "src/pages/governance.astro",
   "line": 0,
   "what": "/governance/",
   "why": "other-layout"
  },
  {
   "check": "status",
   "file": "src/pages/hylonome.astro",
   "line": 0,
   "what": "/hylonome/",
   "why": "missing"
  },
  {
   "check": "status",
   "file": "src/pages/nessus.astro",
   "line": 0,
   "what": "/nessus/",
   "why": "missing"
  },
  {
   "check": "status",
   "file": "src/pages/pholus.astro",
   "line": 0,
   "what": "/pholus/",
   "why": "missing"
  },
  {
   "check": "shell",
   "file": "src/pages/privacy.astro",
   "line": 0,
   "what": "/privacy/",
   "why": "other-layout"
  },
  {
   "check": "shell",
   "file": "src/pages/profile/[username].astro",
   "line": 0,
   "what": "/profile/[username]/",
   "why": "other-layout"
  },
  {
   "check": "description",
   "file": "src/pages/profile/[username].astro",
   "line": 42,
   "what": "/profile/[username]/",
   "why": "missing"
  },
  {
   "check": "shell",
   "file": "src/pages/submit.astro",
   "line": 0,
   "what": "/submit/",
   "why": "other-layout"
  },
  {
   "check": "status",
   "file": "src/pages/synedrion.astro",
   "line": 0,
   "what": "/synedrion/",
   "why": "missing"
  },
  {
   "check": "shell",
   "file": "src/pages/terms.astro",
   "line": 0,
   "what": "/terms/",
   "why": "other-layout"
  },
  {
   "check": "shell",
   "file": "src/pages/tools/[slug]/edit.astro",
   "line": 0,
   "what": "/tools/[slug]/edit/",
   "why": "other-layout"
  },
  {
   "check": "description",
   "file": "src/pages/tools/[slug]/edit.astro",
   "line": 12,
   "what": "/tools/[slug]/edit/",
   "why": "missing"
  },
  {
   "check": "shell",
   "file": "src/pages/tools/[slug]/index.astro",
   "line": 0,
   "what": "/tools/[slug]/",
   "why": "other-layout"
  }
 ],
 "waived": [],
 "limits": [
  "Sources were read and nothing was rendered: no page was built, served or opened in a browser.",
  "Links built at run time (href={...}) and external links were counted but not checked or fetched.",
  "Only the text of the files was matched; comments, strings and markup are not told apart."
 ]
}
```

Run 2: the finished tree (hub fixes 1-3, 13 `shell` waivers):

    python3.12 -B scripts/site_check.py --root .

Exit code 0.

```json
{
 "schema": "site-check/1",
 "site": "centaur.tools",
 "ok": true,
 "counts": {
  "pages": 24,
  "scanned": 49,
  "internal": 82,
  "external": 49,
  "dynamic": 37,
  "failures": 0,
  "waived": 13
 },
 "checks": [
  {
   "id": "link",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "anchor",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "shell",
   "failures": 0,
   "waived": 13
  },
  {
   "id": "shell-parts",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "nav",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "title",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "description",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "status",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "outside-asset",
   "failures": 0,
   "waived": 0
  },
  {
   "id": "waiver",
   "failures": 0,
   "waived": 0
  }
 ],
 "failures": [],
 "waived": [
  {
   "check": "shell",
   "file": "src/pages/dashboard.astro",
   "line": 0,
   "what": "/dashboard/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/explore.astro",
   "line": 0,
   "what": "/explore/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/forum/[category].astro",
   "line": 0,
   "what": "/forum/[category]/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/forum/index.astro",
   "line": 0,
   "what": "/forum/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/forum/new.astro",
   "line": 0,
   "what": "/forum/new/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/forum/thread/[id].astro",
   "line": 0,
   "what": "/forum/thread/[id]/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/governance.astro",
   "line": 0,
   "what": "/governance/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/privacy.astro",
   "line": 0,
   "what": "/privacy/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/profile/[username].astro",
   "line": 0,
   "what": "/profile/[username]/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/submit.astro",
   "line": 0,
   "what": "/submit/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/terms.astro",
   "line": 0,
   "what": "/terms/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/tools/[slug]/edit.astro",
   "line": 0,
   "what": "/tools/[slug]/edit/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  },
  {
   "check": "shell",
   "file": "src/pages/tools/[slug]/index.astro",
   "line": 0,
   "what": "/tools/[slug]/",
   "why": "other-layout",
   "reason": "registry page, not yet moved to the shared layout"
  }
 ],
 "limits": [
  "Sources were read and nothing was rendered: no page was built, served or opened in a browser.",
  "Links built at run time (href={...}) and external links were counted but not checked or fetched.",
  "Only the text of the files was matched; comments, strings and markup are not told apart."
 ]
}
```
