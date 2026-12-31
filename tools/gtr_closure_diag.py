#!/usr/bin/env python3
"""M336 step 1 (spec analyses/M336_gtr_repair_spec.md rev 2): read-only generator-node closure diagnostic.
Writes analyses/M336_closure_diag.json and analyses/M336_closure_perdrive.csv only; never touches drive_master.csv or fuel_recon_master.csv.
Per fuel-instrumented, canonical-clean drive (ens_outlier_v2 == False, distance > 0) re-runs recon_engine.central_estimate_v2_persample and reports,
on ONE common mask, ratio-of-sums totals (kWh/100 km) and day-clustered percentile-bootstrap CIs (seed 42, 4000 draws).
Provenance: reads raw/ via XT_RAW_DIR exactly as fuel_recon.py does (F03: 333/489 raw/ copies are lower-precision re-exports; this is the published-pipeline basis).
Usage: XT_RAW_DIR=$PWD/raw python tools/gtr_closure_diag.py [--limit N]"""
import os, sys, json, argparse
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT)
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import numpy as np, pandas as pd
import recon_engine as RE
sys.path.insert(0, os.path.join(ROOT, "tools"))
from day_bootstrap import ratio_boot_ci
import fuel_recon as FR

NB, SEED = 4000, 42

def _rule_frame(dm):
    """M999 (M951 S2): gross energy on the active throughput integration rule (tools/exposure_frame.py, loaded by path); under r0 the same object."""
    import importlib.util, os
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(here, "exposure_frame.py") if os.path.basename(here) == "tools" else os.path.join(here, "tools", "exposure_frame.py")
    spec = importlib.util.spec_from_file_location("exposure_frame", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.TF.throughput_frame(dm)


def _norm(fn):
    import re
    m = re.match(r"^(\d{4})-?(\d{2})-?(\d{2})[ _](\d{2})-?(\d{2})-?(\d{2})\.csv$", fn)
    return "%s%s%s_%s%s%s.csv" % m.groups() if m else fn

def _raw_names():
    """canonical master key (YYYYMMDD_HHMMSS.csv) -> on-disk file name in raw/ (separators vary: spaces, dashes, underscores)."""
    import re
    out = {}
    for fn in os.listdir(os.path.join(ROOT, "raw")):
        m = re.match(r"^(\d{4})-?(\d{2})-?(\d{2})[ _](\d{2})-?(\d{2})-?(\d{2})\.csv$", fn)
        if m: out["%s%s%s_%s%s%s.csv" % m.groups()] = fn
    return out

def per_drive(f, mrow, raw):
    off = float(mrow.get("I_offset_A_applied", 0.0) or 0.0)
    g = RE.load_drive(raw, off)
    if g is None: return None
    pc = RE.precompute(g)
    agg, ps = RE.central_estimate_v2_persample(pc, mrow, "central")
    dt = ps["dt"]; Pg = ps["Pgen_t"]
    E_gen_ps = float(np.sum(Pg * dt) / 3600.0)
    eo = float(mrow.get("charge_eng_only_kwh", 0) or 0); du = float(mrow.get("charge_dual_kwh", 0) or 0)
    rg = float(mrow.get("charge_pure_regen_kwh", 0) or 0)
    dist = float(mrow["distance_km"])
    return dict(file=f, date=str(mrow["date"]), drive_type=mrow["drive_type"], km=dist,
                E_gen=agg["E_gen"], E_gen_ps=E_gen_ps, g2t=agg["E_gen_to_trac"], trac=agg["E_trac_gross"], b2t=agg["E_batt_to_trac"],
                eng_only=eo, dual=du, regen=rg, gross_chg=float(mrow.get("gross_charge_kwh", np.nan)),
                soc_start=float(mrow.get("soc_start", np.nan)), soc_end=float(mrow.get("soc_end", np.nan)))

def ratio(d, num, den="km", scale=100.0):
    return float(d[num].sum() / d[den].sum() * scale)

def dayboot(d, fn, nb=NB, seed=SEED):
    days = d["date"].unique(); idx = {k: g for k, g in d.groupby("date")}
    rng = np.random.default_rng(seed); out = []
    for _ in range(nb):
        pick = rng.choice(len(days), len(days))
        out.append(fn(pd.concat([idx[days[i]] for i in pick])))
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]

