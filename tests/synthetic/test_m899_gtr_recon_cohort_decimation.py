"""M899 (analyses/M899_spec.md): known answers for the cohort-split decimation bracket tool: the wrapper of wire_gtr_seasonal.aggregate captures the merged frame of the "All" call and restores the module attribute
(also on an exception), the per-cohort aggregation equals the released aggregate and the stored cohort entries (G2a-cohort in miniature), the partition identity, the flag rule, and the survival of the sibling leaf
through refresh_gtr_headline.refresh."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import gtr_recon_decimation as G
import gtr_recon_cohort_decimation as C
import wire_gtr_seasonal as W

A = json.load(open("summary_arrays.json", encoding="utf-8"))
cc = A["seasonalCharts"]["_meta"]["cohortCounts"]
merged = W.load_merged()
orig_agg = W.aggregate


def _fake_variant(a):
    d = W.aggregate(merged, "All", cc["all"])
    pdv = {f: [g, fg] for f, g, fg in zip(merged["file"], merged["generator_kWh_100"], merged["f_gen"])}
    return {"tag": "native", "f": 1, "p": 0, "leaves": G.flatten(d, merged), "perDrive": pdv, "lost": [], "kdkc": {}, "seconds": 0}


real = G._variant
G._variant = _fake_variant
try:
    r = C._variant_c(([], 1, 0, "native", False))
finally:
    G._variant = real
assert W.aggregate is orig_agg                                                           # the module attribute is restored
sc = A["seasonalCharts"]["charts"]["GeneratorTractionRecon"]["data"]
for c, _ in C.COHORTS:
    ent = r["cohorts"][c]
    assert ent["aggDict"] == json.loads(json.dumps(sc[c], default=float)), c            # whole-dict equality with the stored cohort entry (G2a-cohort in miniature)
tot = lambda k: sum(r["cohorts"][c]["leaves"][k] for c, _ in C.COHORTS)
for k in ("nProduction", "nDrives", "nFgenNaN", "nFuelRows"):
    assert tot(k) == r["allLeaves"][k], k                                                # partition identity
assert r["cohorts"]["cold"]["fuelLUnrounded"]["nReleasedRule"] == r["cohorts"]["cold"]["leaves"]["nDrives"]


def _boom(a):
    W.aggregate(merged, "All", cc["all"])
    raise RuntimeError("boom")


G._variant = _boom
try:
    try:
        C._variant_c(([], 1, 0, "native", False))
        raise AssertionError("expected the exception")
    except RuntimeError:
        pass
finally:
    G._variant = real
assert W.aggregate is orig_agg                                                           # restored after an exception too

# stored-entry flatten drops the two per-drive counts the entry does not carry
sl = C.stored_cohort_leaves(sc["warm"])
assert "nFuelRows" not in sl and "nFgenNaN" not in sl and sl["nProduction"] == sc["warm"]["nProduction"]
# flag rule
assert C._flag("corpus.fGen", 0.006, 0.5) is True and C._flag("corpus.fGen", 0.004, 0.5) is False
assert C._flag("corpus.generator", 0.2, 10.0) is True and C._flag("flows.genToBatt", 5.0, 1.0) is None and C._flag("corpus.generator", None, 10.0) is None

# the sibling leaf survives refresh_gtr_headline.refresh (it assigns keys, never replaces the block); the M879 leaf is untouched
import refresh_gtr_headline as R
P = json.load(open("summary_arrays.json", encoding="utf-8"))
P["generatorTractionRecon"]["decimationBracketCohorts"] = {"marker": "kept"}
out = R.refresh(copy.deepcopy(P), merged)[0]
assert out["generatorTractionRecon"].get("decimationBracketCohorts") == {"marker": "kept"}
assert out["generatorTractionRecon"].get("decimationBracket") == P["generatorTractionRecon"].get("decimationBracket")
print("test_m899_gtr_recon_cohort_decimation OK")
