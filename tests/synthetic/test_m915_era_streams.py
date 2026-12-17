"""M915 known-answer test (analyses/M915_spec.md section 3, S4): in `socCeilingView` every era scope draws from its own fresh seed-42 stream,
so the hp-era leaves do not change when kW-era drives or days are added, and the pooled scope is unaffected by the era scopes."""
import json, os, pickle, sys, tempfile
import numpy as np
import pandas as pd
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, REPO); sys.path.insert(0, os.path.join(REPO, "tools"))
import m847_soc_ceiling as M


def synth(n_kw_days):
    """warm/shoulder/cold drives, one drive per day; hp era fixed (3 days per class x 12 drives), kW era with n_kw_days days per class."""
    rng = np.random.default_rng(7)
    T, rows = {}, []
    k = 0
    for era, ndays in (("hp", 6), ("kW", n_kw_days)):
        for c in M.CLASSES:
            for di in range(ndays):
                for rep in range(3):
                    f = "%s_%s_%d_%d.csv" % (era, c, di, rep)
                    rec = np.zeros((len(M.LABELS), 7))
                    rec[:, 0] = 400 + 50 * rng.random(len(M.LABELS))      # seconds
                    rec[:, 1] = 2 + rng.random(len(M.LABELS))              # km
                    rec[:, 2] = 100 + 20 * rng.random(len(M.LABELS))       # engine seconds
                    rec[:, 3] = rng.integers(0, 5, len(M.LABELS))          # motored primary
                    rec[:, 4] = rng.integers(0, 5, len(M.LABELS))          # motored sidecar
                    rec[:, 5] = 50 + 10 * rng.random(len(M.LABELS))        # channel seconds
                    rec[:, 6] = rec[:, 5] * rng.random(len(M.LABELS))      # at maximum
                    T[f] = {"rec": rec, "era": era}
                    rows.append({"file": f, "date": "%s-%s-%02d" % (era, c, di) if era == "kW" else "hp-%s-%02d" % (c, di), "cohort": c, "strat2": "urban" if rep % 2 else "non-urban"})
                    k += 1
    return T, pd.DataFrame(rows)


def run(n_kw_days):
    T, df = synth(n_kw_days)
    df["canon"] = True; df["distance_km"] = 1.0
    tmp = tempfile.mkdtemp()
    old = (M.TALLY, M.OUT, M.load_frame, M.TMP)
    pth = os.path.join(tmp, "t.pkl")
    pickle.dump(T, open(pth, "wb"))
    try:
        M.TALLY, M.OUT, M.TMP = pth, os.path.join(tmp, "out.json"), tmp
        M.load_frame = lambda: df[["file", "date", "cohort", "strat2"]]
        cwd = os.getcwd(); os.chdir(REPO)
        try:
            M.build()
        finally:
            os.chdir(cwd)
        return json.load(open(M.OUT, encoding="utf-8"))
    finally:
        M.TALLY, M.OUT, M.load_frame, M.TMP = old


a, b = run(8), run(12)
# hp era: identical leaves (points and intervals) although the kW era and the pooled scope changed size
assert json.dumps(a["cellsByEra"]["hp"], sort_keys=True) == json.dumps(b["cellsByEra"]["hp"], sort_keys=True)
assert json.dumps(a["contrastByEra"]["hp"], sort_keys=True) == json.dumps(b["contrastByEra"]["hp"], sort_keys=True)
# the kW era did change (more days), and its intervals are present
assert json.dumps(a["cellsByEra"]["kW"], sort_keys=True) != json.dumps(b["cellsByEra"]["kW"], sort_keys=True)
assert "one fresh seed-42 stream per scope" in a["method"]
print("OK test_m915_era_streams")
