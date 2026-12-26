"""M924 (analyses/M924_spec.md Rev 2): known-answer tests of the pure kernels of tools/cell_spread_support.py on toy series (no raw data), plus a static guard on the live tree:
the unfloored ranked record equals the legacy Records row population (argmax of the master column)."""
import os, sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import cell_spread_support as S

T0 = pd.Timestamp("2026-01-01 12:00:00")
ts = lambda *ms: np.array([T0 + pd.Timedelta(milliseconds=m) for m in ms])

# 1. pairing is LEFT-keyed on Vmax, tolerance inclusive (300 ms), an exact tie takes the BACKWARD Vmin sample, a Vmin sample may be reused
t = ts(0, 1000, 2000)
p = S.build_pairs(ts(0, 1000), [3.6, 3.7], [3.5, 3.5], [100.0, 100.0])        # Vmax at 0 and 1000, Vmin at 0 and 1000 (same timestamps)
assert list(np.round(p["spread_mv"], 3)) == [100.0, 200.0], p
# the public function takes aligned vectors (one frame, NaN where a PID is not logged): rows = union of times
rows = sorted(set(list(ts(0, 300, 1000))))
tt = np.array(rows)
vmax = [3.6, np.nan, 3.7]; vmin = [np.nan, 3.5, np.nan]; cur = [80.0, np.nan, 80.0]
p = S.build_pairs(tt, vmax, vmin, cur)
assert len(p) == 1 and abs(p["spread_mv"].iloc[0] - 100.0) < 1e-6 and abs(p["vskew_ms"].iloc[0] - 300.0) < 1e-6, p
# 300.001 ms is outside
tt2 = np.array(list(ts(0, 301)) + list(ts(1000)))
p = S.build_pairs(tt2, [3.6, np.nan, np.nan], [np.nan, 3.5, np.nan], [80.0, np.nan, np.nan])
assert p is None, p
# tie: Vmin at -100 and +100 ms around the Vmax sample: the backward sample is taken
tt3 = np.array(list(ts(-100, 0, 100)))
p = S.build_pairs(tt3, [np.nan, 3.6, np.nan], [3.5, np.nan, 3.4], [80.0, 80.0, 80.0])
assert abs(p["spread_mv"].iloc[0] - 100.0) < 1e-6, p
# a Vmin sample may be reused by two Vmax samples
tt4 = np.array(list(ts(0, 100, 200)))
p = S.build_pairs(tt4, [3.6, np.nan, 3.7], [np.nan, 3.5, np.nan], [80.0, 80.0, 80.0])
assert list(np.round(p["spread_mv"], 3)) == [100.0, 200.0], p

# 2. range filter [2, 5] V and the current artifact gate (|I| < 900 A): out-of-range samples never pair
p = S.build_pairs(ts(0, 1000), [6.0, 3.6], [3.5, 3.5], [80.0, 80.0])
assert len(p) == 1 and abs(p["spread_mv"].iloc[0] - 100.0) < 1e-6, p
p = S.build_pairs(ts(0, 1000), [3.6, 3.6], [3.5, 3.5], [950.0, 80.0])
assert len(p) == 2 and list(p["I"]) == [80.0, 80.0] and abs(p["iskew_ms"].iloc[0] - 1000.0) < 1e-6, p      # the 950 A sample is gated out, so the first pair takes the nearest remaining sample (1000 ms away)

# 3. loaded / low-current, inverted pairs, current missing -> not loaded
tt = np.array(list(ts(0, 1000, 2000, 9000)))      # the last pair has no current sample within 1500 ms: discarded, not loaded
p = S.build_pairs(tt, [3.6, 3.5, 3.6, 3.6], [3.5, 3.6, 3.5, 3.5], [60.0, 60.0, 2.0, np.nan])
st = S.drive_stats(p)
assert st["nLoaded"] == 2 and st["nLowCurrent"] == 1 and st["nInverted"] == 1 and st["nNoInv"] == 1 and st["nPairs"] == 3, st
assert abs(st["max"] - 100.0) < 1e-6 and S.support_class(st["nLoaded"]) == "thin"

# 4. events: the gap rule is inclusive at the limit (5 s joins, 5.001 s splits; 10 s sensitivity)
tsec = np.array([0.0, 1.0, 6.0, 12.0, 30.0])
assert S._events(tsec, 5.0) == 3 and S._events(tsec, 10.0) == 2 and S._events(np.array([0.0, 5.0]), 5.0) == 1 and S._events(np.array([0.0, 5.001]), 5.0) == 2 and S._events(np.array([]), 5.0) == 0

