#!/usr/bin/env python3
"""M917 (analyses/M917_spec.md): reconcile the hp-era tally of socCeilingView (stored tally) with the from-raw audit tallies.
Reads: the stored per-drive tally (pickle, the one written by tools/m847_soc_ceiling.py --extract BEFORE the M917 resolver fix),
the repaired tally (pickle written by the fixed --extract), the M915 audit tallies and meta (audit/tmp, git-ignored), drive_master.csv, the raw directory.
Writes analyses/M917_reconcile.json. Diagnostic only: nothing is spliced into the payload.
Usage: PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw python tools/m917_hp_tally_reconcile.py STORED.pkl REPAIRED.pkl"""
import hashlib, json, os, pickle, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd
import project_paths as PP

LABELS = ["<40", "40-50", "50-55", "55-60", "60-63", "63-66", "66-69", "69-72", "72-100"]
OUT = os.path.join(ROOT, "analyses", "M917_reconcile.json")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def cell_tally(T, frame, era, cls, k):
    """stored-tally definition: drives with SoC seconds in band k, class by cohort, era by tally era."""
    sub = frame[(frame["cohort"] == cls) & (frame["file"].map(lambda f: T.get(f, {}).get("era")) == era)]
    sec = pp = at = 0.0; drv = set(); days = set(); drvpp = set()
    for r in sub.itertuples():
        v = T.get(r.file)
        if not v or "rec" not in v:
            continue
        rec = v["rec"][k]
        if rec[0] > 0:
            drv.add(r.file); days.add(r.date); sec += rec[0]
        if rec[5] > 0:
            drvpp.add(r.file)
        pp += rec[5]; at += rec[6]
    return {"nDrivesSoc": len(drv), "nDrivesWithPp": len(drvpp), "nDays": len(days), "socSeconds": sec, "ppSeconds": pp, "ppAtMaxShare": (at / pp) if pp > 0 else None}


def cell_audit(A, meta, era, cls, band):
    rows = []
    for fn, e, st, c in A:
        if st != "ok" or e != era:
            continue
        m = meta.loc[fn]
        if m.ens_outlier_v2 is True or m.ens_outlier_v2 != False or not m.distance_km > 0 or m.thermal_regime_raw != cls:
            continue
        if band in c and c[band][0] > 0:
            rows.append((fn, m.date, c[band][0], c[band][1]))
    s = sum(r[2] for r in rows); a = sum(r[3] for r in rows)
    return {"nDrives": len(rows), "nDays": len({r[1] for r in rows}), "seconds": s, "ppAtMaxShare": (a / s) if s > 0 else None}


