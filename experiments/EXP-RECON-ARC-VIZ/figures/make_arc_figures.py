#!/usr/bin/env python3
"""
EXP-RECON-ARC-VIZ -- data-backed figure set for the Voyager reconstruction arc.

Renders two publication-clean PNGs from COMMITTED results JSON only. Every plotted
number is read at run time from a tracked artifact (no value is hard-coded, estimated
or fabricated); where a committed artifact has no value, it is omitted, not guessed.

Figures
  fig1_binding_gap_convergence.png
      The campaign throughline: the decisive effect size + its control/null for each
      biological scale (single-neuron B1, synapse B2, small-circuit B3, fly EPG ring,
      molecular Patch-seq, observation-model calcium). The one positive -- B2 measured
      synaptic-efficacy recovery -- stands out against the structure/type/molecular
      negatives. Negatives are first-class and labelled.
  fig2_bench001_measured_vs_reference.png
      OBRI-BENCH-001 prediction contest: within-type template (the bar) vs own-AdEx
      reference vs the WP-EVAL toolkit GLM / AdEx-equal-info rows, with the per-cell
      reliability ceiling and MDE context.

Sources (all git-tracked; resolved relative to the repo root, never an absolute path):
  benchmarks/obri-bench-001/baselines.json
  experiments/EXP-CIRCUIT-RECON/frozen_manifest.json         (B2 Control B, structured)
  experiments/EXP-CIRCUIT-RECON-MULTI/results.json           (B3 phaseOn_PY + shuffle null)
  experiments/EXP-PATCHSEQ-MOLEC-EPHYS/results.json          (molecular vs t-type)
  experiments/EXP-CALCIUM-SPIKE-TRANSFER/results.json        (observation-model headroom)
  experiments/EXP-EPG-RING-RECON/results.json               (EPG phase/width skill)
  site/voyager-bench/data/leaderboard.json                  (bench-001 leaderboard rows)

CPU-only, deterministic, no network. Requires matplotlib + numpy.
Run (from anywhere):  python3 experiments/EXP-RECON-ARC-VIZ/figures/make_arc_figures.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

# ---------------------------------------------------------------------------
# Paths -- repo root is resolved from this file's location, so the shipped
# script text carries no machine-specific absolute path.
# ---------------------------------------------------------------------------
HERE = Path(__file__).resolve()
REPO_ROOT = HERE.parents[3]          # figures -> EXP-RECON-ARC-VIZ -> experiments -> repo root
OUT_DIR = HERE.parent
DPI = 200

# Accessible palette (Okabe-Ito derived; categorical set validated for CVD separation).
C_POS = "#117733"     # positive / survives decisive control  (status: good)
C_NEG = "#595959"     # negative / collapses to null           (status: neutral)
C_GHOST = "#E69F00"   # apparent pre-control effect            (de-emphasised)
C_BLUE = "#0072B2"    # own-AdEx reference model
C_ORANGE = "#E69F00"  # GLM toolkit baseline
C_PINK = "#CC79A7"    # AdEx-equal-info toolkit baseline
C_BAR = "#44AA99"     # within-type template (the bar to beat)
C_FLOOR = "#BBBBBB"   # passive floor
INK = "#222222"
MUTED = "#666666"
NULLLINE = "#999999"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.edgecolor": "#888888",
    "axes.linewidth": 0.8,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def load(rel: str):
    with open(REPO_ROOT / rel) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Load committed artifacts
# ---------------------------------------------------------------------------
baselines = load("benchmarks/obri-bench-001/baselines.json")
b2_manifest = load("experiments/EXP-CIRCUIT-RECON/frozen_manifest.json")
b3 = load("experiments/EXP-CIRCUIT-RECON-MULTI/results.json")
patch = load("experiments/EXP-PATCHSEQ-MOLEC-EPHYS/results.json")
calcium = load("experiments/EXP-CALCIUM-SPIKE-TRANSFER/results.json")
epg = load("experiments/EXP-EPG-RING-RECON/results.json")
leaderboard = load("site/voyager-bench/data/leaderboard.json")


# ===========================================================================
# FIGURE 1 -- binding-gap convergence (forest plot of decisive effect sizes)
# ===========================================================================
def build_fig1_rows():
    """Each row = (label lines, metric text, decisive point, [lo,hi] or None,
    verdict 'POS'/'NEG', value_text, ghost_point_or_None, ghost_text_or_None)."""

    # --- B1 single neuron (mammal) : operating-point-matched control is decisive ---
    sc = baselines["honest_scope"]["individual_timing_scoped_NEGATIVE_B1c"]
    b1_dec = sc["E1_gamma_operating_point_matched"]
    b1_app_mean = baselines["baselines"]["own_adex_fit"]["aggregate_delta_vs_template"]
    b1_app_ci = baselines["baselines"]["own_adex_fit"]["delta_ci95"]

    # --- B2 synapse (mammal) : Control B (zero data-quantity asymmetry) is decisive ---
    cb = b2_manifest["recovery_controls"]["control_B_single_condition_fit"]["delta_rmse"]

    # --- B3 small circuit (crab) : condition-mean advantage, but shuffle null is decisive ---
    p0 = b3["prep_out"][0]                       # target phaseOn_PY (PRIMARY)
    b3_cond = p0["boot"]["cond"]                 # delta vs condition-mean (model - baseline RMSE)
    b3_adv = -b3_cond["delta_mean"]              # flip sign: positive = reconstruction better
    b3_adv_ci = [-b3_cond["delta_ci"][1], -b3_cond["delta_ci"][0]]
    b3_frac = p0["shuffle_null"]["frac_shuffles_beating_connectome"]

    # --- EPG fly ring : real kernel vs shuffled-connectome null (phase skill) ---
    ph = epg["phase_skill"]

    # --- Patch-seq molecular (mammal) : within-t-type residual is decisive ---
    mg = patch["splits"]["mouse_grouped"]
    pr = mg["molecular_resid"]
    pdelta = mg["delta_molecular_minus_ttype"]

    # --- Calcium observation-model (mammal) : fitted-transfer headroom @100ms is decisive ---
    hr = calcium["by_bin"]["100ms"]["headroom_M2_minus_bestbaseline"]

    rows = []
    rows.append(dict(
        label=["B1  Single neuron", "mammal · Allen Cell Types (30 cells)"],
        metric="ΔΓ own-AdEx − within-type template, operating-point-matched",
        point=b1_dec["mean_delta"], ci=b1_dec["ci95"], verdict="NEG",
        vtext=f"{b1_dec['mean_delta']:+.3f}  CI[{b1_dec['ci95'][0]:+.3f},{b1_dec['ci95'][1]:+.3f}]  ({b1_dec['n_positive']})",
        ghost=b1_app_mean, ghost_ci=b1_app_ci,
        ghost_text=f"apparent {b1_app_mean:+.3f} → collapses under control",
    ))
    rows.append(dict(
        label=["B2  Synapse", "mammal · Allen SynPhys (paired recordings)"],
        metric="ΔRMSE withheld 4 s recovery, own TM vs own-nearest raw (Control B)",
        point=cb["mean"], ci=[cb["lo"], cb["hi"]], verdict="POS",
        vtext=f"{cb['mean']:+.3f}  CI[{cb['lo']:+.3f},{cb['hi']:+.3f}]  ({cb['frac_pos']*100:.0f}% pos)",
        ghost=None, ghost_ci=None, ghost_text=None,
    ))
    rows.append(dict(
        label=["B3  Small circuit", "crustacean · crab pyloric CPG (STG)"],
        metric="phaseOn_PY advantage vs condition-mean  (decisive test = shuffled-connectome null)",
        point=b3_adv, ci=b3_adv_ci, verdict="NEG",
        vtext=f"beats generic mean {b3_adv:+.3f}  —  but {b3_frac*100:.0f}% of 200 wiring-shuffles tie/beat",
        ghost=None, ghost_ci=None, ghost_text=None,
    ))
    rows.append(dict(
        label=["EPG  Ring attractor", "fly · Drosophila EPG, DANDI:000289"],
        metric="bump-phase skill ΔS, real kernel − shuffled-connectome null",
        point=ph["dS"], ci=ph["dS_ci"], verdict="NEG",
        vtext=f"ΔS {ph['dS']:+.3f}  CI[{ph['dS_ci'][0]:+.3f},{ph['dS_ci'][1]:+.3f}]  (crosses 0; width fails cosine)",
        ghost=None, ghost_ci=None, ghost_text=None,
    ))
    rows.append(dict(
        label=["Patch-seq  Molecular", "mammal · Scala 2021 M1 (1231 cells)"],
        metric="within-t-type residual R² of channel/receptor transcripts → ephys",
        point=pr["mean_R2"], ci=pr["ci95"], verdict="NEG",
        vtext=f"resid R² {pr['mean_R2']:+.3f}  CI[{pr['ci95'][0]:+.3f},{pr['ci95'][1]:+.3f}]  (Δ vs t-type {pdelta['mean']:+.3f})",
        ghost=None, ghost_ci=None, ghost_text=None,
    ))
    rows.append(dict(
        label=["Calcium  Obs. model", "mammal · jGCaMP8, DANDI:000168"],
        metric="fitted linear transfer headroom over naive deconvolution (100 ms bin)",
        point=hr["median"], ci=hr["ci"], verdict="NEG",
        vtext=f"headroom {hr['median']:+.3f}  CI[{hr['ci'][0]:+.3f},{hr['ci'][1]:+.3f}]  (calcium = coarse-rate proxy)",
        ghost=None, ghost_ci=None, ghost_text=None,
    ))
    return rows


def draw_fig1():
    rows = build_fig1_rows()

    # Separate context row: model-class fidelity (NOT individual / NOT binding-gap).
    mc = baselines["honest_scope"]["model_class_reconstructability_CONFIRMED_B1b"]
    sub = mc["excitatory_plus_pvalb_subgroup"]
    context = dict(
        label=["B1b  Model class", "mammal · all-active vs AdEx (excit+Pvalb)"],
        metric="ΔΓ multi-compartment − reduced AdEx, held-out timing (subgroup)",
        point=sub["mean_delta"], ci=sub["ci95"], verdict="POS",
        vtext=f"ΔΓ {sub['mean_delta']:+.3f}  CI[{sub['ci95'][0]:+.3f},{sub['ci95'][1]:+.3f}]  ({sub['n_positive']})  — model-class, NOT individual",
    )

    n = len(rows) + 1  # + context row
    fig = plt.figure(figsize=(14.0, 8.8))
    # Two panels: forest (left) + text column (right); shared y range, no shared plot.
    ax = fig.add_axes([0.012, 0.11, 0.455, 0.79])    # forest
    axt = fig.add_axes([0.470, 0.11, 0.520, 0.79])   # text column

    ymax = n + 1.4
    ys = list(range(n, 1, -1))        # main rows, top first
    y_ctx = 0.6                       # context row sits below a divider

    def ytf(y):
        return y / ymax               # map data-y -> axt fraction (axt ylim 0..ymax)

    ax.set_ylim(0.0, ymax)
    axt.set_ylim(0.0, ymax)
    axt.set_xlim(0.0, 1.0)
    axt.axis("off")

    ax.axvline(0.0, color=NULLLINE, lw=1.4, ls="--", zorder=1)
    ax.text(0.0, n + 0.8, "null / control level", color=MUTED, fontsize=9,
            ha="center", va="bottom")

    def put_text_row(y, metric, vtext, col, verdict, bold):
        chip = "POSITIVE" if verdict == "POS" else "NEGATIVE"
        axt.text(0.0, y, chip, color="white", fontsize=7.6, fontweight="bold",
                 ha="left", va="center",
                 bbox=dict(boxstyle="round,pad=0.30", fc=col, ec="none"))
        axt.text(0.135, y + 0.17, metric, color=INK, fontsize=8.4, ha="left", va="center")
        axt.text(0.135, y - 0.17, vtext, color=col, fontsize=8.4, ha="left", va="center",
                 fontweight="bold" if bold else "normal")

    for row, y in zip(rows, ys):
        col = C_POS if row["verdict"] == "POS" else C_NEG
        if row["ghost"] is not None:
            if row["ghost_ci"] is not None:
                ax.plot(row["ghost_ci"], [y + 0.18, y + 0.18], color=C_GHOST,
                        lw=2.0, alpha=0.5, zorder=2)
            ax.plot(row["ghost"], y + 0.18, "o", color=C_GHOST, ms=7, alpha=0.75, zorder=3)
            ax.annotate("", xy=(row["point"], y), xytext=(row["ghost"], y + 0.18),
                        arrowprops=dict(arrowstyle="->", color=C_GHOST, alpha=0.6, lw=1.3))
            ax.text(row["ghost"], y + 0.36, row["ghost_text"], color=C_GHOST,
                    fontsize=7.6, ha="center", va="bottom")
        if row["ci"] is not None:
            ax.plot(row["ci"], [y, y], color=col, lw=3.6, solid_capstyle="round", zorder=4)
        ax.plot(row["point"], y, "o", color=col, ms=11, zorder=5,
                markeredgecolor="white", markeredgewidth=1.2)
        ax.text(-0.158, y + 0.13, row["label"][0], color=INK, fontsize=10.5,
                fontweight="bold", ha="left", va="center")
        ax.text(-0.158, y - 0.17, row["label"][1], color=MUTED, fontsize=8.2,
                ha="left", va="center")
        put_text_row(y, row["metric"], row["vtext"], col,
                     row["verdict"], row["verdict"] == "POS")

    # divider + context row (drawn in both panels via figure-level line)
    ax.axhline(1.35, color="#DDDDDD", lw=1.0, zorder=0)
    axt.axhline(1.35, color="#DDDDDD", lw=1.0, zorder=0)
    col = C_POS
    ax.plot(context["ci"], [y_ctx, y_ctx], color=col, lw=3.0, solid_capstyle="round",
            alpha=0.85, zorder=4)
    ax.plot(context["point"], y_ctx, "D", color=col, ms=9, zorder=5,
            markeredgecolor="white", markeredgewidth=1.0, alpha=0.9)
    ax.text(-0.158, y_ctx + 0.13, context["label"][0], color=INK, fontsize=10.0,
            fontweight="bold", ha="left", va="center")
    ax.text(-0.158, y_ctx - 0.17, context["label"][1], color=MUTED, fontsize=8.0,
            ha="left", va="center")
    put_text_row(y_ctx, context["metric"], context["vtext"], col, "POS", False)
    ax.text(-0.158, 1.02,
            "CONTEXT — reconstructable fidelity (type / model-class), separate from the binding-gap question above",
            color=MUTED, fontsize=8.0, style="italic", ha="left", va="center")

    # forest axes cosmetics
    ax.set_xlim(-0.16, 0.30)
    ax.set_yticks([])
    ax.set_xticks([-0.1, 0.0, 0.1, 0.2, 0.3])
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="x", length=4, labelsize=9)
    ax.set_xlabel("reconstruction advantage over the decisive null / control\n"
                  "(each row in its native metric; 0 = null; magnitudes not cross-comparable)",
                  fontsize=9.2, color=INK)

    # title block
    fig.suptitle("The anatomy→function binding gap converges across scales and species",
                 x=0.012, y=0.985, ha="left", fontsize=15, fontweight="bold", color=INK)
    ax.set_title("The one positive is B2 (measured synaptic-efficacy recovery). Anatomy / type / molecular\n"
                 "priors reconstruct the TYPE, not the INDIVIDUAL or the specific wiring.",
                 loc="left", fontsize=9.0, color=MUTED, pad=8)

    # legend in the text panel, bottom area (below the context row)
    handles = [
        Patch(fc=C_POS, ec="none", label="POSITIVE — CI beats decisive null / control"),
        Patch(fc=C_NEG, ec="none", label="NEGATIVE — collapses / not separated from null"),
        plt.Line2D([0], [0], marker="o", color=C_GHOST, ls="none", ms=7, alpha=0.75,
                   label="apparent effect before the decisive control"),
    ]
    ax.legend(handles=handles, loc="upper right", fontsize=8.0, frameon=True,
              framealpha=0.95, edgecolor="#DDDDDD", bbox_to_anchor=(1.0, 0.99))

    fig.text(0.012, 0.012,
             "Sources: baselines.json · EXP-CIRCUIT-RECON/frozen_manifest.json · EXP-CIRCUIT-RECON-MULTI/results.json · "
             "EXP-PATCHSEQ-MOLEC-EPHYS/results.json · EXP-CALCIUM-SPIKE-TRANSFER/results.json · EXP-EPG-RING-RECON/results.json. "
             "Every value read from a committed JSON; nothing estimated. Fidelity ≠ mechanism; model-fit ≠ validated biological reconstruction; individual-specificity stays 0% here.",
             fontsize=6.9, color=MUTED, ha="left", va="bottom")

    out = OUT_DIR / "fig1_binding_gap_convergence.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


# ===========================================================================
# FIGURE 2 -- OBRI-BENCH-001 measured-vs-reference prediction contest
# ===========================================================================
def draw_fig2():
    rows = {r["model"]: r for r in leaderboard["rows"]}
    own = rows["OBRI own-AdEx reference"]["fidelity"]
    tmpl = rows["within-type template (THE BAR TO BEAT)"]["fidelity"]
    glm = [r for r in leaderboard["rows"] if r["architecture"] == "statistical-glm"][0]["fidelity"]
    adex_eq = [r for r in leaderboard["rows"]
               if "equal-information" in r["model"]][0]["fidelity"]
    floor = rows["passive floor (RC membrane, never spikes)"]["fidelity"]

    # per-cell reliability ceiling (mean over the 9 reliability-valid cells) from baselines.json
    pc = baselines["baselines"]["own_adex_fit"]["per_cell"]
    ceilings = [v["ceiling"] for v in pc.values()]
    mean_ceiling = sum(ceilings) / len(ceilings)
    frac_ceiling = baselines["baselines"]["own_adex_fit"]["mean_frac_of_ceiling"]
    n_above_mde = baselines["headline"]["n_above_mde"]
    n_cells = baselines["baselines"]["own_adex_fit"]["n_cells_included"]

    # bars (left to right, descending by role clarity)
    bars = [
        ("OBRI own-AdEx\nreference", own["mean_gamma"], C_BLUE, "re-run-internal", own.get("n_cells")),
        ("within-type\ntemplate (THE BAR)", tmpl["mean_gamma"], C_BAR, "re-run-internal", tmpl.get("n_cells")),
        ("GLM\n(WP-EVAL toolkit)", glm["mean_gamma"], C_ORANGE, "self-reported", glm.get("n_cells")),
        ("AdEx equal-info\n(WP-EVAL toolkit)", adex_eq["mean_gamma"], C_PINK, "self-reported", adex_eq.get("n_cells")),
        ("passive floor\n(never spikes)", floor["mean_gamma"], C_FLOOR, "re-run-internal", floor.get("n_cells")),
    ]

    fig, ax = plt.subplots(figsize=(10.8, 7.4))
    x = list(range(len(bars)))
    vals = [b[1] for b in bars]
    cols = [b[2] for b in bars]
    ax.bar(x, vals, color=cols, width=0.62, zorder=3, edgecolor="white", linewidth=1.0)

    # value labels + verification + n
    for xi, (lbl, v, c, ver, nc) in zip(x, bars):
        ax.text(xi, v + 0.012, f"Γ = {v:.4f}", ha="center", va="bottom",
                fontsize=10, fontweight="bold", color=INK)
        tag = f"{ver}" + (f" · n={nc}" if nc is not None else " · n not fixed")
        ax.text(xi, max(v, 0) + 0.038, tag, ha="center", va="bottom",
                fontsize=7.4, color=MUTED)

    # reliability ceiling line + band
    ax.axhline(mean_ceiling, color="#AA4499", lw=1.6, ls=(0, (5, 3)), zorder=2)
    ax.text(len(bars) - 0.52, mean_ceiling, f" mean per-cell reliability ceiling ≈ {mean_ceiling:.3f}",
            color="#AA4499", fontsize=8.6, ha="right", va="bottom")

    # the-bar annotation
    ax.axhline(tmpl["mean_gamma"], color=C_BAR, lw=1.0, ls=":", alpha=0.7, zorder=1)

    # Delta / MDE / ceiling context box for the reference model
    dci = own["delta_ci95"]
    ctx = (
        "OBRI own-AdEx vs the bar:\n"
        f"  ΔΓ = {own['mean_delta_vs_template']:+.4f}  CI[{dci[0]:+.4f}, {dci[1]:+.4f}]  (CI-separated > 0)\n"
        f"  but only {n_above_mde} cells clear their own MDE, and reaches {frac_ceiling:.2f}× the reliability ceiling\n"
        f"  → does NOT survive the operating-point-matched control (excitability, not reconstructed timing)"
    )
    ax.text(0.015, 0.975, ctx, transform=ax.transAxes, fontsize=8.4, color=INK,
            ha="left", va="top",
            bbox=dict(boxstyle="round,pad=0.5", fc="#F3F6F8", ec="#CBD5DB", lw=0.8))

    ax.set_xticks(x)
    ax.set_xticklabels([b[0] for b in bars], fontsize=9)
    ax.set_ylabel("held-out Noise-2 Γ coincidence factor (Jolivet–Kistler, Δ = 3 ms)", fontsize=9.6)
    ax.set_ylim(0, max(mean_ceiling, max(vals)) + 0.09)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#EEEEEE", lw=0.8, zorder=0)
    ax.set_axisbelow(True)

    fig.suptitle("OBRI-BENCH-001 — can you reconstruct a real neuron?  Measured vs reference",
                 x=0.012, y=0.985, ha="left", fontsize=14.5, fontweight="bold", color=INK)
    ax.set_title("Held-out frozen-noise spike timing, 9 reliability-valid Allen cells. The bar to beat is the\n"
                 "within-type template; the open headroom is the gap up to the per-cell reliability ceiling.",
                 loc="left", fontsize=9.0, color=MUTED, pad=8)

    fig.text(0.012, 0.012,
             "Sources: site/voyager-bench/data/leaderboard.json (rows) · benchmarks/obri-bench-001/baselines.json (ceiling / MDE / Δ CI).\n"
             "Caveat: WP-EVAL rows (GLM, AdEx equal-info) are self-reported through the architecture-neutral adapter on the local subset — n not\n"
             "fixed to the 9-cell reference, not cell-for-cell comparable. Benchmark performance ≠ biological discovery.",
             fontsize=6.9, color=MUTED, ha="left", va="bottom")

    fig.subplots_adjust(left=0.085, right=0.985, top=0.855, bottom=0.155)
    out = OUT_DIR / "fig2_bench001_measured_vs_reference.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


if __name__ == "__main__":
    f1 = draw_fig1()
    f2 = draw_fig2()
    print("wrote:", f1.name)
    print("wrote:", f2.name)
