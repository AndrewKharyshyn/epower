#!/usr/bin/env python3
"""M1022 (spec analyses/M1022_spec.md Rev 1): the one-shot held-out look of the frozen M495 hazard fit. No refit.

  python tools/m1022_heldout.py rehearse --tables T.pkl --out audit/tmp/m1022/rehearsal.json   # hard stops, then an in-sample code test
  python tools/m1022_heldout.py run      --tables T.pkl                                        # once: analyses/M1022_result.json

T.pkl is the output of `python tools/m318_run.py tables` on the whole corpus. Hazards are model-derived, events detector-derived (M231).
"""
import argparse, hashlib, json, os, pickle, platform, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd

import m119v2_model as m
import m428_oot as O
import m495_rolling_origin as R

SIDES = ("start", "stop")
ART = os.path.join(ROOT, "analyses", "M495_frozen_fit.json")
RESULT = os.path.join(ROOT, "analyses", "M1022_result.json")
ART_SHA = "0be2cf961ae221f460fa074462e8ab0980fdb3e10d42fc2163fd310f8aca88e4"
MASTER_MD5 = "9d43013775f03224b12ac0d00da2d116"
LAST_TRAIN = "2026-10-17"
FREEZE_LOCAL = pd.Timestamp("2026-10-23 22:29:10")          # merge of the frozen artifact, local time
TRAIN_COUNTS = {"start": (463303, 6403), "stop": (363304, 6373)}
THRESH = {"drives": 100, "days": 40, "eventsPerSide": 300, "essDays": 15}
LEVELS = ((2.5, 97.5), (1.25, 98.75))                        # 95 %, and 97.5 % for two sides (sensitivity)
BOOT_B, SEED = 4000, 42


class HardStop(SystemExit):
    pass


def need(ok, what):
    if not ok:
        raise HardStop("M1022 hard stop (no metric computed, the look is not consumed): " + what)


def held_out_files(dm):
    start = pd.to_datetime(dm["date"].astype(str) + " " + dm["time_start"].astype(str))
    return set(dm.loc[(dm["date"].astype(str) > LAST_TRAIN) & (start > FREEZE_LOCAL), "file"])


def preconditions(te):
    """Booleans only: nothing else about the held-out rows leaves this function."""
    per_day = te.groupby("day").size().to_numpy(float)
    return {"drives": bool(te["file"].nunique() >= THRESH["drives"]), "days": bool(te["day"].nunique() >= THRESH["days"]),
            "events": bool(te["y"].sum() >= THRESH["eventsPerSide"]),
            "effectiveDayClusters": bool(len(per_day) > 0 and per_day.sum() ** 2 / (per_day ** 2).sum() >= THRESH["essDays"])}


def wording(states):
    d1, d2, d3 = states["D1"], states["D2"], states["D3"]
    if d1 == "FAIL" or d2 == "MATERIAL":
        out = "degradation flagged (planning thresholds)"
    elif d1 == "PASS" and d2 == "within" and d3 != "MATERIAL" and (states["jackknifeD1"], states["jackknifeD2"]) == (d1, d2):
        out = "no material out-of-time degradation detected (planning thresholds; not equivalence)"
    else:
        why = [x for x, bad in (("D2 " + d2, d2 != "within"), ("D3 MATERIAL", d3 == "MATERIAL"),
                                ("the jackknife disagrees", (states["jackknifeD1"], states["jackknifeD2"]) != (d1, d2))) if bad]
        out = "not established: " + "; ".join(why)
    return out + (" [extrapolation]" if d3 == "MATERIAL" else "")


def bands(te, p):
    out, edges = [], (-np.inf,) + O.TPACK_BANDS + (np.inf,)
    tp = te["tpack"].to_numpy(float)
    for lo, hi in zip(edges[:-1], edges[1:]):
        mk = (tp >= lo) & (tp < hi)
        ev, ex = float(te["y"].to_numpy(float)[mk].sum()), float(p[mk].sum())
        lab = ("< %g C" % hi) if lo == -np.inf else ((">= %g C" % lo) if hi == np.inf else "%g to < %g C" % (lo, hi))
        out.append({"band": lab, "atRiskSeconds": int(mk.sum()), "events": int(ev), "expected": round(ex, 2), "OE": round(ev / ex, 4) if ex > 0 and ev > 0 else None})
    return out


