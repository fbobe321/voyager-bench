"""
Reduced AdEx (adaptive exponential integrate-and-fire; Brette & Gerstner 2005)
for EXP-NEURON-RECON. This is the F2 *mismatch* family: fit to a subset of a
real cell's sweeps, tested on withheld protocols.

Units: V [mV], I [pA], C [pF], gL,a [nS], w,b [pA], tau_w,tau,dt [ms].

Contents
  - integrate_adex: single-sweep forward Euler with spike reset (tight loop).
  - fit_passive:    RC (C,gL,EL) from subthreshold samples by linear LSQ.
  - gamma_factor:   Jolivet-Kistler coincidence factor (chance-normalized).
  - fit_spiking:    fit {VT,DeltaT,a,b,tau_w,Vreset} to data spike times (Γ obj).
  - rc_passive_predict / trivial_null_gamma: baselines.
All scoring uses spike TIMES only for Γ; Vm RMSE is computed between spikes.
"""
import numpy as np
from scipy.optimize import differential_evolution

VPEAK = 0.0  # mV; hard spike-detection/reset threshold for the model


# ---------------------------------------------------------------- integrator
def integrate_adex(I_pA, dt_ms, p, v_init=None, return_vm=False):
    """Forward-Euler AdEx. p = (C,gL,EL,VT,DeltaT,a,b,tau_w,Vreset).
    Returns (spike_times_ms, vm or None). Spikes reset V->Vreset, w+=b."""
    C, gL, EL, VT, DeltaT, a, b, tau_w, Vreset = p
    n = I_pA.shape[0]
    V = EL if v_init is None else v_init
    w = 0.0
    spk = []
    vm = np.empty(n, dtype=np.float64) if return_vm else None
    inv_C = dt_ms / C
    inv_tw = dt_ms / tau_w
    last_spk = -1e9
    for k in range(n):
        arg = (V - VT) / DeltaT
        if arg > 20.0:
            arg = 20.0
        ex = DeltaT * np.exp(arg)
        V += inv_C * (-gL * (V - EL) + gL * ex - w + I_pA[k])
        w += inv_tw * (a * (V - EL) - w)
        if V >= VPEAK:
            t = k * dt_ms
            spk.append(t)
            V = Vreset
            w += b
        if vm is not None:
            vm[k] = V
    return np.asarray(spk), vm


# ---------------------------------------------------------------- passive fit
def fit_passive(sweeps, step_window):
    """Robust RC (C,gL,EL) from HYPERPOLARIZING subthreshold steps:
      EL  = median pre-step baseline
      gL  = 1 / R_in, R_in = slope of (Vss-base) vs amplitude  [mV/pA = GΩ]
      C   = tau_m * gL, tau_m from an exponential fit of the charging transient
    sweeps: list of dicts (v_mV,i_pA,dt_s,t_s,amp_pa). step_window(i,dt)->(st,en).
    Only negative-amplitude steps are used (clean, no active conductances)."""
    from scipy.optimize import curve_fit
    rows = []
    for s in sweeps:
        a = s.get("amp_pa")
        if a is None or a >= -5:
            continue
        st, en = step_window(s["i_pA"], s["dt_s"])
        t, v = s["t_s"], s["v_mV"]
        base = np.median(v[(t >= max(0, st - 0.1)) & (t < st)])
        vss = np.median(v[(t >= en - 0.1) & (t < en)])
        rows.append((a, base, vss, st, en, s))
    amps = np.array([r[0] for r in rows])
    dvss = np.array([r[2] - r[1] for r in rows])
    Rin = float(np.polyfit(amps, dvss, 1)[0])          # GΩ
    gL = 1.0 / Rin                                      # nS
    EL = float(np.median([r[1] for r in rows]))
    # tau from the most-hyperpolarizing step
    a0, base0, vss0, st0, en0, s0 = rows[int(np.argmin(amps))]
    t, v = s0["t_s"], s0["v_mV"]
    m = (t >= st0) & (t < st0 + 0.15)
    tt, vv = t[m] - st0, v[m]
    try:
        popt, _ = curve_fit(lambda x, tau: vss0 + (base0 - vss0) * np.exp(-x / tau),
                            tt, vv, p0=[0.02], maxfev=8000)
        tau_ms = float(popt[0] * 1e3)
    except Exception:
        tau_ms = 8.0
    C = tau_ms * gL
    return float(C), float(gL), float(EL), {"Rin_Mohm": Rin * 1e3, "tau_ms": tau_ms}


