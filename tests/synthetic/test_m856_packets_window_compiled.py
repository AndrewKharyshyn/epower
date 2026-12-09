"""M856 (analyses/M856_spec.md Rev 3, section 12 test 2): known-answer tests of the compiled packets and window views: the compiled block equals the existing estimator on concatenated records AND an independent re-implementation of one
histogram quantile (with its day interval, documented RNG protocol) and of the median-R interval; drive-share-weighted sensitivity known answer; reconciliation; the verdict is in the payload builder and absent from the display text."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import energy_packets as EP
import window_use as WU
import cadence_compiled as CC

zero_db = {"nComplete": 0, "nBelow1": 0, "whComplete": 0.0, "whBelow1": 0.0, "residualDisc": 0.0, "residualChg": 0.0}


def prec(day, whs, signs=None):
    n = len(whs)
    return {"day": day, "base": {"wh": list(whs), "sign": signs or [1] * n, "dur_s": [10.0] * n, "cens_start": [False] * n, "cens_end": [False] * n}, "db1": zero_db, "db2": zero_db, "db5": zero_db}


days = ["2026-02-%02d" % d for d in range(1, 9)]
fast = [prec(days[i], [2.0 + 0.5 * i, 5.0, 11.0 + i]) for i in range(5)]
slow = [prec(days[3 + i], [3.0 + 0.4 * i, 7.0, 40.0 + 3 * i, 60.0]) for i in range(5)]
cf, cs_, cu = EP.stratum_block(fast), EP.stratum_block(slow), EP.stratum_block(fast + slow)
assert cu["nDrives"] == cf["nDrives"] + cs_["nDrives"] == 10 and cu["nRunsAll"] == cf["nRunsAll"] + cs_["nRunsAll"] == 35 and cu["nDays"] == 8   # days 4-5 shared: one cluster each


def indep_q(values_by_day, q):
    """independent histogram quantile: bin = floor((log10(x) + 4) / 0.02); first bin whose cumulative count reaches q * total; value 10 ** (edge + 0.01)"""
    allv = [x for d in values_by_day.values() for x in d]
    b = np.floor((np.log10(np.clip(np.array(allv), 1e-4, 1e4)) + 4.0) / 0.02 + 1e-9).astype(int)
    nb = 400
    h = np.bincount(b, minlength=nb)
    c = np.cumsum(h)
    k = int(np.searchsorted(c, q * c[-1]))
    return float(10 ** (-4.0 + 0.02 * k + 0.01))


by = {}
for r in fast + slow:
    by.setdefault(r["day"], []).extend(r["base"]["wh"])
pt = indep_q(by, 0.5)
assert abs(cu["overall"]["energyWh"]["completeOnly"]["median"]["value"] - round(pt, 4)) < 1e-3, (cu["overall"]["energyWh"]["completeOnly"]["median"], pt)
# interval of the median under the documented protocol (days resampled, per-day histograms summed)
ud = sorted(by)
def hist_of(v):
    b = np.floor((np.log10(np.clip(np.array(v), 1e-4, 1e4)) + 4.0) / 0.02 + 1e-9).astype(int); return np.bincount(b, minlength=400)
H = np.array([hist_of(by[d]) for d in ud])
idx = np.random.default_rng(42).integers(0, len(ud), size=(4000, len(ud)))
def qh(h, q):
    c = np.cumsum(h); k = int(np.searchsorted(c, q * c[-1])); return 10 ** (-4.0 + 0.02 * k + 0.01)
bs = [qh(H[r].sum(0), 0.5) for r in idx]
lo, hi = np.quantile(bs, [0.025, 0.975])
ci = cu["overall"]["energyWh"]["completeOnly"]["median"]["ci95"]
assert ci is not None and abs(ci[0] - round(float(lo), 4)) < 2e-3 and abs(ci[1] - round(float(hi), 4)) < 2e-3, (ci, lo, hi)
# envelope within one bin
assert CC.hist_in_bins(cu["overall"]["energyWh"]["completeOnly"]["median"]["value"], cf["overall"]["energyWh"]["completeOnly"]["median"]["value"], cs_["overall"]["energyWh"]["completeOnly"]["median"]["value"])
assert CC.hist_in_bins(10.0, 10.0, 10.0) and not CC.hist_in_bins(20.0, 10.0, 12.0)

# drive-share-weighted known answer: fast 3 drives x 2 runs at 5 Wh, slow 2 drives x 50 runs at 50 Wh: natural median is the slow value, the drive-share-weighted median the fast value
fa = [prec(days[i], [5.0, 5.0]) for i in range(3)]; sl = [prec(days[i + 3], [50.0] * 50) for i in range(2)]
assert abs(EP.stratum_block(fa + sl)["overall"]["energyWh"]["completeOnly"]["median"]["value"] - 50.0) < 3.0
ws = CC.weighted_packet_sensitivity(EP, fa, sl)
assert ws["driveShare"] == {"fast": 0.6, "slow": 0.4} and abs(ws["rows"]["overall"]["energyWh"]["median"]["value"] - 5.0) < 0.2, ws["rows"]["overall"]["energyWh"]["median"]

# window: compiled median R and its interval
def wrec(day, kwh_up, gross, soc0=50.0, soc1=60.0, dur=900.0):
    ex = {"upper": kwh_up / 3.0, "lower": kwh_up / 3.5, "netSegSum": 0.0, "nSeg": 1, "supportedS": dur, "gapS": 0.0, "gapShare": 0.0}
    return {"day": day, "file": day + "x", "rec": {"ah": ex, "kwh": dict(ex, upper=kwh_up, lower=kwh_up * 0.9), "kwhOff": kwh_up, "kwhOff2p": kwh_up}, "socMin": soc0, "socMax": soc1, "gross": gross, "durationS": dur, "iOff": 0.0, "vMed": 330.0}
wf = [wrec(days[i], 0.5 + 0.05 * i, 1.6 + 0.1 * i) for i in range(6)]; wsl = [wrec(days[2 + i], 0.4 + 0.04 * i, 1.0 + 0.2 * i) for i in range(6)]
soc = {"widthPoints": 30.0}
bf, bs_, bu = WU.stratum_block(wf, soc), WU.stratum_block(wsl, soc), WU.stratum_block(wf + wsl, soc)
assert bu["nDrives"] == 12 and bu["nDays"] == 8
Rv = np.array([r["gross"] / r["rec"]["kwh"]["upper"] for r in wf + wsl]); dd = [r["day"] for r in wf + wsl]
assert abs(bu["throughputOverExcursion"]["median"] - round(float(np.median(Rv)), 3)) < 1e-9
uds = sorted(set(dd)); byd = {u: Rv[[i for i, d in enumerate(dd) if d == u]] for u in uds}
idx = np.random.default_rng(42).integers(0, len(uds), size=(4000, len(uds)))
b2 = [np.median(np.concatenate([byd[uds[j]] for j in row])) for row in idx]
l2, h2 = np.quantile(b2, [0.025, 0.975])
assert bu["throughputOverExcursion"]["ci95"] == [round(float(l2), 3), round(float(h2), 3)], (bu["throughputOverExcursion"]["ci95"], l2, h2)
assert CC.pooled_pct_in_gap(Rv, float(np.median(Rv)), float(np.median(Rv[:6])), float(np.median(Rv[6:])))
# the verdict is computed in the payload block and is absent from the display text
assert "verdictAtCap2.1" in bu["throughputOverExcursion"]
import io
src = open("xtrail_summary.jsx", encoding="utf-8").read() if os.path.exists("xtrail_summary.jsx") else ""
assert "verdictAtCap" not in src.split("data-window-compiled")[1][:4000] if "data-window-compiled" in src else True
# F7 evaluation across subsets or notApplicable
assert CC.f7_spread([10.0, 49.9])["flag"] is False and CC.f7_spread([10.0, 50.1])["flag"] is True and CC.f7_spread([30.0])["status"] == "notApplicable"
print("test_m856_packets_window_compiled: OK")
