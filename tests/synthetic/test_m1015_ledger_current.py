"""M1015 (audit 2026-12-31, F10): the evidence ledger must quote the current engine-start model scores.

The ledger row copies scores from socHysteresisV2. A later refresh of that block that does not rebuild the
ledger leaves two sets of scores on the page; this test fails on that state, whatever the stage order is.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def mismatches(arrays):
    v2 = arrays["socHysteresisV2"]
    cur = v2["ladder"]["start"]["fiveVarDur"]
    rows = [r for r in arrays["evidenceLedger"]["rows"] if r.get("sourceKey") == "socHysteresisV2" and "START" in r.get("topic", "")]
    if len(rows) != 1:
        return ["expected one START ledger row, found %d" % len(rows)]
    p = rows[0]["primary"]
    out = []
    for name, got, want in (("value", p.get("value"), cur.get("prAuc")), ("ci95", p.get("ci95"), cur.get("prAucCI")),
                            ("events", (p.get("support") or {}).get("events"), cur.get("events"))):
        if got != want:
            out.append("%s: ledger %r, model block %r" % (name, got, want))
    return out


def main():
    with open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8") as fh:
        arrays = json.load(fh)
    bad = mismatches(arrays)
    assert not bad, "evidence ledger is stale: %s" % "; ".join(bad)
    stale = json.loads(json.dumps(arrays))
    stale["socHysteresisV2"]["ladder"]["start"]["fiveVarDur"]["prAuc"] += 0.001
    assert mismatches(stale), "the check does not detect a refreshed model block"
    print("PASS test_m1015_ledger_current")


if __name__ == "__main__":
    main()
