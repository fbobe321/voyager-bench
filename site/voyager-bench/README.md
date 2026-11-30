# Voyager Bench — static site prototype (WP-SITE)

Internal, locally previewable, GitHub-Pages-ready static website + leaderboard for
**Voyager Bench — Open Benchmarks for Neural Reconstruction**. Static HTML / CSS /
vanilla JS + version-controlled JSON records. No server, no build step to view, no
analytics, no external data calls. **Not deployed.** Trademark/naming review for
"Voyager" is **pending** (no clearance claimed).

## Pages (PRD §5)
`index.html` (home) · `challenges.html` · `leaderboard.html` · `datasets.html` ·
`submit.html` · `research.html` · `docs.html`.

## Data records drive the pages
Canonical, reviewable source of truth: `data/*.json`
(`meta`, `leaderboard`, `challenges`, `datasets`, `research`). The pages read
`data/records.js` (a committed bundle of the identical JSON) so they open from
`file://` — browsers block `fetch()` of local files on a `file://` origin. Over
http the pages also fetch the JSON directly for freshness.

Edit a record → re-bundle:
```
python3 data/gen_data.py
```
(stdlib only; not required just to view the site.)

## Preview locally
Opens directly from `file://`. To serve it the way GitHub Pages does:
```
cd site/voyager-bench
python3 -m http.server 8000
# open http://localhost:8000/
```

## Data honesty
Every leaderboard/challenge/dataset/research value is a real committed number
(flagship baselines from `benchmarks/obri-bench-001/baselines.json` and the WP-EVAL
toolkit evaluations). No demonstration scores are invented; anything not yet built
is labelled "placeholder / not yet available". Leaderboard rows carry a verification
status (default `self-reported`) and architecture class. Allen data is reference-only
(link, not mirror).

## Hosting cost
**$0** — static files on GitHub Pages. No founder-hosted services, no database, no
inbound port. Public deployment is a separate owner-gated phase (Phase 8).
