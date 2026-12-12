"""M900 (analyses/M900_spec.md Rev 2): known answers for the sensitivity / simultaneity / speedSplit decimation bracket tool: the read_csv shim thins only the tested files, forwards usecols and keywords, matches by basename,
passes other pandas attributes through and forces f = 1 through the conversion path; the bracket definition, the flag and escalation kinds, the exact stored-block comparison, the leaf layout, the stored block key sets,
and the survival of the sibling leaf through refresh_gtr_headline.refresh."""
import copy, json, os, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import gtr_family_decimation as F

# ---- shim: a tiny two-file directory
d = tempfile.mkdtemp(prefix="m900_")
df = pd.DataFrame({"time": ["10:00:00.0", "10:00:01.0", "10:00:02.0", "10:00:03.0", "10:00:04.0", "10:00:05.0"], "v": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], "Latitude": [50.0] * 6, "txt": ["a"] * 6})
for n in ("in.csv", "out.csv"):
    df.to_csv(os.path.join(d, n), index=False)
ctr = {"phase": "x", "hits": {}, "loads": {}}
sh = F._Shim(["in.csv"], 2, 0, False, ctr)
a = sh.read_csv(os.path.join(d, "in.csv"), low_memory=False, usecols=lambda c: c in {"time", "v", "Latitude"})        # usecols callable and keywords are forwarded
assert list(a.columns) == ["time", "v", "Latitude"]
assert a["v"].tolist()[0] == 1.0 and np.isnan(a["v"].tolist()[1]) and a["v"].tolist()[2] == 3.0 and np.isnan(a["v"].tolist()[3])         # k mod 2 == 0 kept
assert a["time"].tolist() == df["time"].tolist() and a["Latitude"].tolist() == [50.0] * 6                                              # time and GPS untouched
o = sh.read_csv(os.path.join(d, "out.csv"))
assert o["v"].tolist() == df["v"].tolist() and ctr["hits"] == {"x": 1}                                                                 # other files native; one hit counted
sh1 = F._Shim(["in.csv"], 1, 0, True, ctr)                                                                                             # f = 1 forced through the conversion path
b = sh1.read_csv(os.path.join(d, "in.csv"))
assert b["v"].tolist() == df["v"].tolist() and b["v"].dtype == float and ctr["hits"] == {"x": 2} and b["txt"].tolist() == ["a"] * 6          # an all-text column is skipped, as in thin_frame
sh0 = F._Shim(["in.csv"], 1, 0, False, ctr)
assert sh0.read_csv(os.path.join(d, "in.csv"))["txt"].tolist() == ["a"] * 6                                                           # not forced: untouched
assert sh.DataFrame is pd.DataFrame and sh.to_datetime is pd.to_datetime                                                              # every other pandas attribute passes through

# ---- bracket, kinds, flags, escalation inputs
assert abs(F._bracket({(2, 0): 11.0, (2, 1): 9.0, (3, 0): 12.0, (3, 1): 12.0, (3, 2): 12.0}, 10.0) - 2.0) < 1e-12                       # max over f of the mean over phases
assert F._bracket({(2, 0): None}, 10.0) is None
assert F.kind_of("sensitivity.3.gen100") == "rate" and F.kind_of("sensitivity.0.fgen") == "ratio" and F.kind_of("sensitivity.0.nClean") == "supportOnly"
assert F.kind_of("simultaneity.urban.fullyBanked") == "share" and F.kind_of("simultaneity.urban.engineOnHours") == "frameSupport" and F.kind_of("speedSplit.120+.distKm") == "frameSupport"
assert F.flag_of("sensitivity.0.gen100", 0.2, 10.0) is True and F.flag_of("sensitivity.0.gen100", 0.05, 10.0) is False
assert F.flag_of("sensitivity.0.fgen", 0.006, 0.5) is True and F.flag_of("sensitivity.0.fgen", 0.004, 0.5) is False
assert F.flag_of("simultaneity.urban.genAloneNeutral", 0.6, 7.0) is True and F.flag_of("simultaneity.urban.genAloneNeutral", 0.4, 7.0) is False
assert F.flag_of("speedSplit.20-60.nDrives", 1.0, 562.0) is True and F.flag_of("speedSplit.20-60.nDrives", 0.0, 562.0) is False
assert F.flag_of("sensitivity.0.nClean", 3.0, 566.0) is None and F.flag_of("speedSplit.0-20.generator", None, 9.0) is None
assert (F.ESC_PCT, F.ESC_RATIO, F.ESC_SHARE_PP, F.FLAG_SHARE_PP) == (0.05, 0.02, 5.0, 0.5)

# ---- stored blocks: key sets, exact comparison, leaf layout
A = json.load(open("summary_arrays.json", encoding="utf-8"))
K = A["generatorTractionRecon"]
assert {k for r in K["sensitivity"] for k in r} == {"axis", "gen100", "trac100", "fgen", "etaBus"} and len(K["sensitivity"]) == 10
assert {k for r in K["simultaneity"] for k in r} == {"type", "nDrives", "engineOnHours", "genPlusBattDischarge", "chargesAndDrives", "genAloneNeutral", "fullyBanked"}
assert {k for r in K["speedSplit"] for k in r} == {"bin", "nDrives", "distKm", "generator", "battery", "fGen"} and len(K["speedSplit"]) == 5
assert F.stored_equal(K["sensitivity"], K["sensitivity"], ("axis", "gen100", "trac100", "fgen", "etaBus")) == []
mod = copy.deepcopy(K["speedSplit"]); mod[2]["distKm"] += 0.1
assert [m["key"] for m in F.stored_equal(K["speedSplit"], mod, ("bin", "distKm"))] == ["distKm"] and F.stored_equal(K["speedSplit"], mod[:4], ("bin",))[0] == {"rowCount": [5, 4]}
L = F.leaves_of([dict(axis="a", gen100=1.0, trac100=2.0, fgen=0.5, etaBus=0.3, nClean=9)], [dict(type="urban", nDrives=3, engineOnHours=1.5, genPlusBattDischarge=1, chargesAndDrives=2, genAloneNeutral=3, fullyBanked=94)],
                [dict(bin="0-20", nDrives=2, distKm=5.0, generator=None, battery=None, fGen=None)])
assert L["sensitivity.0.gen100"] == 1.0 and L["simultaneity.urban.fullyBanked"] == 94.0 and L["speedSplit.0-20.generator"] is None and len(L) == 5 + 6 + 5
assert A["generatorTractionRecon"].get("decimationBracket") and A["generatorTractionRecon"].get("decimationBracketCohorts")

# ---- the sibling leaf survives refresh_gtr_headline.refresh; the M879 and M899 leaves and the three stored blocks are untouched
import refresh_gtr_headline as R
import wire_gtr_seasonal as W
merged = W.load_merged()
P = json.load(open("summary_arrays.json", encoding="utf-8"))
P["generatorTractionRecon"][F.LEAF] = {"marker": "kept"}
out = R.refresh(copy.deepcopy(P), merged)[0]
assert out["generatorTractionRecon"].get(F.LEAF) == {"marker": "kept"}
for k in (F.M879_LEAF, F.M899_LEAF) + F.BLOCKS:
    assert json.dumps(out["generatorTractionRecon"][k], sort_keys=True) == json.dumps(P["generatorTractionRecon"][k], sort_keys=True), k
print("test_m900_gtr_family_decimation OK")
