"""M1033: the display blocks copy only the displayed fields of the audited results and match the payload."""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import m1033_cards as M


def main():
    A = M.load("summary_arrays.json")
    built = M.blocks()
    for key, block in built.items():
        assert A[key] == json.loads(json.dumps(block)), key + " differs from the result files"
    t = json.dumps(built["temperatureHours"])
    for hidden in ("point", "ci95", "difference"):
        assert hidden not in t, "annual values and intervals must not reach the payload: " + hidden
    b = built["bufferTimescale"]
    ref = [x for x in b["bands"] if x["reference"]]
    assert len(ref) == 1 and ref[0]["rel"] == 1.0 and ref[0]["ci95"] is None
    assert "contrast" not in json.dumps(b) and "states" not in b
    base = {"verdict": "not established", "states": {"primary": "above", "cadence_fast": "unsupported"}, "alignmentLimitedBands": []}
    src = M.load("analyses/M1023_result.json")
    assert M.buffer_block(dict(src, reading=base), ["a", "b"], 1)["supportOnly"] is True
    worse = dict(base, states={"primary": "not above", "cadence_fast": "unsupported"})
    assert M.buffer_block(dict(src, reading=worse), ["a", "b"], 1)["supportOnly"] is False
    assert M.audit_flag("0" * 32) is False
    print("PASS test_m1033_cards")


if __name__ == "__main__":
    main()
