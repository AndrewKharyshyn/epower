#!/usr/bin/env python3
"""M1008 known-answer test of tools/m1008_w5.py: class support floor, ratio ranges, mixing, table rows equal to their source leaves."""
import json, os, sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m1008_w5 as W  # noqa: E402


def frame():
    rows = []
    for day in range(1, 13):
        for i in range(3):
            rows.append({"day": f"2026-09-{day:02d}", "km": 1.0, "num": 0.10, "cohort": "warm"})    # 10 per 100 km
            rows.append({"day": f"2026-09-{day:02d}", "km": 10.0, "num": 0.50, "cohort": "warm"})   # 5 per 100 km
    rows.append({"day": "2026-09-01", "km": 3.0, "num": 9.0, "cohort": "cold"})                     # under the support floor
    return pd.DataFrame(rows)


def main():
    assert W.overall(0.2, 10.0, 20.0) == 12.0
    # M1010 (E1): an unchanged block with a stamp of another master is re-stamped; a current one is left alone.
    st = lambda h: {"_artifactStamps": {"t": {"corpusHash": h}}, "t": 1}
    assert W.keys_to_write(st("new"), {"t": 1}, "new") == []
    assert W.keys_to_write(st("old"), {"t": 1}, "new") == ["t"]
    assert W.keys_to_write(st("new"), {"t": 2}, "new") == ["t"]
    d = frame()
    assert sorted(W.class_cells(d, [2.0, 5.0])) == ["long trips, warm", "short trips, warm"]
    r = W.ranges(d, [2.0, 5.0])
    s = {x["id"]: x for x in r["scenarios"]}
    assert s["lowest"]["rateUnlogged"] == 5.0 and s["highest"]["rateUnlogged"] == 10.0 and s["short"]["rateUnlogged"] == 10.0, s
    obs = d.num.sum() / d.km.sum() * 100
    assert abs(r["observed"] - round(obs, 3)) < 1e-9
    for x in s.values():
        for b in x["byM"]:
            assert abs(b["est"] - round(W.overall(b["m"], obs, x["rateUnlogged"]), 3)) < 1e-9
            assert b["ci95"][0] <= b["ci95"][1]
    A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
    for row, (key, path, _, _, _) in zip(A["decimationTable"]["rows"], W.BRACKETS):
        leaf = A[key]["decimationBracket"]["strata"]["fast"]
        for p in path:
            leaf = leaf[p]
        assert row["native"] == leaf["native"] and row["b"] == leaf["b"], key
    print("OK test_m1008_w5")


if __name__ == "__main__":
    main()
