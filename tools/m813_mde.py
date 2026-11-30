"""M813 (analyses/M813_spec.md Rev 2, R4): simulated power / minimum detectable effect of the day-block permutation test (report only, never a gate).

Day-level sequences of the observed length and observed day keys: each day is 'urban-only' or 'not' (two classes); the next day repeats the previous day's class with probability lam
(extra persistence) and otherwise draws its class independently from the observed marginal; the day's composition is drawn with replacement from the observed pool of that class.
Power = share of simulated sequences with p < 0.05 (primary: whole run; S1: ISO year-week strata), 499 permutations per test. lam = 0 gives the type-I error.
Writes analyses/M813_mde.json. Usage: python tools/m813_mde.py [--reps 200]"""
import json, os, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
import compute_summary_arrays as C  # noqa: E402

reps = int(sys.argv[sys.argv.index("--reps") + 1]) if "--reps" in sys.argv else 200
dm = pd.read_csv("drive_master.csv")
d = C._full_datetimes(dm).dropna(subset=["ts_full"]).sort_values("ts_full").reset_index(drop=True)
idx = {c: i for i, c in enumerate(C.CLASS_ORDER)}
segs, sdays, cur, cdays = [], [], [], []
for _, r in d.iterrows():
    cls = r["drive_type"] if r["drive_type"] in idx else None
    if cls is None:
        if cur:
            segs.append(cur); sdays.append(cdays); cur, cdays = [], []
        continue
    cur.append(idx[cls]); cdays.append(str(r["ts_full"])[:10])
if cur:
    segs.append(cur); sdays.append(cdays)
runs = C._daypermute_blocks(segs, sdays)
blocks = [b for run in runs for b in run]
pool = {0: [labs for _, labs in blocks if all(c == 0 for c in labs)], 1: [labs for _, labs in blocks if any(c != 0 for c in labs)]}
q1 = len(pool[1]) / len(blocks)
keys = [dv for _, (dv, _) in enumerate(blocks)]
rng = np.random.default_rng(2026)
out = {"sourceSpec": "analyses/M813_spec.md Rev 2 R4", "reps": reps, "nPermutationsPerTest": 499, "nDayBlocks": len(blocks), "marginalNotUrbanOnlyDay": round(q1, 4), "grid": []}
for lam in (0.0, 0.1, 0.2, 0.3, 0.5):
    hit_p = hit_s = 0
    for _ in range(reps):
        cls = []
        for i in range(len(blocks)):
            cls.append(cls[-1] if (i and rng.random() < lam) else int(rng.random() < q1))
        sim = [(keys[i], list(pool[c][int(rng.integers(0, len(pool[c])))])) for i, c in enumerate(cls)]
        r1 = C._regime_daypermute_core([sim], len(C.CLASS_ORDER), 499, int(rng.integers(1, 10**6)), None)
        r2 = C._regime_daypermute_core([sim], len(C.CLASS_ORDER), 499, int(rng.integers(1, 10**6)), "week")
        hit_p += int(r1 is not None and r1["p"] < 0.05); hit_s += int(r2 is not None and r2["p"] < 0.05)
    out["grid"].append({"lam": lam, "powerPrimary": round(hit_p / reps, 3), "powerS1": round(hit_s / reps, 3)})
    print(out["grid"][-1], flush=True)
ok80 = [g["lam"] for g in out["grid"] if g["lam"] > 0 and g["powerPrimary"] >= 0.8 and g["powerS1"] >= 0.8]
out["mde80"] = ok80[0] if ok80 else "not reached on the grid"
out["note"] = "report only; lam is the extra probability that a day repeats the previous day's class (urban-only day or not); a non-rejection is 'not established at this support', never 'absent'"
with open(os.path.join("analyses", "M813_mde.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
print("mde80:", out["mde80"])
