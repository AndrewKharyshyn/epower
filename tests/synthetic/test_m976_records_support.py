"""M976 (analyses/M976_spec.md Rev 2) known-answer test: the kernels of the Records support rule on constructed series, the stage wiring, the language rules, and the committed payload and page."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
os.chdir(ROOT)
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import numpy as np
import records_support as R
import delta_report as D
import language_gate as lg

near = lambda a, b, e=1e-9: abs(a - b) <= e
F = lambda *x: np.array(x, float)

# 1. rule 1: a lone spike is not supported, the plateau is; the 3 s and margin limits are inclusive; minima mirror maxima
p = R.single_peak(F(0, 1, 2, 10), F(100, 100, 98, 120), 1, False)
assert p["peak"] == 120 and p["supported"] == 100 and p["tSupported"] == 0, p
assert R.single_peak(F(0, 3), F(100, 95), 1, False)["supported"] == 100
assert R.single_peak(F(0, 3.1), F(100, 95), 1, False)["supported"] is None and R.single_peak(F(0, 1), F(100, 94.9), 1, False)["supported"] is None
assert R.single_peak(F(0, 1), F(-7, -6), -1, True)["supported"] == -7 and R.single_peak(F(0, 1), F(-7, -5.9), -1, True)["supported"] is None
d = lambda f, day, peak, sup: dict(file=f, day=day, peak=peak, supported=sup)
x = R.pick_single([d("a", "1", 10.0, None), d("b", "1", 9.5, None), d("c", "2", 8.0, 8.0)], True)
assert x["winner"]["file"] == "c", x                                    # the same day does not support a reading; 8 is not within 1 unit of 9.5
x = R.pick_single([d("a", "1", 10.0, None), d("c", "2", 9.0, None)], True)
assert x["winner"]["file"] == "a" and x["winner"]["supportedBy"] == ["another day"] and x["runnerUp"]["file"] == "c", x
x = R.pick_single([d("a", "1", 10.0, 10.0), d("b", "2", 10.0, 10.0)], True)
assert x["winner"]["file"] == "a" and [t["file"] for t in x["ties"]] == ["b"], x

# rule 1, slowly polled temperature (Rev 2): the previous / next reading within 30 s counts only when no other reading lies within 3 s; other channels keep the 3 s rule
slow = lambda t, v, s=True: R.single_peak(F(*t), F(*v), -1, True, slow=s)
x = slow((0, 4, 8), (-6, -7, -5))
assert x["supported"] == -7 and x["via"] == "previous or next reading within 30 s", x
assert slow((0, 4, 8), (-6, -7, -5), False)["supported"] is None and slow((0, 30), (-7, -6))["supported"] == -7 and slow((0, 30.1), (-7, -6))["supported"] is None
assert slow((0, 4), (-7, -5.9))["supported"] is None and slow((0, 4, 8), (-7, -5, -7))["supported"] is None      # margin 1 C; the next reading but one is not adjacent
assert slow((0, 2, 6), (-4, -7, -7))["supported"] == -7 and slow((0, 2, 6), (-4, -7, -6))["tSupported"] == 6, "a reading with another one within 3 s keeps the 3 s rule"
assert [n for n, (c, _, _) in R.SINGLES.items() if c.startswith("T")] == ["T1max", "T2max", "T3max", "T4max", "T1min", "T2min", "T3min", "T4min", "engCoolant", "hvCoolant", "motor", "oil", "intakeMax", "intakeMin"]

# 2. rule 2, power: the voltage limit decides (discharge current is negative in the raw channel)
q = R.power_peaks(F(0, 1), F(-200, -210), F(0.1, 1.3), F(350, 360), (0.25, 0.35))
assert near(q["0.25"]["discharge"]["kw"], 70.0) and near(q["0.35"]["discharge"]["kw"], 75.6) and q["0.25"]["charge"] is None, q
# rule 2, state: both sides, rpm > 400 strict, inside the tolerance
s = lambda rpm, tq, tol=3.0: R.state_peaks(F(1), F(100), (F(0, 2), F(*rpm)), (F(0, 2), F(*tq)), tol)
z = s((500, 500), (-20, -20))
assert z["dual"]["a"] == 100 and z["engOn"]["a"] == 100 and z["regen"] is None, z
assert s((500, 500), (-20, 5))["dual"] is None and s((500, 400), (-20, -20)) == {"dual": None, "regen": None, "engOn": None}
assert s((400, 0), (-20, -20))["regen"]["a"] == 100 and s((500, 500), (-20, -20), 0.5)["dual"] is None

# 3. rule 3: three readings, three speeds, no reversal, 1.0 to 2.5 s
a = R.accel_peaks(F(0, 0.5, 1.0, 1.5), F(0, 5, 10, 15))
assert near(a["max"]["g"], 10 / 3.6 / R.G) and a["max"]["nReadings"] >= 3 and a["min"] is None, a
assert R.accel_peaks(F(0, 1.2), F(0, 30))["max"] is None and R.accel_peaks(F(0, 1.2), F(0, 30), 2)["max"] is not None
assert R.accel_peaks(F(0, 0.5, 1.2), F(0, 0, 30))["max"] is None and R.accel_peaks(F(0, 0.5, 1.2), F(0, 31, 30))["max"] is None
assert near(R.accel_peaks(F(0, 0.5, 1.0), F(20, 10, 0))["min"]["g"], -20 / 3.6 / R.G)

# 4. a changed holder is flagged at an ingestion; the stage is wired and stamped
k = "recordsSupport.Peak discharge power.holder"
assert len(D.reading_flags({k: "a"}, {k: "b"})) == 1 and D.reading_flags({k: "a"}, {k: "a"}) == []
with open("tools/ingest_stages.json", encoding="utf-8") as f:
    assert "tools/records_support.py" in f.read()
with open("tools/restamp_ingest.py", encoding="utf-8") as f:
    assert "recordsSupport" in f.read()

# 5. the committed payload: every row is there, a replaced value stays as the former value and in the note, the rule values agree with the shown texts
with open("summary_arrays.json", encoding="utf-8") as f:
    A = json.load(f)
B, rows = A["recordsSupport"], {r["metric"]: r for r in A["records"]}
dec = {x["metric"]: x for x in B["rows"]}
assert len(rows) == len(A["records"]) == B["nRows"] == len(dec) and set(rows) == set(dec) and "recordsSupport" in A["_artifactStamps"]
assert B["postHoc"] is True and "after seeing the data" in B["label"] and all(v["nMismatch"] == 0 for v in B["reproduction"].values())
assert D.readings_of(A)[k] is not None
for m, x in dec.items():
    r = rows[m]
    assert x["value"] == r.get("displayValue", r["value"]) and x["drive"] == r["drive"], m
    assert ("former" in r) == (x["decision"] == "better-supported value") == ("support" in r), m
    if "former" in r:
        assert r["former"]["value"] in r["note"] and "Former value, kept as context" in r["note"] and "after seeing the data" in r["disclosure"]["eligibilityRule"], m
    for t in (r["note"], r.get("label", "")):
        assert lg.scan_text(t) == [], (m, lg.scan_text(t))
num = lambda m: float(rows[m]["value"].split("\u00b0")[0].split()[0].lstrip("+").rstrip("g%"))
P, sh = "Peak discharge power", dec["Peak discharge power"]["shown"]
assert near(num(P), sh["value"], 0.051) and sh["gapS"] <= R.GAP_S and near(sh["currentA"] * sh["voltageV"] / 1000, sh["value"], 0.01)
od = A["officialDisclosureCorrelation"]["power"]
assert near(od["measuredPeakKw"], num(P)) and od["measuredPeakDrive"] == rows[P]["drive"]
assert num("Battery temp (pack mean)") == A["temperatureRecordComplete"]["record"]["primary"]["value"]
for side in ("acceleration", "braking"):
    y = dec["Peak acceleration"][side]["shown"]
    assert y["nReadings"] >= 3 and y["nSpeeds"] >= 3 and 1.0 <= y["durS"] <= 2.5 and near((y["v1"] - y["v0"]) / 3.6 / R.G / y["durS"], y["value"], 0.002), y
bt = rows["Battery temp min"]
assert bt["value"] == "-7\u00b0C" and dec["Battery temp min"]["decision"] == "kept" and "former" not in bt
w = dec["Peak acceleration"]["windowDrives"]
assert w["either"] >= max(w["acceleration"], w["braking"]) > 0 and w["of"] == B["population"]["nDrives"] and "%d of %d drives" % (w["either"], w["of"]) in rows["Peak acceleration"]["note"]
order = [r["metric"] for r in A["records"]]
assert order.index(R.NET1) == order.index(R.NET0) + 1 or order.index(R.NET0) == order.index(R.NET1) + 1
assert order.index("Highest net battery draw (drives of at least 1 km)") < order.index("Highest net battery draw")

# 6. the page renders the label and the displayed value; the retired wording is detected and absent from the sources
with open("xtrail_summary.jsx", encoding="utf-8") as f:
    jsx = f.read()
assert "{r.label||r.metric}" in jsx and "{r.displayValue||r.value}" in jsx and "S.recordsSupport.label" in jsx
OLD = {"M976-coldest-cells": "coldest state the cells have been observed in", "M976-map-independent": "an independent sensor corroborating the boost channel", "M976-boost-dedicated": "Highest turbocharger boost from the dedicated channel", "M976-map-peaks": "Intake-manifold pressure peaks at",
       "M976-pack-mean-four": "Highest 4-sensor mean", "M976-standstill-bound": "Sets the upper bound on the parasitic term", "M976-zero-speed": "Highest share of drive time at zero speed",
       "M976-pack-mean-beside": 'It is a sensitivity beside the "Battery temp (pack mean)" row above', "M976-run-row": 'The "Longest contiguous 130+ km/h discharge run" row above is a capped timeline'}
for rid, t in OLD.items():
    assert rid in lg.scan_text("x " + t + " y"), rid
    assert t not in jsx, rid
print("test_m976_records_support: OK (%s)" % json.dumps(B["counts"]))