def derive(d):
    """Derived per-drive columns of the closure table (one place, used for the run and for the M398 hybrid run)."""
    d["g2b_master"] = d.eng_only + d.dual
    d["g2b_model"] = d.E_gen_ps - d.g2t            # closes by construction (diagnostic only)
    d["excess"] = d.g2t + d.g2b_master - d.E_gen   # F04 quantity (spec definition: master charge columns)
    d["excess_engonly"] = d.g2t + d.eng_only - d.E_gen   # H1 variant: dual (engine-on torque-verified regen) removed from the generator branch
    d["gen_def_gap"] = d.E_gen_ps - d.E_gen        # H4: regime-volume vs per-sample node
    d["excess_ps"] = d.g2t + d.g2b_master - d.E_gen_ps
    d["batt_in"] = d.g2b_master + d.regen
    d["batt_resid"] = d.batt_in - d.b2t
    d["batt_resid_modelg2b"] = d.g2b_model + d.regen - d.b2t
    return d


def attributed_repin(d, prev, rec, names):
    """M398 (analyses/M398_spec.md): on an identity drift in --ingest mode, recompute the previous IDs from the PRE-ingestion master rows (git HEAD) with the current code (the hybrid run);
    if it reproduces the pin exactly and the drift is confined to the recalibration columns and within tolerance, re-pin automatically. Anything else: the old STOP."""
    import io, subprocess, hashlib
    import m372_closure_common as CM
    import recal_gate as RG
    try:
        raw_head = subprocess.check_output(["git", "show", os.environ.get("XT_CLOSURE_PRE_REF", "HEAD") + ":drive_master.csv"], cwd=ROOT, stderr=subprocess.DEVNULL)      # M466: XT_CLOSURE_PRE_REF = the commit whose master the pin was made on, when the closure was CARRIED across an ingestion (the attribution still requires the hybrid run to reproduce the pin exactly)
    except Exception:
        return CM.assert_previous_identity(d, prev)               # no pre-ingestion master available: the old STOP (writes the drift report)
    head_md5 = hashlib.md5(raw_head).hexdigest()
    old_typed = pd.read_csv(io.BytesIO(raw_head)).set_index("file", drop=False)
    old_str = pd.read_csv(io.BytesIO(raw_head), dtype=str, keep_default_na=False)
    new_str = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), dtype=str, keep_default_na=False)
    rows = []
    for f in prev["file"]:
        raw = names.get(_norm(f))
        if f not in old_typed.index or raw is None or not os.path.exists(RE.BASE + raw):
            break
        r = per_drive(f, old_typed.loc[f], raw)
        if r is None:
            break
        rows.append(r)
    if len(rows) != len(prev):
        CM.write_drift_report(d, prev)
        raise SystemExit("STOP (M398): the hybrid run could not be built for every previous ID (%d of %d)" % (len(rows), len(prev)))
    d_h = derive(pd.DataFrame(rows))
    try:
        orig = None
        try:
            _o = CM.load_record().get("originalPin")
            if _o and _o.get("path") != rec.get("path"):
                orig = pd.read_csv(os.path.join(ROOT, _o["path"]))
        except Exception:
            orig = None
        ev = CM.attribute_recalibration_drift(d, prev, rec, d_h, old_str, new_str, RG.RECAL_COLS, head_md5, orig=orig)
    except SystemExit:
        CM.write_drift_report(d, prev)
        raise
    CM.write_drift_report(d, prev, attribution=ev)
    return CM.repin_previous(d, prev, rec, "auto (M398): closure drift attributed to the recalibrated offset columns (hybrid run reproduces the pin exactly; changed columns %s)" % ev["masterColumnsChangedOnPreviousIds"], evidence=ev)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--m372", action="store_true", help="M372: outputs to analyses/M372_*; raw sha256 + published-ID-set checks BEFORE any estimate; M366 basis label")
    ap.add_argument("--ingest", action="store_true", help="M377c: ingestion mode: outputs to analyses/M377c_*; expected-set rule (previous set pinned in analyses/gtr_closure_record.json) instead of the M336 baseline equality")
    ap.add_argument("--repin-reason", help="M377c: ONE-TIME re-pin of the previous per-drive file (after an acknowledged recalibration and a passing attribution test); skips the identity check and writes the new pin")
    a = ap.parse_args()
    assert not (a.m372 and a.ingest), "--m372 and --ingest are exclusive"
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"))
    dm = _rule_frame(dm)
    names = _raw_names()
    skipped = {"no_file": 0, "no_fuel": 0, "outlier": 0, "none": 0}
    elig = []
    for _, m in dm.iterrows():                      # phase 1: eligibility only (no estimate is computed here)
        f = m["file"]
        raw = names.get(_norm(f))
        if raw is None or not os.path.exists(RE.BASE + raw): skipped["no_file"] += 1; continue
        if m.get("ens_outlier_v2") is True or str(m.get("ens_outlier_v2")) == "True" or not (float(m["distance_km"]) > 0): skipped["outlier"] += 1; continue
        if not FR._has_fuel(RE.BASE + raw): skipped["no_fuel"] += 1; continue
        if pd.isna(m.get("I_offset_A_applied")) or pd.isna(m.get("charge_eng_only_kwh")) or pd.isna(m.get("charge_dual_kwh")):
            skipped["no_battery_inputs"] = skipped.get("no_battery_inputs", 0) + 1; continue   # M336 audit: NaN offset => zero battery power in the published recon
        elig.append((f, m, raw))
    checks = None
    if a.ingest:
        import m372_closure_common as CM
        checks = {"rawOriginals": CM.check_raw_originals({_norm(f): raw for f, _, raw in elig}), "flags": CM.assert_flags_equal(dm), "expectedSet": CM.assert_expected_set([f for f, _, _ in elig], dm)}
        print("M377c checks passed:", json.dumps({k: v for k, v in checks.items() if k != "expectedSet"}), flush=True)
    if a.m372:
        import m372_closure_common as CM
        checks = {"rawOriginals": CM.check_raw_originals({_norm(f): raw for f, _, raw in elig}), "baselineSet": CM.assert_baseline_set([f for f, _, _ in elig], dm)}
        print("M372 checks passed:", json.dumps(checks), flush=True)
    rows = []
    for f, m, raw in elig:
        r = per_drive(f, m, raw)
        if r is None: skipped["none"] += 1; continue
        rows.append(r)
        if a.limit and len(rows) >= a.limit: break
    d = pd.DataFrame(rows)
    d = derive(d)
    PFX = "M377c_closure" if a.ingest else ("M372_closure" if a.m372 else "M336_closure")
    assert not (a.m372 or a.ingest) or not PFX.startswith("M336"), "M372 / ingestion mode must never write M336 files"
    if a.ingest:
        import m372_closure_common as CM
        _prev, _rec = CM.previous_perdrive()
        if a.repin_reason:
            checks["repin"] = CM.repin_previous(d, _prev, _rec, a.repin_reason)
            print("M377c RE-PIN written:", json.dumps(checks["repin"]["previousPerDrive"]), flush=True)
        else:
            _drift, _, _miss, _, _ = CM.identity_drift(d, _prev)
            if not _drift and not _miss:
                checks["previousIdentity"] = CM.assert_previous_identity(d, _prev)
            else:                                                          # M398: attribution (hybrid run); falls back to the old STOP when it cannot be established
                checks["repin"] = attributed_repin(d, _prev, _rec, names)
                checks["previousIdentity"] = {"attributedRecalibrationDrift": True, "newPin": checks["repin"]["previousPerDrive"]}
                print("M398 attributed re-pin:", json.dumps(checks["repin"]["previousPerDrive"]), flush=True)
    d.round(5).to_csv(os.path.join(ROOT, "analyses", PFX + "_perdrive.csv"), index=False, lineterminator="\n")
    tot = {c: ratio(d, c) for c in ["E_gen", "E_gen_ps", "g2t", "g2b_master", "g2b_model", "eng_only", "dual", "regen", "b2t", "trac",
                                    "excess", "excess_engonly", "excess_ps", "gen_def_gap", "batt_resid", "batt_resid_modelg2b"]}
    rel = lambda x: float(x.excess.sum() / x.E_gen.sum())
    # M383 (audit F22): every closure statistic is an additive ratio of column sums; the day bootstrap runs on per-day sufficient statistics
    # (tools/day_bootstrap.py; same draws, estimator, percentile CI: test_day_bootstrap.py checks the former per-draw pd.concat loop to 1e-12)
    relv = {"excess": ("excess", "E_gen"), "excess_engonly": ("excess_engonly", "E_gen"),
            "excess_ps": ("excess_ps", "E_gen_ps"), "gen_def_gap": ("gen_def_gap", "E_gen")}
    res = {"milestone": "M377c" if a.ingest else ("M372" if a.m372 else "M336"), "step": 1, "basis": ((CM.M372_BASIS + "; ") if (a.m372 or a.ingest) else "raw/ via XT_RAW_DIR (F03: lower-precision re-exports; published-pipeline basis); ") + "canonical-clean (ens_outlier_v2 False), distance>0, fuel PID",
           "n_drives": int(len(d)), "n_days": int(d.date.nunique()), "km": float(d.km.sum()), "skipped": skipped,
           "per100km_totals": {k: round(v, 3) for k, v in tot.items()},
           "relative_to_generator": {}, "closure_rule": "95% day-clustered CI of excess/E_gen inside +/-5% overall and per drive-type stratum with n>=10",
           "strata": {}}
    for k, (num, den) in relv.items():
        ci = ratio_boot_ci(d, num, den); est = float(d[num].sum() / d[den].sum())
        res["relative_to_generator"][k] = {"est": round(est, 4), "ci95": [round(ci[0], 4), round(ci[1], 4)], "closed": bool(ci[0] >= -0.05 and ci[1] <= 0.05)}
    for t, g in d.groupby("drive_type"):
        s = {"n": int(len(g)), "days": int(g.date.nunique())}
        if len(g) >= 10:
            ci = ratio_boot_ci(g, "excess", "E_gen"); s["excess_rel"] = {"est": round(rel(g), 4), "ci95": [round(ci[0], 4), round(ci[1], 4)], "closed": bool(ci[0] >= -0.05 and ci[1] <= 0.05)}
        else:
            s["excess_rel"] = "n<10: not evaluated"
        res["strata"][t] = s
    dd = d.assign(dual_share=d.dual / d.g2b_master.replace(0, np.nan), gen_per_km=d.E_gen / d.km)
    cols = ["excess", "dual_share", "gen_per_km", "gen_def_gap"]
    res["exploratory_corr_with_excess_per_km"] = {c: round(float(np.corrcoef((dd.excess / dd.km).fillna(0), (dd[c] / (dd.km if c in ("excess", "gen_def_gap") else 1)).fillna(0))[0, 1]), 3) for c in cols[1:]}
    res["share_drives_excess_positive"] = round(float((d.excess > 0).mean()), 3)
    res["share_dual_in_g2b_master"] = round(float(d.dual.sum() / d.g2b_master.sum()), 4)
    if a.m372 or a.ingest:
        import subprocess
        res["m372"] = {"checks": checks, "scriptGit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(), "summaryArraysSha256Start": os.environ.get("M372_ARRAYS_SHA", "")}
    with open(os.path.join(ROOT, "analyses", PFX + "_diag.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1, ensure_ascii=False); fh.write("\n")
    print(json.dumps({k: res[k] for k in ("n_drives", "n_days", "per100km_totals", "relative_to_generator", "strata", "share_dual_in_g2b_master")}, indent=1))

if __name__ == "__main__":
    main()
