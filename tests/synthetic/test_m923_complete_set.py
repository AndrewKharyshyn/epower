"""M923 (analyses/M923_spec.md Rev 2): known-answer tests of the pure kernels of tools/temp_complete_set.py on toy probe series (no raw data)."""
import os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import temp_complete_set as T

S = lambda *xs: np.array([int(round(x * 1e9)) for x in xs], dtype="int64")
ser = lambda **kw: {p: T._valid(S(*[a for a, _ in v]), [b for _, b in v]) for p, v in kw.items()}

# 1. one-probe row: at 10 s only T1 reads 46 C; the others have a complete set near 20 s at 40 C
s = ser(T1=[(10, 46.0), (20, 40.0)], T2=[(19.5, 40.0)], T3=[(20.5, 40.0)], T4=[(21.0, 40.0)])
d = T.drive_stats(s, 3.0)
assert d["Mp"] == 46.0 and d["Mc"] == 40.0, d                                   # the partial row sets Mp, never Mc
assert d["nComplete"] >= 1 and d["nAnchors"] == 5, d
# 2. nearest-sample ties go to the EARLIER sample
v, dt = T.nearest(S(1.0), S(0.0, 2.0), np.array([10.0, 20.0]), 5.0)
assert v[0] == 10.0, v
# 3. tolerance is inclusive and tested in integer ns
v, _ = T.nearest(S(0.0), S(3.0), np.array([1.0]), 3.0); assert v[0] == 1.0
v, _ = T.nearest(S(0.0), S(3.001), np.array([1.0]), 3.0); assert np.isnan(v[0])
# 4. a missing probe column: no complete anchor, Mc is None (not zero), Mp still defined
s = ser(T1=[(0, 30.0), (1, 31.0)], T2=[(0, 30.0)], T3=[(0, 30.0)])
d = T.drive_stats(s, 3.0)
assert d["Mc"] is None and d["nComplete"] == 0 and d["Mp"] is not None, d
# 5. range filter: a reading outside [-40, 90] never becomes a sample
s = ser(T1=[(0, 100.0), (1, 30.0)], T2=[(1, 30.0)], T3=[(1, 30.0)], T4=[(1, 30.0)])
assert len(s["T1"][0]) == 1 and T.drive_stats(s, 3.0)["Mc"] == 30.0
# 6. strong monotonicity in tau: nComplete and Mc are non-decreasing; complete(1 s) is a subset of complete(10 s) with the same m_c
rng = np.random.default_rng(7)
for _ in range(60):
    series = {}
    for p in T.PROBES:
        n = int(rng.integers(5, 40))
        series[p] = T._valid(S(*np.sort(rng.uniform(0, 120, n))), rng.uniform(20, 50, n))
    prev_n, prev_M = -1, -1e9
    comp = {}
    for ta in T.TAUS:
        anchors, V, A = T.union_rule(series, ta)
        c = np.isfinite(V).all(axis=1)
        comp[ta] = (c, V)
        st = T.drive_stats(series, ta)
        assert st["nComplete"] >= prev_n, (ta, st["nComplete"], prev_n)
        if st["Mc"] is not None:
            assert st["Mc"] >= prev_M - 1e-12 or prev_n == 0, (ta, st["Mc"], prev_M)
            prev_M = st["Mc"]
        prev_n = st["nComplete"]
        assert st["Mc"] is None or st["Mc"] <= st["Mp"] + 1e-12                       # Mc_union <= Mp_union
    c1, V1 = comp[1.0]; c10, V10 = comp[10.0]
    assert (c10 | ~c1).all()                                                        # complete(1 s) subset of complete(10 s)
    assert np.allclose(V1[c1], V10[c1])                                              # the same nearest values, hence the same m_c
# 7. legacy rule: base = the FIRST probe present (T2 when T1 is absent); the master rounds to 0.1 C
s = ser(T2=[(0, 30.04), (10, 31.0)], T3=[(1, 32.0)], T4=[(11, 34.0)])
L = T.legacy_rule(s)
assert L["nProbes"] == 3 and L["nRows"] == 2, L
assert L["max"] == round(max((30.04 + 32.0) / 2, (31.0 + 34.0) / 2), 1), L           # row 10 s: T2 31, T4 34 (T3 is >3 s away), mean 32.5
assert L["max"] == 32.5, L
# 8. the T1-anchored complete rule (four probes present) never exceeds the legacy partial maximum: Mc_T1 <= legacy <= Mp_union
for _ in range(60):
    series = {p: T._valid(S(*np.sort(rng.uniform(0, 60, 25))), rng.uniform(20, 50, 25)) for p in T.PROBES}
    L = T.legacy_rule(series)
    if L["Mc_T1"] is not None:
        assert L["Mc_T1"] <= L["max"] + 0.051, L                                     # the master max is rounded to 0.1
    assert L["max"] <= T.drive_stats(series, 3.0)["Mp"] + 0.051
# 9. gradient: hot minus the mean on complete observations, the per-drive peaks and the histogram
s = ser(T1=[(0, 40.0)], T2=[(0, 30.0)], T3=[(0, 30.0)], T4=[(0, 30.0)])
d = T.drive_stats(s, 3.0, hist=True)
assert d["Mc"] == 32.5 and d["hotMax"] == 40.0 and abs(d["hotMinusMeanMax"] - 7.5) < 1e-9 and abs(d["D2"] - 7.5) < 1e-9, d
assert sum(d["hist"]) == 1 and d["hist"][int(7.5 / T.HIST_STEP)] == 1, d["hist"][:5]
# 10. C7: the legacy Records row = the cap-only maximum of the master column; every tie is listed; None / NaN / above-cap values never win
pairs = [("a", 46.0), ("b", 46.0), ("c", 45.9), ("d", None), ("e", float("nan")), ("f", 95.0)]
L = T.legacy_record(pairs)
assert L["value"] == 46.0 and L["drives"] == ["a", "b"] and L["n"] == 3 and L["cap"] == 80.0, L
assert T.legacy_record([("x", None), ("y", 99.0)]) is None
# the same selection on the live master reproduces the legacy Records row of the payload ("Battery temp (pack mean)")
import json
import pandas as pd
dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file", "T_pack_mean_max"], low_memory=False)
live = T.legacy_record(list(zip(dm["file"], dm["T_pack_mean_max"])))
A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
row = next(r for r in A["records"] if r["metric"] == "Battery temp (pack mean)")
assert row.get("former", row)["value"] == "%.0f\u00b0C" % live["value"], (row["value"], live)      # M976: the row shows the complete-set record, the legacy value is its former value
assert row["value"] == "%.2f\u00b0C" % A["temperatureRecordComplete"]["record"]["primary"]["value"], row["value"]
print("test_m923_complete_set: OK (legacy record %.1f C, %d drive(s) at the maximum)" % (live["value"], len(live["drives"])))
