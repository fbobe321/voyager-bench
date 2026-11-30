#!/usr/bin/env bash
# OBRI/Voyager Bench 001 -- fetch the Allen Cell Types single-cell ephys NWBs (30-cell frozen corpus).
#
# Source: Allen Cell Types Database (all-active single-cell electrophysiology, mouse neocortex).
#   https://celltypes.brain-map.org/  (public RMA API: api.brain-map.org)
# License: Allen Institute Terms of Use -- research / non-commercial use, ATTRIBUTION REQUIRED.
#   The raw NWB may be FETCHED from the Allen source but is reference-only: it is NOT re-hosted,
#   NOT redistributed, and NEVER committed to this repo (data/raw/ is gitignored). OBRI fetches-not-rehosts.
# DANDI-free: resolved directly against the Allen RMA API with curl + python3 stdlib (no allensdk, no pip).
# Compute: CPU-only, network-only -- no GPU needed.
#
# Two-step RMA resolution per specimen (AllenSDK-free):
#   1) model::Specimen [id$eq{SID}]                          -> ephys_result_id
#   2) model::WellKnownFile NWBDownload [attachable_id$eq..] -> download_link (/api/v2/well_known_file_download/..)
#   3) GET https://api.brain-map.org{download_link}          -> {DEST}/{SID}_ephys.nwb
#
# Usage:  OBRI_DATA_DIR=/your/data/dir bash benchmarks/obri-bench-001/fetch_data.sh
# The loader (experiments/EXP-NEURON-RECON/loader.py) reads each file at
#   ${OBRI_DATA_DIR:-<repo>/data/raw}/allen_celltypes/{specimen_id}_ephys.nwb
set -euo pipefail

DEST="${OBRI_DATA_DIR:-data/raw}/allen_celltypes"
API="https://api.brain-map.org"

# 30 FROZEN corpus specimen ids (experiments/EXP-NEURON-RECON/frozen_manifest_full.json).
SPECIMENS=(
  313862167 314642645 314822529 314831019 318808427 320207387 320654829 320668879 321906005 323535089
  324266189 324493977 327962063 333604946 341442651 382982932 396608557 471077857 471129934 471819401
  473020156 473540161 473601979 473943881 474626527 475057898 475585413 477127614 478110866 483101699
)

mkdir -p "$DEST"
echo "Fetching Allen Cell Types ephys NWBs (Allen Institute ToU, reference-only) -> ${DEST}"
echo "  ${#SPECIMENS[@]} specimen(s); resumable (skips files already present with size>0)."

for SID in "${SPECIMENS[@]}"; do
  OUT="${DEST}/${SID}_ephys.nwb"
  if [[ -s "$OUT" ]]; then
    SZ=$(python3 -c "import os,sys;print(f'{os.path.getsize(sys.argv[1])/1e6:.1f}')" "$OUT")
    echo "  have ${SID} (${SZ} MB)"
    continue
  fi
  # Two-step RMA resolve + download, pure python3 stdlib (urllib url-encodes the $ in RMA criteria).
  python3 - "$API" "$SID" "$OUT" <<'PY'
import json, os, sys, urllib.request, urllib.parse
api, sid, out = sys.argv[1], sys.argv[2], sys.argv[3]
base = api + "/api/v2/data/query.json"

def q(criteria):
    url = base + "?" + urllib.parse.urlencode({"criteria": criteria})
    with urllib.request.urlopen(url, timeout=120) as r:
        d = json.load(r)
    if not d.get("success", False) or not d.get("msg"):
        raise SystemExit(f"  FAIL {sid}: RMA query returned no rows for: {criteria}")
    return d["msg"]

# 1) specimen -> ephys_result_id
msg = q(f"model::Specimen,rma::criteria,[id$eq{sid}]")
erid = msg[0].get("ephys_result_id")
if not erid:
    raise SystemExit(f"  FAIL {sid}: no ephys_result_id on specimen")
# 2) ephys_result -> NWBDownload well-known-file download_link
wkf = q(f"model::WellKnownFile,rma::criteria,well_known_file_type[name$eq'NWBDownload'],[attachable_id$eq{erid}]")
link = wkf[0].get("download_link")
if not link:
    raise SystemExit(f"  FAIL {sid}: no download_link on NWBDownload well-known-file")
# 3) download
url = api + link
tmp = out + ".part"
print(f"  get  {sid}  (ephys_result_id={erid})")
urllib.request.urlretrieve(url, tmp)
os.replace(tmp, out)
print(f"  done {sid}  ({os.path.getsize(out)/1e6:.1f} MB)")
PY
done

echo "Done. Expect ${#SPECIMENS[@]} files at ${DEST}/{specimen_id}_ephys.nwb"
echo "Attribution (REQUIRED, Allen Institute ToU): Allen Institute for Brain Science (2015)."
echo "  Allen Cell Types Database -- cell electrophysiology. https://celltypes.brain-map.org/"
echo "NOTE: raw NWB is reference-only -- it must stay gitignored and NEVER be committed or re-hosted."
echo "Then score with that dir (pinned CPU-only NEURON venv):"
echo "  OBRI_DATA_DIR=\"${OBRI_DATA_DIR:-data/raw}\" experiments/EXP-MAMM-NEURON01/external/venv/bin/python benchmarks/obri-bench-001/evaluate.py --self-test"
