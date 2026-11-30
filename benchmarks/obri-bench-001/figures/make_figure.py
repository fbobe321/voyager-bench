"""
OBRI Bench 001 -- measured-vs-predicted figure generator (deterministic, CPU, no browser).

Renders `measured_vs_predicted.png`: a real held-out Noise-2 recording of one representative
cell overlaid with the OBRI reference (own-fit AdEx) model's prediction, so a visitor can SEE
what the model gets right (coincident spikes) and where it fails (missed / extra spikes, wrong
subthreshold Vm).

Rendering uses Pillow (PIL) directly -- matplotlib is not in the pinned NEURON/allensdk venv, so
we rasterize the traces ourselves rather than add a dependency. The numbers plotted are REAL:
  - measured Vm + spikes : loaded from the Allen NWB (held-out Noise-2 sweep, frozen epoch)
  - predicted Vm + spikes: the own-fit AdEx (params from the committed-run checkpoint) integrated
                           on the SAME held-out stimulus via the reused adex.integrate_adex

Honest degradation: if the Allen raw data / allensdk / the per-cell fit checkpoint is not present
in this container, the real trace cannot be drawn without fabrication, so the script instead
renders a labelled bar chart of the COMMITTED baseline Gamma numbers from baselines.json and says
so on the figure. Either way nothing is invented.

Run:
    <venv>/bin/python benchmarks/obri-bench-001/figures/make_figure.py
"""
import os
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(BENCH, "..", ".."))
EXP = os.path.join(REPO, "experiments", "EXP-NEURON-RECON")
CKPT = os.path.join(EXP, "ckpt_full")
OUT = os.environ.get("OBRI_FIG_OUT", os.path.join(HERE, "measured_vs_predicted.png"))
REP_CELL = "396608557"       # Pvalb L5 -- clearest held-out signal (own Gamma 0.578, 71% of ceiling)
EPOCH_START_S = 10.0         # frozen epoch is [10,21] s; loader time is RELATIVE (0..11 s)
WIN_REL = (0.0, 2.0)         # first 2 s of the epoch (relative), displayed as absolute time below

if EXP not in sys.path:
    sys.path.insert(0, EXP)
import adex  # noqa: E402  (reused integrator -- not rewritten)

W, H = 1180, 760
BG = (255, 255, 255)
AX = (40, 40, 40)
DATA_C = (20, 90, 200)       # measured
MODEL_C = (210, 70, 20)      # predicted
GRID = (225, 225, 225)


def _font(sz):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
    return ImageFont.load_default()


def real_trace_available():
    try:
        import importlib
        importlib.import_module("allensdk.core.nwb_data_set")
    except Exception:
        return False
    from loader import DATA_DIR
    return (os.path.exists(os.path.join(DATA_DIR, f"{REP_CELL}_ephys.nwb"))
            and os.path.exists(os.path.join(CKPT, f"{REP_CELL}_noisefit.json")))


def _load_real():
    from loader import Cell
    man = json.load(open(os.path.join(EXP, "frozen_manifest_full.json")))
    fc = man["frozen_constants"]
    epoch = tuple(fc["noise_epoch_s"])
    sw = man["cells"][REP_CELL]["splitC"]["predict_Noise2"][0]
    cell = Cell(REP_CELL)
    swd = cell.nwb.get_sweep(int(sw))
    hz = float(swd["sampling_rate"])
    dec = max(1, int(round(fc["score_target_dt_ms"] / (1e3 / hz))))
    s = cell.load_sweep(sw, decimate=dec)
    dt = s["dt_s"]
    a0, b0 = epoch
    k0, k1 = int(a0 / dt), int(b0 / dt)
    i_pA = s["i_pA"][k0:k1]
    v_mV = s["v_mV"][k0:k1]
    t = s["t_s"][k0:k1] - a0
    data_spk = s["spk_t_s"][(s["spk_t_s"] >= a0) & (s["spk_t_s"] < b0)] - a0
    params = json.load(open(os.path.join(CKPT, f"{REP_CELL}_noisefit.json")))["params"]
    model_spk_ms, model_vm = adex.integrate_adex(i_pA, dt * 1e3, tuple(params), return_vm=True)
    model_spk = model_spk_ms / 1e3
    return {"sweep": int(sw), "dt": dt, "t": t, "v_data": v_mV, "v_model": model_vm,
            "data_spk": data_spk, "model_spk": model_spk, "cre": man["cells"][REP_CELL]["cre"],
            "layer": man["cells"][REP_CELL]["layer"]}


