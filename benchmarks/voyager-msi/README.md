# Voyager MSI benchmark (`VOYAGER-MSI-001`)

**Minimum Sufficient Information to reconstruct measured synaptic efficacy** (held Allen SynPhys).
Build-ready, internal; **promotion to frozen / public is OWNER-GATED.** No data is committed.

This directory turns the **reviewed** `EXP-MSI-SYNPHYS` body (and its `-COMPETE` / `-SELECT-RESOLVE`
follow-ups) into a standing benchmark others can submit to. It makes **no new scientific claim** and preserves
the **downgraded and falsified** competitive results faithfully — honesty is a feature.

| File | What |
|---|---|
| [`BENCHMARK.md`](BENCHMARK.md) | full transparent spec: tracks A–E, frozen protocol, baselines, gaming-vector mitigations, scope |
| [`baselines.json`](baselines.json) | the reviewed reference numbers (EB fidelity; random/feasible/oracle selection; **DOWNGRADED A1 + FALSIFIED B1**; Track-C resolution) |
| [`split.json`](split.json) | the frozen protocol (content-hashed; **metadata only, NO raw data**) — generate with `make_split.py` |
| [`scorer/msi.py`](scorer/msi.py) | the frozen scorer, **vendored VERBATIM** from `experiments/EXP-MSI-SYNPHYS/msi.py` |
| [`evaluate.py`](evaluate.py) | orchestrator: leak gate + content-hash + data-presence + MSIModel scoring (Tracks A/C), reusing the frozen scorer |
| [`msi_model.py`](msi_model.py) | the `MSIModel` submission interface (+ `EBReferenceModel` example) |
| [`msi_submission.schema.json`](msi_submission.schema.json) | submission manifest schema (validated verbatim by `../toolkit/validate_submission.py`) |
| [`submission_template/`](submission_template/) | `build() -> MSIModel` template + example (the EB reference) |

## Quick start

```bash
# self-test + reviewed reference table (no data needed to SEE the baselines)
python3 benchmarks/voyager-msi/evaluate.py --self-test

# with a local Allen SynPhys cache (OBRI_DATA_DIR), reproduce the EB table live:
OBRI_DATA_DIR=<local Allen SynPhys release> python3 benchmarks/voyager-msi/evaluate.py --reference pooled
```

## Honest eval label

**OPEN-DATA REPRODUCIBILITY, not blind competitive validation.** The SynPhys DB is public, so targets are
re-derivable; scores are reproducible reference numbers. A weakly-blind secret-split track is possible but
defeatable from the public DB — a caveated secondary option, never the headline.

## Track C — negative baseline = **open challenge**

Track C (active measurement selection) is **retained** even though feasible selectors to date only **match the
subclass proxy** and never reach the oracle. A negative result **establishes the baseline + the competitor
opportunity; it does not eliminate the question.** The honest baseline is *"feasible selectors to date ≈
subclass proxy; oracle (f80 0.3) unreached"*, with an **open, falsifiable invitation** to CI-separably beat the
feasible proxy toward the oracle. The reviewed `-COMPETE` B1 (FALSIFIED: ties the proxy) and `-SELECT-RESOLVE`
(effectively closed; tiny type-structural beat, oracle unreached) are carried in full in `baselines.json`.

## Scope (binding)

Scalar first-pulse efficacy, mammalian cortex, detectable connections only (lower bound), estimation-theoretic
— a quantification of the measurement-necessity result, NOT new biology / reconstruction / identity. No
composite across tracks. Does not transfer to C. elegans.
