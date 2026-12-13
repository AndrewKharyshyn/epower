"""M901 (analyses/M901_spec.md Rev 2): known answers for the gtrClosure decimation bracket tool: the read_csv shim (thins only the tested files, forwards usecols and keywords, matches by basename, forces f = 1 through the
conversion path, passes other pandas attributes through); the copied 23-variant dictionary equals the producer's literal (names, contents, order); the block assembly (core_from) reproduces the stored block from the stored
M377c result files; the bracket / flag / kind rules; both day-clustered bootstrap variants of the spec (audit definitions A1 and A2) reproduced by a second implementation on a hand-built table; the survival of the sibling leaf
through refresh_gtr_headline.refresh and the gtr_closure_refresh allow-list check."""
import ast, copy, json, os, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import gtr_closure_decimation as C
import gtr_interval_sens as GIS
import day_bootstrap as DB

# ---- shim: a tiny two-file directory
d = tempfile.mkdtemp(prefix="m901_")
df = pd.DataFrame({"time": ["10:00:00.0", "10:00:01.0", "10:00:02.0", "10:00:03.0", "10:00:04.0", "10:00:05.0"], "v": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], "Latitude": [50.0] * 6, "txt": ["a"] * 6})
for n in ("in.csv", "out.csv"):
    df.to_csv(os.path.join(d, n), index=False)
ctr = {"phase": "x", "hits": {}, "loads": {}}
sh = C._Shim(["in.csv"], 2, 0, False, ctr)
a = sh.read_csv(os.path.join(d, "in.csv"), low_memory=False, usecols=lambda c: c in {"time", "v", "Latitude"})
assert list(a.columns) == ["time", "v", "Latitude"] and a["v"].tolist()[0] == 1.0 and np.isnan(a["v"].tolist()[1]) and a["v"].tolist()[2] == 3.0
assert a["time"].tolist() == df["time"].tolist() and a["Latitude"].tolist() == [50.0] * 6
assert sh.read_csv(os.path.join(d, "out.csv"))["v"].tolist() == df["v"].tolist() and ctr["hits"] == {"x": 1}
b = C._Shim(["in.csv"], 1, 0, True, ctr).read_csv(os.path.join(d, "in.csv"))
assert b["v"].tolist() == df["v"].tolist() and b["v"].dtype == float and ctr["hits"] == {"x": 2} and b["txt"].tolist() == ["a"] * 6
assert C._Shim(["in.csv"], 1, 0, False, ctr).read_csv(os.path.join(d, "in.csv"))["txt"].tolist() == ["a"] * 6 and sh.DataFrame is pd.DataFrame

# ---- the copied variant dictionary equals the producer's literal, names, contents and order
tree = ast.parse(open("tools/gtr_interval_sens.py", encoding="utf-8").read())
lit = None
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef) and node.name == "main":
        for st in ast.walk(node):
            if isinstance(st, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "V" for t in st.targets) and isinstance(st.value, ast.Dict):
                lit = ast.literal_eval(st.value)
assert lit is not None and list(lit) == list(C.VAR23) and lit == C.VAR23 and len(lit) == 23

# ---- the block assembly reproduces the stored block from the stored M377c files; leaf counts
A = json.load(open("summary_arrays.json", encoding="utf-8"))
blk = A["generatorTractionRecon"]["gtrClosure"]
st2 = json.load(open("analyses/M377c_step2_result.json", encoding="utf-8"))
dg = json.load(open("analyses/M377c_closure_diag.json", encoding="utf-8"))
core = C.core_from(dg["per100km_totals"], dg["relative_to_generator"], st2["variants"], st2["stop_triggered"])
Ls, Bs = C.flat(blk)
Lc, Bc = C.flat(core)
assert Ls == Lc and Bs == Bc and len(Ls) == 26 and len(Bs) == 5 and set(Bs) == set(C.BOOLS), (len(Ls), [k for k in Ls if Ls[k] != Lc.get(k)])

# ---- bracket, kinds, flags
assert abs(C._bracket({(2, 0): 11.0, (2, 1): 9.0, (3, 0): 12.0, (3, 1): 12.0, (3, 2): 12.0}, 10.0) - 2.0) < 1e-12 and C._bracket({(2, 0): None}, 10.0) is None
assert C.kind_of("per100km.generator") == "rate" and C.kind_of("fGen.est") == "fraction" and C.kind_of("alphaStar.nInfeasibleDrivesBaseline") == "count"
assert C.flag_of("per100km.generator", 0.2, 10.0) is True and C.flag_of("per100km.generator", 0.05, 10.0) is False
assert C.flag_of("fGen.est", 0.006, 0.5) is True and C.flag_of("fGen.est", 0.004, 0.5) is False and C.flag_of("alphaStar.nInfeasibleDrivesBaseline", 1.0, 41.0) is True and C.flag_of("fGen.est", None, 0.5) is None
assert (C.FLAG_FRAC, C.ESC_FRAC, C.ESC_PCT, C.FLAG_PCT) == (0.005, 0.02, 0.05, 0.01)

# ---- both resampling variants of the spec (audit A1 and A2) reproduced by a second implementation on a hand-built table
rng0 = np.random.default_rng(7)
n, nd = 90, 14
days = ["2026-05-%02d" % (1 + (i * 5) % nd) for i in range(n)]               # first-appearance order differs from sorted order
tab = pd.DataFrame({"file": ["f%d.csv" % i for i in range(n)], "date": days, "km": rng0.uniform(2, 30, n), "E_gen": rng0.uniform(1, 9, n), "g2t": rng0.uniform(0.5, 5, n), "eng_only": rng0.uniform(0, 1.5, n),
                    "dual": rng0.uniform(0, 1.0, n), "regen": rng0.uniform(0, 0.8, n), "b2t": rng0.uniform(0, 3, n), "trac": rng0.uniform(2, 10, n)})
