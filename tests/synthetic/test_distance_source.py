"""M930c known-answer tests (analyses/M930c_spec.md Rev 1): tools/distance_source.py derive / plan / gates on constructed rows; the real master is checked for the rule against its published labels (read only)."""
import csv, io, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import distance_source as D

# derive
assert D.derive({"odo_start": "100.0", "odo_end": "103.4", "distance_km": "3.4"}) == "odo_endpoint"
assert D.derive({"odo_start": "100.0", "odo_end": "103.4", "distance_km": "3.405"}) is None                     # beyond 1e-6: not labelled at the primary tolerance
assert D.derive({"odo_start": "100.0", "odo_end": "103.4", "distance_km": "3.405"}, D.TOL_SENS) == "odo_endpoint"   # sensitivity tolerance only
assert D.derive({"odo_start": "100.0", "odo_end": "103.4", "distance_km": "3.4000000000001"}) == "odo_endpoint"  # float noise
assert D.derive({"odo_start": "100.0", "odo_end": "103.4", "distance_km": "3.41"}) is None                     # distance differs from the endpoints
assert D.derive({"odo_start": "7969.5", "odo_end": "7967.0", "distance_km": "0.44"}) is None                   # reversed endpoints (the trip_meter drive): not labelled by the rule
assert D.derive({"odo_start": "", "odo_end": "5", "distance_km": "5"}) is None and D.derive({"odo_start": "1", "odo_end": "nan", "distance_km": "0"}) is None

# plan and gates on a constructed master
H = ["file", "odo_start", "odo_end", "distance_km", "distance_source", "ens_outlier_v2", "x"]
rows = [H,
        ["a.csv", "10.0", "12.5", "2.5", "", "False", "p"],             # empty, resolvable
        ["b.csv", "10.0", "12.5", "2.5", "odo_endpoint", "False", "q"],  # already labelled: untouched
        ["c.csv", "7969.5", "7967.0", "0.44", "trip_meter", "False", "r"],
        ["d.csv", "", "", "1.0", "", "True", "s"]]                      # empty, unresolved: flagged, not invented
new, filled, unres = D.plan(rows)
assert filled == ["a.csv"] and [u["file"] for u in unres] == ["d.csv"], (filled, unres)
assert new[1][4] == "odo_endpoint" and new[2] == rows[2] and new[3] == rows[3] and new[4] == rows[4]
g = D.gates(rows, new)
assert g["pass"] and g["cellsChangedOutsideDistanceSource"] == 0 and g["labelledCellsOverwritten"] == 0, g
bad = [list(r) for r in new]
bad[1][6] = "changed"                                                   # a change outside the column fails the gate
assert not D.gates(rows, bad)["pass"]
bad = [list(r) for r in new]
bad[2][4] = "odo_monotonic"                                             # overwriting a published label fails the gate
assert not D.gates(rows, bad)["pass"]
bad = [list(r) for r in new]
bad[1][D.ML16.index("ens_outlier_v2") if False else 5] = "True"        # an ML column change is counted
assert D.gates(rows, bad)["ml16Diffs"] == "1/16"

# csv round trip with CRLF is byte-identical
raw = D.render(rows)
assert D.render(list(csv.reader(io.StringIO(raw.decode("utf-8"), newline="")))) == raw

# the real master (read only): the rule reproduces every published label and does not label the trip_meter row
p = os.path.join(ROOT, "drive_master.csv")
if os.path.exists(p):
    rr, rawm = D.read_rows(p)
    assert D.render(rr, D.eol_of(rawm)) == rawm      # M983: the master keeps its own line ending (LF since the eol shim)
    ka = D.check_known_answer(rr)
    assert ka["publishedOdoEndpointRows"] > 0 and ka["ruleDisagrees"] == 0 and ka["tripMeterLabelledByRule"] == 0, ka
    nw, fl, un = D.plan(rr)
    assert all(u.get("reason") for u in un) and D.gates(rr, nw)["pass"]   # an unresolved row is allowed (M919: it stays in the corpus) but must carry a stated reason
print("OK test_distance_source")
