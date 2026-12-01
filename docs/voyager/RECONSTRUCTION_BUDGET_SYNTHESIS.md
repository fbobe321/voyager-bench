# The Reconstruction Budget — Voyager (formerly OBRI) Scientific Synthesis (Phase-10 §9)

**Internal, decision-grade. NOT for publication or outreach — publication stays owner-gated. 2026-11-30.**

Question answered: *What measurements are necessary and sufficient to reconstruct an
individual nervous system's function, and what has Voyager actually established?*

This is the Phase-10 §9 scientific synthesis. It **builds on** the pre-Phase-10 technical arc
(commit `4934d46`) and expands it with the Phase-10 large-scale functional-reconstruction results
(the IBL flagship, the published GIF/SRM competitive score, the cross-mouse individual-specificity
review, the GPU rung-3 pilot, the VB-2P drift-generality test) and a complete **six-category
epistemic tagging** of every finding (§9). A separate plain-language public summary accompanies it:
`docs/voyager/VOYAGER_FINDINGS_PLAIN_LANGUAGE.md`.

Every quantitative claim is tagged to a committed artifact: a claim ID in
`experiments/data_acquisition/claims_to_register.json`, a `RESULT.md` / `results.json`, and/or a
git commit hash. No number appears here that is not in a committed artifact. Where a positive was
downgraded or falsified under review, that is preserved, not hidden. "Confirmed",
"exploratory/flagged", "survives-downgraded", and "falsified" are kept distinct throughout.

**Scope discipline (binding, restated in §9.6):** every finding below is a limitation of the
**methods and measurements tested**, on specific datasets, NOT a universal law about what is
reconstructable in principle. In particular, "measured per-edge efficacy is the gate" is a
**method/substrate-scoped** empirical result, NOT a claim that individual-specific *function* can
never be recovered without every synaptic weight — the Phase-10 reframe (§8) makes that question
(functional reconstruction without microscopic weights) a first-class, still-open objective.

---

## 1. Thesis

**Within the scales and modalities Voyager has tested, the gate on reconstructing an
individual nervous system's function is MEASURED per-edge functional efficacy — the actual
strength/dynamics of each connection — not structural, cell-type, molecular, or morphological
priors.** A shared population-canonical wiring diagram plus a cell-type atlas sets the
*generic* dynamics of a system; it does not set the individual, prep-, or condition-specific
deviation. The lone reconstruction positive that survives a decisive confound control and
out-of-sample confirmation is at exactly the per-connection functional-measurement scale (B2,
`CLM-SYNPHYS-RECOVERY-RECON`). Every attempt to substitute a cheaper prior — connectome
topology, transcriptomic type, channel/receptor gene panels, morphology shape — for that
measurement has come back negative or type-mediated under proper controls.

This is stated as an **established-within-scope finding**, not a universal impossibility
claim. The surviving individual-specificity positives (§5) are existence-proofs that *some*
measured signals carry individual/functional structure; they live in tuning **geometry and
dynamics over time**, not in intrinsic single-cell biophysics.

**Phase-10 reframe (binding, owner directive).** The program's substrates test *microscopic*
reconstruction (recover the weights). A distinct, higher-value question is *functional*
reconstruction: can an individual's responses / internal dynamics be reconstructed from observed
population activity **without** every synaptic weight? Phase-10 opened a large-scale substrate (IBL
Brain-Wide Map, 139 mice, one task) to test exactly this. The honest Phase-10 result so far (§8):
single-trial population dynamics ARE reconstructable without weights (co-smoothing), but the
apparent "individual-specific" advantage is, under adversarial review, the **standard
single-trial-vs-PSTH co-smoothing gap** (definitionally own-animal), and condition/stimulus tuning
is **generic across mice** — so no individual fingerprint is demonstrated at acute-ephys population
scale. The genuine individual-identity signal remains the longitudinal tuning-geometry one (R2,
§5), and the strong individual-reconstruction test is **data-gated**.

---

## 2. Original questions, registry, and methodology