def main():
    import m646_cohort_contrast as M
    stored = pickle.load(open(sys.argv[1], "rb")); repaired = pickle.load(open(sys.argv[2], "rb"))
    A = pickle.load(open(os.path.join(ROOT, "audit", "tmp", "m915_audit_cells_N.pkl"), "rb"))
    meta = pd.read_csv(os.path.join(ROOT, "audit", "tmp", "m915_audit_meta.csv"), encoding="utf-8").set_index("file")
    dm = pd.read_csv("drive_master.csv", usecols=["file", "date", "distance_km", "ens_outlier_v2"], low_memory=False, encoding="utf-8")
    frame = M.load(); frame = frame[frame["canon"] & (frame["distance_km"] > 0)][["file", "date", "cohort"]]
    res = {"milestone": "M917", "spec": "analyses/M917_spec.md", "specSha256": sha("analyses/M917_spec.md"), "masterMd5": md5("drive_master.csv"),
           "scriptSha256": sha(__file__), "storedTallySha256": sha(sys.argv[1]), "repairedTallySha256": sha(sys.argv[2])}
    # D1 raw resolution
    old = [PP.resolve_raw(f) for f in dm["file"]]; new = [PP.resolve_raw_any(f) for f in dm["file"]]
    res["D1_rawResolution"] = {"nMaster": len(dm), "resolvedByResolveRaw": int(sum(1 for p in old if p)), "resolvedOnlyByDigitMatch": int(sum(1 for o, n in zip(old, new) if not o and n)),
                               "unresolvedByBoth": int(sum(1 for n in new if not n)),
                               "unresolvedKeyForms": {"compactYYYYMMDD_HHMMSS": int(sum(1 for f, o in zip(dm["file"], old) if not o and re.fullmatch(r"\d{8}_\d{6}\.csv", f))),
                                                      "other": int(sum(1 for f, o in zip(dm["file"], old) if not o and not re.fullmatch(r"\d{8}_\d{6}\.csv", f)))}}
    # header era by raw read
    hera = {}
    for f, p in zip(dm["file"], new):
        if not p:
            hera[f] = "noraw"; continue
        h = pd.read_csv(p, nrows=0, encoding="utf-8").columns
        hera[f] = "kW" if "[BMS] Input possible power (kW)" in h else ("hp" if "[BMS] Input possible power (hp)" in h else "none")
    res["D1_rawResolution"]["headerEraCounts"] = pd.Series(hera).value_counts().to_dict()
    # D2 era assignment
    def ct(T):
        t = pd.DataFrame({"header": pd.Series(hera), "tally": pd.Series({f: (T[f].get("era") if "rec" in T.get(f, {}) else "notTallied") for f in hera})})
        t["tally"] = t["tally"].fillna("none")
        return {f"{a}|{b}": int(n) for (a, b), n in t.groupby(["header", "tally"]).size().items()}
    res["D2_eraCrosstab(header|tally)"] = {"stored": ct(stored), "repaired": ct(repaired)}
    # D3 eligibility
    aud = set(f for f in meta.index if meta.loc[f, "ens_outlier_v2"] == False and meta.loc[f, "distance_km"] > 0)
    fr = set(frame["file"])
    res["D3_eligibility"] = {"nFrame": len(fr), "nAuditFrame": len(aud), "onlyInFrame": sorted(fr - aud)[:10], "nOnlyInFrame": len(fr - aud), "onlyInAudit": sorted(aud - fr)[:10], "nOnlyInAudit": len(aud - fr)}
    # D4 class
    j = frame.set_index("file").join(meta[["thermal_regime_raw"]])
    res["D4_class"] = {"agreement": float((j["cohort"] == j["thermal_regime_raw"]).mean())}
    # D5 cells
    cells = {}
    for era, cls, band in (("hp", "warm", "69-72"), ("hp", "shoulder", "66-69"), ("hp", "warm", "72-100"), ("hp", "shoulder", "69-72"), ("kW", "warm", "66-69"), ("kW", "shoulder", "60-63"), ("kW", "cold", "50-55")):
        k = LABELS.index(band)
        cells[f"{era} {cls} {band}"] = {"stored": cell_tally(stored, frame, era, cls, k), "repaired": cell_tally(repaired, frame, era, cls, k), "audit": cell_audit(A, meta, era, cls, band)}
    res["D5_cells"] = cells
    # D6: provenance of "83 drives / 31 days"
    sel = {}
    for name, fn_ in {"hp, all classes, any band": lambda e, c, b: e == "hp", "hp, all classes, band 69-72": lambda e, c, b: e == "hp" and b == "69-72", "hp, warm, any band": lambda e, c, b: e == "hp" and c == "warm"}.items():
        fs = set(); ds = set()
        for fn, e, st, cc in A:
            if st != "ok" or fn not in aud:
                continue
            m = meta.loc[fn]
            for b, (s, a) in cc.items():
                if s > 0 and fn_(e, m.thermal_regime_raw, b):
                    fs.add(fn); ds.add(m.date)
        sel[name] = {"nDrives": len(fs), "nDays": len(ds)}
    res["D6_eightyThreeSearch"] = sel
    json.dump(res, open(OUT, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, default=float)
    print(json.dumps({k: res[k] for k in ("D1_rawResolution", "D2_eraCrosstab(header|tally)", "D3_eligibility", "D4_class", "D6_eightyThreeSearch")}, indent=1, default=float))
    for k, v in cells.items():
        print(k, json.dumps(v, default=float))


if __name__ == "__main__":
    main()
