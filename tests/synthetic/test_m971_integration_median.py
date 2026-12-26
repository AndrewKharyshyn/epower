"""M971 (analyses/M971_spec.md Rev 1): known answers of the median / concentration keys of the independent re-integration, the ledger note, and their presence in the committed payload and the built dashboard."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import compute_summary_arrays as C
import energy_mc_precompute as P

KEYS = ("maxAbsDevPctFile", "medianAbsDevPctThroughput", "nDrivesAbsDevPctAbove1", "meanAbsDevPctThroughputWithoutLargest")


def row(name, dev, thr):
    blk = {"devThroughputKwh": dev}
    return {"file": name, "nISamples": 9, "nVSamples": 9, "grid": {P.V_ALIGN_TOL_MS: {"throughput": thr}},
            "independentIntegrationCheck": {"trueTrapezoidal": blk, "midpointRule": dict(blk)}}


def main():
    # percentages 0.1, 0.2 (negative sign), 1.0 (not above 1), 50; the largest Wh deviation (big.csv) is not the largest percentage; no reference -> not in the percentages
    rows = [row("a.csv", 0.001, 1.0), row("b.csv", -0.002, 1.0), row("big.csv", 1.0, 100.0), row("small.csv", 0.05, 0.1),
            row("noref.csv", 0.5, 0.0), {"file": "bad.csv", "error": "insufficient I/V samples"}]
    agg = P._aggregate_independent_integration_check(rows)
    t = agg["trueTrapezoidal"]
    assert t["n"] == 5 and t["nSkipped"] == 1 and t["maxAbsDevPctFile"] == "small.csv" and t["maxAbsDevPctThroughput"] == 50.0
    assert t["medianAbsDevPctThroughput"] == 0.6 and t["nDrivesAbsDevPctAbove1"] == 1
    assert t["meanAbsDevPctThroughputWithoutLargest"] == round(1.3 / 3, 4) and t["meanAbsDevPctThroughput"] == round(51.3 / 4, 4)
    assert not set(KEYS) & set(agg["midpointRule"])
    one = P._aggregate_independent_integration_check([row("a.csv", 0.001, 1.0)])["trueTrapezoidal"]
    assert one["meanAbsDevPctThroughputWithoutLargest"] is None and one["medianAbsDevPctThroughput"] == 0.1
    assert "deviation is <0.0001% of" in C._integration_agreement_note(dict(t, medianAbsDevPctThroughput=0.0))      # never shown as 0

    A, R = (json.loads((ROOT / p).read_text(encoding="utf-8")) for p in ("summary_arrays.json", "analyses/M971_result.json"))
    tt = A["energyUncertaintyMC"]["independentIntegrationCheck"]["trueTrapezoidal"]
    assert all(tt.get(k) is not None for k in KEYS), "payload keys missing"
    assert tt["n"] >= tt["nDrivesAbsDevPctAbove1"] and 0 < tt["medianAbsDevPctThroughput"] <= tt["p95AbsDevPctThroughput"]
    assert R["control"]["publishedValuesReproducedExactly"] and set(KEYS) <= set(R["trueTrapezoidal"])
    r = next(x for x in A["evidenceLedger"]["rows"] if x["sourceKey"] == "energyUncertaintyMC")
    c = next(x for x in r["checks"] if "medianValue" in x)
    assert (c["value"], c["medianValue"], c["p95Value"]) == (tt["meanAbsDevPctThroughput"], tt["medianAbsDevPctThroughput"], tt["p95AbsDevPctThroughput"])
    assert r["notes"] == C._integration_agreement_note(tt)
    html = (ROOT / "xtrail_dashboard.html").read_text(encoding="utf-8")
    assert all(f'"{k}"' in html for k in KEYS + ("medianValue",)), "dashboard was built without the M971 keys"
    print("OK test_m971_integration_median")


if __name__ == "__main__":
    main()
