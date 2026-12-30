#!/usr/bin/env python3
"""records_disclosure.py (M291, external audit Section 10 "record-object contract" / B8).

Attaches a machine-readable `disclosure` object to every entry in summary_arrays.json -> records,
ending the `sane_max` silent-drop: an extremum computed under a sanity/eligibility rule now carries
the rule, the number of drives that rule excluded (`excludedByCap`), and — when any were excluded —
the raw pre-cap extremum. On this corpus the only record with real exclusions is the OBD engine-load
peak, which reported 211.0 % while silently dropping 10 drives up to 1712.5 % (OBD Absolute Load PID
artefacts). Idempotent (re-attaches from the live drive_master.csv on every run); reads drive_master.csv
READ-ONLY and never changes any record's value or attribution.

Run AFTER _records() has populated summary_arrays.json (e.g. after compute_summary_arrays.py), like the
other records_*.py post-passes. The caps below mirror the sane_max/sane_min/abs_min caps in
compute_summary_arrays._records exactly; keep them in sync if a cap changes there.
"""
import json, os
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("XT_WORK") or (_HERE if os.path.exists(os.path.join(_HERE, "drive_master.csv")) else os.path.dirname(_HERE))

# metric-prefix -> (column, cap, direction, unit, note-on-the-channel)
CAPPED = [
    ("Peak engine load", "eng_load_abs_max", None, "max", "%",
     "OBD Absolute Engine Load PID; values above the cap are sensor/PID artefacts"),
    ("Peak motor torque", "target_torque_max", None, "max", "Nm", "target-torque channel"),
    ("Max speed", "speed_max", None, "max", "km/h", "vehicle speed"),
    ("Battery temp (pack mean)", "T_pack_mean_max", 80, "max", "C", "pack-mean temperature"),
    ("Engine coolant peak", "T_eng_coolant_max", 120, "max", "C", "engine coolant"),
    ("HV coolant peak", "T_coolant_max", 120, "max", "C", "VCM/HV coolant loop"),
    ("Traction motor temperature", "T_motor_max", 130, "max", "C", "motor temperature"),
    ("Oil temperature peak", "T_oil_max", 150, "max", "C", "oil temperature"),
    ("Peak discharge current", "peak_I_discharge", 300, "max", "A", "discharge current"),
    ("Peak discharge power", "peak_discharge_kw", 150, "max", "kW", "discharge power"),
    ("Max engine speed", "eng_rpm_max", None, "max", "rpm", "engine rpm"),
    ("Peak boost", "boost_max", None, "max", "bar", "boost pressure"),
    ("Peak intake manifold pressure", "map_kpa_max", None, "max", "kPa", "manifold absolute pressure"),
    ("Battery intake air temperature max", "T_intake", 80, "max", "C", "intake-air temperature"),
    ("Largest single-drive throughput", "gross_throughput_kwh", 100, "max", "kWh", "per-drive gross throughput"),
    ("Maximum SoC", "soc_max", 100, "max", "%", "state of charge"),
    ("Deepest 80-120", "soc_band", 100, "max", "%", "engine-on discharge band share"),
    ("Highest moving-average speed", "speed_mean_moving", 200, "max", "km/h", "moving-average speed"),
]
# M939: CAPPED rows with cap None have NO whole-drive cap: the channel is quarantined sample by sample at the source (sample_bounds.py); column -> channel of the shared table
SAMPLE_CHANNEL = {"eng_load_abs_max": "eng_load_abs", "target_torque_max": "target_torque", "speed_max": "speed", "eng_rpm_max": "eng_rpm", "boost_max": "boost", "map_kpa_max": "map_kpa"}
PID_CEILING = {"map_kpa_max": 255}      # a one-byte PID cannot report above this: a value at the ceiling may be clipped
# additional minimum-support / eligibility notes for pooled or gated records
SUPPORT = {
    "Longest contiguous 130+": "contiguous run of net discharge above 130 km/h from the per-drive run column; the state is checked only at the end of each time step and steps of up to 5 s count, so it can overstate a run; 0 s reported as unavailable",
    "Cumulative 130+": "cumulative time in net discharge above 130 km/h in one drive (not a continuous run)",
    "Most stationary": "eligible drives require distance_km > 0.5 km (excludes standstill-only logs)",
    "Lowest net battery draw": "SoC-neutral pool: |soc_delta_kwh| < 0.05 and net_draw > 0",
    "Longest 130+": "longest contiguous engine-on discharge run above 130 km/h; 0 s reported as unavailable",
    "Deepest 80-120": "requires >= 120 s of in-band time (M14 validity gate)",
}


