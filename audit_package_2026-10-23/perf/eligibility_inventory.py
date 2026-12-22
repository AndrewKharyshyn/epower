"""PF stream: corpus / eligibility inventory recomputed from current disk (read-only), compared with the payload.
Usage: python eligibility_inventory.py REPO_ROOT OUT_JSON
Independent masks written here from the stated basis text of S.eligibility.families (not imported from the pipeline)."""
import hashlib, json, sys
from collections import Counter
from pathlib import Path
import pandas as pd

R = Path(sys.argv[1]).resolve(); OUT = Path(sys.argv[2])
tb = lambda s: s.astype(str).str.strip().str.lower().eq("true")
dm = pd.read_csv(R / "drive_master.csv", low_memory=False)
man = json.loads((R / "raw_manifest.json").read_text(encoding="utf-8"))
S = json.loads((R / "summary_arrays.json").read_text(encoding="utf-8"))
raw_files = sorted(p.name for p in (R / "raw").iterdir() if p.is_file())
recs = man["files"]
role = Counter(r["role"] for r in recs)
_sha = {}
for n in raw_files:
    _sha[n] = hashlib.sha256((R / "raw" / n).read_bytes()).hexdigest()
_by_sha = {}
for n, h in _sha.items():
    _by_sha.setdefault(h, []).append(n)
sha_match = {k: sum(1 for r in recs if r["role"] == k and r["sha256"] in _by_sha) for k in role}
unmatched_raw = sorted(n for n, h in _sha.items() if h not in {r["sha256"] for r in recs})
dup_content = sorted(v for v in _by_sha.values() if len(v) > 1)
raw_names_by_role = {k: sorted(r["raw_name"] for r in recs if r["role"] == k) for k in role}
canon = {r["canonical"]: r for r in recs if r["role"] == "canonical"}
master_files = set(dm["file"])
res = {"masterMd5": hashlib.md5((R / "drive_master.csv").read_bytes()).hexdigest(),
       "raw": {"nFilesInRawDir": len(raw_files), "manifestRecords": len(recs), "manifestRoles": dict(role), "manifestRecordsWithSha256MatchInRaw": sha_match,
               "rawFilesWhoseSha256IsNotInManifest": unmatched_raw, "rawFilesWithDuplicateContent": dup_content,
               "rawNamesEqualManifestRawName": sum(1 for r in recs if r["raw_name"] in set(raw_files))},
       "master": {"rows": len(dm), "uniqueFiles": int(dm["file"].nunique()), "columns": dm.shape[1],
                  "masterEqualsCanonicalManifest": master_files == set(canon),
                  "canonicalNotInMaster": sorted(set(canon) - master_files), "masterNotInCanonical": sorted(master_files - set(canon)),
                  "nDates": int(dm["date"].nunique()), "firstDate": str(dm["date"].min()), "lastDate": str(dm["date"].max()),
                  "distanceKmSum": round(float(dm["distance_km"].sum()), 1), "durationHSum": round(float(dm["duration_s"].sum()) / 3600, 2),
                  "driveType": dict(Counter(dm["drive_type"].fillna("NA")))}}
# separation of e-4ORCE / comparison_only
aux = [r for r in recs if r["role"] in ("auxiliary", "comparison_only")]
res["separation"] = {"auxOrComparisonInMaster": sorted(r["canonical"] for r in aux if r["canonical"] in master_files or r["raw_name"] in master_files),
                     "e4orceMasterRows": int(len(pd.read_csv(R / "e4orce_master.csv"))) if (R / "e4orce_master.csv").exists() else None,
                     "e4orceFilesInDriveMaster": sorted(set(pd.read_csv(R / "e4orce_master.csv")["file"]) & master_files) if (R / "e4orce_master.csv").exists() else None,
                     "auxiliaryRawNames": [r["raw_name"] for r in aux]}
# exclusions
v2 = tb(dm["ens_outlier_v2"]); inv = tb(dm["ens_invalid"])
clean = ~v2
res["exclusion"] = {"ens_outlier_v2_true": int(v2.sum()), "ens_invalid_true": int(inv.sum()), "disagree": int((v2 != inv).sum()),
                    "excludedFiles": sorted(dm.loc[v2 | inv, "file"]), "ens_outlier_v2_null": int(dm["ens_outlier_v2"].isna().sum())}
# I/V availability
noI = dm["n_I_samples"].fillna(0) <= 0
res["ivAvailability"] = {"n_I_samples_zero_or_null": int(noI.sum()), "files_no_current": sorted(dm.loc[noI, "file"]),
                         "V_pack_median_null": int(dm["V_pack_median"].isna().sum()),
                         "gross_throughput_null": int(dm["gross_throughput_kwh"].isna().sum()),
                         "gross_throughput_null_files": sorted(dm.loc[dm["gross_throughput_kwh"].isna(), "file"]),
                         "energy_null_reason": dict(Counter(dm["energy_null_reason"].fillna("<none>")))}