**Original questions (the program's spine).** (Q1) What is the minimum measurement set sufficient
to reconstruct an individual nervous system's function above a population/type baseline? (Q2) Can a
cheaper structural/type/molecular/morphological prior substitute for direct functional measurement?
(Q3) Where does individual-specific signal actually live — intrinsic biophysics, or tuning geometry
/ dynamics over time? (Q4, Phase-10) Can individual-specific *dynamics* be reconstructed from
observed activity *without* microscopic weights?

**Registry / methodology (the integrity discipline).** Results are registered as versioned claims
in `experiments/data_acquisition/claims_to_register.json` (each with statement, provenance class,
review status, scope caveats, and committed sources). Method invariants, applied throughout:
pre-registration frozen **before** scoring (verified by `git log -S` ancestry); held-out / dev-eval
disjoint splits; CI-separation as the decision bar (not point estimates); mandatory adversarial
review for any consequential positive; first-class recording of negatives and of Voyager's **own**
downgraded/falsified submissions (§7). "Reconstruction ≠ function ≠ identity ≠ consciousness ≠
whole-system" is enforced as a labelling rule, not a disclaimer.

---

## 3. The binding gap across scales

Across six+ scales/systems, the same test recurs: does a shared structural/type prior
reconstruct held-out individual/condition-specific function beyond a generic baseline, and
does it beat a shuffled-structure null? **B2 (measured per-edge efficacy) is the only positive.**

| Scale / system | Test | Verdict | Claim ID (commit) |
|---|---|---|---|
| Single neuron (timing, individual) | Own-fit model vs within-type template, held-out frozen-noise spike timing, operating-point-matched control | **NEGATIVE** — individual signal is excitability/operating-point, not reconstructable timing; raw +0.066 → matched −0.002 CI[−0.036,0.036]; all-active same collapse | `CLM-NEURON-RECON-INDIV-NEGATIVE` (control `0853a61`) |
| Synapse (per-connection STP) | Own measured Tsodyks-Markram fit vs own nearest raw measurement, withheld recovery regime | **POSITIVE (bounded, aggregate)** — dRMSE median +0.140 / mean +0.243 CI[+0.214,+0.277], 615 exps; survives Control B +0.168 CI[+0.146,+0.190] | `CLM-SYNPHYS-RECOVERY-RECON` (`c39e943`, review `78f5cf1`) |
| Small circuit (crab pyloric) | Textbook connectome vs shuffled-connectome null, held-out collective rhythm deviation | **NEGATIVE** (conclusive-within-readout) — beats condition-mean but 47% of topology shuffles tie/beat real wiring | `CLM-PYLORIC-CONNECTOME-SUFFICIENCY-NEGATIVE` (`820a445`, review `3971f34`) |
| Fly ring attractor (EPG) | FlyWire-783 EPG connectome vs degree-preserved shuffle, rich 20–47 ROI bump readout | **NEGATIVE** — real kernel ΔS CI[−0.017,+0.259] crosses 0; recovery is generic ring dynamics | `CLM-EPG-RING-CONNECTOME-NONIDENTIFIABLE-NEGATIVE` (`3d00539`) |
| C. elegans chemotaxis / connectome (prior arc) | Count-based connectome → function | **NEGATIVE** — measured functional weights missing = binding gap (summarized in memory/ORKB; worm-data-blocked) | (program prior; see §10 walls) |
| Embodied worm (closed-loop) | Connectome-driven crawling, 292k evals | **NEGATIVE** — re-derives data-limited conclusion independently (prior arc) | (program prior) |

Reduced-AdEx AND all-active multi-compartment models BOTH fail to reconstruct the *individual*
single neuron (`CLM-NEURON-RECON-INDIV-NEGATIVE`, all-active collapse +0.030 CI[−0.007,0.069]
sign-p=0.50). The richer biophysical model class DOES reconstruct the **type/model-class**
dynamics (non-Htr3a +0.152 CI[+0.061,+0.263], `CLM-NEURON-ALLACTIVE-RECON-CONFIRMED`, `9001986`,
review `fab8b80`) — but explicitly 0% individual specificity, and that model-class advantage is
protocol-specific and does NOT generalize cross-protocol (B2-GENERALIZE bound in the same claim).
So: **structure/type priors reconstruct the generic/type level; the individual and the
prep/condition deviation require measurement.**

---

## 4. The measured-modality-beyond-type sweep (molecular / morphological / cross-species)

A systematic sweep asked: does any accessible measured modality carry individual (within-type)
intrinsic-ephys structure *beyond the cell-type label*? **Conclusion: no modality beyond cell
TYPE + cell SIZE.** Morphology's one apparent win downgraded to size-mediated biophysics and
then to a definitive negative at power.

| Modality | Held-out increment beyond type | Verdict | Claim ID (commit) |
|---|---|---|---|
| Molecular (Patch-seq, 328-gene channel/receptor panel) | Δ vs t-type = **−0.077** CI[−0.101,−0.047]; within-type residual −0.037 (entirely <0) | **NEGATIVE** — entirely type-mediated | `CLM-PATCHSEQ-MOLEC-EPHYS-TYPE-MEDIATED-NEGATIVE` (`77b3292`) |
| Morphology (5 summary morphometrics) — first pass | +0.046 CI[+0.025,+0.067]; within-type +0.036 | **FLAGGED POSITIVE → review** | `CLM-MORPH-EPHYS-...` (`a9cebc4` flagged) |
| Morphology — after independent size control | Collapses to **+0.000 CI[−0.002,+0.002]** when full 3-D size subspace removed; pure-shape morphometrics ~0 | **SURVIVES-DOWNGRADED** (size-mediated, no shape channel) | `CLM-MORPH-EPHYS-BEYOND-TYPE-SIZE-MEDIATED-SURVIVES-DOWNGRADED` (`63994bb`) |
| Morphology shape — powered confirmatory retest (N=509, 667 SWC) | Δ shape-beyond-(type+size) = **+0.0020 CI[−0.0148,+0.0172]** (spans 0); realized MDE 0.016 | **DEFINITIVE NEGATIVE at power** — closes the morphology axis | `CLM-MORPH-SHAPE-BEYOND-SIZE-NEGATIVE-POWERED` (`72b7559`) |
| Cross-species size→ephys (mouse↔human) | mouse→human 0.68 of ceiling, human→mouse 0.31; neither meets 0.70 bar | **PARTIALLY-CONSERVED** (biophysics-level, asymmetric; NOT individual, NOT beyond-size) | `CLM-XSPECIES-SIZE-EPHYS-PARTIALLY-CONSERVED` (`31ff566`) |

The morphology arc is the sweep's integrity showcase: a bounded-positive was flagged, sent to
independent adversarial review (the size→input-resistance cable-theory tautology was the named
threat), downgraded to size-mediated, and then — once the remaining ~606 Allen SWC files were
in hand — definitively retired as a negative at MDE 0.016. Measured anatomy sets cell **type**
and cell **size** biophysics; it does not carry a size-independent shape→ephys channel, and it
does not reconstruct individual identity. Calcium's observation-model loss is measured separately:
~31/43/61% of spike-rate variance recovered at 40/100/250 ms (`CLM-CALCIUM-SPIKE-PROXY-LOSS-MEASURED`,
`dddb8f8`) — a measured fact, not a budget line that priors fix.

---

## 5. What DOES carry individual signal — tuning-identity (R2) + drift

Reviewed positives show individual-specific signal is real — but each is one dataset, one
region, one modality, and none is "reconstruction." The theme: individual signal lives in
**tuning geometry / dynamics over time**, not in intrinsic biophysics.

| Positive | What it establishes | Scope / honesty | Claim ID (commit) |
|---|---|---|---|
| **R2 tuning-fingerprint identity** (DANDI:001676, ADn HD cells, 1P calcium) | Head-direction tuning fingerprints are individually specific and PERSIST across sessions (~weeks); out-of-sample confirmed on a 3rd blind-selected subject sub-A0667 (3/3 cohorts clear floor at CI-lower, HD-shuffle collapses); within-dataset 5-subject replication | CONFIRMED **within dataset**; a NECESSARY CONDITION for reconstruction, **NOT** reconstruction/identity/consciousness; cross-dataset (001431) only PARTIAL/rate-carried, blanket "general" NOT supported | `CLM-INDIV-SPECIFICITY-R2-CONFIRMED` (fresh `1f97e24`, review `db5210f`) |
| **Drift-magnitude propensity** (DANDI:001431, V1 ephys) | A cell's own strictly-past tuning-drift magnitude forecasts its future-session drift beyond population average + rate + attendance | **SURVIVES-DOWNGRADED**: honest primary 2/5 animals CI-separated under continuous reliability control (~40% of raw signal is reliability nuisance); 5/5 point-positive, animal-level p≈0.02; modest, NOT general, NOT reconstruction | `CLM-DRIFT-PREDICT-V1-MAGNITUDE-POSITIVE-MODEST-SCOPED-REVIEWED` (reviewed 2026-11-29) |
| **Individual circuit-causal prediction** (DANDI:001868, S1 ICMS, sub-ICMS43) | Own measured ICMS recruitment map predicts per-cell activation of a WITHHELD current level on a probed electrode (AUC 0.79–0.92) beating generic spread, kNN, population-excitability (at/below chance), and rate-matched shuffle — CI-separated 4/4 sessions | **BOUNDED positive** — program's FIRST individual-specific held-out functional PREDICTION; does NOT generalize to unprobed electrode or across sessions (~chance); single animal; cross-animal UNTESTED; never "reconstruction"/"proved" | `CLM-INDIV-CIRCUIT-CAUSAL-BOUNDED` (`d5b3d1b`, review `fa23ec1`) |

Counter-evidence kept honest: the drift signal does **NOT** generalize to a 2nd substrate —
on DANDI:000711 (Allen Visual Behavior 2P), 0/3 subjects survive the same continuous
reliability control (`CLM-DRIFT-PREDICT-GENERALITY`), and the Phase-10 better-powered retry was
itself data-gated (§8). The single-neuron per-cell direction residual is a first-class NEGATIVE on
the HD ring (001676). Individual signal is real but narrow and geometry/dynamics-borne.

---

## 6. MSI / measurement-selection (how much, which, must be measured)

On the Allen SynPhys measured-efficacy substrate, the Minimum-Sufficient-Information work
quantifies the reconstruction budget directly.

- **EB-shrinkage baseline** (`CLM-MSI-SYNPHYS-SUFFICIENCY`, `daf2764`, SURVIVES-DOWNGRADED):
  an empirical-Bayes estimator combining a cell-type prior with a connection's OWN measured
  first-pulse efficacy reconstructs per-connection log|amplitude| far above type (combined-k1
  R²=+0.418 CI[+0.378,+0.454] vs type R²=+0.118; rising to 0.748 at k=5 toward ceiling 0.864;
  structural/distance R²~0.009). **Surviving contributions** under review: (1) the EB shrinkage
  mechanism on real data; (2) **per-edge individual-specificity** — within-type measurement↔connection
  shuffle drives the estimate BELOW the type baseline (k5 +0.748 → −0.436); (3) the
  **subset-sufficiency bound** — no feasible selector gives an oracle shortcut (feasible proxy
  f80≈0.9 ≈ random vs oracle 0.3), so reconstructing the whole efficacy map requires measuring ~all
  connections. **Demoted as near-definitional:** "combined >> type" and the MSI crossover "k*=1"
  are expected given reliability(0.96) ≫ type-predictability(≤0.17); must not be headlined.

- **Subset-sufficiency / Track-C active selection** (`CLM-MSI-SELECT-RESOLVE-TRACKC`, `85923b7`,
  supervisor-verified): **effectively CLOSED.** At full power a learned feasible selector beats
  the subclass-residual-variance proxy by only +0.0241 AUC CI[+0.0071,+0.0407] (EVAL ties:
  +0.0152 CI[−0.0185,+0.0362]); the oracle advantage is ~10× larger (+0.240) and the selector
  does not move f80 toward the oracle. The beat is **type-structural** (accessible covariates add
  nothing beyond subclass partition: Δρ +0.039 CI[−0.012,+0.090], not separated). Track-C is a
  reproducible reference with near-zero competitive headroom, NOT a live competition. The
  subset-sufficiency bound STANDS.

- **Synthetic contrast** (`CLM-MSI-SYNTHETIC-SUFFICIENCY`, `285803a`, engineering-feasibility,
  NOT biology): on a known-latent generator, the minimum sufficient set is 3–4 of 5 modality
  classes (no single class suffices; structure-alone and efficacy-alone negative but complementary
  ~0.63); cost-aware greedy selection beats random (AUC 0.71 vs 0.27). **Key contrast:** synthetic
  (known latents) → greedy selection works; SynPhys-empirical → feasible selector ≈ random.

Underpinning both: the per-connection weight is itself type-unpredictable yet reproducible.
Cell type explains only **~7%** of held-out excitatory synaptic amplitude (excitatory R²=0.071
CI[0.019,0.115]; inhibitory ~0; STP ~0), `CLM-SYNPHYS-WEIGHT-UNPREDICTABLE` (`bb3863a`) — and
the per-connection mean strength is **~96% reliable** (reliability 0.964), so ~89% of the
between-synapse variance is **reproducible biology unexplained by cell type**, not trial noise,
`CLM-SYNPHYS-RESIDUAL-REPRODUCIBLE` (`afc1854`).

---

## 7. Competitive validation (GIF/SRM published) + integrity firewall

- **Bench-001 confirmed win — NOW PUBLISHED** (`CLM-BENCH001-GIF-COMPETE`, result section in
  `EXP-BENCH001-COMPETE/RESULT.md` + `results.json`, review-confirmed):
  a GIF/SRM model scores held-out Γ **0.2703 vs 0.1832** reference on OBRI-BENCH-001 (Δ-vs-template
  +0.1529 CI[+0.0628,+0.2616], 8/9 cells; raw improvement 0.1832→0.2703 ≈ **47.5%**), scored through
  the frozen Authority scorer with the leak gate on. Independent review: **Q1 CONFIRMED**
  (leakage-free, dev/eval-clean, bit-for-bit reproduced, robust to dropping the ceiling cell and
  the top Pvalb cell). **Q2 honest scope:** the advantage is ~**45% operating-point/excitability**
  (raw +0.153 → rate-matched +0.085 CI[0.011,0.160]), the residual is Pvalb-concentrated (loses
  CI-separation when the dominant Pvalb cell is dropped, +0.073 CI[−0.006,0.155]) and confounded
  with GIF-vs-AdEx model class → **a better Γ score, NOT a proven individual-timing reconstruction.**
  **Publication status (Phase-10):** published to the external public benchmark repo
  `fbobe321/voyager-bench` (commit `3bf3b8a`, a *separate* repository — not in this tree) with the
  internal publish-tracking commit `3201a0b`; numbers match the committed artifacts and all §2
  disclosures are present; leak-scan clean. **Honest framing: this is a LEADING SUBMITTED SCORE on
  the benchmark's primary metric — NOT a public-verified leaderboard number and NOT SOTA.** The
  live-site deploy and any leaderboard launch remain owner-gated.

- **Integrity firewall — Voyager's OWN submissions downgraded/falsified under the same review**
  (`fe0affa`, `af42aae`): Voyager entered two SynPhys competitive submissions and both failed the
  adversarial review applied to any external entry.
  - `CLM-MSI-COMPETE-HETNOISE-BEATS-EB`: **DOWNGRADED** — real and leakage-clean but efficiency-only
    at k≥2 (EVAL k5 +0.755 vs +0.731, Δ+0.024); ties EB at k=1, so fails the frozen k=1-AND-k=5 win
    rule (the RESULT headline had silently relaxed it).
  - `CLM-MSI-COMPETE-FEASIBLE-SELECTOR-BEATS-RANDOM`: **FALSIFIED** — the baseline's own feasible
    subclass proxy also beats random; the learned selector ties it head-to-head (Δ+0.012 CI crosses 0).
    "First feasible selector to beat random" was a false premise; subset-sufficiency bound stands.

  The review gate's legitimate-downgrade track record is a **credibility asset**, not a liability:
  it downgraded the morphology bounded-positive and then retired it at power (§4); downgraded the
  single-neuron individual-timing positive to a scoped NEGATIVE (§3); downgraded the drift positive
  to 2/5-under-control (§5); held R2 at EXPLORATORY through four cohorts until a de-novo-frozen
  out-of-sample subject confirmed it (§5); downgraded the IBL cross-mouse "individual-specific"
  framing to the standard co-smoothing gap (§8); and demoted the MSI "combined≫type"/"k*=1"
  headlines as near-definitional (§6). Surviving first-class negatives are recorded
  (`CLM-MSI-COMPETE-EB-K1-UNBEATEN`, `CLM-MSI-COMPETE-COVPRIOR-NO-GENERALIZE`, both SURVIVE).

---

## 8. Phase-10 — large-scale functional reconstruction (IBL flagship) and the
functional-without-weights reframe

Phase-10 opened a deliberately larger, many-individual, one-shared-task functional substrate to
test the owner's central question (Q4): can individual-specific *dynamics* be reconstructed from
observed activity **without** microscopic weights?

**Flagship substrate — IBL Brain-Wide Map (DANDI:000409)** (dataset discovery `78fd240`,
`docs/voyager/PHASE10_DATASET_DISCOVERY.md`): 139 mice · 459 sessions / 699 probes · 621,733 units
(75,708 QC) · 279 brain areas · one shared visual-decision task · CC-BY-4.0, fully open (DANDI
302→S3, no token). The 49.7 TB headline is video-inflated; the ephys NWB is streamed in bounded
byte-range subsets (~0.2–0.4 GB processed/session), CPU-feasible. Competitive prior-art
(`5ee4b72`, `docs/voyager/PHASE10_COMPETITIVE_PRIORART.md`): the NLB co-smoothing SOTA band is
~0.37–0.39 co-bps (macaque reaching, ≈4 animals, near-saturated); **there is no IBL co-smoothing
leaderboard** — Voyager would set the bar, not chase one. The individual-calibrated-beats-
matched-population contrast with identity-permutation controls is **largely unoccupied at spiking
population scale** — the white space Task C targets.

**Feasibility + CPU baseline** (`15519bf`): streamability confirmed real; baseline co-smoothing
**0.170 bits/spike**; Δ(individual − population) **+0.134 (6/6 mice)**; within-condition shuffle
null −0.085; task-GLM ≈ 0 (clean functional-without-weights). **§8 feasibility = QUALIFIED GO.**

**Confound-hardening at N=26** (`da72860`, superseded/strengthened by `e7bc81d`): Δ(individual −
population) = **+0.189 CI[0.147,0.235], 26/26 mice**; all five CPU controls survive — area-matched
+0.202, yield/unit-parity +0.165, condition-matched +0.250, split-half r=0.92, shuffle null
collapses −0.146. Caveats carried: behavioral-accuracy confound r≈−0.42 (behavior-match deferred);
the linear model already sits at ~91% of its own full-rank ceiling (0.259/0.289).

**Cross-mouse (literal mismatched-individual) control → MANDATORY REVIEW →
SURVIVES-DOWNGRADED** (`CLM-IBL-CROSSMOUSE-OWNPOP-REQUIRED-SINGLETRIAL-SURVIVES-DOWNGRADED`,
control `7194366`, review `14c45b3`): OWN single-trial reconstruction co-bps **0.265 [0.211,0.324]**
vs a strongly-aligned mismatched-individual (OTHER, 25 donor mice mapped via CCA/Procrustes/ridge,
cross-mouse corr R² 0.50–0.63) **0.061 [0.048,0.075]**, Δ = **+0.204 [0.154,0.261], 26/26**.
**The decisive honest decomposition:** the *entire* Δ is the within-animal **single-trial**
component (OWN − OWN_cond = +0.206); the cross-mouse **condition-transfer** component (OWN_cond −
OTHER) = **+0.000 [−0.011,0.005]**. A reviewer-run fairer pooled-denoised OTHER not only fails to
close the gap (+0.194) but **beats** the target's own condition means (OWN_cond − OTHER_pooled =
−0.012, 25/26) → **condition/stimulus tuning is GENERIC across mice, the opposite of individual-tuning
specificity.** The flagship Δ(individual − population) equals this quantity per-mouse to <1e-6, so
it shares the framing. **Correct scope:** the finding is a narrow **measurement-requirement** — no
other individual's population (even pooled + well-aligned) substitutes for the target's OWN
simultaneously-recorded population when reconstructing *single-trial* held-out activity; the
mechanism is the **standard single-trial-vs-PSTH co-smoothing gap**, definitionally own-animal —
**NOT a persistent individual fingerprint, NOT individual stimulus-tuning specificity.**

