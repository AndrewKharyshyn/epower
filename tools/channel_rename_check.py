#!/usr/bin/env python3
"""M827: evidence for the logger-app channel renames from 2026-11-21 (Director condition I1). Writes analyses/M827_channel_rename_check.json.
Reports, from the files: (1) for each renamed pair the number of files carrying both names (zero = no direct equality test possible) and the first/last dates;
(2) where both names exist (fuel rate), element-wise equality; (3) the plausibility ratios: rate integral / fuel counter (old vs new files) and oil minus coolant
(end gap, peak gap, correlation) old vs new; (4) columns present in the earlier files and absent from the new ones and vice versa.
Wording: the new names are READ AS the old channels because the relations to other channels are unchanged; this is not a proof of identity.
Usage: XT_RAW_DIR=raw python tools/channel_rename_check.py [--old-from 2026-10-20] [--new-from 2026-11-21]"""
import csv, glob, json, os, sys
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
OLD_FROM = sys.argv[sys.argv.index("--old-from") + 1] if "--old-from" in sys.argv else "2026-10-20"
NEW_FROM = sys.argv[sys.argv.index("--new-from") + 1] if "--new-from" in sys.argv else "2026-11-21"
PAIRS = {"fuelRate": ("Витрати палива (L/h)", "Миттєва витрата палива (л/год) (L/h)"),
         "oilTemperature": ("Температура олії у двигуні (℃)", "Температура моторної оливи (℃)"),
         "vgtActualA": ("Variable Geometry Turbo A Position (%)", "Положення турбіни зі змінною геометрією A (%)"),
         "vgtCommandedA": ("Commanded Variable Geometry Turbo A Position (%)", "Задане положення турбіни зі змінною геометрією A (%)"),
         "vgtCommandedB": ("Commanded Variable Geometry Turbo B Position (%)", "Задане положення турбіни зі змінною геометрією B (%)"),
         "railPressureCommanded": ("Commanded Fuel Rail Pressure (kPa)", "Заданий тиск у паливній рампі (kPa)"),
         "airFuelRatio": ("Співвідношення паливо/повітря ()", "Задане еквівалентне співвідношення паливо/повітря ()"),
         "throttleCommanded": ("Задане положення дросельної заслінки (РХХ) (%)", "Задане положення приводу дросельної заслінки (%)")}
COOL, USED = "Температура охолодної рідини (℃)", "Використане паливо (L)"
files = sorted(os.path.basename(f) for f in glob.glob(os.path.join(RAW, "20*.csv")))
hdr = {f: set(next(csv.reader(open(os.path.join(RAW, f), encoding="utf-8-sig", newline="")))) for f in files}
old = [f for f in files if OLD_FROM <= f[:10] < NEW_FROM]
new = [f for f in files if f[:10] >= NEW_FROM]
out = {"oldWindow": [OLD_FROM, NEW_FROM], "nOldFiles": len(old), "nNewFiles": len(new), "pairs": {}}
for k, (o, n) in PAIRS.items():
    fo = [f for f in files if o in hdr[f]]
    fn = [f for f in files if n in hdr[f]]
    both = [f for f in files if o in hdr[f] and n in hdr[f]]
    r = {"oldName": o, "newName": n, "nFilesOld": len(fo), "nFilesNew": len(fn), "nFilesBoth": len(both), "lastOldNameFile": fo[-1] if fo else None, "firstNewNameFile": fn[0] if fn else None}
    if both:
        eq = 0
        for f in both:
            d = pd.read_csv(os.path.join(RAW, f), usecols=[o, n], low_memory=False).apply(pd.to_numeric, errors="coerce")
            eq += int(np.array_equal(d[o].fillna(-9).values, d[n].fillna(-9).values))
        r["elementwiseEqualFiles"] = eq
    out["pairs"][k] = r

def _ratio(f, col):
    d = pd.read_csv(os.path.join(RAW, f), usecols=["time", col, USED], low_memory=False)
    t = np.unwrap(pd.to_timedelta(d["time"].str[-12:]).dt.total_seconds().to_numpy(), period=86400)
    r = pd.to_numeric(d[col], errors="coerce"); u = pd.to_numeric(d[USED], errors="coerce"); m = r.notna().to_numpy()
    if m.sum() < 30 or u.notna().sum() < 2: return None
    integ = np.sum(r.to_numpy()[m][:-1] * np.diff(t[m]).clip(max=5)) / 3600
    du = u.dropna().iloc[-1] - u.dropna().iloc[0]
    return float(integ / du) if du > 0.05 else None

def _oil(f, col):
    d = pd.read_csv(os.path.join(RAW, f), usecols=lambda c: c in (col, COOL), low_memory=False).apply(pd.to_numeric, errors="coerce")
    if col not in d or COOL not in d: return None
    x = d.ffill().dropna()
    if len(x) < 120: return None
    return dict(end=float(x[col].iloc[-1] - x[COOL].iloc[-1]), peak=float(x[col].max() - x[COOL].max()), corr=float(x[col].corr(x[COOL])))
fo, fn = PAIRS["fuelRate"][1], PAIRS["fuelRate"][1]
rat = {t: [x for x in (_ratio(f, fo) for f in L if fo in hdr[f] and USED in hdr[f]) if x is not None] for t, L in (("old", old), ("new", new))}
out["fuelRateIntegralOverCounter"] = {t: {"n": len(v), "median": round(float(np.median(v)), 4), "iqr": [round(float(np.percentile(v, 25)), 4), round(float(np.percentile(v, 75)), 4)],
                                          "p5_p95": [round(float(np.percentile(v, 5)), 4), round(float(np.percentile(v, 95)), 4)]} for t, v in rat.items()}
O, N = PAIRS["oilTemperature"]
oo = [x for x in (_oil(f, O) for f in old if O in hdr[f]) if x]; on = [x for x in (_oil(f, N) for f in new if N in hdr[f]) if x]
out["oilMinusCoolant"] = {t: {"n": len(v), "medianEndGapC": round(float(np.median([x["end"] for x in v])), 2), "medianPeakGapC": round(float(np.median([x["peak"] for x in v])), 2),
                              "medianCorr": round(float(np.nanmedian([x["corr"] for x in v])), 3)} for t, v in (("old", oo), ("new", on))}
ao, an = set().union(*[hdr[f] for f in old]), set().union(*[hdr[f] for f in new])
out["columnsOnlyInNewFiles"], out["columnsOnlyInOldFiles"] = sorted(an - ao), sorted(ao - an)
with open(os.path.join(ROOT, "analyses", "M827_channel_rename_check.json"), "w", encoding="utf-8", newline="\n") as fh:
    fh.write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(json.dumps({k: out[k] for k in ("fuelRateIntegralOverCounter", "oilMinusCoolant")}, ensure_ascii=False))
