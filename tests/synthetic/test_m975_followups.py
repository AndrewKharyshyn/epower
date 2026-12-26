"""M975 (analyses/M975_spec.md): known answers of the pooled day bootstrap of the attenuation distance; ledger class of the rows computed from logged signals; no mV fallback in the seasonal pack-spread column."""
import csv
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

import compute_seasonal as CS
import compute_summary_arrays as C

E = C.WARMUP_GRID
NB = len(E) - 1


def rates(tau, base=4.0):
    """excess exp(-d / tau) over the last bin: ln(excess) = -d / tau exactly, so the attenuation distance is tau."""
    return [base + float(np.exp(-E[b] / tau)) for b in range(NB - 1)] + [base]


def day(name, tau, n):
    return pd.DataFrame({"day": name, "bin": np.repeat(np.arange(NB), n), "dfuel": np.repeat(np.array(rates(tau)) / 3600.0, n)})


def grid(tau, seed, n=600):
    r = np.random.default_rng(seed)
    dist = np.cumsum(np.full(n, 60.0)) / 3600.0
    b = np.digitize(dist, E[1:-1])
    return pd.DataFrame({"spd": 60.0, "acc": np.cumsum(np.array(rates(tau))[b]) / 3600.0, "cool": np.linspace(20, 85, n), "erpm": 1500 + 50 * r.normal(size=n),
                         "load": 50 + 5 * r.normal(size=n), "soc": 60.0, "oil": np.linspace(20, 80, n) + r.normal(size=n)})


def main():
    # the rules of the point
    assert abs(-1.0 / C._attenuation_slope(rates(2.0), [50] * NB, E) - 2.0) < 1e-9
    assert C._attenuation_slope(rates(2.0), [19] * NB, E) is None                                   # bins below 20 samples do not count
    assert C._attenuation_slope([4.0] * NB, [50] * NB, E) is None                                   # no excess
    assert C._attenuation_slope(rates(2.0), [50, 50, 50] + [0] * (NB - 3), E) is None               # fewer than 4 bins
    # two days of very different size: replicates are {A,A}, {A,B}, {B,B}; B alone never reaches 20 samples per bin, also when drawn twice
    A, B = day("2026-01-01", 2.0, 100), day("2026-01-02", 8.0, 8)
    boots = C._attenuation_boot(pd.concat([A, B]), ["2026-01-01", "2026-01-02"], E)
    pooled = (100 * np.array(rates(2.0)) + 8 * np.array(rates(8.0))) / 108
    mixed = -1.0 / C._attenuation_slope(pooled, [108] * NB, E)
    equal = -1.0 / C._attenuation_slope((np.array(rates(2.0)) + np.array(rates(8.0))) / 2, [108] * NB, E)
    vals = sorted({round(x, 6) for x in boots})
    assert vals == sorted({2.0, round(mixed, 6)}) and abs(mixed - equal) > 0.2, (vals, mixed, equal)     # sample-pooled, not the former equal day weights
    rng = np.random.default_rng(42)
    draws = [sorted(rng.choice(np.array(["a", "b"]), 2, replace=True)) for _ in range(2000)]
    assert len(boots) == sum(d != ["b", "b"] for d in draws)                                         # same seed and draws; only {B,B} is invalid

    # end to end: every day has the same decay, so point and interval are tau; a flat fuel rate gives no estimate and no interval
    files = ["202601%02d_080000.csv" % d for d in range(1, 8)]
    dm, orig = pd.DataFrame({"file": files}), C._of_grid
    try:
        C._of_grid = lambda fn, rl, rd: grid(2.0, files.index(fn))
        diag = {}
        out = C._thermal_fuel_penalty_continuous(dm, diag=diag)["attenuationDistance"]
        assert out["attenuationKm"] == 2.0 and out["ci95Km"] == [2.0, 2.0] and out["nBoots"] == 2000 and out["isMonotonicDecay"], out
        assert len(diag["attenuationDays"]) == 7 and "pooled" in out["method"]
        C._of_grid = lambda fn, rl, rd: grid(2.0, files.index(fn)).assign(acc=np.arange(600) * 4.0 / 3600.0)
        assert C._thermal_fuel_penalty_continuous(dm)["attenuationDistance"] is None
    finally:
        C._of_grid = orig

    # committed payload, result file and dashboard
    P, R = (json.loads((ROOT / p).read_text(encoding="utf-8")) for p in ("summary_arrays.json", "analyses/M975_result.json"))
    cls = {r["sourceKey"]: r["evidenceClass"] for r in P["evidenceLedger"]["rows"]}
    assert cls["energyUncertaintyMC"] == cls["startEventChain"] == "derived" and "measured" not in cls.values()
    assert not any("evidenceClass 'measured'" in w for c in P["channelDependency"]["claims"] for w in c.get("wordingConflicts") or [])
    assert R["control"]["pointAndAllOtherValuesReproducedExactly"] and set(R["attenuationDistance"]["populations"]) == {"all", "warm", "shoulder", "cold"}
    html = (ROOT / "xtrail_dashboard.html").read_text(encoding="utf-8")
    assert "evidenceClass 'measured' on a derived quantity" not in html, "dashboard was built before M975"

    # seasonal table: rebuilt from the tracked inputs; the column is the raw-derived value (degC) or missing, a true 0 stays 0
    trip = {r["file"].strip(): r["pack_spread_max_c"] for r in csv.DictReader(open(ROOT / "raw_temperature_triplets.csv", encoding="utf-8", newline=""))}
    with tempfile.TemporaryDirectory() as td:
        CS.build(out_dir=td)
        fresh = (Path(td) / "seasonal_drive_master.csv").read_bytes().replace(b"\r\n", b"\n")
    committed = (ROOT / "seasonal_drive_master.csv").read_bytes().replace(b"\r\n", b"\n")
    assert fresh == committed, "seasonal table differs from its rebuild"
    rows = {r["file"]: r["pack_spread_max_c"] for r in csv.DictReader(committed.decode("utf-8").splitlines())}
    num = lambda x: None if x in (None, "") else float(x)
    assert all(num(v) == num(trip.get(k)) for k, v in rows.items())
    assert "" in rows.values() and 0.0 in {num(v) for v in rows.values()}
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "attenuationDistance" and isinstance(v, dict) and v.get("attenuationKm") is not None:
                    yield v
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)
    shown = [b for rel in ("summary_arrays.json", "cohort_arrays.json") for b in walk(json.loads((ROOT / rel).read_text(encoding="utf-8")))]
    assert not shown or (ROOT / "analyses/M975_audit.json").exists(), "an attenuation distance is now estimable and would be displayed: blind audit needed first (analyses/M975_spec.md Rev 1)"
    print("OK test_m975_followups")


if __name__ == "__main__":
    main()
