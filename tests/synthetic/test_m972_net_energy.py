"""M972 (analyses/M972_spec.md, section 3): known answers of tools/regen_net_energy.py. Constant discharge gives a negative net; a sign change inside an interval matches the exact integral of I V; the negated run keeps the
intervals; charge-only minus net equals discharge / KE in every cell and draw; a table with other rows or another charge is refused. The payload block is consistent, reproduces the bars' charge-only cells and is not displayed."""
import json, os, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import numpy as np
import pandas as pd
import compute_summary_arrays as C
import regen_net_energy as N
import regen_v2 as R
import regen_v2_agg as G
import regen_v2_cache as K

SP, RPM, I_, V_ = "[VCM] Vehicle Speed (km/h)", "Оберти двигуна (rpm)", "[BMS] HV Battery Current (A)", "[BMS] HV Battery voltage (V)"
SOC = "[BMS] HV State of charge (%)"
TC = ["[BMS] HV Battery Temperature Sensor %d (℃)" % k for k in (1, 2, 3, 4)]


def frame(speed, cur, volt=360.0):
    n = len(speed)
    d = {"time": pd.Timestamp("2026-03-01 10:00:00") + pd.to_timedelta(np.arange(n), unit="s"), SP: np.array(speed, float), RPM: np.zeros(n), I_: np.full(n, cur, float) if np.isscalar(cur) else np.array(cur, float),
         V_: np.full(n, volt, float) if np.isscalar(volt) else np.array(volt, float), SOC: np.full(n, 60.0)}
    return pd.DataFrame({**d, **{c: np.full(n, 30.0) for c in TC}})


def both(df):
    a, b = R.extract_drive(df, C=C), N.discharge_of(df, C)
    assert N.same_intervals(a["intervals"], b["intervals"])
    return a, b


KWH = 1000.0 * 3600.0
# ---- constant discharge: no charge, the discharge is I V t, the net is negative
df = frame([50, 40, 30, 20], -20.0)
a, b = both(df)
assert a["intervals"]["charge"].sum() == 0 and abs(b["intervals"]["charge"].sum() - 3 * 20 * 360 / KWH) < 1e-15
assert (df[I_] == -20.0).all()                                                  # the caller's frame is untouched
# ---- a sign change inside one interval: charge - discharge = the exact integral of the quadratic I V
a, b = both(frame([50, 40], [-30, 50], [350, 356]))
exact = (-30 * 350 + 4 * 10 * 353 + 50 * 356) / 6.0 / KWH
net = a["intervals"]["charge"].sum() - b["intervals"]["charge"].sum()
assert a["intervals"]["charge"].sum() > 0 and b["intervals"]["charge"].sum() > 0 and abs(net - exact) < 1e-15, (net, exact)
assert abs((a["bins"]["charge"] - b["bins"]["charge"]).sum() - exact) < 1e-15    # the speed bins carry the same total
# ---- the interval comparison sees a changed attribute, a missing row and an absent side
iv = a["intervals"]
assert not N.same_intervals(iv, dict(iv, dt=iv["dt"] + 1e-9)) and not N.same_intervals(iv, {k: v[:0] for k, v in iv.items()}) and not N.same_intervals(iv, None) and N.same_intervals(None, None)
assert N.same_intervals(dict(iv, soc=np.array([np.nan])), dict(iv, soc=np.array([np.nan])))

# ---- aggregation: six drives on six days; discharge between the charging samples, a trimmed trailing plateau that discharges
frames = [frame([80, 70, 60, 50, 40, 40], [30, 20 + i, -25, -15, -10 - i, -10 - i]) for i in range(6)]
cols, dis_iv, dis_bin = {k: [] for k in ["iv_" + k for k in K.IV_KEYS] + ["bin_dv2", "bin_charge", "bin_touch", "iv_chargeOff", "bin_chargeOff", "drive"]}, [], []
for i, f in enumerate(frames):
    a, b = R.extract_drive(f, C=C, i_off=0.0), N.discharge_of(f, C)
    for k in K.IV_KEYS:
        cols["iv_" + k].append(a["intervals"][k])
    for k in ("dv2", "charge", "touch", "chargeOff"):
        cols["bin_" + k].append(a["bins"][k])
    cols["iv_chargeOff"].append(a["intervals"]["chargeOff"]); cols["drive"].append(np.full(len(a["intervals"]["t0"]), i, np.int32))
    dis_iv.append(b["intervals"]["charge"]); dis_bin.append(b["bins"]["charge"])
