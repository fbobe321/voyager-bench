#!/usr/bin/env bash
# OBRI Bench 002 -- fetch the DANDI:001676 head-direction-stability dataset.
#
# DANDI:001676 (version 0.251205.2137). License: CC-BY-4.0 (attribution).
# Data is CC-BY but is NEVER committed to this repo (gitignored). OBRI fetches-not-rehosts.
# A representative longitudinal subject (e.g. sub-A0642 / sub-A0668 / sub-A0662) is enough to
# reproduce the within-dataset reference gates; the full dandiset is ~50.9 GB (not required).
#
# Usage:  bash benchmarks/obri-bench-002-sameneuron/fetch_data.sh [SUBJECT]   # default sub-A0668
set -euo pipefail

DEST="${OBRI_DATA_DIR:-data/raw/dandi/001676}"
SUBJECT="${1:-sub-A0668}"
DANDISET="001676"
VERSION="0.251205.2137"

mkdir -p "$DEST"
echo "Fetching DANDI ${DANDISET} (${VERSION}, CC-BY) subject ${SUBJECT} -> ${DEST}"
echo "Requires the 'dandi' CLI (pip install dandi). Token-free public access."

# Download only the requested subject's NWBs (avoid the full ~50.9 GB dandiset).
dandi download -o "$DEST" --existing refresh \
  "https://dandiarchive.org/dandiset/${DANDISET}/${VERSION}" \
  --path "${SUBJECT}" 2>/dev/null || \
  dandi download -o "$DEST" "https://dandiarchive.org/dandiset/${DANDISET}/${VERSION}"

echo "Done. Expect: ${DEST}/${SUBJECT}_ses-*_behavior+ophys.nwb"
echo "NOTE: raw NWB must stay gitignored -- never commit it."
