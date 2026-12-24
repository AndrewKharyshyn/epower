"""M951 S1 (analyses/M951_spec.md): the ONE substitution point for the rule-dependent master columns, in the manner of tools/exposure_frame.py.

r0: the very same DataFrame object (the master is on r0). c1: a copy whose gross, charge-bucket, share, gtc and fce columns come from throughput_c1.csv.
drive_master.csv is never written. A drive with a finite master value and no sidecar row is a coverage error, never an r0 fallback. Not wired into any build until stage S2.
"""
import os
import sys

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import throughput_rule as TR      # noqa: E402

SIDECAR = os.path.join(ROOT, "throughput_c1.csv")
AH_COLS = ("ah_discharge", "ah_charge", "ah_throughput")


class ThroughputCoverageError(RuntimeError):
    pass


def _sidecar(path=None):
    p = path or SIDECAR
    if not os.path.exists(p):
        raise ThroughputCoverageError("sidecar %s missing (tools/throughput_c1.py)" % p)
    sc = pd.read_csv(p, encoding="utf-8")
    if sc["file"].duplicated().any():
        raise ThroughputCoverageError("sidecar has duplicate file keys")
    return sc.set_index("file")


def throughput_frame(dm, rule=None, sidecar_path=None):
    rule = rule or TR.rule_from_env()
    if rule == TR.R0:
        return dm
    if rule != TR.C1:
        raise ValueError("unknown rule %r" % (rule,))
    sc = _sidecar(sidecar_path)
    out = dm.copy()
    replaced = [c for c in TR.REPLACED_COLUMNS if c in out.columns]
    absent = [c for c in replaced if c not in sc.columns]
    if absent:
        raise ThroughputCoverageError("sidecar lacks rule-dependent columns: %r" % absent)
    for c in replaced:
        new = out["file"].map(sc[c])
        missing = out[c].notna() & new.isna()
        if missing.any():
            raise ThroughputCoverageError("%s: %d drives have a master value and no c1 value, e.g. %s" % (c, int(missing.sum()), out.loc[missing, "file"].iloc[0]))
        out[c] = new.where(out[c].notna())
    out.attrs["throughputRule"] = rule
    return out
