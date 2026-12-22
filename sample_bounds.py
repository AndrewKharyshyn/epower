#!/usr/bin/env python3
"""sample_bounds.py (M939, spec analyses/M939_spec.md; owner-approved table 2026-12-21): ONE shared entry point for the plausible range of every
PID channel, at SAMPLE level. A sample outside its bound is set to missing at the source (never the whole drive; raw files untouched) and
carries a reason code. Same pattern as soc_spike.soc_quarantine_mask, which stays the rule for the SoC channel (range first, then the spike rule).

Bounds are inclusive at both ends: a value equal to a bound is valid. `kind`: physical (a limit of the quantity itself), policy (chosen from the
observed range of legitimate values, owner-approved), existing (the limit the builder already applied before M939, kept so the master does not move).
Reason codes: below_range, above_range, not_available_code (a code the logger or controller writes for "no reading"), saturation_code (a value at
the ceiling of a one-byte PID where a physical range cannot apply).
Wording for any display: "quarantined at the source as an out-of-range sample", never "corrected"."""
import hashlib
import json
import numpy as np

REASON_BELOW = "below_range"
REASON_ABOVE = "above_range"
REASON_NA = "not_available_code"
REASON_SAT = "saturation_code"

# channel -> dict(lo, hi, unit, kind, codes)  (channel = the working name of compute_drive_summary_v6.COL_MAP)
# codes: {value: reason}: values that are quarantined for the stated reason even if they lie inside [lo, hi]; they are checked before the range.
BOUNDS = {
    "soc":           {"lo": 0.0,    "hi": 100.0, "unit": "%",    "kind": "physical", "codes": {}},     # rule owner: soc_spike.py (range first, then the spike rule)
    "I":             {"lo": -500.0, "hi": 500.0, "unit": "A",    "kind": "policy",   "codes": {}},
    "V":             {"lo": 200.0,  "hi": 450.0, "unit": "V",    "kind": "existing", "codes": {}},
    "T1":            {"lo": -40.0,  "hi": 90.0,  "unit": "C",    "kind": "existing", "codes": {}},
    "T2":            {"lo": -40.0,  "hi": 90.0,  "unit": "C",    "kind": "existing", "codes": {}},
    "T3":            {"lo": -40.0,  "hi": 90.0,  "unit": "C",    "kind": "existing", "codes": {}},
    "T4":            {"lo": -40.0,  "hi": 90.0,  "unit": "C",    "kind": "existing", "codes": {}},
    "T_intake":      {"lo": -40.0,  "hi": 90.0,  "unit": "C",    "kind": "existing", "codes": {-100.0: REASON_NA}},
    "T_coolant":     {"lo": -40.0,  "hi": 200.0, "unit": "C",    "kind": "existing", "codes": {}},
    "T_motor":       {"lo": -40.0,  "hi": 200.0, "unit": "C",    "kind": "existing", "codes": {}},
    "T_eng_coolant": {"lo": -40.0,  "hi": 200.0, "unit": "C",    "kind": "existing", "codes": {}},
    "T_oil":         {"lo": -40.0,  "hi": 200.0, "unit": "C",    "kind": "existing", "codes": {}},
    "Vcell_max":     {"lo": 2.0,    "hi": 5.0,   "unit": "V",    "kind": "existing", "codes": {}},
    "Vcell_min":     {"lo": 2.0,    "hi": 5.0,   "unit": "V",    "kind": "existing", "codes": {}},
    "speed":         {"lo": 0.0,    "hi": 180.0, "unit": "km/h", "kind": "policy",   "codes": {}},     # owner 2026-12-21 (official limit 170 km/h, FWD)
    "speed_obd":     {"lo": 0.0,    "hi": 180.0, "unit": "km/h", "kind": "policy",   "codes": {}},
    "eng_rpm":       {"lo": 0.0,    "hi": 7000.0, "unit": "rpm", "kind": "policy",   "codes": {}},
    "boost":         {"lo": -1.0,   "hi": 3.0,   "unit": "bar",  "kind": "policy",   "codes": {}},
    "eng_load_abs":  {"lo": 0.0,    "hi": 300.0, "unit": "%",    "kind": "policy",   "codes": {}},     # a policy limit: the PID allows far larger values
    "eng_load_calc": {"lo": 0.0,    "hi": 100.0, "unit": "%",    "kind": "physical", "codes": {}},
    "map_kpa":       {"lo": 0.0,    "hi": 255.0, "unit": "kPa",  "kind": "policy",   "codes": {}},     # 255 = one-byte PID ceiling: kept, flagged at the ceiling (Q5), never quarantined
    "target_torque": {"lo": -400.0, "hi": 400.0, "unit": "Nm",   "kind": "policy",   "codes": {}},
    "soc_vcm":       {"lo": 0.0,    "hi": 100.0, "unit": "%",    "kind": "physical", "codes": {255.0: REASON_SAT}},
}


def table_sha256():
    """SHA-256 of the canonical JSON of BOUNDS (recorded in the CHANGELOG entry; a change of any bound changes it)."""
    blob = json.dumps({k: {**v, "codes": {str(c): r for c, r in sorted(v["codes"].items())}} for k, v in sorted(BOUNDS.items())},
                      sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def has_bound(channel):
    return channel in BOUNDS


def reasons(channel, values):
    """Array of reason codes ('' = valid) for an array of values. NaN is not a sample (reason '')."""
    b = BOUNDS[channel]
    v = np.asarray(values, dtype=float)
    out = np.full(v.shape, "", dtype=object)
    with np.errstate(invalid="ignore"):
        out[v < b["lo"]] = REASON_BELOW
        out[v > b["hi"]] = REASON_ABOVE
    for code, why in b["codes"].items():
        out[v == code] = why
    out[np.isnan(v)] = ""
    return out


def quarantine_mask(channel, values):
    """Boolean mask: True where the sample is quarantined (outside the inclusive bounds, or a registered code)."""
    return reasons(channel, values) != ""
