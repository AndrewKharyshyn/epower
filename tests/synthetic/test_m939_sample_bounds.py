"""M939 known-answer test (analyses/M939_spec.md): the shared sample-level plausible-range table.
(1) bounds are inclusive and reason codes are exact; NaN is not a sample; the registered codes (-100 intake air, 255 soc_vcm) are quarantined inside the range;
(2) the table hash changes with any bound; (3) the builder `_series` drops exactly the quarantined samples and nothing else (one drive, never the whole drive);
(4) a known-answer engine-load series: the maximum is the largest retained value; (5) the records disclosure for a retired cap reports no excluded drive;
(6) every channel the builder reads with a bound is in the table; the owner-set speed limit is 180 km/h and the SoC channel stays with soc_spike."""
import copy, os, sys
import numpy as np
import pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import sample_bounds as SB

# (1) inclusive bounds
for ch in ("I", "V", "speed", "eng_load_abs", "target_torque", "boost", "map_kpa"):
    b = SB.BOUNDS[ch]
    v = np.array([b["lo"], b["hi"], (b["lo"] + b["hi"]) / 2])
    assert not SB.quarantine_mask(ch, v).any(), ch                                    # a value equal to a bound is valid
    assert SB.quarantine_mask(ch, np.array([b["lo"] - 1e-6]))[0] and SB.quarantine_mask(ch, np.array([b["hi"] + 1e-6]))[0], ch
r = SB.reasons("eng_load_abs", np.array([10.0, 300.0, 300.5, 1712.5, -0.1, np.nan]))
assert list(r) == ["", "", SB.REASON_ABOVE, SB.REASON_ABOVE, SB.REASON_BELOW, ""], list(r)
assert list(SB.reasons("T_intake", np.array([-100.0, -40.0, 36.0, 107.0]))) == [SB.REASON_NA, "", "", SB.REASON_ABOVE]
assert list(SB.reasons("soc_vcm", np.array([100.0, 255.0, 101.0, 80.0]))) == ["", SB.REASON_SAT, SB.REASON_ABOVE, ""]
assert not SB.quarantine_mask("map_kpa", np.array([255.0]))[0]                         # Q5: the one sample at the ceiling is kept (disclosed), never quarantined
assert SB.BOUNDS["speed"]["hi"] == 180.0 and SB.BOUNDS["speed_obd"]["hi"] == 180.0     # owner 2026-12-21
assert SB.BOUNDS["eng_load_abs"]["hi"] == 300.0 and SB.BOUNDS["eng_load_abs"]["kind"] == "policy"

# (2) the table hash
h0 = SB.table_sha256()
assert len(h0) == 64 and h0 == SB.table_sha256()
saved = copy.deepcopy(SB.BOUNDS)
SB.BOUNDS["I"]["hi"] = 501.0
assert SB.table_sha256() != h0
SB.BOUNDS.clear(); SB.BOUNDS.update(saved)
assert SB.table_sha256() == h0

# (3) the builder: a series loses only the quarantined samples
import compute_drive_summary_v6 as v6
n = 12
t = pd.Series(pd.date_range("2026-01-01", periods=n, freq="s"))
df = pd.DataFrame({"eng_load_abs": [5, 40, 60, 1204.7, 80, 216.5, 90, 70, 1319.2, 50, 45, 30],
                   "I": [10, -205, 213, 1049.95, 20, 30, 40, 500, -500, 501, 60, 70],
                   "speed": [0, 50, 100, 170, 180, 181, 90, 80, 60, 40, 20, 10],
                   "T_intake": [20, -100, 25, 107, 30, 31, 32, -100, 26, 27, 28, 29]})
s = v6._series(df, t, "eng_load_abs")
assert len(s) == n - 2 and s["v"].max() == 216.5, (len(s), s["v"].max())                 # (4) known answer: 1204.7 and 1319.2 are set to missing, the maximum is the largest retained value
si = v6._series(df, t, "I")
assert len(si) == n - 2 and si["v"].max() == 500.0 and si["v"].min() == -500.0
sp = v6._series(df, t, "speed", lo=0, hi=260)                                              # the call-site limits are not read for a table channel
assert sp["v"].max() == 180.0 and len(sp) == n - 1
ti = v6._series(df, t, "T_intake", lo=-40, hi=90)
assert len(ti) == n - 3 and ti["v"].min() == 20.0 and ti["v"].max() == 32.0

# (5) records disclosure for a retired cap
import records_disclosure as RD
dm = pd.DataFrame({"eng_load_abs_max": [80.0, 216.5, 204.7, 194.1], "map_kpa_max": [250.0, 255.0, np.nan, 100.0]})
d = RD._cap_disclosure(dm, "eng_load_abs_max", None, "max", "%", "engine load")
assert d["excludedByCap"] == 0 and d["cap"] is None and d["keptExtremum"] == 216.5 and "quarantined at the source" in d["eligibilityRule"], d
d2 = RD._cap_disclosure(dm, "map_kpa_max", None, "max", "kPa", "manifold pressure")
assert d2["atPidCeiling"]["ceiling"] == 255 and d2["atPidCeiling"]["nDrivesAtCeiling"] == 1, d2
assert not any(c[2] is not None and c[1] in ("eng_load_abs_max", "map_kpa_max", "speed_max", "target_torque_max", "eng_rpm_max", "boost_max") for c in RD.CAPPED)

# (6) coverage: every channel the builder bounds is in the table; SoC stays with soc_spike
for ch in ("I", "V", "T1", "T2", "T3", "T4", "T_intake", "T_coolant", "T_motor", "T_eng_coolant", "T_oil", "Vcell_max", "Vcell_min", "speed", "speed_obd", "eng_rpm",
           "boost", "eng_load_abs", "eng_load_calc", "map_kpa", "target_torque", "soc_vcm"):
    assert SB.has_bound(ch), ch
s_soc = v6._series(pd.DataFrame({"soc": [50.0, 103.5, 51.0, 52.0]}), t[:4], "soc")
assert s_soc["v"].max() == 52.0 and len(s_soc) == 3                                       # M919 range rule, unchanged
print("OK test_m939_sample_bounds")
