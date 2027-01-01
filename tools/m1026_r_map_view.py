#!/usr/bin/env python3
"""M1026 (spec analyses/M1026_spec.md Rev 1): the frozen M1020 circuit-model R0 fit, read out on a temperature x SoC grid. Development table only; no raw file,
no later drive, no trend. Model-derived, never measured resistance or DCIR. Writes analyses/M1026_result.json (not for display)."""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import m1020_ecm as E      # noqa: E402  (frozen; imported, never edited)
import m948_r_map as M     # noqa: E402

T_GRID = tuple(range(5, 41, 5))
SOC_GRID = (60.0, 65.0, 70.0)
HALF = 2.5
MIN_DRIVES, MIN_DAYS = 10, 5


def cell(df, t, s):
    return df[(df["T"] >= t - HALF) & (df["T"] < t + HALF) & (df["soc"] >= s - HALF) & (df["soc"] < s + HALF)]


def supported(c):
    return len(c) >= MIN_DRIVES and c["date"].nunique() >= MIN_DAYS


def fit(df, terms, with_month=True):
    X, names = M.design(df, terms, with_month=with_month)
    y, w = np.log(df["R"].to_numpy(float)), M.day_weights(df["date"])
    return M.wls(X, y, w), X, y, w, names


def points(terms, t, s, dt, month, with_month=True):
    g = pd.DataFrame({"T": [float(t)], "soc": [float(s)], "dt": [float(dt)], "month": [float(month)], "lnrms": [np.nan]})
    return M.design(g, terms, with_month=with_month)[0]


def grid(dev, terms, month, dt, boot=True, with_month=True):
    """{(T, SoC): {"R0mOhm", "ci95", ...}} for the supported cells of `dev`, fitted on `dev`."""
    if len(dev) < 30:
        return {}
    beta, X, y, w, _ = fit(dev, terms, with_month)
    bb = M.boot_beta(X, y, w, dev["date"].to_numpy()) if boot else None
    ratio = dev["R"].to_numpy(float) / np.exp(X @ beta)
    out = {}
    for t in T_GRID:
        for s in SOC_GRID:
            c = cell(dev, t, s)
            if not supported(c):
                continue
            x = points(terms, t, s, dt, month, with_month)
            pos = dev.index.get_indexer(c.index)
            o = np.argsort(ratio[pos])
            cw = np.cumsum(w[pos][o])
            med = float(ratio[pos][o][np.searchsorted(cw, 0.5 * cw[-1])])
            rec = {"R0mOhm": float(np.exp(x @ beta)[0]), "nDrives": int(len(c)), "nDays": int(c["date"].nunique()), "meanT": float(c["T"].mean()),
                   "meanSoc": float(c["soc"].mean()), "meanDt": float(c["dt"].mean()), "meanMonth": float(c["month"].mean()), "observedOverPredicted": med}
            if boot:
                rec["ci95"] = [float(v) for v in np.percentile(np.exp(bb @ x[0]), [2.5, 97.5])]
            out["%d C, %d %%" % (t, int(s))] = rec
    return out


def build(dev, terms, month):
    dt0 = float(np.median(dev["dt"]))
    fast, slow = dev[dev["dt"] < E.CADENCE_SPLIT_S].reset_index(drop=True), dev[dev["dt"] >= E.CADENCE_SPLIT_S].reset_index(drop=True)
    primary = grid(dev, terms, month, dt0)
    sens = {
        "noMonthTerm": grid(dev, terms, month, dt0, False, False),
        "dtAtFastMedian": grid(dev, terms, month, float(np.median(fast["dt"])), False),
        "dtAtSlowMedian": grid(dev, terms, month, float(np.median(slow["dt"])), False),
        "fastDrivesFit": grid(fast, terms, month, float(np.median(fast["dt"])), False),
        "slowDrivesFit": grid(slow, terms, month, float(np.median(slow["dt"])), False),
        "staticModel": grid(E.as_quantity(dev, "R_static"), terms, month, dt0, False),
        "twoRcModel": grid(E.as_quantity(dev, "R_2rc"), terms, month, dt0, False),
    }
    for key, rec in primary.items():
        lo, hi = rec["ci95"]
        rec["sensitivities"] = {k: (v[key]["R0mOhm"] if key in v else None) for k, v in sens.items()}
        rec["dependsOnModelForm"] = [k for k, v in rec["sensitivities"].items() if v is not None and not lo <= v <= hi]
    cells = {"%d C, %d %%" % (t, int(s)): ("supported" if "%d C, %d %%" % (t, int(s)) in primary else "not supported") for t in T_GRID for s in SOC_GRID}
    return {"evaluation": {"dtS": dt0, "nDrives": int(len(dev)), "nDays": int(dev["date"].nunique())}, "cellStatus": cells, "cells": primary}