**GPU rung-3 pilot → flat NEGATIVE, ladder STOPS** (`93a8885`, 0.044 GPU-h): an LFADS-lite BiGRU
does **not** beat the full-rank linear ceiling on IBL co-smoothing — GRU − ceiling = **−0.026
CI[−0.056,−0.0005]** (CI below 0; 1/5 sessions clear a +0.01 bar); train ≈ val (not under-training).
Nonlinear/temporal modeling adds no headroom over the linear latent at 50 ms resolution → rung-5 is
**not** run as a headroom play; GPU is not justified for co-smoothing here. Honest untested axis
(deliberately not chased on a flat result): raw-spike finer-resolution temporal structure.

**Drift-generality on Allen VB-2P → DATA-GATED / under-powered**
(`CLM-DRIFT-GENERALITY-VB2P-DATA-GATED-UNDERPOWERED`, `c29d30d`): after the continuous reliability
control the aggregate per-cell drift-propensity reduction is null (mean +0.0036, t(13)=1.10,
p=0.29) and 2/14 mice pass (raw reduction significant, +0.0198, p=0.0009); only **14/31 mice are
scorable**, below the N=19 power bar → **not a definitive substrate-specific negative; generality
UNRESOLVED.** This corrects the dataset-discovery "VB-2P clears N≥19" estimate: the effective N for
a reliability-controlled drift test is 14, far below the raw tracked-neuron headline.

