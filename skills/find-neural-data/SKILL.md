---
name: find-neural-data
description: >-
  Search OBRI's committed neural-dataset catalog (DANDI, Allen, MICrONS, Zenodo, ...) by
  keyword and get, per dataset, its modality, species, license, and DERIVED
  redistribution rights, offline. Use when you need to find a neuroscience dataset for a
  given species/modality and must know whether you may REDISTRIBUTE it (not merely access
  it) before using or sharing it.
---

# find-neural-data

## Purpose
Find datasets in OBRI's acquisition catalog and get rights-aware metadata. Crucially,
"publicly accessible" is **not** treated as "redistributable": redistribution status is
DERIVED from the license/terms via the federated manifest adapter (`redistribution-permitted`
/ `rights-unclear` / `redistribution-restricted`), so an agent cannot assume it may re-host
a dataset just because it can download it.

## Inputs
- Positional search terms (ALL must match), e.g. `calcium c elegans`.
- `--inspect <dataset_id>` (optional): adapt one dataset to the manifest schema and
  validate it, showing the full normalized record.
- `--json` (optional).

## Outputs
- Per matching dataset: `id`, `name`, `recording_modality`, `species`, `license` +
  `license_name`, `redistribution_status` + rationale, `availability`, `repo_url`,
  `primary_pub_doi`.
- `--inspect`: the adapted manifest record + `schema_valid` + any schema errors.
- `evidence_status`: `ok` | `insufficient` | `not_found`.

## Required tools
- Python 3.10+, `jsonschema` (already a project dep). No network.
- Reuses `scripts/obri_cli.py` → `data-manifests/schema/adapters.py` + the catalog JSON.

## Data dependencies
- `experiments/data_acquisition/datasets_to_register.json` (committed catalog).
- `data-manifests/schema/dataset_manifest.schema.json` (for `--inspect` validation).

## Compute
- Milliseconds; CPU-only.

## Permissions
- Read-only. No downloads are performed — this searches METADATA only. No credentials.

## Failure conditions
- No dataset matches → exit 1, `evidence_status="insufficient"`, nothing invented.
- `--inspect` with an unknown id → `not_found` plus the list of available ids.

## Example usage
```bash
python skills/find-neural-data/run.py "calcium c elegans"
python skills/find-neural-data/run.py "synaptic physiology"
python skills/find-neural-data/run.py --inspect DANDI:000981 --json
```

## Scientific limitations
- The catalog is OBRI's acquisition ledger, not an exhaustive index of neuroscience
  data. Fields such as `availability` describe OBRI's local verification state, not the
  upstream archive's guarantees.
- Redistribution status is a best-effort derivation from license text; for `rights-unclear`
  datasets you MUST check the upstream terms before redistributing. Access ≠ rights.