def disclose(res, dev):
    """Director decision on the M1026 result: disclosures only, no number changes."""
    for rec in res["cells"].values():
        rec["dependsOnModelFormExcludingStatic"] = [k for k in rec["dependsOnModelForm"] if k != "staticModel"]
    fast, slow = dev[dev["dt"] < E.CADENCE_SPLIT_S], dev[dev["dt"] >= E.CADENCE_SPLIT_S]
    ratio = [rec["sensitivities"]["staticModel"] / rec["R0mOhm"] - 1 for rec in res["cells"].values() if rec["sensitivities"]["staticModel"]]
    res["notes"] = [
        "fast and slow refits are read at their own median dt (%.3f and %.3f s), so they mix a refit with a dt change; the protocol did not say which dt" % (fast["dt"].median(), slow["dt"].median()),
        "the static column keeps %d of %d drives (values outside the physical range are dropped); it is a different quantity including polarisation, %+.0f to %+.0f %% against R0" % (len(E.as_quantity(dev, "R_static")), len(dev), 100 * min(ratio), 100 * max(ratio)),
        "the static model flags every cell where it exists; %d of %d cells are flagged by something else; the dtAt* entries are input settings, not model forms" % (sum(bool(r["dependsOnModelFormExcludingStatic"]) for r in res["cells"].values()), len(res["cells"])),
        "some flags lie near the interval edge and can change with the bootstrap seed (audit)",
        "intervals resample days only: they exclude model misfit, the dt choice and the model form; week clustering widens them up to about 1.3 times (audit)",
        "observedOverPredicted is an in-sample check",
    ]
    return res


def main():
    with open(os.path.join(ROOT, "analyses", "M1020_freeze.json"), encoding="utf-8") as fh:
        frz = json.load(fh)
    csv = os.path.join(ROOT, frz["devDrivesCsv"])
    assert M.sha_file(csv) == frz["devDrivesCsvSha256"], "the frozen development table has changed"
    assert M.sha_file(E.__file__) == frz["scriptSha256"], "the frozen script has changed"
    assert all(M.sha_file(os.path.join(ROOT, f)) == h for f, h in frz["modules"].items()), "a frozen module has changed"
    d = pd.read_csv(csv, encoding="utf-8", dtype={"date": str, "time_start": str, "file": str})
    dev = d[d["eligible"].astype(str) == "True"].reset_index(drop=True)
    assert len(dev) == frz["nDevDrives"] and dev["date"].nunique() == frz["nDevDays"], "development set differs"
    beta = fit(dev, frz["terms"])[0]
    assert np.allclose(beta, frz["coefficients"], rtol=1e-6, atol=1e-8), "the refit does not reproduce the frozen coefficients"
    res = {"milestone": "M1026", "spec": "analyses/M1026_spec.md", "status": "descriptive, not for display", "quantity": "model-derived circuit-model R0, typical (geometric) level, mOhm; intervals pointwise for the fitted surface",
           "freeze": "analyses/M1020_freeze.json", "freezeSha256": M.sha_file(os.path.join(ROOT, "analyses", "M1020_freeze.json")), "scriptSha256": M.sha_file(os.path.abspath(__file__))}
    res.update(build(dev, frz["terms"], frz["heldMonth"]))
    disclose(res, dev)
    M.write_json(os.path.join(ROOT, "analyses", "M1026_result.json"), res)
    print(json.dumps({"supportedCells": len(res["cells"]), "evaluation": res["evaluation"]}))


if __name__ == "__main__":
    main()