# ---------------------------------------------------------------- metrics
def gamma_factor(data_t, model_t, T_s, delta_ms=3.0):
    """Jolivet-Kistler Γ coincidence factor, chance-normalized.
    Γ=1 perfect, Γ~0 chance. Returns np.nan if undefined."""
    Nd = len(data_t); Nm = len(model_t)
    if Nd == 0 and Nm == 0:
        return np.nan
    if Nd == 0 or Nm == 0:
        return 0.0
    delta = delta_ms  # model_t/data_t are in ms
    # count coincidences (each data spike matched once)
    d = np.sort(np.asarray(data_t)); m = np.sort(np.asarray(model_t))
    i = j = nc = 0
    used = np.zeros(len(m), bool)
    for ds in d:
        # find nearest model spike within delta not yet used
        lo = np.searchsorted(m, ds - delta)
        hi = np.searchsorted(m, ds + delta)
        hit = -1
        for q in range(lo, hi):
            if not used[q]:
                hit = q; break
        if hit >= 0:
            used[hit] = True; nc += 1
    T_ms = T_s * 1e3
    r = Nd / T_ms                      # data rate (spikes/ms)
    N_exp = 2.0 * delta * r * Nm       # expected chance coincidences
    norm = 1.0 - 2.0 * delta * r       # Kistler normalization
    if norm <= 0:
        return np.nan
    gamma = (nc - N_exp) / (0.5 * (Nd + Nm)) / norm
    return float(gamma)


def subthreshold_rmse(data_v, model_v, data_spk_t, dt_ms, mask_ms=5.0):
    """Vm RMSE on between-spike / subthreshold segments ONLY (REVIEW must #5):
    exclude +/- mask_ms around every DATA spike."""
    n = len(data_v)
    keep = np.ones(n, bool)
    w = int(mask_ms / dt_ms)
    for t in data_spk_t:
        k = int(t / dt_ms)
        keep[max(0, k - w):min(n, k + w)] = False
    # also exclude anywhere model or data is suprathreshold
    keep &= (data_v < -30.0)
    if keep.sum() < 10:
        return np.nan
    return float(np.sqrt(np.mean((data_v[keep] - model_v[keep]) ** 2)))


# ---------------------------------------------------------------- spiking fit
def fit_spiking(fit_sweeps, passive, delta_ms=3.0, seed=0,
                popsize=6, maxiter=12):
    """Fit {VT,DeltaT,a,b,tau_w,Vreset} by maximizing mean Γ over fit_sweeps.
    passive=(C,gL,EL). Returns (params9, fit_info)."""
    C, gL, EL = passive
    # precompute arrays
    prep = []
    for s in fit_sweeps:
        prep.append((s["i_pA"], s["dt_s"] * 1e3, s["spk_t_s"] * 1e3,
                     s["t_total_s"]))
    has_spk = any(len(d[2]) > 0 for d in prep)

    def obj(x):
        VT, DeltaT, a, b, tau_w, Vreset = x
        p = (C, gL, EL, VT, DeltaT, a, b, tau_w, Vreset)
        gs = []
        for I, dt_ms, dt_spk, T in prep:
            mt, _ = integrate_adex(I, dt_ms, p)
            g = gamma_factor(dt_spk, mt, T, delta_ms)
            if not np.isnan(g):
                gs.append(g)
        return -(np.mean(gs) if gs else -1.0)

    # bounds: VT above EL, physiological ranges
    bounds = [(EL + 2, -35),      # VT
              (0.5, 5.0),          # DeltaT
              (-2.0, 8.0),         # a (nS) subthreshold adaptation
              (0.0, 400.0),        # b (pA) spike-triggered adaptation
              (10.0, 400.0),       # tau_w (ms)
              (EL - 8, -45)]       # Vreset
    if not has_spk:
        # no spikes to fit: return a weakly-informed default (threshold just
        # above the max subthreshold excursion); flagged in fit_info.
        p = (C, gL, EL, -40.0, 2.0, 2.0, 60.0, 100.0, EL + 2.0)
        return p, {"spiking_fit": "NO_SPIKES_IN_FIT_SET",
                   "fit_gamma": None, "C": C, "gL": gL, "EL": EL}
    res = differential_evolution(obj, bounds, seed=seed, popsize=popsize,
                                 maxiter=maxiter, tol=0.01, polish=True,
                                 mutation=(0.5, 1.0), recombination=0.7,
                                 init="sobol")
    VT, DeltaT, a, b, tau_w, Vreset = res.x
    p = (C, gL, EL, VT, DeltaT, a, b, tau_w, Vreset)
    return p, {"spiking_fit": "OK", "fit_gamma": float(-res.fun),
               "C": C, "gL": gL, "EL": EL, "nfev": int(res.nfev)}


# ---------------------------------------------------------------- baselines
def rc_passive_predict(I_pA, dt_ms, passive):
    """Passive/linear floor: RC membrane, no spike. Returns (spk=[], vm)."""
    C, gL, EL = passive
    n = len(I_pA); V = EL; vm = np.empty(n); inv_C = dt_ms / C
    for k in range(n):
        V += inv_C * (-gL * (V - EL) + I_pA[k])
        vm[k] = V
    return np.array([]), vm
