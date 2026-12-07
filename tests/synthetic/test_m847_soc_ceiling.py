"""M847 known-answer tests (analyses/M847_spec.md Rev 3): band edges, class-stratified day bootstrap, joint-support standardisation, payload consistency."""
import json, os, sys
import numpy as np
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, REPO); sys.path.insert(0, os.path.join(REPO, "tools"))
import m847_soc_ceiling as M

# fixed before any result (owner decision (b) 2026-10-14; spec 8.3 / 8.4)
assert M.LABELS == ["<40", "40-50", "50-55", "55-60", "60-63", "63-66", "66-69", "69-72", "72-100"]
assert M.MAX_FLAG_KW == 63.70 and (M.FLOOR_S, M.FLOOR_DRIVES, M.FLOOR_DAYS) == (200, 10, 5) and (M.NB, M.SEED) == (4000, 42)
assert M.RPM_MOT == 2000.0 and M.BOOST_MOT == -0.70 and M.LOAD_MAX == 8.0 and M.RPM_SIDE == 1400.0
import n06_bms_power_map as N
assert N.MAX_FLAG_KW == M.MAX_FLAG_KW          # the maximum flag is the released map's constant, never retyped

# known answer: ratio of sums per draw; a constant ratio gives a degenerate draw set
num = np.array([[2.0], [4.0], [6.0]]); den = np.array([[10.0], [20.0], [30.0]])
idx = np.random.default_rng(1).integers(0, 3, size=(50, 3))
r = M.boot_ratio(num, den, idx)
assert np.allclose(r, 0.2)
assert np.isnan(M.boot_ratio(np.zeros((2, 1)), np.zeros((2, 1)), np.array([[0, 1]]))).all()

# payload consistency (skipped before the splice)
A = json.load(open(os.path.join(REPO, "summary_arrays.json"), encoding="utf-8"))
V = A.get("socCeilingView")
if V:
    assert V["bands"] == M.LABELS
    assert V["control"]["reproducesReleased"] is True
    for c in M.CLASSES:
        for b in M.LABELS:
            cell = V["cells"][c][b]
            if cell["status"] == "supported":
                assert cell["seconds"] >= 200 and cell["nDrives"] >= 10 and cell["nDays"] >= 5, cell
            if cell["status"] == "not shown":
                assert "motPrimaryPerEngineS" not in cell
    for c, v in V["contrast"].items():
        for mk, x in v.items():
            assert 0 < x["referenceMassCovered"] <= 1.0
    assert "never a temperature effect" in V["label"]
print("OK test_m847_soc_ceiling")
