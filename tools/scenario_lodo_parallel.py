#!/usr/bin/env python3
"""M1010 (audit optimisation 3): the leave-one-day-out step of tools/scenario_validation.py over several processes.

The left-out days are independent (common random numbers, same seed), so each process computes every n-th day and the parts are merged in the order of the serial loop.
The result is the file the serial `--what lodo` writes. scenario_validation.py itself is pinned by analyses/M832/freeze.json and is not changed.
Usage: python tools/scenario_lodo_parallel.py [--dir analyses/M713] [--jobs N] [--draws 120]"""
import argparse, json, multiprocessing, os, sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import scenario_validation as SV  # noqa: E402

SCENARIO = "S2_balanced_owner_expected"
JOBS = max(1, min(4, (os.cpu_count() or 2) // 3))          # runs beside the other parallel scenario steps


def part(task):
    """-> (baseline, {(pool, i): {metric: relative change}}) for the days of this part."""
    dir_, draws, k, n = task
    M = SV.SE.load_model(dir_, "production")
    sc = SV.SE.scenarios(M.ODO_KM)[SCENARIO]
    pools = sc.get("pools", ("summer", "autumn"))
    ones = {nm: np.ones((draws, len(M.POOL[nm]))) for nm in pools}
    base, _ = SV.SE.run_scenario(M, sc, draws, counts=ones)
    days = [(nm, i, d) for nm in pools for i, d in enumerate(M.POOL[nm])]
    out = {}
    for j in range(k, len(days), n):
        nm, i, d = days[j]
        c = {key: v.copy() for key, v in ones.items()}
        c[nm][:, i] = 0.0
        o, _ = SV.SE.run_scenario(M, sc, draws, counts=c)
        out[j] = (M.cal["day"].values[d], {h: float(np.mean(o[h]) / np.mean(base[h]) - 1) for h in SV.HEADLINE if h in o and np.mean(base[h]) != 0})
    return {h: float(np.mean(base[h])) for h in SV.HEADLINE if h in base}, out


def lodo(dir_, draws=120, jobs=JOBS):
    tasks = [(dir_, draws, k, jobs) for k in range(jobs)]
    if jobs == 1:
        parts = [part(tasks[0])]
    else:
        with multiprocessing.get_context("spawn").Pool(jobs) as pool:
            parts = pool.map(part, tasks)
    assert all(p[0] == parts[0][0] for p in parts), "the parts disagree on the baseline"
    rows = {}
    for _, out in parts:
        rows.update(out)
    return {"draws": draws, "days": {rows[j][0]: rows[j][1] for j in sorted(rows)}, "baseline": parts[0][0]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(ROOT, "analyses", "M713"))
    ap.add_argument("--jobs", type=int, default=JOBS)
    ap.add_argument("--draws", type=int, default=120)
    a = ap.parse_args(argv)
    with open(os.path.join(a.dir, "scenario_lodo.json"), "w", encoding="utf-8") as f:
        json.dump(lodo(a.dir, a.draws, a.jobs), f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
