"""
GIF / SRM reduced neuron model for OBRI-BENCH-001.

Design (see DESIGN.md):
  Subthreshold membrane is fit by LINEAR REGRESSION to the recorded Noise-1 Vm
  (the lever the reference AdEx's gamma-only objective ignores):
      C dV/dt = -gL (V - EL) + I - Iadapt,   Iadapt(t) = sum_m eta_m(t)
  where eta_m are spike-triggered current components (exponential basis, fixed
  timescales, amplitudes fit by regression). Recovered from the closed-form fit:
      dV/dt = a1*V + a2 + a3*I - sum_m b_m * (spike (x) exp(-s/tau_m))
      C = 1/a3 ; gL = -a1*C ; EL = -a2/a1 ; eta amp_m = b_m * C

  Spike mechanism = adaptive threshold GIF:
      theta(t) = theta_inf + sum of spike-triggered threshold components (exp basis)
      spike when V >= theta ; on spike: V -> Vreset, refractory t_ref,
      eta and threshold components receive their jump.
  The spike-mechanism params {theta_inf, thr-jump amps, Vreset} are fit by
  MAXIMIZING fit-split gamma (metric-aligned), subthreshold filter held fixed.

  Everything is in physical units (mV, pA, pF, nS, ms) so a model fit at dt=0.2 ms
  simulates correctly at the score dt=0.1 ms.

CPU-only, numpy. No data paths, no secrets.
"""
import numpy as np

# fixed exponential timescales (ms) for the spike-triggered current eta and threshold kernels
ETA_TAUS = np.array([3.0, 30.0, 150.0])     # fast reset + medium + slow adaptation current
THR_TAUS = np.array([5.0, 50.0])            # adaptive-threshold components


# --------------------------------------------------------------------------- helpers
def _spike_conv(spk_idx, n, dt_ms, taus):
    """For each tau, the causal convolution of the spike train (unit impulses at
    spk_idx) with exp(-s/tau), evaluated on the full grid. Returns (n, len(taus))."""
    out = np.zeros((n, len(taus)), dtype=np.float64)
    decay = np.exp(-dt_ms / taus)
    state = np.zeros(len(taus))
    si = 0
    spk_idx = np.asarray(spk_idx, dtype=int)
    for k in range(n):
        state *= decay
        # add impulses that occurred at sample k (apply AFTER decay so effect starts next step)
        while si < len(spk_idx) and spk_idx[si] == k:
            state += 1.0
            si += 1
        out[k] = state
    return out


# --------------------------------------------------------------------------- subthreshold fit
def fit_subthreshold(sweeps, exclude_pre_ms=0.5, exclude_post_ms=4.0, ridge=1e-3):
    """Linear regression of dV/dt onto [V, 1, I, eta-basis] using non-spike samples.
    sweeps: list of dicts with i_pA, v_mV, dt_ms, spk_t_ms. Returns param dict."""
    X_list, y_list = [], []
    dt_ms = sweeps[0]["dt_ms"]
    for s in sweeps:
        V = np.asarray(s["v_mV"], float)
        I = np.asarray(s["i_pA"], float)
        n = len(V)
        spk_t = np.asarray(s["spk_t_ms"], float)
        spk_idx = np.round(spk_t / dt_ms).astype(int)
        spk_idx = spk_idx[(spk_idx >= 0) & (spk_idx < n)]
        # dV/dt via centered difference (mV/ms)
        dV = np.zeros(n)
        dV[1:-1] = (V[2:] - V[:-2]) / (2 * dt_ms)
        # eta basis convolutions
        E = _spike_conv(spk_idx, n, dt_ms, ETA_TAUS)   # (n, M)
        # mask: drop spike windows (upstroke + early reset) and trace edges
        keep = np.ones(n, bool)
        keep[:2] = keep[-2:] = False
        wpre = int(exclude_pre_ms / dt_ms)
        wpost = int(exclude_post_ms / dt_ms)
        for k in spk_idx:
            keep[max(0, k - wpre):min(n, k + wpost)] = False
        # also drop clearly suprathreshold samples
        keep &= (V < -20.0)
        Xs = np.column_stack([V, np.ones(n), I, -E])   # note -E so eta amp sign is "current subtracted"
        X_list.append(Xs[keep])
        y_list.append(dV[keep])
    X = np.vstack(X_list)
    y = np.concatenate(y_list)
    # ridge-regularized least squares
    A = X.T @ X + ridge * np.eye(X.shape[1])
    coef = np.linalg.solve(A, X.T @ y)
    a1, a2, a3 = coef[0], coef[1], coef[2]
    b = coef[3:]                                   # eta-basis coefs (on -E, i.e. subtracted current)
    C = 1.0 / a3
    gL = -a1 * C
    EL = -a2 / a1
    eta_amp = b * C                                # pA per unit spike, per component
    return {"C": float(C), "gL": float(gL), "EL": float(EL),
            "eta_taus": ETA_TAUS.tolist(), "eta_amp": eta_amp.tolist(),
            "dt_fit_ms": dt_ms,
            "r_in_Mohm": float(1e3 / gL) if gL != 0 else None}


