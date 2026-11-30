"""
EXP-NEURON-RECON loader — extends the EXP-MAMM-NEURON01 ephys-loading approach
to ALL protocol classes in the held Allen Cell-Types NWB-v1 files.

SI-UNIT QUIRK (load-bearing, preserved from EXP-MAMM-NEURON01/allen_loader note):
  NWB-v1 from the Allen Cell Types DB stores the stimulus in AMPERES and the
  response in VOLTS directly. The HDF5 `conversion` attribute is spurious and
  must NOT be applied. AllenSDK's NwbDataSet.get_sweep() returns the raw stored
  arrays, so we simply scale:  response[V] * 1e3 -> mV ,  stimulus[A] * 1e9 -> nA
  (equivalently *1e12 -> pA). Verified 2026-11-27: resting Vm ~ -75 mV, 70 pA
  step -> stimulus raw 7.0e-11 A.

This module reads sweeps for every protocol class (Long Square, Ramp,
Ramp-to-Rheobase, Noise 1/2, Short Square, Short Square - Triple,
Square - 2s Suprathreshold, Square - 0.5ms Subthreshold) and returns
time/Vm/I arrays plus detected spike times, with optional decimation.
"""
import os
import numpy as np
from allensdk.core.nwb_data_set import NwbDataSet

# Portable data location: override with OBRI_DATA_DIR (holds the per-dataset subdirs); defaults to the
# repo-relative data/raw/allen_celltypes. No internal absolute path is baked into this public module.
_REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR = os.path.join(os.environ.get("OBRI_DATA_DIR", os.path.join(_REPO, "data", "raw")), "allen_celltypes")


def _dec(s):
    return s.decode() if isinstance(s, bytes) else s


class Cell:
    def __init__(self, cell_id, data_dir=DATA_DIR):
        self.cell_id = str(cell_id)
        self.path = f"{data_dir}/{self.cell_id}_ephys.nwb"
        self.nwb = NwbDataSet(self.path)
        self._index = None

    def index(self):
        """Return list of dicts {sweep, protocol, amp_pa} for every sweep."""
        if self._index is not None:
            return self._index
        rows = []
        for sw in sorted(self.nwb.get_sweep_numbers()):
            try:
                md = self.nwb.get_sweep_metadata(sw)
            except Exception:
                md = {}
            rows.append({
                "sweep": int(sw),
                "protocol": _dec(md.get("aibs_stimulus_name")),
                "amp_pa": (None if md.get("aibs_stimulus_amplitude_pa") is None
                           else float(md.get("aibs_stimulus_amplitude_pa"))),
            })
        self._index = rows
        return rows

    def sweeps_of(self, protocol):
        return [r for r in self.index() if r["protocol"] == protocol]

    def load_sweep(self, sw, decimate=1, spike_thr_mV=-20.0, refractory_ms=2.0):
        """Load one sweep. Returns dict with SI-corrected arrays.

        decimate: keep every Nth sample (applied AFTER full-rate spike detection).
        Spikes are detected on the FULL-RATE recorded Vm (upward crossing of
        spike_thr_mV with a refractory period), so decimation never moves a spike.
        """
        swd = self.nwb.get_sweep(int(sw))
        hz = float(swd["sampling_rate"])
        v_mV = np.asarray(swd["response"], dtype=np.float64) * 1.0e3   # V  -> mV
        i_pA = np.asarray(swd["stimulus"], dtype=np.float64) * 1.0e12  # A  -> pA
        dt_full = 1.0 / hz
        t_full = np.arange(v_mV.size) * dt_full
        # spike detection at full rate (upward threshold crossing + refractory)
        spk_t = self._detect_spikes(t_full, v_mV, spike_thr_mV, refractory_ms, hz)
        if decimate > 1:
            v = v_mV[::decimate]
            i = i_pA[::decimate]
            t = t_full[::decimate]
            dt = dt_full * decimate
        else:
            v, i, t, dt = v_mV, i_pA, t_full, dt_full
        return {
            "sweep": int(sw), "hz": hz, "dt_s": dt,
            "t_s": t, "v_mV": v, "i_pA": i,
            "spk_t_s": spk_t, "t_total_s": float(t_full[-1]),
        }

    @staticmethod
    def _detect_spikes(t, v, thr, refr_ms, hz):
        above = v >= thr
        cross = np.where((~above[:-1]) & (above[1:]))[0] + 1
        if cross.size == 0:
            return np.array([], dtype=np.float64)
        refr = refr_ms * 1e-3
        out = [t[cross[0]]]
        for idx in cross[1:]:
            if t[idx] - out[-1] >= refr:
                out.append(t[idx])
        return np.asarray(out, dtype=np.float64)

    @staticmethod
    def step_window(i_pA, dt_s, thresh_pa=5.0):
        """Return (start_s, end_s) of the main (last contiguous) step in a
        Long-Square / Square stimulus."""
        nz = np.nonzero(np.abs(i_pA) > thresh_pa)[0]
        if nz.size < 2:
            return (0.0, float(len(i_pA) * dt_s))
        gaps = np.where(np.diff(nz) > 1)[0]
        start = int(nz[gaps[-1] + 1]) if gaps.size else int(nz[0])
        end = int(nz[-1])
        return (start * dt_s, end * dt_s)


if __name__ == "__main__":
    for cid in ["488386504", "531526539"]:
        c = Cell(cid)
        from collections import Counter
        prot = Counter(r["protocol"] for r in c.index())
        print(cid, dict(prot))
        s = c.load_sweep(c.sweeps_of("Long Square")[-1]["sweep"], decimate=5)
        print("  LS last: Vm range %.1f..%.1f mV, I max %.0f pA, nspk=%d, dt=%.1e s"
              % (s["v_mV"].min(), s["v_mV"].max(), np.abs(s["i_pA"]).max(),
                 len(s["spk_t_s"]), s["dt_s"]))
