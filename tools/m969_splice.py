#!/usr/bin/env python3
"""M969 (analyses/M969_spec.md Rev 1): splice the floored net-draw row into summary_arrays.json records, from the builder (compute_summary_arrays._records) and records_disclosure, after checking that the builder
reproduces every existing builder row. The block steadySpreadRecords is written by tools/steady_spread_records.py --splice. Then --result writes analyses/M969_result.json from the payload. Nothing existing changes."""
import hashlib, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
os.chdir(ROOT)
import pandas as pd  # noqa: E402

METRIC, AFTER = "Highest net battery draw (drives of at least 1 km)", "Highest net battery draw"
ARR = "summary_arrays.json"


def md5():
    with open("drive_master.csv", "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def main():
    import compute_summary_arrays as C
    import exposure_frame as XF
    import records_disclosure as RD
    m0 = md5()
    dm = pd.read_csv("drive_master.csv", low_memory=False, encoding="utf-8")
    with open(ARR, encoding="utf-8") as f:
        A = json.load(f)
    built = {r["metric"]: r for r in json.loads(json.dumps(C._records(XF.exposure_frame(dm))))}
    A["records"] = [r for r in A["records"] if r["metric"] != METRIC]
    before = json.dumps(A["records"], sort_keys=True)
    have = {r["metric"]: r for r in A["records"]}
    moved = [m for m, r in built.items() if m != METRIC and (m not in have or any(have[m].get(k) != v for k, v in r.items()))]
    assert not moved, ("the builder does not reproduce these published rows", moved)
    one = RD.apply({"records": [dict(built[METRIC])]}, dm)["records"][0]
    pos = next(i for i, r in enumerate(A["records"]) if r["metric"] == AFTER) + 1
    A["records"].insert(pos, one)
    assert json.dumps([r for r in A["records"] if r["metric"] != METRIC], sort_keys=True) == before
    assert md5() == m0
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print(json.dumps(one, ensure_ascii=False))


def result():
    with open(ARR, encoding="utf-8") as f:
        A = json.load(f)
    row, S = next(r for r in A["records"] if r["metric"] == METRIC), A["steadySpreadRecords"]
    sha = {}
    for p in ("tools/steady_spread_records.py", "tools/cell_spread_support.py", "tools/m949_spread.py", "tools/m969_splice.py", "compute_summary_arrays.py", "records_disclosure.py"):
        with open(p, "rb") as f:
            sha[p] = hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()
    with open("analyses/M969_spec.md", "rb") as f:
        spec = hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()
    out = {"milestone": "M969", "spec": "analyses/M969_spec.md Rev 1", "specSha256": spec, "provenance": {"masterMd5": md5(), "nDrivesMaster": A["meta"]["totalDrives"], "rawListSha256": S["inputs"]["rawListSha256"], "codeSha256": sha,
           "raw": "raw/ = sha256-verified originals (M366)"},
           "partA_netDrawFloor": {"row": {k: row[k] for k in ("metric", "value", "drive", "note")}, **row["distanceFloor"]},
           "partB": "not run here: split off to M972 (spec Rev 1)",
           "partC_cellSpread": {k: S[k] for k in ("rule", "loadedPairs", "steadyPairs", "sameDrives", "sensitivityM949Rule", "limits")},
           "methodFlags": {"interval": "none: sampled extrema", "randomSubset": "one seeded draw per drive (seed 42)"}}
    with open("analyses/M969_result.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("written analyses/M969_result.json")


if __name__ == "__main__":
    result() if "--result" in sys.argv else main()