tab["g2b"] = tab.eng_only + tab.dual
tab["excess"] = (tab.g2t + tab.g2b) - tab.E_gen
tab["excess_eo"] = (tab.g2t + tab.eng_only) - tab.E_gen
tab["excess_engonly"] = tab["excess_eo"]
tab["g2b_master"] = tab.g2b
ci_prod = DB.ratio_boot_ci(tab, "excess", "E_gen")


def a1(df, num, den):
    uniq = list(dict.fromkeys(df["date"]))
    di = np.array([uniq.index(x) for x in df["date"]])
    nd_ = len(uniq)
    sn = np.bincount(di, weights=df[num].to_numpy(float), minlength=nd_)
    sd = np.bincount(di, weights=df[den].to_numpy(float), minlength=nd_)
    rng = np.random.default_rng(42)
    pick = np.stack([rng.choice(nd_, nd_) for _ in range(4000)])
    dtot = sd[pick].sum(axis=1)
    ok = (dtot != 0) & np.isfinite(dtot)
    out = 1.0 * sn[pick].sum(axis=1)[ok] / dtot[ok]
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))], float(df[num].sum() / df[den].sum())


ci_a1, est_a1 = a1(tab, "excess", "E_gen")
assert ci_a1 == ci_prod, (ci_a1, ci_prod)
rows = [dict(file=r.file, km=r.km, date=r.date, dt_="urban", E_gen=r.E_gen, G=r.g2t, trac=r.trac, L=r.eng_only, dual=r.dual, regen=r.regen) for r in tab.itertuples()]
dd = GIS.pool(rows)
res = GIS.stats(dd)
cols = ["km", "E_gen", "G", "trac", "L", "dual", "regen", "X_lo", "X_hi"]
day = dd.groupby("date")[cols].sum()
Am = day.values
nn = len(Am)
rng = np.random.default_rng(42)
cnt = np.stack([np.bincount(rng.integers(0, nn, nn), minlength=nn) for _ in range(4000)])
S = cnt @ Am
ix = {c: i for i, c in enumerate(cols)}
r_f = S[:, ix["G"]] / S[:, ix["trac"]]
assert res["f_gen"]["ci95"] == [round(float(np.percentile(r_f, 2.5)), 4), round(float(np.percentile(r_f, 97.5)), 4)] and res["f_gen"]["est"] == round(float(day["G"].sum()) / float(day["trac"].sum()), 4)
al = (S[:, ix["E_gen"]] - S[:, ix["G"]] - S[:, ix["L"]]) / np.where(S[:, ix["dual"]] > 0, S[:, ix["dual"]], np.nan)
a0 = (float(day["E_gen"].sum()) - float(day["G"].sum()) - float(day["L"].sum())) / float(day["dual"].sum())
assert res["alpha_star"]["est"] == round(a0, 3) and res["alpha_star"]["ci95"] == [round(float(np.nanpercentile(al, 2.5)), 3), round(float(np.nanpercentile(al, 97.5)), 3)]
r_lo = S[:, ix["X_lo"]] / S[:, ix["E_gen"]]
assert res["X_lo_rel"]["ci95"] == [round(float(np.percentile(r_lo, 2.5)), 4), round(float(np.percentile(r_lo, 97.5)), 4)]

# ---- the sibling leaf survives refresh_gtr_headline.refresh and the gtr_closure_refresh allow-list check; other leaves untouched
import refresh_gtr_headline as R
import wire_gtr_seasonal as W
import gtr_closure_refresh as GR
merged = W.load_merged()
P = json.load(open("summary_arrays.json", encoding="utf-8"))
P["generatorTractionRecon"][C.LEAF] = {"marker": "kept"}
out = R.refresh(copy.deepcopy(P), merged)[0]
assert out["generatorTractionRecon"].get(C.LEAF) == {"marker": "kept"}
for k in C.OTHER_LEAVES:
    assert json.dumps(out["generatorTractionRecon"][k], sort_keys=True) == json.dumps(P["generatorTractionRecon"][k], sort_keys=True), k
new = GR.splice_plan(P, P["generatorTractionRecon"]["gtrClosure"])
assert GR.allow_check(P, new) == []

# ---- the committed result: the one drive that returns no reconstruction in either producer is the same natively and in every thinned run (not lost by thinning); G1 counter rule
RR = json.load(open("analyses/M901_gtr_closure_bracket.json", encoding="utf-8"))
for s in ("fast", "slow"):
    for fp, dg in RR["strata"][s]["diagnostics"].items():
        assert dg["lostDiag"] == ["20260723_173055.csv"] and dg["lostStep2"] == ["20260723_173055.csv"], (s, fp)
assert RR["gates"]["G1"]["passed"] and RR["gates"]["G2"]["passed"] and all(v["equal"] for v in RR["gates"]["G1"]["counters"].values())
assert RR["gates"]["G1"]["counters"]["wrapped_1"]["expectedStep2Hits"] == 2 * 565 - 1 and RR["basis"]["nDrives"] == 564 and RR["basis"]["nEligibleDrives"] == 565
assert RR["strata"]["slow"]["nEligibleDrivesInStratum"] == 208 and RR["strata"]["slow"]["nClosureDrivesInStratum"] == 207
print("test_m901_gtr_closure_decimation OK")