**MSI reference benchmark built** (`VOYAGER-MSI-001`, `benchmarks/voyager-msi/`, build `5ee4b72`,
review-fixes `d1284ad`): tracks A–E + leak gate + schema + validator + passing example;
independently adversarially reviewed (FIX-before-finalize — caught 2 real enforcement gaps:
honor-system budget-k now physically enforced; dev/eval G6 now implemented) + leakage/claim-accuracy
PASS. Incorporates the reviewed and downgraded/falsified SynPhys results (A1 DOWNGRADED / B1
FALSIFIED / Track-C effectively-closed as an OPEN-CHALLENGE baseline). **Public release / frozen
promotion + SynPhys-redistribution license remain OWNER-GATED.**

**Cross-program reconciliation (the honest picture).** Individual identity, where it is genuinely
demonstrated, lives in **stable tuning GEOMETRY over time** — the R2 001676 longitudinal-calcium
fingerprint (CONFIRMED within dataset, §5) — **NOT** in an acute-ephys co-smoothing "individual"
advantage (which is the single-trial-vs-PSTH gap). IBL has acute Neuropixels (no cross-session unit
tracking), so it cannot test persistent fingerprints; the strong individual-reconstruction test
(longitudinal tracked cells) is **data-gated**, the same wall as drift-generality. **Honest
Phase-10 flagship position:** IBL is a valid co-smoothing / population-reconstruction benchmark
(Voyager would set the bar) **plus** a scoped measurement-requirement finding — honestly **NOT**
"individual-specific reconstruction."