SOC_NOTE_OLD = ("Highest SoC observed in these logs. It does not establish the absolute controller ceiling or BMS intent; "
                "no logged drive reached 100%.")
SOC_NOTE_NEW = ("Highest SoC among retained samples. It does not establish the absolute controller ceiling or BMS intent; "
                "no retained sample reached 100%. Out-of-range samples, where any exist, are quarantined at the source as "
                "logging artefacts (see the record disclosure).")


def _rule_frame(dm):
    """M999 (M951 S2): gross energy on the active throughput integration rule (tools/exposure_frame.py, loaded by path); under r0 the same object."""
    import importlib.util, os
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(here, "exposure_frame.py") if os.path.basename(here) == "tools" else os.path.join(here, "tools", "exposure_frame.py")
    spec = importlib.util.spec_from_file_location("exposure_frame", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.TF.throughput_frame(dm)


def _soc_quarantine_leaf():
    """M919: count of SoC samples quarantined at the source by the physical-range rule, read from the script-written data_health.json (soc_spike.range_excluded)."""
    import hashlib
    p = os.path.join(WORK, "data_health.json")
    try:
        with open(p, "rb") as f:
            raw = f.read()
        blk = json.loads(raw.decode("utf-8"))["soc_spike"]
        ex = blk.get("range_excluded") or []
        return {"nSamples": len(ex), "nDrives": len({e["file"] for e in ex}), "maxValue": (max(e["value"] for e in ex) if ex else None),
                "reason": "range", "rule": blk.get("range_rule", {}).get("order"), "source": "data_health.json soc_spike.range_excluded",
                "dataHealthSha256": hashlib.sha256(raw).hexdigest()}
    except (OSError, ValueError, KeyError):
        return {"status": "not available: data_health.json soc_spike block missing"}


def _sample_quarantine_leaf(channel):
    """M939: counts of samples quarantined at the source for one channel, read from the script-written data_health.json (sample_quarantine block)."""
    import hashlib
    import sample_bounds as SB
    p = os.path.join(WORK, "data_health.json")
    try:
        with open(p, "rb") as f:
            raw = f.read()
        blk = json.loads(raw.decode("utf-8"))["sample_quarantine"]["channels"].get(channel) or {}
        b = SB.BOUNDS[channel]
        return {"nSamples": int(blk.get("nSamples", 0)), "nDrives": int(blk.get("nDrives", 0)), "maxValue": blk.get("maxValue"), "minValue": blk.get("minValue"),
                "reasons": blk.get("reasons", {}), "bound": [b["lo"], b["hi"]], "unit": b["unit"], "kind": b["kind"],
                "boundsTableSha256": SB.table_sha256(), "source": "data_health.json sample_quarantine", "dataHealthSha256": hashlib.sha256(raw).hexdigest()}
    except (OSError, ValueError, KeyError):
        return {"status": "not available: data_health.json sample_quarantine block missing"}


def _cap_disclosure(dm, col, cap, direction, unit, chan_note):
    s = dm[col].dropna()
    if cap is None:          # M939: no whole-drive cap; the sample-level bound is the rule
        ext = float(s.max()) if direction == "max" else float(s.min())
        d = {"eligibilityRule": f"no whole-drive cap: samples of {chan_note} outside the plausible range are quarantined at the source as out-of-range samples, one sample at a time (sample_bounds.py, M939); the drive stays in the record",
             "column": col, "cap": None, "nNonNull": int(len(s)), "excludedByCap": 0, "keptExtremum": round(ext, 3),
             "quarantinedAtSource": _sample_quarantine_leaf(SAMPLE_CHANNEL[col])}
        if col in PID_CEILING:
            d["atPidCeiling"] = {"ceiling": PID_CEILING[col], "nDrivesAtCeiling": int((s >= PID_CEILING[col]).sum()),
                                 "reading": "a one-byte PID cannot report above its ceiling: a value at the ceiling may be clipped, so the extremum is a lower bound of the true peak"}
        return d
    if direction == "max":
        n_ex = int((s > cap).sum())
        kept = s[s <= cap]
        raw = float(s.max()) if len(s) else None
        keptx = float(kept.max()) if len(kept) else None
    else:  # min with a low cap
        n_ex = int((s < cap).sum())
        kept = s[s >= cap]
        raw = float(s.min()) if len(s) else None
        keptx = float(kept.min()) if len(kept) else None
    d = {
        "eligibilityRule": f"sanity cap: {col} {'<=' if direction=='max' else '>='} {cap} {unit} "
                           f"(physical-plausibility bound on {chan_note})",
        "column": col, "cap": cap, "nNonNull": int(len(s)),
        "excludedByCap": n_ex,
        "keptExtremum": round(keptx, 3) if keptx is not None else None,
    }
    if n_ex > 0:
        d["rawExtremum"] = round(raw, 3)
        d["excludedNote"] = (f"{n_ex} drive(s) with {col} "
                             f"{'up to' if direction=='max' else 'down to'} {round(raw,3)} {unit} "
                             f"excluded as out-of-range artefacts ({'>' if direction=='max' else '<'} {cap} {unit} cap); "
                             f"the reported record is the {direction} of the in-range values.")
    return d


AUDIT_ONLY = {
    "Lowest net battery draw": ("net draw on a SoC-neutral drive is a near-zero balance by construction and was retired "
                                "as an efficiency metric (M35); kept for audit only, not a battery-work or efficiency floor "
                                "(audit 2026-09-24 §7b)"),
}


def _winner_validity(dm, drive_label):
    """M295: resolve a record's winning drive label(s) to master rows and report canonical validity."""
    import records_resistance as RR
    files = list(dm.file)
    lab = {}
    for f in files:
        try:
            lab.setdefault(RR.drive_label(f, files), []).append(f)
        except Exception:
            pass
    parts = [p.strip() for p in str(drive_label or "").split("/") if p.strip()]
    hits = [f for p in parts for f in lab.get(p, [])]
    if not hits:
        return {"winnerValidity": "unresolved", "winnerFiles": []}
    bad = dm[dm.file.isin(hits)]
    inv = bad[(bad.ens_invalid.astype(str).str.lower() == "true") | (bad.ens_outlier_v2.astype(str).str.lower() == "true")]
    return {"winnerValidity": "canonically_invalid" if len(inv) else "canonical_clean",
            "winnerFiles": sorted(hits)}


def apply(arr, dm):
    recs = arr.get("records", [])
    for r in recs:
        metric = r.get("metric", "")
        disc = None
        if metric.startswith("Battery intake air temperature max"):
            # M340 (audit F07): native-sample maximum from the raw side-pass CSV (battery_temp_extremes.csv), canonical-clean winners only
            _te_p = os.path.join(WORK, "battery_temp_extremes.csv")
            if os.path.exists(_te_p):
                import hashlib as _hl
                _te = pd.read_csv(_te_p)
                if "intake_max_raw" in _te.columns:
                    # M939: no whole-drive cap; the native samples are quarantined one by one (range -40..90 C and the not-available code -100, sample_bounds.py)
                    _nn = _te["intake_max"].dropna()
                    disc = {"eligibilityRule": "no whole-drive cap: intake-air samples outside the plausible range are quarantined at the source as out-of-range samples, one sample at a time (sample_bounds.py, M939); the drive stays in the record",
                            "column": "intake_max", "cap": None, "nNonNull": int(len(_nn)), "excludedByCap": 0, "keptExtremum": round(float(_nn.max()), 3),
                            "rawExtremum": round(float(_te["intake_max_raw"].max()), 3), "quarantinedAtSource": _sample_quarantine_leaf("T_intake")}
                    disc["sidecar"] = "battery_temp_extremes.csv"
                    _bad = set(dm.loc[dm.ens_invalid.astype(str).str.lower().eq("true") | dm.ens_outlier_v2.astype(str).str.lower().eq("true"), "file"])
                    disc["nNonNullCanonicalClean"] = int(_te[~_te.file.isin(_bad)]["intake_max_raw"].notna().sum())
                    disc["appliesTo"] = "each native sample: a sample outside the plausible range is set to missing; the drive's other samples count"
                    disc["sidecarSha256"] = _hl.sha256(open(_te_p, "rb").read()).hexdigest()
        if disc is None and isinstance(r.get("support"), dict):          # M976: the headline value was picked by the support rule; its eligibility is that rule, not the former row's cap
            disc = {"eligibilityRule": r["support"]["eligibilityRule"], "excludedByCap": 0, "nEligible": r["support"].get("nEligible")}
        for prefix, col, cap, direction, unit, chan_note in CAPPED:
            if disc is not None:
                break
            if metric.startswith(prefix) and col in dm.columns:
                disc = _cap_disclosure(dm, col, cap, direction, unit, chan_note)
                if col == "soc_max":
                    disc["quarantinedAtSource"] = _soc_quarantine_leaf()      # M919: the artefact is not hidden, it is quarantined and counted
                    if isinstance(r.get("note"), str) and SOC_NOTE_OLD in r["note"]:      # idempotent migration of the payload text (the builder text carries the new wording)
                        r["note"] = r["note"].replace(SOC_NOTE_OLD, SOC_NOTE_NEW)
                break
        if disc is None and isinstance(r.get("distanceFloor"), dict):          # M969: a declared distance floor; the counts come from the builder's block
            F = r["distanceFloor"]
            P = next(x for x in F["byFloor"] if x["floorKm"] == F["declaredFloorKm"])
            disc = {"eligibilityRule": f"{F['population']} and distance_km >= {F['declaredFloorKm']:g} km; no plausibility cap applied", "excludedByCap": 0, "column": F["column"],
                    "minDistanceKm": F["declaredFloorKm"], "nEligible": P["nEligible"], "excludedByDistanceFloor": P["nExcludedByFloor"], "dependsOnFloor": F["dependsOnFloor"]}
        if disc is None:
            disc = {"eligibilityRule": "corpus argmax/argmin over non-null drives; no plausibility cap "
                                       "applied (or cap not exceeded)", "excludedByCap": 0}
        for prefix, txt in SUPPORT.items():
            if metric.startswith(prefix) and not isinstance(r.get("support"), dict):
                disc["minSupport"] = txt
        disc.update(_winner_validity(dm, r.get("drive")))
        for prefix, why in AUDIT_ONLY.items():
            if metric.startswith(prefix):
                r["auditOnly"] = True; disc["auditOnlyReason"] = why
        r["disclosure"] = disc
    arr["recordsContract"] = ("Every record carries a `disclosure` object: the eligibility/sanity rule, the count "
        "excluded by that rule (excludedByCap), and — when any were excluded — the raw pre-cap extremum "
        "(records_disclosure.py, audit B8). No extremum is reported without disclosing what its rule removed. "
        "M295: every record also states whether its winning drive is canonically clean (winnerValidity); a canonically "
        "invalid drive cannot win (builder eligibility), and conceptually weak extrema are flagged auditOnly.")
    # M235 artifact-stamp gate: every top-level key must be stamped. recordsContract is a derived,
    # corpus-invariant note; stamp it from the `records` stamp (same corpus identity) so build_html.js
    # accepts it without changing any corpus hash.
    import copy as _copy
    stamps = arr.get("_artifactStamps")
    if isinstance(stamps, dict) and "records" in stamps:
        st = _copy.deepcopy(stamps["records"])
        if isinstance(st, dict):
            st["computationStatus"] = "computed"
            st["computationStatusNote"] = "M291: records disclosure contract (records_disclosure.py, audit B8)."
        stamps["recordsContract"] = st
    return arr


if __name__ == "__main__":
    dm = pd.read_csv(os.path.join(WORK, "drive_master.csv"), low_memory=False)
    dm = _rule_frame(dm)
    p = os.path.join(WORK, "summary_arrays.json")
    arr = json.load(open(p, encoding="utf-8"))
    arr = apply(arr, dm)
    json.dump(arr, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)      # M939: LF, as the splice and the payload writers
    flagged = [(r["metric"], r["disclosure"]["excludedByCap"], r["disclosure"].get("rawExtremum"))
               for r in arr["records"] if r.get("disclosure", {}).get("excludedByCap", 0) > 0]
    print("records:", len(arr["records"]), "| with disclosure:", sum("disclosure" in r for r in arr["records"]))
    print("records disclosing exclusions:", flagged)