def run_side(tr, te, art_side, b=BOOT_B, seed=SEED):
    """The frozen fit applied to complete-case rows te; tr (complete-case training rows) only defines the support."""
    p, p1, p0v = R.apply_frozen(art_side, te)
    blk, per, union = O.assess(tr, te, p, p0v, p1, b, seed)
    lv = R.PiecesQ(te["day"].values, te["y"].to_numpy(float), p, p0v, p1).boot_levels(b, seed, LEVELS)
    blk["ci975TwoSides"] = {k: (O._ci_round(v[1]) if v else None) for k, v in lv.items()}
    blk["wording"] = wording(blk["states"])
    out = {"primary": blk, "support": {"perPredictor": per, **union}, "OEbyPackTemperatureBand": bands(te, p)}
    inside = ~O.support_excess(tr, te)[2]
    for name, mask in (("inSupport", inside), ("outOfSupport", ~inside)):
        if mask.sum() and te[mask]["day"].nunique() > 2:
            s, _, _ = O.assess(tr, te[mask].reset_index(drop=True), p[mask], p0v[mask], p1[mask], b, seed + 1, with_support=False)
            out.setdefault("supportSplit", {})[name] = {k: s[k] for k in ("nDrives", "nDays", "atRiskSeconds", "events", "essDays", "point", "ci95Percentile")} | {"share": round(float(mask.mean()), 5)}
    y = te["y"].to_numpy(float)
    perd = te.assign(_ll=O._ll_vec(y, p), _ll0=O._ll_vec(y, p0v), _ev=y).groupby("file").agg(ll=("_ll", "sum"), ll0=("_ll0", "sum"), ev=("_ev", "sum"))
    el = perd[perd["ev"] >= O.MIN_EVENTS_PER_DRIVE]
    skill = 1 - el["ll"] / el["ll0"]
    out["perDrive"] = {"minEvents": O.MIN_EVENTS_PER_DRIVE, "nDrivesEligible": int(len(el)),
                       "medianSkillVsB0": O._r(skill.median()) if len(el) else None, "shareSkillAbove0": O._r((skill > 0).mean(), 4) if len(el) else None}
    return out


