#!/usr/bin/env python3
"""M951 S1: per-drive throughput under both rules, from the same I/V pairs as the energy block of compute_drive_summary_v6.py (its own loaders and tolerances).

The r0 pass repeats the master's rounding order and must reproduce every master column at stored precision, and ah_throughput.csv; else nothing is written.
The c1 values go to the sidecar throughput_c1.csv. drive_master.csv is read only.
Usage: python tools/throughput_c1.py [--check] [--rebuild]
"""
import json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import throughput_rule as TR          # noqa: E402
import ah_throughput as AH            # noqa: E402  (raw loader by master file key)

SIDECAR = os.path.join(ROOT, "throughput_c1.csv")
SUMMARY = os.path.join(ROOT, "throughput_c1_summary.json")
METHOD_VERSION = 1
KWH = ("gross_discharge_kwh", "gross_charge_kwh", "gross_throughput_kwh", "charge_eng_on_kwh", "charge_eng_off_kwh", "charge_eng_only_kwh",
       "charge_dual_kwh", "charge_pure_regen_kwh", "charge_lowtq_engoff_kwh")
DERIVED = ("charge_fraction", "regen_share_of_charge", "motor_regen_lower_pct", "motor_regen_upper_pct", "gtc", "fce")
REPLACED = KWH + DERIVED                 # master columns the c1 frame replaces; net_draw and peaks are not rule dependent
AH_COLS = ("ah_discharge", "ah_charge", "ah_throughput")
MASTER_TOL = 1e-9
AH_TOL = 1.5e-6                          # ah_throughput.csv is exported with 6 decimals
NET_TOL_KWH = 1e-6


def pairs(csv_bytes):
    """aligned samples of one drive exactly as the v6 energy block builds them; None if there is nothing to integrate."""
    import compute_drive_summary_v6 as D
    df, t = D._prep_bytes(csv_bytes)
    I = D._series(df, t, "I")
    V = D._series(df, t, "V", lo=200, hi=450)
    if I is None or V is None or len(I) <= 2:
        return None
    e = D._asof(I.copy(), V, "V", D.V_ALIGN_TOL).dropna(subset=["V"])
    e = D._asof(e, D._series(df, t, "eng_rpm", lo=0), "eng_rpm", D.ENG_ALIGN_TOL)
    if len(e) < 2:
        return None
    e["Id"] = -e["v"]
    e["P"] = e["Id"] * e["V"] / 1000.0
    dt = (e["t"].diff().dt.total_seconds().clip(lower=0, upper=D.DT_CAP_S).fillna(0) / 3600.0).to_numpy()
    tq = D._series(df, t, "target_torque")
    tqr = None
    if tq is not None:
        tqr = (D._asof(e.copy(), tq, "tq", "1500ms")["tq"].fillna(0) < -15).to_numpy()
    return {"dt": dt, "P": e["P"].to_numpy(), "Id": e["Id"].to_numpy(dtype=float), "eng": (e["eng_rpm"].fillna(0) > 400).to_numpy(), "tqr": tqr,
            "cap_kwh": D.CAP_KWH}


def columns(s, rule):
    """the replaced master columns (same rounding order as v6) plus unrounded Ah and net."""
    disc, chg = TR.split(s["dt"], s["P"], rule)
    eng, tqr = s["eng"], s["tqr"]
    r = {"gross_discharge_kwh": round(float(disc.sum()), 4), "gross_charge_kwh": round(float(chg.sum()), 4)}
    thr = r["gross_discharge_kwh"] + r["gross_charge_kwh"]
    gc = r["gross_charge_kwh"]
    r["gross_throughput_kwh"] = round(thr, 4)
    r["gtc"] = round(thr / s["cap_kwh"], 4)
    r["fce"] = round(thr / (2 * s["cap_kwh"]), 4)
    r["charge_eng_on_kwh"] = round(float(chg[eng].sum()), 4)
    r["charge_eng_off_kwh"] = round(float(chg[~eng].sum()), 4)
    r["charge_fraction"] = round(gc / thr * 100, 1) if thr > 0 else None
    r["regen_share_of_charge"] = round(r["charge_eng_off_kwh"] / gc * 100, 1) if gc > 0 else None
    if tqr is not None:
        for name, mask in (("charge_eng_only_kwh", eng & ~tqr), ("charge_dual_kwh", eng & tqr), ("charge_pure_regen_kwh", ~eng & tqr),
                           ("charge_lowtq_engoff_kwh", ~eng & ~tqr)):
            r[name] = round(max(float(chg[mask].sum()), 0), 4)
        if gc > 0:
            r["motor_regen_lower_pct"] = round(r["charge_pure_regen_kwh"] / gc * 100, 1)
            r["motor_regen_upper_pct"] = round((r["charge_pure_regen_kwh"] + r["charge_dual_kwh"]) / gc * 100, 1)
    ad, ac = TR.split(s["dt"], s["Id"], rule)
    r.update(ah_discharge=float(ad.sum()), ah_charge=float(ac.sum()))
    r["ah_throughput"] = r["ah_discharge"] + r["ah_charge"]
    r["net_unrounded"] = float(disc.sum() - chg.sum())
    r["bucket_residual"] = float(chg.sum() - chg[eng].sum() - chg[~eng].sum())
    return r


