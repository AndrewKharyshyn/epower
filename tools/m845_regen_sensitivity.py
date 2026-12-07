#!/usr/bin/env python3
"""M845 (analyses/M845_spec.md Rev 2, change 3): regenSensitivity300 = the engine-off proxy at the FORMER threshold (rpm <= 300) against the unified rule (rpm <= 400) for EVERY displayed cell of regenDisplayV2.

Three modes (each policy runs in its own process because the extractor reads the threshold from XT_REGEN_ENGINE_OFF_RPM and uses its own per-drive cache directory):
  --run THR --out FILE [--days FILE]   builds regenDisplayV2 at that threshold with the released builders (tools/regen_display.build) in a scratch cache; records the calendar days of every Cohort label
                                       (pass 1) or forces a COMMON day set per label (pass 2, --days) so the day-clustered bootstrap draws are SHARED between the two thresholds (same seed 42, 4000 draws, same D);
                                       pass 2 also keeps the per-cell bootstrap draws for the paired difference.
  --combine                            pairs the two pass-2 payloads cell by cell (same path), writes analyses/M845_regen_sensitivity.json: per cell est400, est300, delta, PAIRED day-clustered percentile interval of the delta,
                                       n / days / status at both thresholds, plus the leaf-level comparison of every other displayed number (b_nat brackets, standardised levels, step labels), B6 and b_nat at both thresholds.
Never writes summary_arrays.json or drive_master.csv. The scratch caches live outside the repo (TEMP)."""
import copy, hashlib, json, os, pickle, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_DIR = os.path.join(ROOT, "analyses")
TMP = os.environ.get("TEMP") or "/tmp"


def run(thr, out, days_file):
    os.environ["XT_REGEN_ENGINE_OFF_RPM"] = str(thr)
    os.environ["XT_REGEN_CACHE_DIR"] = os.path.join(TMP, "m845_regen_cache_%d" % thr)
    os.chdir(ROOT)
    for p_ in (ROOT, os.path.join(ROOT, "tools")):
        if p_ not in sys.path:
            sys.path.insert(0, p_)
    import numpy as np
    import regen_v2 as R
    import regen_v2_agg as G
    import regen_display as RD
    assert R.POLICY["engineOffRpm"] == float(thr), R.POLICY
    force = pickle.load(open(days_file, "rb")) if days_file else None
    seen = {}
    orig_init, orig_cb, orig_cell = G.Cohort.__init__, G.Cohort.cell_block, RD.cell

    def init(self, T, dm, mask_drive, label, days=None, row_mask=None, hold_from=None):
        if days is None and force is not None and label in force:
            days = np.array(force[label])
        orig_init(self, T, dm, mask_drive, label, days=days, row_mask=row_mask, hold_from=hold_from)
        if force is None:
            seen.setdefault(label, set()).update(str(x) for x in self.days)

    def cell_block(self, view, mask, mats=None, labels=None, cadmask=None):
        out = orig_cb(self, view, mask, mats, labels, cadmask)
        if force is None or not out:
            return out
        m, lab_ = (mats, labels) if mats is not None else self.mats(view)
        C, _, Kt = self.sums(m, mask)[:3]
        nbc, nbk = self.counts @ C, self.counts @ Kt
        with np.errstate(invalid="ignore", divide="ignore"):
            dr = np.where(nbk > 0, 100.0 * nbc / np.where(nbk > 0, nbk, 1.0), np.nan)
        for j, lb in enumerate(lab_):
            if lb in out and out[lb].get("n"):
                out[lb]["_draws"] = dr[:, j].astype(np.float32)
        return out

    def cell(c):
        r = orig_cell(c)
        if "_draws" in c:
            r["_draws"] = c["_draws"]
        return r
    G.Cohort.__init__, G.Cohort.cell_block, RD.cell = init, cell_block, cell
    t0 = time.time()
    db = RD.build(workers=5)
    res = {"thr": thr, "payload": db, "daysSeen": {k: sorted(v) for k, v in seen.items()}, "policy": R.POLICY, "policyHash": R.POLICY_HASH, "seconds": round(time.time() - t0, 1)}
    pickle.dump(res, open(out, "wb"))
    print(json.dumps({"thr": thr, "seconds": res["seconds"], "gates": db["gates"].get("pass"), "labels": len(seen)}))