def dims(m):
    s = dm.loc[m]
    return {"n": int(m.sum()), "days": int(s["date"].nunique()), "km": round(float(s["distance_km"].sum()), 1)}


typed = dm["drive_type"].notna() & (dm["drive_type"] != "unknown")
mine = {"Headline totals (km, kWh, GTC, duration)": pd.Series(True, index=dm.index),
        "Drive-condition statistics (per-type)": typed & clean,
        "80-120 km/h engine-on discharge (M14/M41)": tb(dm["deficit_80_120_valid"]),
        "EV traction census (M53)": tb(dm["ev_valid"]) & clean,
        "V-regression resistance (M25 power fade)": dm["vreg_R_pack_mohm"].notna(),
        "V-sag resistance proxy": dm["vsag_R_pack_mohm"].notna(),
        "Cell-spread trend (M19)": dm["cell_spread_loaded_p95_adj_mv"].notna() & clean,
        "Current-integral energy metrics": dm["gross_throughput_kwh"].notna()}
fam_cmp = []
for f in S["eligibility"]["families"]:
    m = mine.get(f["family"])
    if m is None:
        fam_cmp.append({"family": f["family"], "payload": [f["n"], f["days"], f["km"]], "recomputed": None}); continue
    d = dims(m)
    fam_cmp.append({"family": f["family"], "payload": [f["n"], f["days"], f["km"]], "recomputed": [d["n"], d["days"], d["km"]],
                    "match": [f["n"], f["days"], f["km"]] == [d["n"], d["days"], d["km"]],
                    "excludedDrivesInsideFamily": int((m & ~clean).sum())})
res["eligibilityFamilies"] = fam_cmp
# per-metric not-null counts on all rows and on canonical-clean rows (key columns)
cols = ["gross_throughput_kwh", "net_draw_kwh_corr2p", "gtc", "fce", "rf_efc", "cell_spread_loaded_p95_adj_mv", "vreg_R_pack_mohm", "vsag_R_pack_mohm",
        "T_pack_mean_max", "soc_start", "soc_band", "engine_on_pct", "ev_dist_pct", "deficit_80_120_pct", "standstill_draw_kw", "regen_share_of_charge",
        "T_intake", "accel_max_g", "map_kpa_max"]
res["perMetricNotNull"] = {c: {"all": int(dm[c].notna().sum()), "clean": int((dm[c].notna() & clean).sum()),
                               "cleanDays": int(dm.loc[dm[c].notna() & clean, "date"].nunique())} for c in cols if c in dm.columns}
# cohorts (seasonal master)
sm = pd.read_csv(R / "seasonal_drive_master.csv", low_memory=False)
res["cohorts"] = {"seasonalRows": len(sm), "seasonalFilesEqualMaster": set(sm["file"]) == master_files,
                  "thermal_regime": dict(Counter(sm["thermal_regime"].fillna("NA"))),
                  "thermal_regime_physical": dict(Counter(sm["thermal_regime_physical"].fillna("NA"))),
                  "overrides": int(sm["thermal_regime_override"].notna().sum() - (sm["thermal_regime_override"].astype(str).str.strip().isin(["", "nan", "False", "false"])).sum()),
                  "daysByRegime": {k: int(g["date"].nunique()) for k, g in sm.groupby(sm["thermal_regime"].fillna("NA"))},
                  "kmByRegime": {k: round(float(g["distance_km"].sum()), 1) for k, g in sm.groupby(sm["thermal_regime"].fillna("NA"))}}
cc = S.get("seasonalCharts", {}).get("_meta", {}).get("cohortCounts")
res["cohorts"]["payloadCohortCounts"] = cc
# fuel-instrumented
fr = pd.read_csv(R / "fuel_recon_master.csv", low_memory=False)
res["fuel"] = {"fuelReconRows": len(fr), "fuelReconUnique": int(fr["file"].nunique()), "fuelReconNotInMaster": sorted(set(fr["file"]) - master_files)[:5],
               "fuelReconCanonicalClean": int(fr["file"].isin(dm.loc[clean & ~inv, "file"]).sum()),
               "fuelReconDays": int(fr["date"].nunique()), "fuelReconKm": round(float(fr["distance_km"].sum()), 1)}
OUT.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
print(json.dumps({k: res[k] for k in ("raw", "exclusion", "separation")}, default=str)[:1500])
for f in fam_cmp: print(f)
print(res["cohorts"]); print(res["fuel"]); print(res["ivAvailability"]["n_I_samples_zero_or_null"], res["ivAvailability"]["energy_null_reason"])
