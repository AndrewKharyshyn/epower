"""M1022 known-answer tests (spec analyses/M1022_spec.md Rev 1): blind preconditions, wording branches, the frozen fit applied unchanged, one-run output."""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd

import m428_oot as O
import m495_rolling_origin as R
import m1022_heldout as H


def synth(seed, n_days, sign=1.0, tp_mean=28.0, first="2026-05-11"):
    rg = np.random.default_rng(seed)
    rows = []
    for i in range(n_days):
        day = (pd.Timestamp(first) + pd.Timedelta(days=i)).strftime("%Y-%m-%d")
        for f in range(3):
            n = 100
            soc, speed = rg.uniform(30, 90, n), rg.uniform(0, 110, n)
            tp, dem, dur = rg.normal(tp_mean, 5, n), rg.normal(0, 1, n), rg.exponential(60, n) + 1
            eta = -4.0 - sign * 0.9 * (soc - 60) / 17 + sign * 0.7 * dem + 0.15 * (speed - 55) / 30 + 0.05 * np.log1p(dur)
            y = (rg.random(n) < 1 - np.exp(-np.exp(eta))).astype(float)
            rows.append(pd.DataFrame({"file": "%s_%d" % (day, f), "day": day, "soc": soc, "speed": speed, "tpack": tp, "demand": dem, "durationS": dur, "y": y}))
    return pd.concat(rows, ignore_index=True)


def main():
    tr = synth(1, 100)
    spec, res, spec1, res1, p0 = O.fit_frozen(tr)
    art = json.loads(json.dumps({"spec": R._spec_dict(spec), "fit": R._fit_dict(res), "baselineB0Rate": p0,
                                 "baselineB1SocOnly": {"spec": R._spec_dict(spec1), "fit": R._fit_dict(res1)}}))
    later = synth(2, 50, first="2026-11-01")
    ok = H.run_side(tr, later, art, b=200)
    assert ok["primary"]["states"]["D1"] == "PASS" and "degradation flagged" not in ok["primary"]["wording"], ok["primary"]
    bad = H.run_side(tr, synth(3, 50, sign=-1.0, first="2026-11-01"), art, b=200)
    assert bad["primary"]["wording"].startswith("degradation flagged"), bad["primary"]["wording"]
    cold = H.run_side(tr, synth(4, 50, tp_mean=0.0, first="2026-11-01"), art, b=200)
    assert cold["primary"]["wording"].endswith("[extrapolation]"), cold["primary"]["wording"]
    assert cold["OEbyPackTemperatureBand"][-1]["atRiskSeconds"] == 0 and cold["OEbyPackTemperatureBand"][-1]["OE"] is None

    st = {"D1": "PASS", "D2": "within", "D3": "not material", "jackknifeD1": "PASS", "jackknifeD2": "within"}
    assert H.wording(st).startswith("no material out-of-time degradation detected")
    assert H.wording(st | {"jackknifeD2": "indeterminate"}).startswith("not established: the jackknife")
    assert H.wording(st | {"D2": "indeterminate", "jackknifeD2": "indeterminate"}) == "not established: D2 indeterminate"
    assert H.wording(st | {"D1": "FAIL"}).startswith("degradation flagged")
    assert H.wording(st | {"D3": "MATERIAL"}) == "not established: D3 MATERIAL [extrapolation]"

    few = H.preconditions(synth(5, 5, first="2026-11-01"))
    assert set(few) == {"drives", "days", "events", "effectiveDayClusters"} and all(isinstance(v, bool) for v in few.values())
    assert not few["drives"] and not few["days"]
    assert all(H.preconditions(later).values())

    dm = pd.DataFrame({"file": ["a", "b", "c"], "date": ["2026-10-17", "2026-10-20", "2026-11-01"], "time_start": ["10:00:00", "10:00:00", "10:00:00"]})
    assert H.held_out_files(dm) == {"c"}          # dated after training and logged after the freeze
    try:
        H.evaluate(lambda d: set(), "unused.pkl", os.path.abspath(__file__))
    except SystemExit as e:
        assert "run once" in str(e)
    else:
        raise AssertionError("an existing output was not refused")
    print("PASS test_m1022_heldout")


if __name__ == "__main__":
    main()
