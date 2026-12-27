"""M981 (analyses/M981_spec.md Rev 1) known-answer test of tools/high_speed_engine_load.py: a synthetic drive CSV with hand-computed seconds, the day bootstrap, and the two texts bound to the block."""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
os.chdir(ROOT)
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import numpy as np
import pandas as pd
import high_speed_engine_load as H
import compute_summary_arrays as C


def drive(seg):
    """seg: [(seconds, speed, rpm, pack current as logged (negative = discharge), load)] at 1 Hz -> CSV bytes"""
    rows = [x for n, *x in seg for _ in range(n)]
    d = pd.DataFrame(rows, columns=["speed", "eng_rpm", "I", "eng_load_calc"])
    d.insert(0, "time", ["12:%02d:%02d.000" % (i // 60, i % 60) for i in range(len(d))])
    d["V"] = 300.0
    return d.to_csv(index=False).encode("utf-8")


# 1. seconds and loads: 100 s discharge at load 40, 60 s charge at 50, then seconds outside the definition (engine off, 400 rpm exactly, speed 79 and 121)
r = H.from_bytes(drive([(101, 100, 2000, -10, 40), (60, 100, 2000, 10, 50), (50, 100, 0, -10, 90), (50, 100, 400, -10, 90), (30, 79, 2000, -10, 90), (30, 121, 2000, -10, 90)]))
assert abs(r["discharge"]["s"] - 100) < 1e-6 and abs(r["discharge"]["loadS"] - 4000) < 1e-6, r["discharge"]["s"]         # the first sample has no step before it
assert abs(r["charge"]["s"] - 60) < 1e-6 and abs(r["charge"]["loadS"] - 3000) < 1e-6
assert abs(r["steady"]["s"] - 100) < 1e-6 and set(np.round(r["steady"]["a"], 6)) == {10.0} and set(np.round(r["steady"]["kw"], 6)) == {3.0}
# 2. current above 30 A is power blending, not steady; a zero current belongs to neither arm
r2 = H.from_bytes(drive([(41, 100, 2000, -40, 40), (20, 100, 2000, 0, 40), (20, 100, 2000, -30, 40)]))
assert abs(r2["discharge"]["s"] - 60) < 1e-6 and abs(r2["steady"]["s"] - 20) < 1e-6 and r2["charge"]["s"] == 0


def res(ld, lc, s=100.0):
    f = lambda x: {"s": s, "sLoad": s, "loadS": s * x, "hist": np.histogram([x], bins=H.EDGES, weights=[s])[0].tolist()}
    return {"discharge": f(ld), "charge": f(lc), "steady": {"s": 2.0, "a": [5.0, 9.0], "kw": [1.5, 2.7], "w": [1.5, 0.5]}}


# 3. pooled means, day clusters, both arms resampled by the same days (a constant gap of 2 points gives a zero-width interval; independent draws would not)
b = H.summarise([("2026-01-01", res(40, 38)), ("2026-01-01", res(44, 42)), ("2026-01-02", res(30, 28)), ("2026-01-03", res(60, 58))])
assert b["discharge"]["meanPct"] == 43.5 and b["charge"]["meanPct"] == 41.5 and b["discharge"]["nDrives"] == 4 and b["discharge"]["nDays"] == 3
assert b["differenceOfMeans"]["est"] == 2.0 and b["differenceOfMeans"]["ci95"] == [2.0, 2.0] and b["discharge"]["ci95"][0] < 43.5 < b["discharge"]["ci95"][1]
assert b["steadyDischargeCurrent"]["medianA"] == {"est": 5.0, "ci95": [5.0, 5.0], "iqr": [5.0, 5.0]} and b["loadCoverage"] == {"discharge": 1.0, "charge": 1.0}
assert H.quantile(np.histogram([10.1, 20.1], bins=H.EDGES, weights=[94, 6])[0], .95) == 20.25 and H.quantile(np.histogram([10.1, 20.1], bins=H.EDGES, weights=[96, 4])[0], .95) == 10.25
assert not C.hs_load_ci_includes_zero(b)

# 4. the texts: no block -> no load clause and no typed number; a block -> its numbers; an interval without 0 -> no "no difference" clause
A = json.load(open("summary_arrays.json", encoding="utf-8"))
m, n, L = A["meta"], A["meta"]["totalDrives"], A[H.KEY]
bare = C._risk_discharge_detail(m, n, None)
assert "calculated engine load" not in bare and "averages" not in bare and "no difference of the means is resolved" not in C._risk_discharge_detail(m, n, b)
assert A["riskDischargeShare"]["detail"] == C._risk_discharge_detail(m, n, L) and "no difference of the means is resolved" in A["riskDischargeShare"]["detail"]
note = next(x for x in A["records"] if x["metric"] == H.RECORD)["note"]
assert C.refresh_record_load_clause(note, L) == note and C._record_load_clause(L) in note
gone = C.refresh_record_load_clause(note, None)
assert "engine load" not in gone and C.refresh_record_load_clause(gone, L) == note
for t in (A["riskDischargeShare"]["detail"], note, bare):
    assert not re.search(r"38%|43%|headroom|identical|indistinguishable|monotonic|0\.61|0\.47|0\.36|architectural|SoC steering|acceleration", t), t

assert "p95 about %.0f%%" % L["discharge"]["p95Pct"] in note and "p95 about %.0f%%" % L["charge"]["p95Pct"] in A["riskDischargeShare"]["detail"]

# 5. payload block against the committed master, and the stage is wired in before the Records stage
assert L["masterMd5"] == __import__("hashlib").md5(open("drive_master.csv", "rb").read()).hexdigest() and L["definition"] == H.DEFINITION
assert L["discharge"]["nDrives"] <= L["nDrivesValid"] == m["deficitValidN"] and C.hs_load_ci_includes_zero(L)
ids = [s["id"] for s in json.load(open("tools/ingest_stages.json", encoding="utf-8"))["stages"]]
assert ids.index("ingest_core") < ids.index("high_speed_engine_load") < ids.index("records_support")
print("test_m981_high_speed_load: OK")
