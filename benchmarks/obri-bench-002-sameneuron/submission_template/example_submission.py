"""
OBRI Bench 002 -- example submission (the reference fingerprint builder).

A submission exposes one function:

    build_fingerprints(session_files, cellreg) -> (Zs, PD, REL)
        session_files: sorted list of this cohort's NWB paths (earlier -> later)
        cellreg:       global-ROI x session identity LABEL table (int; -1 = absent)
        returns:
          Zs : (n_global_cells, n_sessions, NB) PD-removed, von-Mises-mu-aligned,
               z-scored SHAPE tensor (NaN where a cell is absent in a session)
          PD : (n_global_cells, n_sessions) preferred direction (radians)
          REL: (n_global_cells, n_sessions) reliability (tuning mean vector length)

evaluate.py feeds (Zs, PD, REL) to the FROZEN metric confirm_676.score (gates A+B +
the within-band shuffled-identity null) and runs the HD-shuffle artifact control.

This example reuses the committed reference extractor confirm_676.extract_cohort
VERBATIM -> it reproduces the committed reference gate numbers. A real submission
replaces the fingerprint with its own (e.g. richer graded-amplitude + multi-feature
descriptors) to try to raise the effect size past gate B under the matched distractor.
"""
import os
import sys

EXP = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..",
                                   "experiments", "EXP-LONGITUDINAL-INDIV"))


def build_fingerprints(session_files, cellreg):
    if EXP not in sys.path:
        sys.path.insert(0, EXP)
    import confirm_676 as C
    # reference fingerprint: PD-removed von-Mises-mu-aligned z-scored SHAPE (hd_shift=False)
    Zs, PD, REL = C.extract_cohort(session_files, cellreg, hd_shift=False)
    return Zs, PD, REL