---

## 9. Epistemic synthesis — six-category tagging, power/uncertainty, limitations, open questions

### 9.1 Six-category epistemic tag for every finding

Every finding is tagged as exactly **one** of: **(1)** established empirical finding · **(2)**
finding limited to specific methods/substrates · **(3)** adequately-powered negative · **(4)**
under-powered / inconclusive · **(5)** scientific hypothesis · **(6)** long-term engineering
objective.

| # | Claim ID / finding (commit) | Category | One-line justification |
|---|---|---|---|
| 1 | `CLM-SYNPHYS-WEIGHT-UNPREDICTABLE` (`bb3863a`) | **1** | Measured, reproducible: cell type explains ~7% of excitatory synaptic amplitude |
| 2 | `CLM-SYNPHYS-RESIDUAL-REPRODUCIBLE` (`afc1854`) | **1** | Measured: ~96% reliable per-connection strength → ~89% reproducible-but-type-unexplained |
| 3 | `CLM-CALCIUM-SPIKE-PROXY-LOSS-MEASURED` (`dddb8f8`) | **1** | Measured observation-model loss (~31/43/61% rate variance at 40/100/250 ms) |
| 4 | `CLM-SYNPHYS-RECOVERY-RECON` (`c39e943`, rev `78f5cf1`) | **2** | B2 positive but scoped: aggregate-only, recovery axis, mammalian SynPhys, no C. elegans transfer |
| 5 | `CLM-NEURON-ALLACTIVE-RECON-CONFIRMED` (`9001986`, rev `fab8b80`) | **2** | Model-class/timing-Gamma only; 0% individual; protocol-specific, no cross-protocol generalization |
| 6 | `CLM-MORPH-EPHYS-BEYOND-TYPE-SIZE-MEDIATED-SURVIVES-DOWNGRADED` (`63994bb`) | **2** | Real increment but size-mediated biophysics; no shape→ephys channel |
| 7 | `CLM-XSPECIES-SIZE-EPHYS-PARTIALLY-CONSERVED` (`31ff566`) | **2** | Size→ephys transfers but asymmetric, size-only, biophysics-level, not individual |
| 8 | `CLM-INDIV-SPECIFICITY-R2-CONFIRMED` (`1f97e24`, rev `db5210f`) | **2** | CONFIRMED within one dataset/region/modality; cross-dataset only partial/rate-carried |
| 9 | `CLM-DRIFT-PREDICT-V1-MAGNITUDE-...-REVIEWED` (reviewed 2026-11-29) | **2** | Survives-downgraded, 2/5 under control, single dataset/region |
| 10 | `CLM-INDIV-CIRCUIT-CAUSAL-BOUNDED` (`d5b3d1b`, rev `fa23ec1`) | **2** | Bounded positive: within-session, probed-electrode only, single animal, cross-animal untested |
| 11 | `CLM-MSI-SYNPHYS-SUFFICIENCY` (`daf2764`) | **2** | Survives-downgraded; EB shrinkage + subset-sufficiency bound; some headlines near-definitional |
| 12 | `CLM-MSI-SYNTHETIC-SUFFICIENCY` (`285803a`) | **2** | In-silico / engineering-feasibility on a known-latent generator, explicitly NOT biology |
| 13 | `CLM-BENCH001-GIF-COMPETE` (`3201a0b`; public `3bf3b8a`) | **2** | Leading submitted score, ~45% operating-point, not individual-timing recon, not SOTA |
| 14 | `CLM-IBL-CROSSMOUSE-OWNPOP-REQUIRED-SINGLETRIAL-SURVIVES-DOWNGRADED` (`14c45b3`) | **2** | Measurement-requirement (own simultaneous recording for single-trial recon); not a fingerprint |
| 15 | `CLM-WORM-*` (5 staged literature anchors, `3493945`) | **2** | Measured but class-level/NMJ/structural anchors; staged_pending_review; open-frontier context only |
| 16 | `CLM-NEURON-RECON-INDIV-NEGATIVE` (`0853a61`) | **3** | Operating-point-matched control decisive; raw +0.066 → matched −0.002; reviewed NO-GO |
| 17 | `CLM-PYLORIC-CONNECTOME-SUFFICIENCY-NEGATIVE` (`820a445`, rev `3971f34`) | **3** | Shuffled-connectome null decisive (47% tie/beat); conclusive-within-3-node-readout |
| 18 | `CLM-EPG-RING-CONNECTOME-NONIDENTIFIABLE-NEGATIVE` (`3d00539`) | **3** | ΔS CI crosses 0 on a rich 20–47 ROI readout; recovery is generic ring dynamics |
| 19 | `CLM-PATCHSEQ-MOLEC-EPHYS-TYPE-MEDIATED-NEGATIVE` (`77b3292`) | **3** | Within-type residual entirely <0; molecular adds nothing beyond t-type |
| 20 | `CLM-MORPH-SHAPE-BEYOND-SIZE-NEGATIVE-POWERED` (`72b7559`) | **3** | N=509, MDE 0.016, Δ spans 0; definitive negative closing the morphology axis |
| 21 | `CLM-MSI-SELECT-RESOLVE-TRACKC` (`85923b7`) | **3** | Full-power: no feasible selector beats proxy toward oracle; subset-sufficiency bound stands |
| 22 | `CLM-MSI-COMPETE-HETNOISE-BEATS-EB` (DOWNGRADED, `fe0affa`) | **3** | Fails frozen k=1-AND-k=5 win rule; efficiency-only at k≥2 |
| 23 | `CLM-MSI-COMPETE-FEASIBLE-SELECTOR-BEATS-RANDOM` (FALSIFIED, `af42aae`) | **3** | Baseline proxy also beats random; learned selector ties it; false premise |
| 24 | `CLM-MSI-COMPETE-EB-K1-UNBEATEN` (SURVIVE) | **3** | First-class surviving negative: EB unbeaten at k=1 |
| 25 | `CLM-MSI-COMPETE-COVPRIOR-NO-GENERALIZE` (SURVIVE) | **3** | First-class surviving negative: covariate prior does not generalize |
| 26 | IBL rung-3 GPU pilot (`93a8885`, no CLM id) | **3** | Nonlinear GRU − linear ceiling = −0.026 CI below 0 at 50 ms; finer-resolution axis untested |
| 27 | `CLM-DRIFT-PREDICT-GENERALITY` (DANDI:000711, N=3) | **4** | 0/3 survive control but power-co-limited (4–6 cells/mouse); bounds, does not falsify, the positive |
| 28 | `CLM-DRIFT-GENERALITY-VB2P-DATA-GATED-UNDERPOWERED` (`c29d30d`) | **4** | 14/31 scorable < N=19 bar; raw signal null after control; generality UNRESOLVED |
| 29 | Functional-without-weights individual-dynamics reconstruction (owner Q4) | **5** | Central open hypothesis; IBL is FwoW-by-construction but the strong test is data-gated |
| 30 | "Individual identity lives in stable tuning geometry over time" (general form) | **5** | Convergent theme (R2 + ICMS) as a *general* claim; broader replication pending |
| 31 | Degeneracy (different microscopic configs → equivalent function at evaluated resolution) | **5** | Hypothesis the IBL 139-mouse / MICrONS-control substrates are positioned to test |
| 32 | Whole-individual functional reconstruction / WBE (Project V) | **6** | Long-term objective; no current substrate claims it |
| 33 | IBL Task-C flagship + MSI reference benchmark platform (`VOYAGER-MSI-001`, `d1284ad`) | **6** | Engineering/benchmark infrastructure; built + reviewed, release owner-gated |