def spawn(*a):
    r = subprocess.run([sys.executable, os.path.abspath(__file__)] + [str(x) for x in a], cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"})
    if r.returncode:
        raise SystemExit("subprocess failed: %r" % (a,))


def leaves(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "_draws":
                continue
            yield from leaves(v, f"{path}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from leaves(v, f"{path}[{i}]")
    else:
        yield path, o


def cells(o, path=""):
    """nodes carrying _draws"""
    if isinstance(o, dict):
        if "_draws" in o:
            yield path, o
        for k, v in o.items():
            if k != "_draws":
                yield from cells(v, f"{path}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from cells(v, f"{path}[{i}]")


def combine():
    import numpy as np
    A = pickle.load(open(os.path.join(TMP, "m845_regen_p2_400.pkl"), "rb"))
    B = pickle.load(open(os.path.join(TMP, "m845_regen_p2_300.pkl"), "rb"))
    c4, c3 = dict(cells(A["payload"])), dict(cells(B["payload"]))
    rows, only4, only3 = [], [], []
    for p in sorted(set(c4) | set(c3)):
        if p not in c3:
            only4.append(p); continue
        if p not in c4:
            only3.append(p); continue
        a, b = c4[p], c3[p]
        d4, d3 = a["_draws"].astype(float), b["_draws"].astype(float)
        dd = d4 - d3
        ok = np.isfinite(dd)
        ci = [round(float(np.percentile(dd[ok], 2.5)), 2), round(float(np.percentile(dd[ok], 97.5)), 2)] if ok.mean() >= 0.975 and ok.sum() else None
        e4, e3 = a.get("eff"), b.get("eff")
        rows.append({"path": p, "eff400": e4, "eff300": e3, "delta": None if e4 is None or e3 is None else round(e4 - e3, 2), "pairedCi95": ci,
                     "deltaExcludesZero": None if ci is None else bool(ci[0] > 0 or ci[1] < 0),
                     "n400": a.get("n"), "n300": b.get("n"), "days400": a.get("days"), "days300": b.get("days"), "drives400": a.get("drives"), "drives300": b.get("drives"),
                     "status400": a.get("status"), "status300": b.get("status"), "statusChanged": a.get("status") != b.get("status"),
                     "ci95At400": a.get("ci95"), "ci95At300": b.get("ci95"),
                     "point300InsideInterval400": None if (e3 is None or a.get("ci95") is None) else bool(a["ci95"][0] <= e3 <= a["ci95"][1]),
                     "point400InsideInterval300": None if (e4 is None or b.get("ci95") is None) else bool(b["ci95"][0] <= e4 <= b["ci95"][1])})
    # every other displayed leaf (b_nat brackets, standardised levels, step labels, S*, flags): leaf-level comparison, unpaired
    L4, L3 = dict(leaves(A["payload"])), dict(leaves(B["payload"]))
    other = []
    for p in sorted(set(L4) & set(L3)):
        x, y = L4[p], L3[p]
        if x != y and not (isinstance(x, float) and isinstance(y, float) and abs(x - y) < 1e-12):
            other.append({"path": p, "at400": x, "at300": y})
    res = {"milestone": "M845", "spec": "analyses/M845_spec.md", "kind": "regenSensitivity300", "method": "same released builders at rpm <= 400 and rpm <= 300; a COMMON calendar-day set per cohort label so the day-clustered percentile bootstrap draws (seed 42, 4000) are shared; interval of the paired difference = percentile of the per-draw (400 minus 300) ratio difference; no multiplicity claim",
           "policy400": A["policy"], "policy300": B["policy"], "cells": rows, "nCells": len(rows), "cellsOnlyAt400": only4, "cellsOnlyAt300": only3,
           "summary": {"nStatusChanged": sum(1 for r in rows if r["statusChanged"]), "nDeltaExcludesZero": sum(1 for r in rows if r["deltaExcludesZero"]), "nPoint300OutsideInterval400": sum(1 for r in rows if r["point300InsideInterval400"] is False),
                       "nPoint400OutsideInterval300": sum(1 for r in rows if r["point400InsideInterval300"] is False), "maxAbsDelta": max([abs(r["delta"]) for r in rows if r["delta"] is not None] or [None])},
           "otherDisplayedLeavesChanged": other, "nOtherLeavesChanged": len(other), "gates400": A["payload"]["gates"], "gates300": B["payload"]["gates"]}
    json.dump(res, open(os.path.join(OUT_DIR, "M845_regen_sensitivity.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, default=float)
    print(json.dumps({"nCells": res["nCells"], **res["summary"], "nOtherLeavesChanged": res["nOtherLeavesChanged"], "only400": len(only4), "only300": len(only3)}, indent=1))


def main():
    a = sys.argv[1:]
    if a and a[0] == "--run":
        run(int(a[1]), a[a.index("--out") + 1], a[a.index("--days") + 1] if "--days" in a else None)
    elif a and a[0] == "--combine":
        combine()
    else:
        # driver: pass 1 (days), union per label, pass 2 (draws), combine
        p1 = {t: os.path.join(TMP, "m845_regen_p1_%d.pkl" % t) for t in (400, 300)}
        for t in (400, 300):
            spawn("--run", t, "--out", p1[t])
        d4, d3 = pickle.load(open(p1[400], "rb"))["daysSeen"], pickle.load(open(p1[300], "rb"))["daysSeen"]
        union = {k: sorted(set(d4.get(k, [])) | set(d3.get(k, []))) for k in set(d4) | set(d3)}
        df = os.path.join(TMP, "m845_regen_days.pkl")
        pickle.dump(union, open(df, "wb"))
        for t in (400, 300):
            spawn("--run", t, "--out", os.path.join(TMP, "m845_regen_p2_%d.pkl" % t), "--days", df)
        combine()


if __name__ == "__main__":
    main()
