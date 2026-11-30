#!/usr/bin/env bash
# OBRI Bench 004 -- fetch the CC0 human L2/3 synaptic-weight dataset.
#
# Dryad doi:10.5061/dryad.t76hdr87b  ==  Zenodo record 10891892  (License: CC0-1.0).
# Data is CC0 (public-domain dedication) but is NEVER committed to this repo (gitignored).
# Only data.zip + README are fetched; code.zip (analysis code) is intentionally skipped.
#
# Usage:  bash benchmarks/obri-bench-004-humanweights/fetch_data.sh
set -euo pipefail

DEST="${OBRI_DATA_DIR:-$(cd "$(dirname "$0")/../.." && pwd)/data/raw/dryad_t76hdr87b}"
RECORD="10891892"
API="https://zenodo.org/api/records/${RECORD}"

mkdir -p "$DEST"
echo "Fetching Zenodo record ${RECORD} (CC0) -> ${DEST}"

# Resolve the data.zip download URL from the Zenodo record API, then fetch + extract.
URL="$(curl -fsSL "$API" \
  | python3 -c "import sys,json; r=json.load(sys.stdin); \
print(next(f['links']['self'] for f in r['files'] if f['key']=='data.zip'))")"

echo "data.zip URL: $URL"
curl -fL "$URL" -o "$DEST/data.zip"
( cd "$DEST" && unzip -o -q data.zip )

echo "Done. Expect: $DEST/data/tconnection_er.csv (+ tr, tcell_*, tcluster_*, data_matrix_*.mat)"
echo "Verify integrity against data/raw/dryad_t76hdr87b/provenance.json sha256 values if present."
echo "NOTE: raw data must stay gitignored -- never commit it."