def md5_file(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def hard_stops(tables_path):
    """Spec order 1. Returns the artifact, the master, the per-side complete-case training rows and the full tables."""
    need(R.sha(ART) == ART_SHA, "frozen artifact sha differs")
    with open(ART, encoding="utf-8") as f:
        art = json.load(f)
    need(R.sha(os.path.join(ROOT, "m119v2_model.py")) == art["_provenance"]["m119v2ModelSha256"], "m119v2_model.py differs from the frozen one")
    need(md5_file(os.path.join(ROOT, "drive_master.csv")) == MASTER_MD5, "master MD5 differs")
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    with open(tables_path, "rb") as f:
        P = pickle.load(f)
    need(list(P["files"]) == list(dm["file"]), "tables were built for another master")
    S, T = P["tables"][0], P["tables"][1]
    import replay_master as RM
    for fn in dm["file"]:
        RM.verify_raw_identity(os.path.join(ROOT, "raw_only", fn), fn)
    seen = set(S["file"]) | set(T["file"])
    for fn in dm["file"]:                                      # a drive absent from both tables must be readable (no silent read error)
        if fn not in seen:
            with open(os.path.join(ROOT, "raw_only", fn), "rb") as f:
                raw = f.read()
            head = pd.read_csv(m.io.BytesIO(raw), nrows=0)
            if "time" in head.columns and m.RPM_COL in head.columns:
                df = pd.read_csv(m.io.BytesIO(raw), usecols=["time"] + [c for c in m._NEEDED if c and c in set(head.columns)], low_memory=False)
                m.drive_samples(df, fn, m._day_key(fn))
    train_files = set(dm.loc[dm["date"].astype(str) <= LAST_TRAIN, "file"])
    train = {}
    for side, tbl in (("start", S), ("stop", T)):
        raw_tr = tbl[tbl["file"].isin(train_files)]
        need((len(raw_tr), int(raw_tr["y"].sum())) == TRAIN_COUNTS[side], "%s training rows do not reproduce the frozen counts" % side)
        cc = raw_tr.dropna(subset=m.CORE5).reset_index(drop=True)
        a = art[side]
        need((len(cc), int(cc["y"].sum())) == (a["trainingRows"]["atRiskSecondsCompleteCase"], a["trainingRows"]["events"]), "%s complete-case training rows differ" % side)
        per, _, _ = O.support_excess(cc, cc)
        for c in O.PREDS:
            need(np.allclose([per[c]["basisP1"], per[c]["basisP99"]], a["trainingP1P99"][c], rtol=1e-12, atol=1e-12), "%s training P1/P99 of %s differ" % (side, c))
        pred = R.apply_frozen(a, cc)[0]
        chk = a["trainingPredictionCheck"]
        need(np.allclose([pred.mean(), pred.sum()], [chk["meanPredicted"], chk["sumPredicted"]], rtol=1e-9, atol=0), "%s frozen predictions do not reproduce" % side)
        train[side] = cc
    return art, dm, train, {"start": S, "stop": T}


def versions():
    import scipy, statsmodels
    return {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "statsmodels": statsmodels.__version__, "pandas": pd.__version__}


def provenance(tables_path, art):
    return {"spec": "analyses/M1022_spec.md", "specSha256": R.sha(os.path.join(ROOT, "analyses", "M1022_spec.md")), "scriptSha256": R.sha(os.path.abspath(__file__)),
            "artifactSha256": ART_SHA, "masterMd5": MASTER_MD5, "tablesSha256": R.sha(tables_path), "versions": versions(),
            "frozenFitVersions": {k: art["_provenance"].get(k) for k in ("python", "numpy", "scipy", "statsmodels", "pandas")},
            "bootB": BOOT_B, "bootSeed": SEED, "status": "secondary, not alpha-controlled; out-of-time, not fully blinded",
            "label": "model-derived hazards, detector-derived events (M231); frozen 606-drive fit applied unchanged"}


def evaluate(select, tables_path, out_path):
    """Hard stops, blind preconditions, then metrics. 'select' picks the evaluated drives from the master. The output is created once."""
    need(not os.path.exists(out_path), "%s exists; the look is run once" % out_path)
    art, dm, train, tables = hard_stops(tables_path)
    files = select(dm)
    rows = {s: tables[s][tables[s]["file"].isin(files)].dropna(subset=m.CORE5).reset_index(drop=True) for s in SIDES}
    pre = {s: preconditions(rows[s]) for s in SIDES}
    print(json.dumps({"preconditions": pre}))
    need(all(all(v.values()) for v in pre.values()), "a blind precondition failed")
    res = {"_provenance": provenance(tables_path, art), "preconditions": pre, "nDrivesSelected": len(files)}
    for s in SIDES:
        res[s] = run_side(train[s], rows[s], art[s])
    with open(out_path, "x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(res, indent=1, ensure_ascii=False, default=lambda x: x.item() if hasattr(x, "item") else str(x)) + "\n")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["rehearse", "run"])
    ap.add_argument("--tables", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    tables = os.path.abspath(a.tables)
    if a.mode == "rehearse":
        need(bool(a.out) and os.path.abspath(a.out) != RESULT, "the rehearsal needs its own output file")
        out = os.path.abspath(a.out)
        cut = str((pd.Timestamp(LAST_TRAIN) - pd.Timedelta(days=28)).date())
        os.chdir(ROOT)
        THRESH.update(drives=1, days=1, eventsPerSide=1, essDays=1)     # a code test on training days, not a reading
        evaluate(lambda dm: set(dm.loc[(dm["date"].astype(str) > cut) & (dm["date"].astype(str) <= LAST_TRAIN), "file"]), tables, out)
        print("rehearsal completed (in-sample code test; no performance reading)")
    else:
        os.chdir(ROOT)
        res = evaluate(held_out_files, tables, RESULT)
        print(json.dumps({s: res[s]["primary"]["wording"] for s in SIDES}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