**Category counts (33 rows; row 15 bundles 5 `CLM-WORM-*` claim IDs → 37 distinct claim/finding items):**

| Category | Meaning | Rows |
|---|---|---|
| 1 | established empirical finding | **3** |
| 2 | finding limited to specific methods/substrates | **12** |
| 3 | adequately-powered negative | **11** |
| 4 | under-powered / inconclusive | **2** |
| 5 | scientific hypothesis | **3** |
| 6 | long-term engineering objective | **2** |

The distribution is the honest shape of the program: a small base of established empirical facts
(the SynPhys weight/reliability substrate + calcium loss), a large band of **scope-limited**
positives (every reconstruction/individual-specificity win is real but narrow), an equally large
band of **adequately-powered negatives** (the cheaper-prior substitutions and Voyager's own failed
submissions), a couple of honestly **under-powered** generality tests, and the forward-looking
hypotheses + engineering objectives. There is **no** finding tagged (1) that asserts individual
reconstruction; the strongest individual-identity result (R2) is tagged (2) because it is
within-dataset and is a necessary condition, not reconstruction.

### 9.2 Statistical power and uncertainty

Decisions are made on **CI-separation**, not point estimates, and effect sizes are reported with
bootstrap CIs throughout (tables §3–§8). Power is explicitly tracked: the morphology axis was
closed only once realized MDE fell from 0.070 (N=60) to 0.016 (N=509) — a positive would have
required Δ > ~0.016 and was not seen; drift-generality is labelled **under-powered** precisely
because effective N (3; 14) fell below the N=19 bar WP-08.6 computed. Several positives are
honestly **CI-crossing-zero under the decisive control** (single-neuron matched −0.002; morphology
+0.000; drift 2/5; GIF drop-top-pvalb +0.073 CI[−0.006,0.155]) and are reported as such, not
rounded up. The MSI "combined≫type" and "k*=1" results are demoted as **near-definitional** given
reliability ≫ type-predictability — a power/identifiability caveat, not a discovery.