def mismatches(file, r0, master_row, ah_row):
    out = []
    for c in REPLACED:
        a, b = r0.get(c), master_row.get(c)
        if (a is None or pd.isna(a)) != (b is None or pd.isna(b)):
            out.append((file, c, a, b))
        elif a is not None and not pd.isna(a) and abs(float(a) - float(b)) > MASTER_TOL:
            out.append((file, c, a, float(b)))
    for c in AH_COLS:
        b = ah_row.get(c)
        if b is None or pd.isna(b) or abs(r0[c] - float(b)) > AH_TOL:
            out.append((file, "sidecar " + c, r0[c], b))
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    os.chdir(ROOT)
    master = pd.read_csv("drive_master.csv", low_memory=False, encoding="utf-8")
    ah = pd.read_csv(AH.SIDECAR, encoding="utf-8", keep_default_na=False, na_values=[""]).set_index("file")
    old = {}
    if os.path.exists(SIDECAR) and "--rebuild" not in argv and "--check" not in argv:
        o = pd.read_csv(SIDECAR, encoding="utf-8", dtype={"raw_sha256": str})
        old = {r["file"]: r for r in o.to_dict("records") if r["method_version"] == METHOD_VERSION}
    load = AH.raw_loader()
    rows, bad, errors = [], [], []
    for m in master.to_dict("records"):
        f = m["file"]
        data = load(f)
        if data is None:
            errors.append((f, "raw file missing"))
            continue
        sha = AH.hashlib.sha256(data).hexdigest()
        if f in old and old[f]["raw_sha256"] == sha:
            rows.append(old[f])
            continue
        row = {"file": f, "date": m["date"], "raw_sha256": sha, "method_version": METHOD_VERSION}
        s = None if pd.isna(m["gross_discharge_kwh"]) else pairs(data)
        if s is None:
            if not pd.isna(m["gross_discharge_kwh"]):
                errors.append((f, "master has energy but no integrable pairs"))
        else:
            r0, c1 = columns(s, TR.R0), columns(s, TR.C1)
            bad += mismatches(f, r0, m, ah.loc[f].to_dict())
            if abs(r0["net_unrounded"] - c1["net_unrounded"]) > NET_TOL_KWH:
                errors.append((f, "net differs between the rules"))
            if abs(c1["bucket_residual"]) > NET_TOL_KWH:
                errors.append((f, "charge buckets do not sum to the charge"))
            row.update({c: c1.get(c) for c in REPLACED + AH_COLS})
        rows.append(row)
    if bad or errors:
        print(json.dumps({"status": "FAILED", "nMismatch": len(bad), "first": bad[:8], "errors": errors[:8]}, default=str))
        return 1
    out = pd.DataFrame(rows, columns=["file", "date", *REPLACED, *AH_COLS, "raw_sha256", "method_version"])
    text = out.to_csv(index=False, lineterminator="\n", float_format="%.6f")
    totals = {c: round(float(out[c].sum()), 4) for c in ("gross_discharge_kwh", "gross_charge_kwh", "gross_throughput_kwh", "gtc", "ah_throughput")}
    summary = {"_provenance": "GENERATED by tools/throughput_c1.py; do not hand-edit", "rule": TR.C1, "methodVersion": METHOD_VERSION,
               "nDrives": int(len(out)), "nDrivesWithPairs": int(out["gross_discharge_kwh"].notna().sum()), "totals": totals,
               "r0ReproducesMasterAndAhSidecar": True, "masterMd5": AH.hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()}
    if "--check" in argv:
        with open(SIDECAR, encoding="utf-8", newline="") as fh:
            same = fh.read() == text
        print(("PASS " if same else "FAIL ") + "throughput_c1.csv " + json.dumps(totals))
        return 0 if same else 1
    with open(SIDECAR, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    with open(SUMMARY, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, indent=1, sort_keys=True)
    print(json.dumps(summary["totals"] | {"nDrivesWithPairs": summary["nDrivesWithPairs"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
