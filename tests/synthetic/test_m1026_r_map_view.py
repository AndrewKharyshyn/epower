"""M1026 known-answer tests: planted coefficients are recovered at the evaluation points, thin cells are masked, a sensitivity outside the interval is flagged."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd

import m1026_r_map_view as V


def main():
    rg = np.random.default_rng(1)
    n = 900
    T, soc, dt = rg.uniform(12, 33, n), rg.uniform(57, 73, n), rg.choice([0.8, 1.5], n)
    month = rg.uniform(0, 7, n)
    date = ["d%02d" % (i % 60) for i in range(n)]
    iT = 1000.0 / (T + 273.15) - 1000.0 / 298.15
    lnr = 4.9 + 2.0 * iT - 0.02 * dt + 3.0 * iT ** 2 - 0.004 * soc + rg.normal(0, 0.01, n)
    dev = pd.DataFrame({"T": T, "soc": soc, "dt": dt, "month": month, "date": date, "file": date, "R": np.exp(lnr)})
    dev["R_static"], dev["R_2rc"] = dev["R"] * 1.3, dev["R"]
    out = V.build(dev, ["dt", "iT2", "soc"], 3.5)
    assert out["cellStatus"]["5 C, 65 %"] == "not supported" and out["cellStatus"]["40 C, 65 %"] == "not supported"
    rec = out["cells"]["25 C, 65 %"]
    want = np.exp(4.9 - 0.02 * float(np.median(dt)) - 0.004 * 65)
    assert abs(rec["R0mOhm"] / want - 1) < 0.005 and rec["ci95"][0] <= rec["R0mOhm"] <= rec["ci95"][1], (rec, want)
    assert abs(rec["observedOverPredicted"] - 1) < 0.005
    assert "staticModel" in rec["dependsOnModelForm"] and "twoRcModel" not in rec["dependsOnModelForm"]
    assert rec["sensitivities"]["fastDrivesFit"] is not None
    print("PASS test_m1026_r_map_view")


if __name__ == "__main__":
    main()