### 9.3 Dataset limitations

Every positive is one dataset / region / modality: R2 = 001676 ADn 1P-calcium; drift = 001431 V1
ephys; circuit-causal = 001868 S1 ICMS single animal; B2 = Allen SynPhys mammalian cortex (no
C. elegans transfer). The IBL flagship is acute Neuropixels (one session/mouse → **no cross-session
unit tracking** → cannot test persistent fingerprints). VB-2P's longitudinal headline (50,476
tracked neurons) collapses to effective N=14 under a reliability-controlled drift test. The worm
per-edge efficacy wall stays **worm-data-BLOCKED**; `CLM-WORM-*` are indirect/class-level
literature anchors (staged_pending_review), cited only as open-frontier context. Calcium is a
coarse-rate, not spike-timing, proxy (quantified). CC-BY licensing is clean for the open substrates;
Stringer 2019 is CC-BY-NC (cannot anchor a public leaderboard); MICrONS 000402 coregistration needs
a free CAVE token (owner-gated, no bypass).

### 9.4 Downgraded and falsified claims (preserved)

Carried in full, not hidden: single-neuron individual-timing positive → **scoped NEGATIVE**
(operating-point control); morphology bounded-positive → **size-mediated** → **powered NEGATIVE**;
drift positive → **SURVIVES-DOWNGRADED** (2/5 under control); MSI "combined≫type"/"k*=1" →
**near-definitional demotion**; Voyager's own `CLM-MSI-COMPETE-HETNOISE-BEATS-EB` → **DOWNGRADED**
and `CLM-MSI-COMPETE-FEASIBLE-SELECTOR-BEATS-RANDOM` → **FALSIFIED**; IBL
"individual-specific functional reconstruction" → **SURVIVES-DOWNGRADED** to a single-trial
measurement-requirement (condition tuning generic); GIF/SRM win → **confirmed score but ~45%
operating-point, not reconstruction, not SOTA**; R2 richer-fingerprint → held **NOT-CONFIRMED**
under a frozen discovery-cohort clause until a de-novo out-of-sample subject confirmed it.

### 9.5 Unresolved questions and proposed next-generation approaches

**Unresolved (the honest frontier):** (a) the **functional-without-weights** question at individual
scale — does a genuine individual-specific residual survive identity-permutation controls on
longitudinal data? (IBL answered the acute-ephys version with a measurement-requirement, not a
fingerprint; the strong test is data-gated). (b) Whether the measured wiring adds anything over a
weights-free functional model — the **MICrONS 000402 structure↔function control arm** (owner-gated
CAVE token) is the one substrate that answers this head-to-head. (c) Cross-animal / cross-session
generality of the individual-circuit-causal positive (2nd animal with a binary per-condition
readout = the named acquisition ask). (d) Drift generality (needs ≥19 individuals × ≥30 reliable
tracked cells × ≥4–6 comparable sessions). (e) Same-animal co-registered structure+function at
scale (the worm per-edge wall).

**Microscopic vs functional framing (the next-gen reorientation).** The program's microscopic
substrates converge on "measured per-edge efficacy is the gate." Phase-10 reframes the *mission*
toward **functional (software) reconstruction**: reconstruct an individual's responses / dynamics /
learning from observed activity, and at every step test whether a gain is **genuine
individual-specific information** or merely **generic population structure** (the mismatched-
individual / identity-permutation control is non-negotiable). Proposed next-gen approaches, ranked
cheap→expensive and gated by the escalation rule (climb only when the prior rung is beaten AND the
individual contrast survives controls): reduced-rank Poisson-GLM co-smoothing (CPU) → state-space /
GLM-HMM → small LFADS-style seq-VAE → NDT-style masked transformer → **POYO/NDT2 pooled-backbone +
individual calibration** (the rung purpose-built for pooled-vs-individual) → GNN/connectome-
conditioned (MICrONS control arm only). The honest expectation, given the rung-3 flat negative and
the cross-mouse downgrade, is that the decisive individual result requires **longitudinal tracked
data**, not bigger acute models.

### 9.6 Binding scope statement

