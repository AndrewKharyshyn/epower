"""M375 known-answer tests for eligibility.py (single canonical-clean rule, analyses/M375_spec.md Rev 2): stop conditions on synthetic frames, the repo's known answers against the
script-written measurement (analyses/M375_eligibility_effect.json; nothing typed), and persistence of the 259-set definition through the real ingestion stage refresh_gtr_headline.py."""
import json, os, shutil, subprocess, sys, tempfile
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
import eligibility as EL


def flags(rows):
    return pd.DataFrame(rows, columns=["file", "ens_outlier_v2", "ens_invalid"])


def raises(fn):
    try:
        fn()
    except EL.EligibilityError:
        return True
    return False


# ---- stop conditions (never treated as clean) ----
F = flags([("a", False, False), ("b", True, True), ("c", False, None), ("d", None, None), ("e", "True", "True"), ("f", False, True)])
assert raises(lambda: EL.excluded_files(F, ["a", "d"])), "a missing ens_outlier_v2 flag must stop"
assert raises(lambda: EL.excluded_files(F, ["a", "zzz"])), "a fuel drive without a drive_master row must stop"
assert raises(lambda: EL.excluded_files(F, ["a", "a"])), "duplicated fuel rows must stop"
assert raises(lambda: EL.excluded_files(F, ["a", "f"])), "ens_invalid / ens_outlier_v2 disagreement must stop"
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td, "dm.csv")
    pd.DataFrame({"file": ["x", "x"], "ens_outlier_v2": [False, False], "ens_invalid": [False, False]}).to_csv(p, index=False)
    assert raises(lambda: EL.load_flags(p)), "duplicated drive_master rows must stop"
# ---- the rule itself ----
assert EL.excluded_files(F, ["a", "b", "c", "e"]) == {"b", "e"}                  # explicit True of either flag excludes; NaN ens_invalid with a False outlier flag does not
assert EL.canonical_clean(["c", "a", "e", "b"], flags=F) == ["c", "a"]           # order kept

# ---- repo invariants on the CURRENT corpus (M401, audit N07: no counts of an earlier snapshot are asserted) ----
eff = json.load(open(os.path.join(ROOT, "analyses", "M375_eligibility_effect.json"), encoding="utf-8"))          # dated immutable fixture (M375 snapshot)
fr = pd.read_csv(os.path.join(ROOT, "fuel_recon_master.csv"))
dmf = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file", "ens_outlier_v2", "ens_invalid"], low_memory=False)
tru = lambda v: str(v).strip().lower() == "true"
indep = set(dmf.loc[dmf["ens_outlier_v2"].map(tru) | dmf["ens_invalid"].map(tru), "file"]) & set(fr["file"])      # independent plain-pandas recomputation
ex = EL.excluded_files(EL.load_flags(os.path.join(ROOT, "drive_master.csv")), fr["file"])
assert set(ex) == indep, "excluded set differs from the independent recomputation"
assert len(fr) - len(ex) == int((~fr["file"].isin(indep)).sum())
m375 = {e["file"] for e in eff["sets"]["excludedByCanonical"]}
assert m375 <= set(dmf.loc[dmf["ens_outlier_v2"].map(tru) | dmf["ens_invalid"].map(tru), "file"]), "a file excluded at M375 is no longer flagged (frozen ML16 flags must not move)"
assert m375 & set(fr["file"]) <= set(ex)          # M1004: a drive without fuel samples may leave the fuel table, its flag stays
import wire_gtr_seasonal as W
os.chdir(ROOT)
m = W.load_merged()
N = len(dmf)
a = W.aggregate(m, "All", N)
keep = m[~m["ens_excluded"]]
assert (a["nProduction"], a["nDrives"], a["kmProduction"]) == (len(keep), int(keep["f_gen"].notna().sum()), round(keep.loc[keep["f_gen"].notna(), "distance_km"].sum(), 1))
a0 = W.aggregate(m, "All", N, canonical=False)                                   # the pre-M375 definition stays reproducible
assert (a0["nProduction"], a0["nDrives"], a0["kmProduction"]) == (len(m), int(m["f_gen"].notna().sum()), round(m.loc[m["f_gen"].notna(), "distance_km"].sum(), 1))
assert a0["nProduction"] - a["nProduction"] == int(m["ens_excluded"].sum())
try:
    W.aggregate(m.drop(columns=["ens_excluded"]), "All", 489)
    raise SystemExit("aggregate() accepted a frame without the canonical flag")
except AssertionError:
    pass

# ---- persistence through the real ingestion stage ----
with tempfile.TemporaryDirectory() as td:
    for f in ("fuel_recon_master.csv", "seasonal_drive_master.csv", "drive_master.csv", "summary_arrays.json", "eligibility.py", "wire_gtr_seasonal.py", "refresh_gtr_headline.py", "fuel_recon_offset_report.json"):
        shutil.copyfile(os.path.join(ROOT, f), os.path.join(td, f))
    r = subprocess.run([sys.executable, "refresh_gtr_headline.py"], cwd=td, capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PYTHONUTF8="1"))
    assert r.returncode == 0, r.stderr[-500:]
    G = json.load(open(os.path.join(td, "summary_arrays.json"), encoding="utf-8"))["generatorTractionRecon"]
    assert (G["nProduction"], G["nDrives"], G["kmProduction"]) == (a["nProduction"], a["nDrives"], a["kmProduction"]), "the ingestion stage lost the canonical-clean definition"
    E = json.load(open(os.path.join(td, "summary_arrays.json"), encoding="utf-8"))["seasonalCharts"]["charts"]["GeneratorTractionRecon"]
    assert {k: E[k] for k in W.ENTRY_META} == W.ENTRY_META

# ---- M707 (B1): a missing flag is NOT an exclusion; every production site must agree on a frame with NaN ----
import numpy as np
DMN = pd.DataFrame({"file": list("abcdef"), "ens_outlier_v2": pd.Series([False, np.nan, True, "True", None, False], dtype=object)})
assert EL.keep_mask(DMN).tolist() == [True, True, False, False, True, True], "explicit True excludes, NaN/None/False kept"
assert bool(DMN["ens_outlier_v2"].astype(bool).iloc[1]), "premise: astype(bool) maps NaN to True (the B1 bug)"
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m638_sample_occupancy as M638, m639_fgen_mix as M639
src = lambda f: open(os.path.join(ROOT, "tools", f), encoding="utf-8").read()
for f in ("m638_sample_occupancy.py", "m639_fgen_mix.py", "regen_v2_agg.py", "regen_std.py", "pcl_gate.py", "pcl_monitor.py"):
    t = src(f)
    assert "EL.keep_mask(" in t and 'ens_outlier_v2"].astype(bool)' not in t and "ens_outlier_v2'].astype(bool)" not in t, f + ": must use eligibility.keep_mask"
DMR = DMN.assign(distance_km=1.0, date="2026-01-01", drive_type="urban")
assert len(M638.run.__code__.co_varnames) and len(DMR[EL.keep_mask(DMR)]) == 4
print("test_eligibility: ok")
