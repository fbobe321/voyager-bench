#!/usr/bin/env bash
# OBRI Bench 003 -- fetch the DANDI:001868 ICMS recruitment dataset (sub-ICMS43 subset).
#
# DANDI:001868 (ICMS S1 chronic 2-photon + NET-probe microstimulation). License: CC-BY-4.0.
# Data is CC-BY but is NEVER committed to this repo (gitignored). OBRI fetches-not-rehosts.
# Only sub-ICMS43 is needed (~134 MB of the 7.5 GB dandiset) -- we fetch ONLY that subfolder.
#
# This uses the stable DANDI REST API (token-free public/OpenAccess) rather than the `dandi` CLI,
# because the CLI's `--path` subfolder flag was removed in recent versions (0.83+) and the plain
# `dandi download <dandiset>` pulls the whole 7.5 GB dandiset. The API path-filter avoids that.
#
# Usage:  OBRI_DATA_DIR=/your/data/dir bash benchmarks/obri-bench-003-circuit/fetch_data.sh
set -euo pipefail

DEST="${OBRI_DATA_DIR:-data/raw/dandi/001868}"
DANDISET="001868"
VERSION="${DANDI_VERSION:-draft}"
API="https://api.dandiarchive.org/api/dandisets/${DANDISET}/versions/${VERSION}/assets"

mkdir -p "$DEST/sub-ICMS43"
echo "Fetching DANDI ${DANDISET} (CC-BY) sub-ICMS43 subset -> ${DEST}/sub-ICMS43  (REST API, token-free)"

# List sub-ICMS43 assets (paginated) and download each, preserving its relative path. Pure curl+python3.
python3 - "$API" "$DEST" <<'PY'
import json, os, sys, urllib.request
api, dest = sys.argv[1], sys.argv[2]
url = api + "/?path=sub-ICMS43&page_size=100"
n = 0
while url:
    with urllib.request.urlopen(url, timeout=60) as r:
        page = json.load(r)
    for a in page.get("results", []):
        rel = a["path"]                        # e.g. sub-ICMS43/sub-ICMS43_ses-...nwb
        out = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        if os.path.exists(out) and os.path.getsize(out) == a.get("size", -1):
            print("  have", rel); n += 1; continue
        dl = api + "/" + a["asset_id"] + "/download/"
        print("  get ", rel, f'({a.get("size",0)/1e6:.1f} MB)')
        urllib.request.urlretrieve(dl, out)
        n += 1
    url = page.get("next")
print(f"downloaded/verified {n} asset(s)")
PY

echo "Done. Expect: ${DEST}/sub-ICMS43/sub-ICMS43_ses-2022-01-11_ophys.nwb (+ other sessions)."
echo "Then run with that dir:  OBRI_DATA_DIR=${DEST} .venv/bin/python -m pytest tests/test_obri_bench_003.py"
echo "Verify per-file SHA-256 against benchmarks/obri-bench-003-circuit/split.json (protocol.session_sha256)."
echo "NOTE: raw NWB must stay gitignored -- never commit it."