These are limitations of the **methods and measurements TESTED**, on specific datasets, NOT a
universal impossibility of reconstructing individual-specific biology, and NOT a claim that
individual function can never be recovered without microscopic weights. The B2 per-edge
reconstruction positive (`CLM-SYNPHYS-RECOVERY-RECON`) and the surviving individual-specificity
positives — R2 tuning-fingerprint identity, drift-magnitude propensity, individual circuit-causal
prediction — are **existence-proofs that SOME measured signals carry individual/functional
structure.** The program's negatives establish that *the specific cheaper priors tried*
(connectome topology, transcriptomic type, channel/receptor panels, morphology shape) do not
substitute for per-edge functional measurement in the readouts tested; they do not establish that
no measurement or no model could. "Reconstruction ≠ function ≠ identity ≠ consciousness ≠
whole-system" throughout.

---

## 10. The reconstruction budget

To reconstruct an individual nervous system's function **above a population/type baseline**:

**Must be MEASURED (not inferable from type/structure priors):**
- **Per-connection functional efficacy** — synaptic strength AND short-term dynamics. Cell type
  explains ~7% of weight (excitatory) and ~0% of STP; ~89% is reproducible-but-type-unexplained.
  No feasible selector skips the measurement toward an oracle (subset-sufficiency bound). This is
  the lone scale where reconstruction succeeds (B2).
- **Individual tuning geometry / dynamics over time** — the surviving individual-specificity signal
  (R2 fingerprints; drift propensity; individual causal recruitment maps). Narrow and
  geometry/dynamics-borne, one dataset each.
- **Own simultaneously-recorded population, for single-trial reconstruction** — no other
  individual's population (even pooled + aligned) substitutes (IBL cross-mouse measurement-
  requirement, §8). This is the standard co-smoothing single-trial-vs-PSTH structure, not a
  fingerprint.

**Already supplied by type/structure priors (do NOT need per-individual measurement):**
- Generic circuit dynamics and triphasic/ring coupling (pyloric, EPG): shuffled-connectome ties
  real wiring for collective dynamics.
- Cell-type and cell-size intrinsic biophysics: type + a size scalar capture the measurable
  intrinsic-ephys structure; molecular and shape add nothing beyond them. Richer biophysical model
  classes reconstruct type/model-class dynamics.
- **Condition/stimulus tuning is generic across individuals** (IBL: a pooled aligned donor model
  meets/beats a target's own condition means) — a Phase-10 negative for individual tuning.
- Calcium is a coarse-rate, not spike-timing, proxy — a measured observation-model loss.

**Remains UNTESTED (the honest open frontier — owner-gated / unmeasured / data-gated):**
- The functional-without-weights individual residual on **longitudinal tracked** data (the strong
  test; acute IBL cannot do it).
- Whether measured wiring adds over a weights-free functional model (MICrONS 000402 control arm,
  CAVE-token owner-gated).
- Targeted causal perturbation at scale (circuit-causal is single-animal, within-session;
  cross-animal untested).
- Same-animal co-registered structure+function at scale (worm per-edge wall, data-BLOCKED).
- Richer compartmental models with dendritic ion-channel distributions (distinct from summary
  morphology); raw-spike finer-resolution temporal structure on IBL (not chased on the rung-3 flat
  result).

---

## 11. Forward (owner-gated)

Surfaced, not taken:

1. **Publish/deploy the GIF/SRM leaderboard** — the score is review-confirmed and already pushed to
   the public benchmark repo (`3bf3b8a`), honestly scoped as a leading submitted score (partly
   operating-point, not SOTA). Live-site deploy and leaderboard launch are owner-gated.
2. **Release the MSI reference benchmark** (`VOYAGER-MSI-001`) — built + independently reviewed;
   public release / frozen promotion + SynPhys-redistribution license owner-gated.
3. **The IBL flagship** — a valid co-smoothing / population-reconstruction benchmark (no existing
   IBL leaderboard → Voyager sets the bar) on the **honest co-smoothing framing**, not an
   "individual-specific reconstruction" headline. Benchmark build owner-framing-surfaced.
4. **Data / measurement unlocks** — MICrONS 000402 CAVE token (the with-weights control arm);
   Dryad `1rn8pk129` binding-gap experiment (one browser-download away, owner executes); a
   ≥19-individual longitudinal tracked set to resolve drift generality and the strong
   individual-reconstruction test.

Nothing pushed from this synthesis; no data committed; external rename / publication / leaderboard
launch remain owner-gated.

---

### Traceability note

Claim backbone: `experiments/data_acquisition/claims_to_register.json` (29 claims; the Phase-10
additions `CLM-IBL-CROSSMOUSE-OWNPOP-REQUIRED-SINGLETRIAL-SURVIVES-DOWNGRADED` and
`CLM-DRIFT-GENERALITY-VB2P-DATA-GATED-UNDERPOWERED` are registered). Per-edge weight/reliability
substrate: `EXP-SYNPHYS-WEIGHTS` (`bb3863a`), `EXP-SYNPHYS-CEILING` (`afc1854`). Phase-10 framing:
`docs/voyager/PHASE10_DATASET_DISCOVERY.md` (`78fd240`), `docs/voyager/PHASE10_COMPETITIVE_PRIORART.md`
(`5ee4b72`), `docs/voyager/AUTONOMOUS_RD_BACKLOG_2026-11-29.md` (Phase-10 entries). IBL arc:
`EXP-IBL-RECON` feasibility `15519bf`, hardening `da72860`/`e7bc81d`, cross-mouse control `7194366`,
review `14c45b3`, rung-3 pilot `93a8885`. Published GIF/SRM: internal `3201a0b`, external repo
`fbobe321/voyager-bench` `3bf3b8a`. MSI benchmark: `benchmarks/voyager-msi/`, review-fixes
`d1284ad`. Pre-Phase-10 synthesis: `4934d46`. Numbers were cross-checked against `results.json`
where present. The worm constraint claims (`CLM-WORM-*`) are staged pending review and are cited
only as context for the open frontier, never as established results. Plain-language companion:
`docs/voyager/VOYAGER_FINDINGS_PLAIN_LANGUAGE.md`.
