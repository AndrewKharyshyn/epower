"""M951 S1 known-answer test: the two rules, the sidecar column builder and the substitution frame."""
import os
import sys
import tempfile

import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import throughput_c1 as C            # noqa: E402
import throughput_frame as F         # noqa: E402
import throughput_rule as TR         # noqa: E402


def test_split():
    dt, x = np.array([0.0, 1.0]), np.array([10.0, -10.0])
    d, c = TR.split(dt, x, TR.R0)
    assert (d.sum(), c.sum()) == (2.5, 2.5)
    d, c = TR.split(dt, x, TR.C1)
    assert (d.sum(), c.sum()) == (5.0, 5.0)
    x = np.random.default_rng(1).normal(0, 20, 1000)
    dt = np.r_[0, np.random.default_rng(2).uniform(0.8, 1.5, 999)]
    a, b = TR.split(dt, x, TR.R0), TR.split(dt, x, TR.C1)
    assert abs((a[0] - a[1]).sum() - (b[0] - b[1]).sum()) < 1e-9 and b[0].sum() >= a[0].sum()


def test_columns():
    P = np.array([0.0, 3600.0, -3600.0, -3600.0])
    s = {"dt": np.array([0.0, 1.0, 1.0, 1.0]) / 3600.0, "P": P, "Id": P / 360.0, "eng": np.array([False, False, True, False]),
         "tqr": np.array([False, False, False, True]), "cap_kwh": 2.1}
    r = C.columns(s, TR.C1)
    # steps: 0 to +1 kW h-units (disc 0.5), +1 to -1 (disc 0.5, chg 0.5), -1 to -1 (chg 1.0)
    assert (r["gross_discharge_kwh"], r["gross_charge_kwh"], r["gross_throughput_kwh"]) == (1.0, 1.5, 2.5), r
    assert C.columns(s, TR.R0)["gross_discharge_kwh"] == 0.75
    assert (r["charge_eng_on_kwh"], r["charge_pure_regen_kwh"]) == (0.5, 1.0)
    assert abs(r["charge_eng_on_kwh"] + r["charge_eng_off_kwh"] - r["gross_charge_kwh"]) < 1e-9
    assert abs(sum(r[c] for c in ("charge_eng_only_kwh", "charge_dual_kwh", "charge_pure_regen_kwh", "charge_lowtq_engoff_kwh")) - r["gross_charge_kwh"]) < 1e-9


def test_frame():
    dm = pd.DataFrame({"file": ["a", "b"], "gross_throughput_kwh": [1.0, np.nan], "net_draw_kwh": [0.1, np.nan]})
    assert F.throughput_frame(dm, TR.R0) is dm
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "s.csv")
        pd.DataFrame({"file": ["a", "b"], "gross_throughput_kwh": [1.2, 5.0]}).to_csv(p, index=False, encoding="utf-8")
        out = F.throughput_frame(dm, TR.C1, p)
        assert out["gross_throughput_kwh"].iloc[0] == 1.2 and np.isnan(out["gross_throughput_kwh"].iloc[1])
        assert out["net_draw_kwh"].equals(dm["net_draw_kwh"]) and dm["gross_throughput_kwh"].iloc[0] == 1.0
        try:
            F.throughput_frame(dm.assign(gtc=[0.5, np.nan]), TR.C1, p)
        except F.ThroughputCoverageError:
            pass
        else:
            raise AssertionError("a sidecar without a rule-dependent column must be a coverage error")
        pd.DataFrame({"file": ["b"], "gross_throughput_kwh": [5.0]}).to_csv(p, index=False, encoding="utf-8")
        try:
            F.throughput_frame(dm, TR.C1, p)
        except F.ThroughputCoverageError:
            pass
        else:
            raise AssertionError("a missing row must be a coverage error")


def test_committed_sidecar_matches_master():
    """over the drives the committed sidecar covers: c1 never below the master's throughput. Drives ingested later are not required until stage S2 adds the ingest step."""
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file", "gross_throughput_kwh", "gross_charge_kwh"], encoding="utf-8")
    sc = pd.read_csv(F.SIDECAR, usecols=["file"], encoding="utf-8")
    dm = dm[dm["file"].isin(sc["file"])].reset_index(drop=True)
    out = F.throughput_frame(dm, TR.C1)
    d = (out["gross_throughput_kwh"] - dm["gross_throughput_kwh"]).dropna()
    assert len(d) > 800 and d.min() > -2e-4


def test_exposure_composition():
    """M999: the exposure frame applies the integration rule first, on both bases; r0 is unchanged."""
    import pandas as pd
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import exposure_frame as XF
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    sc = pd.read_csv(os.path.join(ROOT, "throughput_c1.csv"), encoding="utf-8").set_index("file")
    assert XF.exposure_frame(dm, XF.LEGACY, rule="r0") is dm and XF.row_overrides(XF.LEGACY, rule="r0") is None
    k = dm["gtc"].notna()
    want = lambda c: dm.loc[k, "file"].map(sc[c]).to_numpy()
    leg = XF.exposure_frame(dm, XF.LEGACY, rule="c1")
    for c in ("gtc", "gross_throughput_kwh", "gross_charge_kwh"):
        assert (leg.loc[k, c].to_numpy() == want(c)).all(), c
    rat = XF.exposure_frame(dm, XF.RATED, rule="c1")
    assert (rat.loc[k, "gtc"].to_numpy() == (dm.loc[k, "file"].map(sc["ah_throughput"]) / XF.CAP_AH_RATED).round(4).to_numpy()).all()
    assert (rat.loc[k, "gross_throughput_kwh"].to_numpy() == want("gross_throughput_kwh")).all()
    assert rat["net_draw_kwh"].equals(dm["net_draw_kwh"])
    ov = XF.row_overrides(XF.LEGACY, rule="c1")
    f = dm.loc[k, "file"].iloc[0]
    assert ov[f]["gtc"] == sc.loc[f, "gtc"] and ov[f]["gross_throughput_kwh"] == sc.loc[f, "gross_throughput_kwh"]
    print("ok test_exposure_composition")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