# 5. support classes at the boundaries
assert [S.support_class(n) for n in (1, 19, 20, 49, 50, 800)] == ["thin", "thin", "limited", "limited", "supported", "supported"]

# 6. histogram quantile equals numpy linear on values held in 0.1 mV bins; negatives are kept
rng = np.random.default_rng(3)
for _ in range(40):
    v = np.rint(rng.normal(15, 9, int(rng.integers(5, 400))) * 10) / 10.0
    off = int(np.rint(v.min() * 10)) - 1
    h = np.bincount(np.rint(v * 10).astype(int) - off, minlength=int(np.rint(v.max() * 10)) - off + 2)
    for q in (0.5, 0.95):
        assert abs(S.hist_quantile(h, off, q) - np.quantile(v, q)) < 1e-9, (q, S.hist_quantile(h, off, q), np.quantile(v, q))
assert S.hist_quantile(np.zeros(5, int), 0, 0.5) is None

# 7. the tight subset: a missing neighbouring current sample leaves it; skews above the limits leave it
tt = np.array(list(ts(0, 1000, 2000)))
p = S.build_pairs(tt, [3.6, 3.6, 3.6], [3.5, 3.5, 3.5], [60.0, 60.0, 60.0])
st = S.drive_stats(p)
assert st["nTight"] == 2 and st["tightMask"] == [1, 1, 0], st              # last gated current sample at or before / first after the pair time: the last pair has none after, so it leaves the tight subset

# 8. the unfloored ranked record is the legacy Records row population; the floors exclude thin drives; ties go to the earliest file
recs = [{"file": "b", "p95": 50.0, "nLoaded": 3}, {"file": "a", "p95": 50.0, "nLoaded": 3}, {"file": "c", "p95": 40.0, "nLoaded": 25}, {"file": "d", "p95": 30.0, "nLoaded": 80}]
assert [x[1] for x in S.candidates(recs, 1)][:2] == ["a", "b"]
assert [x[1] for x in S.candidates(recs, 20)] == ["c", "d"] and [x[1] for x in S.candidates(recs, 50)] == ["d"]
dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file", "cell_spread_loaded_p95_mv", "n_loaded_spread_samples"], low_memory=False)
dm = dm[dm["cell_spread_loaded_p95_mv"].notna()]
top = dm.loc[dm["cell_spread_loaded_p95_mv"].idxmax()]
import json
A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
row = next(r for r in A["records"] if r["metric"] == "Cell spread under load (per-drive p95)")
assert row.get("former", row)["value"] == "%.0f mV" % top["cell_spread_loaded_p95_mv"], (row["value"], top.to_dict())      # M976: the row shows the record with the 20-pair floor, the unfloored value is its former value
# 9. delta-report helpers (Director): a changed floored winner and a near-tie are flags; a clear margin is not
import delta_report as D
arr = {"cellSpreadSupport": {"records": {"floor20": {"drive": "a", "runnerUpOtherDay": {"marginMv": 0.2}}, "floor50": {"drive": "a", "runnerUpOtherDay": {"marginMv": 1.0}}}}}
assert D.readings_of(arr) == {"cellSpreadSupport.floor20.winner": "a", "cellSpreadSupport.floor50.winner": "a"}
fl = D.cell_spread_margin_flags(arr)
assert len(fl) == 1 and "floor20" in fl[0] and "near-tie" in fl[0], fl                  # 1.0 mV is not below the limit
assert D.reading_flags({"cellSpreadSupport.floor20.winner": "a"}, {"cellSpreadSupport.floor20.winner": "b"}) == ["cellSpreadSupport: winner changed (cellSpreadSupport.floor20.winner: a -> b)"]
assert D.reading_flags({"cellSpreadSupport.floor20.winner": "a"}, {"cellSpreadSupport.floor20.winner": "a"}) == []
assert D.reading_flags({"powerFade.E0": "x"}, {"powerFade.E0": "y"}) == ["powerFade: reading changed (powerFade.E0: x -> y)"]    # the existing wording is unchanged
print("test_m924_cell_spread: OK (legacy record %.1f mV on %d loaded pairs)" % (top["cell_spread_loaded_p95_mv"], top["n_loaded_spread_samples"]))