# --------------------------------------------------------------------------- simulate
def simulate_spikes(params, I_pA, dt_ms, v_init=None):
    """Forward-Euler GIF with adaptive threshold. Returns spike times (ms).
    Scalar-unrolled (3 eta + 2 threshold exponential components) to avoid per-step
    numpy overhead; falls back to the general path for other component counts."""
    eta_taus = params["eta_taus"]; eta_amp = params["eta_amp"]
    thr_taus = params["thr_taus"]; thr_amp = params["thr_amp"]
    if len(eta_taus) == 3 and len(thr_taus) == 2:
        return _sim_3_2(params, I_pA, dt_ms, v_init)
    return _sim_general(params, I_pA, dt_ms, v_init)


def _sim_3_2(params, I_pA, dt_ms, v_init):
    C = params["C"]; gL = params["gL"]; EL = params["EL"]
    et = params["eta_taus"]; ea0, ea1, ea2 = params["eta_amp"]
    tt = params["thr_taus"]; ta0, ta1 = params["thr_amp"]
    theta_inf = params["theta_inf"]; Vreset = params["Vreset"]
    t_ref_ms = params.get("t_ref_ms", 2.0); Vclip = params.get("Vclip", 40.0)
    import math
    ed0 = math.exp(-dt_ms / et[0]); ed1 = math.exp(-dt_ms / et[1]); ed2 = math.exp(-dt_ms / et[2])
    td0 = math.exp(-dt_ms / tt[0]); td1 = math.exp(-dt_ms / tt[1])
    gL_inv_C = gL * dt_ms / C; inv_C = dt_ms / C
    e0 = e1 = e2 = 0.0; h0 = h1 = 0.0
    V = EL if v_init is None else v_init
    ref_steps = int(round(t_ref_ms / dt_ms)); ref = 0
    spk = []
    Ilist = I_pA.tolist() if hasattr(I_pA, "tolist") else list(I_pA)
    for k in range(len(Ilist)):
        e0 *= ed0; e1 *= ed1; e2 *= ed2; h0 *= td0; h1 *= td1
        if ref > 0:
            ref -= 1; V = Vreset; continue
        V += inv_C * (Ilist[k] - (e0 * ea0 + e1 * ea1 + e2 * ea2)) - gL_inv_C * (V - EL)
        if V > Vclip:
            V = Vclip
        if V >= theta_inf + h0 * ta0 + h1 * ta1:
            spk.append(k * dt_ms); V = Vreset
            e0 += 1.0; e1 += 1.0; e2 += 1.0; h0 += 1.0; h1 += 1.0; ref = ref_steps
    return np.asarray(spk, dtype=float)


def _sim_general(params, I_pA, dt_ms, v_init=None):
    C = params["C"]; gL = params["gL"]; EL = params["EL"]
    eta_taus = np.asarray(params["eta_taus"]); eta_amp = np.asarray(params["eta_amp"])
    thr_taus = np.asarray(params["thr_taus"]); thr_amp = np.asarray(params["thr_amp"])
    theta_inf = params["theta_inf"]; Vreset = params["Vreset"]
    t_ref_ms = params.get("t_ref_ms", 2.0); Vclip = params.get("Vclip", 40.0)
    n = len(I_pA); V = EL if v_init is None else v_init
    eta_state = np.zeros(len(eta_taus)); thr_state = np.zeros(len(thr_taus))
    eta_decay = np.exp(-dt_ms / eta_taus); thr_decay = np.exp(-dt_ms / thr_taus)
    inv_C = dt_ms / C; ref_steps = int(round(t_ref_ms / dt_ms)); ref = 0; spk = []
    for k in range(n):
        eta_state *= eta_decay; thr_state *= thr_decay
        if ref > 0:
            ref -= 1; V = Vreset; continue
        V += inv_C * (-gL * (V - EL) + I_pA[k] - eta_state @ eta_amp)
        if V > Vclip:
            V = Vclip
        if V >= theta_inf + thr_state @ thr_amp:
            spk.append(k * dt_ms); V = Vreset
            eta_state += 1.0; thr_state += 1.0; ref = ref_steps
    return np.asarray(spk, dtype=float)
