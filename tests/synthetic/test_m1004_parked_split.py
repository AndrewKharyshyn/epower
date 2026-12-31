"""M1004 (spec analyses/M1004_spec.md A9): the split of modelled parked hours by what the cloud saw. Toy gaps, known answers."""
import os, sys
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import parked_time_budget as P


def gaps():
    out = []
    for i in range(36):
        out.append({"i": i + 1, "arrDate": "2026-10-%02d" % (i % 12 + 1), "g": 10.0, "T0": 20.0, "a0": 5.0, "a1": 5.0, "A": 5.0, "cls": P.cls_of(10.0), "status": "assigned", "reason": "",
                    "unlogged": False, "prevFile": "p%d" % i, "nextFile": "n%d" % i, "afterExcluded": False, "hourEnd": 12.0, "nextFirst": 10.0})
    return out


def main():
    g = gaps()
    table = pd.DataFrame([{"prev": "p%d" % i, "next": "n%d" % i, "class": "stationary_consistent" if i < 12 else "driving_observed"} for i in range(24)])
    m = P.attach_cloud_groups(g, table)
    assert m["nAssignedUnmatched"] == 12 and abs(m["unmatchedShare"] - 1 / 3) < 1e-4, m
    assert [x["grp"] for x in g[::12]] == [0, 1, 2]                                  # unmatched pairs are unknown, never "no movement seen"
    res = P.evaluate(g, 10.0)
    pm = P.metrics(res)
    assert abs(sum(pm["grp%d:parkedHours" % n] for n in range(3)) - pm["parkedHours"]) < 1e-9 and abs(pm["parkedHours"] - 360.0) < 1e-6
    gs = {k: {"min": v, "max": v} for k, v in pm.items() if isinstance(v, float)}
    assert P.cloud_split(g, pm, gs, m, {})["status"] == "not shown"                   # too many unmatched
    table = pd.DataFrame([{"prev": x["prevFile"], "next": x["nextFile"], "class": "stationary_consistent" if i < 27 else "uncertain"} for i, x in enumerate(g)])
    m = P.attach_cloud_groups(g, table)
    pm = P.metrics(P.evaluate(g, 10.0))
    gs = {k: {"min": v, "max": v} for k, v in pm.items() if isinstance(v, float)}
    b = P.cloud_split(g, pm, gs, m, {"name": "t"})
    assert b["status"] == "exploratory" and [r["nGaps"] for r in b["groups"]] == [27, 0, 9]
    assert [r["shown"] for r in b["groups"]] == [True, False, False]                  # support floor: 10 gaps on 5 days
    plain = P.evaluate([{k: v for k, v in x.items() if k != "grp"} for x in g], 10.0)
    assert (plain["bands"] == P.evaluate(g, 10.0)["bands"]).all()                     # no model change
    print("test_m1004_parked_split: OK")


if __name__ == "__main__":
    main()