T = {k: np.concatenate(v) for k, v in cols.items()}
Tn, Td = N.net_tables(T, np.concatenate(dis_iv), np.concatenate(dis_bin))
dm = pd.DataFrame({"file": ["d%d.csv" % i for i in range(6)], "date": ["2026-03-0%d" % (i + 1) for i in range(6)], "drive_type": ["urban"] * 6, "ev_rpm_dt_med_s": [0.5] * 6})
co_c, co_n, co_d = (G.Cohort(X, dm, np.ones(6, bool), "t") for X in (T, Tn, Td))
no_b = {(v, s): {l: (None, None, None) for l in N.cells(co_c, v, s)[0]} for _, v, s in N.VIEWS}
out, chk = N.stratum_cells(co_c, co_n, co_d, no_b)
assert chk["maxDrawIdentityPp"] < 1e-9 and chk["minDischargeDrawPct"] >= 0
tot = out["totals"]["rows"]["all"]
keep = ~T["iv_trimmed"]
ke = (R.KE_FACTOR * C._mass_for_drive("urban", "d0.csv") * T["iv_dv2"][keep]).sum()
hand = 100 * (T["iv_charge"][keep].sum() - np.concatenate(dis_iv)[keep].sum()) / ke
assert tot["netPct"] == round(hand, 2) and tot["n"] == 24 and tot["status"] == "thin" and tot["netCi95"][0] <= tot["netPct"] <= tot["netCi95"][1]
assert abs(tot["chargeOnlyPct"] - tot["netPct"] - tot["dischargePct"]) <= 0.0151
assert tot["netTrimmedPlateausIncludedPct"] < tot["netPct"]                       # the trailing plateau only discharges
low = out["speed"]["rows"]["40-50"]
assert low["netPct"] < 0 and low["netMassRange"][0] < low["netPct"] < low["netMassRange"][1]      # negative cells stay negative, the range stays ordered
assert co_n.est.sum() == keep.sum()                                               # the sensitivity restores the estimator population

# ---- the sidecar writer accepts the cache of the bars and refuses another charge or another interval set
with tempfile.TemporaryDirectory() as td:
    import drive_raw_cache as drc
    K.CACHE_DIR, N.SIDE = os.path.join(td, "c"), os.path.join(td, "c", "net_discharge")
    N._FL = lambda fn: frames[0]
    K.extract_and_store("x.csv", "base", "sha", {"extractorSrc": "s"}, 0.0, N._FL)
    assert N._work(("x.csv", "base", {"variant": "base"})) is None
    Tx = K.load(["x.csv"], "base")[0]
    tn, _, dmax = N.with_discharge(Tx, ["x.csv"], ["base"])
    assert dmax == 0.0 and np.allclose(tn["iv_charge"], Tx["iv_charge"] - dis_iv[0], atol=1e-15)
    N._FL = lambda fn: frames[3]
    assert "charge differs" in N._work(("x.csv", "base", {"variant": "base"}))
    N._FL = lambda fn: frame([80, 70, 60], 10.0)
    assert "intervals differ" in N._work(("x.csv", "base", {"variant": "base"}))
    try:
        N.with_discharge(dict(Tx, iv_t0=Tx["iv_t0"] + 1), ["x.csv"], ["base"]); raise AssertionError("other rows accepted")
    except SystemExit:
        pass

# ---- payload block and stage
with open("summary_arrays.json", encoding="utf-8") as f:
    A = json.load(f)
B, P = A[N.KEY], A["regenDisplayV2"]["cohorts"]["all"]["strata"]
assert N.KEY in A["_artifactStamps"] and B["displayed"] is False and set(B["strata"]) == {"fast", "slow"} and B["checks"]["chargeOnlyCellsDiffering"] == 0
for p, st in B["strata"].items():
    pairs = [(st["totals"], P[p]["totals"])] + [(r, P[p]["views"][v]["bySoc"]["allSoc"]["rows"][l]) for v in st["views"] for l, r in st["views"][v]["rows"].items()]
    for r, q in pairs:
        assert (r["n"], r["drives"], r["days"], r["status"], r.get("chargeOnlyPct")) == (q["n"], q["drives"], q["days"], q["status"], q.get("eff")), (p, r, q)
        if "netPct" in r:
            assert r["dischargePct"] >= 0 and abs(r["chargeOnlyPct"] - r["netPct"] - r["dischargePct"]) <= 0.0151
with open("xtrail_summary.jsx", encoding="utf-8") as f:
    assert N.KEY not in f.read()                                                  # display deferred to the owner's answer
with open(os.path.join("tools", "ingest_stages.json"), encoding="utf-8") as f:
    ids = [z["id"] for z in json.load(f)["stages"]]
assert ids.index("regen_v2") < ids.index("regen_net_energy") < ids.index("stamp_basis")
print("OK test_m972_net_energy")