def _poly(draw, t, y, x0, x1, ytop, ybot, tmin, tmax, ymin, ymax, color, width=1):
    sx = (x1 - x0) / (tmax - tmin)
    sy = (ybot - ytop) / (ymax - ymin)
    m = (t >= tmin) & (t <= tmax)
    tt, yy = t[m], y[m]
    if len(tt) < 2:
        return
    # decimate to ~ pixel resolution for a crisp line
    step = max(1, len(tt) // (2 * (x1 - x0)))
    pts = [(x0 + (tt[k] - tmin) * sx, ybot - (yy[k] - ymin) * sy) for k in range(0, len(tt), step)]
    draw.line(pts, fill=color, width=width)


def render_real():
    d = _load_real()
    img = Image.new("RGB", (W, H), BG)
    dr = ImageDraw.Draw(img)
    fb, fm, fs = _font(26), _font(17), _font(14)

    dr.text((30, 18), "OBRI Bench 001 - measured vs predicted (held-out Noise-2)", font=fb, fill=AX)
    dr.text((30, 52),
            f"cell {REP_CELL}  {d['cre']} L{d['layer']}  |  sweep {d['sweep']}  |  "
            f"blue = measured recording, orange = own-fit AdEx prediction on the SAME withheld stimulus",
            font=fs, fill=AX)

    tmin, tmax = WIN_REL
    # ---- Panel 1: voltage overlay ----
    x0, x1, yt, yb = 70, W - 30, 100, 420
    vcat = np.concatenate([d["v_data"], d["v_model"]])
    ymin = float(np.nanpercentile(vcat, 0.2)) - 3
    ymax = min(40.0, float(np.nanpercentile(vcat, 99.9)) + 3)
    dr.rectangle([x0, yt, x1, yb], outline=AX)
    for gv in np.linspace(ymin, ymax, 5):
        yy = yb - (gv - ymin) / (ymax - ymin) * (yb - yt)
        dr.line([(x0, yy), (x1, yy)], fill=GRID)
        dr.text((x0 - 55, yy - 7), f"{gv:5.0f}", font=fs, fill=AX)
    dr.text((x0 - 62, yt - 24), "Vm (mV)", font=fm, fill=AX)
    _poly(dr, d["t"], d["v_data"], x0, x1, yt, yb, tmin, tmax, ymin, ymax, DATA_C, 1)
    _poly(dr, d["t"], d["v_model"], x0, x1, yt, yb, tmin, tmax, ymin, ymax, MODEL_C, 1)

    # ---- Panel 2: spike raster (data vs model) + coincidence ----
    rx0, rx1, rt, rb = 70, W - 30, 470, 600
    dr.rectangle([rx0, rt, rx1, rb], outline=AX)
    dr.text((rx0 - 62, rt - 24), "spikes", font=fm, fill=AX)
    sx = (rx1 - rx0) / (tmax - tmin)
    drow = rt + 30
    mrow = rt + 85
    dr.text((rx1 - 230, drow - 20), "measured", font=fs, fill=DATA_C)
    dr.text((rx1 - 230, mrow - 20), "predicted (AdEx)", font=fs, fill=MODEL_C)
    dspk = d["data_spk"][(d["data_spk"] >= tmin) & (d["data_spk"] <= tmax)]
    mspk = d["model_spk"][(d["model_spk"] >= tmin) & (d["model_spk"] <= tmax)]
    for ts in dspk:
        x = rx0 + (ts - tmin) * sx
        dr.line([(x, drow - 12), (x, drow + 12)], fill=DATA_C, width=1)
    for ts in mspk:
        x = rx0 + (ts - tmin) * sx
        dr.line([(x, mrow - 12), (x, mrow + 12)], fill=MODEL_C, width=1)
    # coincidence markers (within Delta = 3 ms): green tick where a model spike matches a data spike
    for ts in mspk:
        if np.any(np.abs(dspk - ts) <= 0.003):
            x = rx0 + (ts - tmin) * sx
            dr.line([(x, drow + 14), (x, mrow - 14)], fill=(0, 150, 0), width=1)
    # time axis
    for gt in np.linspace(tmin, tmax, 5):
        x = rx0 + (gt - tmin) * sx
        dr.line([(x, rb), (x, rb + 5)], fill=AX)
        dr.text((x - 12, rb + 8), f"{gt + EPOCH_START_S:.1f}", font=fs, fill=AX)
    dr.text(((rx0 + rx1) // 2 - 30, rb + 28), "time (s)", font=fm, fill=AX)

    # ---- caption with real committed numbers ----
    cap_y = 650
    dr.text((30, cap_y),
            "green verticals = coincident spikes (|dt| <= 3 ms) -> what the model gets right; "
            "unmatched blue = missed, unmatched orange = extra.", font=fs, fill=AX)
    dr.text((30, cap_y + 24),
            "Full-sweep held-out Gamma (committed run): own-AdEx 0.578  |  within-type template 0.278  "
            "|  reliability ceiling 0.812 (own = 71% of ceiling).", font=fs, fill=AX)
    dr.text((30, cap_y + 48),
            "Honest scope: own>template here is largely EXCITABILITY/operating-point, not timing beyond "
            "cell type (collapses under the matched control -- see baselines.json).", font=fs, fill=(140, 60, 0))
    img.save(OUT)
    return "real"


def render_summary():
    """Fallback: committed-number bar chart (no raw data available -> do not fabricate a trace)."""
    bl = json.load(open(os.path.join(BENCH, "baselines.json")))
    pc = bl["baselines"]["own_adex_fit"]["per_cell"]
    cells = list(pc.keys())
    img = Image.new("RGB", (W, H), BG)
    dr = ImageDraw.Draw(img)
    fb, fm, fs = _font(26), _font(17), _font(13)
    dr.text((30, 18), "OBRI Bench 001 - held-out Noise-2 Gamma (committed baselines)", font=fb, fill=AX)
    dr.text((30, 52), "Raw Allen data not present in this container -> rendering committed numbers "
            "from baselines.json (no trace fabricated).", font=fs, fill=(140, 60, 0))
    x0, yb, yt = 90, 620, 110
    gmax = 0.9
    n = len(cells)
    bw = (W - 140) / n
    for gv in np.linspace(0, gmax, 10):
        yy = yb - gv / gmax * (yb - yt)
        dr.line([(x0, yy), (W - 40, yy)], fill=GRID)
        dr.text((x0 - 50, yy - 7), f"{gv:.1f}", font=fs, fill=AX)
    dr.text((x0 - 60, yt - 26), "Gamma", font=fm, fill=AX)
    for k, c in enumerate(cells):
        bx = x0 + k * bw
        own = pc[c]["gamma_own"]; tmpl = pc[c]["gamma_template"]; ceil = pc[c]["ceiling"]
        dr.rectangle([bx + 6, yb - ceil / gmax * (yb - yt), bx + bw - 6, yb], fill=(225, 225, 225))
        dr.rectangle([bx + 10, yb - tmpl / gmax * (yb - yt), bx + bw / 2 - 2, yb], fill=(20, 90, 200))
        dr.rectangle([bx + bw / 2 + 2, yb - own / gmax * (yb - yt), bx + bw - 10, yb], fill=(210, 70, 20))
        dr.text((bx + 8, yb + 6), c[:6], font=fs, fill=AX)
    dr.text((x0, yb + 34), "grey = reliability ceiling   blue = within-type template   orange = own-fit AdEx",
            font=fs, fill=AX)
    dr.text((x0, yb + 58), "aggregate mean Delta(own-template) = +0.066, cell-bootstrap 95% CI [0.014, 0.133]; "
            "only 2/9 clear per-cell MDE; collapses under operating-point match.", font=fs, fill=(140, 60, 0))
    img.save(OUT)
    return "summary"


def main():
    mode = render_real() if real_trace_available() else render_summary()
    print(f"WROTE {OUT} (mode={mode})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
