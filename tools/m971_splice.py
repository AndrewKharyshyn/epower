"""M971 (analyses/M971_spec.md Rev 1): median and concentration of the per-drive deviation of the independent energy re-integration.
Runs energy_mc_precompute.build() on the raw originals; control first: every value already published in independentIntegrationCheck must be reproduced exactly,
else STOP with nothing written. Then an additive splice: the new trueTrapezoidal keys, medianValue of the evidence-ledger check and the ledger note.
Writes analyses/M971_result.json. Usage: XT_RAW_DIR=<raw> python tools/m971_splice.py"""
import hashlib
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import numpy as np
import pandas as pd

NEW_KEYS = ("maxAbsDevPctFile", "medianAbsDevPctThroughput", "nDrivesAbsDevPctAbove1", "meanAbsDevPctThroughputWithoutLargest")
CHECK = "Independent re-integration (M220"


def digest(rel, algo="sha256"):
    with open(os.path.join(ROOT, rel), "rb") as f:
        return hashlib.new(algo, f.read()).hexdigest()


def diff(a, b, path=""):
    """[(path, old, new)] of every changed, added or removed leaf or subtree."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in list(a) + [k for k in b if k not in a]:
            if k not in a or k not in b:
                out.append((f"{path}/{k}", a.get(k, "<absent>"), b.get(k, "<absent>")))
            else:
                out += diff(a[k], b[k], f"{path}/{k}")
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diff(x, y, f"{path}/{i}")]
    return [] if a == b else [(path, a, b)]


def run_build(dm, offset):
    """build() opens <raw_dir>/<master key>; the raw files carry their original names, so it reads a temporary folder of hard links (as the ingestion staging does)."""
    import energy_mc_precompute as P
    import project_paths as PP
    PP.assert_raw_lookup(list(dm["file"].dropna().astype(str)))
    with tempfile.TemporaryDirectory() as td:
        for f in dm["file"].dropna().astype(str):
            os.link(PP.resolve_raw_any(f), os.path.join(td, f))
        return P.build(td, dm, offset_point_a=offset)


def main():
    os.chdir(ROOT)
    import compute_summary_arrays as C
    path = os.path.join(ROOT, "summary_arrays.json")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    A, before = json.loads(text), json.loads(text)
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), encoding="utf-8")
    rows, meta = run_build(dm, float(A["offsetUncertainty"]["pointEstimateA"]))
    new = json.loads(json.dumps(meta["independentIntegrationCheck"]))
    old = A["energyUncertaintyMC"]["independentIntegrationCheck"]
    moved = [d for d in diff(old, new) if d[0] not in {f"/trueTrapezoidal/{k}" for k in NEW_KEYS} | {"/dataQualityNote/finding"}]
    assert not moved, ("control failed: the re-run does not reproduce the published values", moved[:10])
    old["dataQualityNote"]["finding"] = new["dataQualityNote"]["finding"]      # Director: text only
    tt = old["trueTrapezoidal"]
    tt.update({k: new["trueTrapezoidal"][k] for k in NEW_KEYS})

    row = next(r for r in A["evidenceLedger"]["rows"] if r["sourceKey"] == "energyUncertaintyMC")
    fresh = next(r for r in C._evidence_ledger(A)["rows"] if r["sourceKey"] == "energyUncertaintyMC")
    chk, fchk = (next(c for c in r["checks"] if c["label"].startswith(CHECK)) for r in (row, fresh))
    chk["medianValue"], row["notes"] = fchk["medianValue"], fresh["notes"]
    assert {k: v for k, v in row.items() if k != "artifactIdentity"} == json.loads(json.dumps(fresh)), "ledger row moved outside the splice scope"

    p = np.array([100.0 * abs(r["independentIntegrationCheck"]["trueTrapezoidal"]["devThroughputKwh"]) / r["grid"][1500]["throughput"]
                  for r in rows if "grid" in r and r["grid"][1500]["throughput"]
                  and "devThroughputKwh" in (r["independentIntegrationCheck"].get("trueTrapezoidal") or {})])
    s = np.sort(p)[::-1]
    share = float(s[0] / s.sum())
    loo = tt["meanAbsDevPctThroughputWithoutLargest"]
    crit = {"largestShareOfSumAtLeast0.5": share >= 0.5, "leaveOneOutMeanAtMostP95": loo <= tt["p95AbsDevPctThroughput"], "countAbove1AtMost5": tt["nDrivesAbsDevPctAbove1"] <= 5}
    dates = dm.set_index("file")["date"].astype(str)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
    res = {"milestone": "M971", "spec": "analyses/M971_spec.md Rev 1", "specSha256": digest("analyses/M971_spec.md"),
           "provenance": {"masterMd5": digest("drive_master.csv", "md5"), "raw": "raw/ = sha256-verified originals (M366)",
                          "codeSha256": {k: digest(k) for k in ("energy_mc_precompute.py", "compute_summary_arrays.py", "tools/m971_splice.py")}},
           "control": {"publishedValuesReproducedExactly": True, "nDrivesReintegrated": len(rows)},
           "estimand": "per-drive absolute deviation of the true-trapezoidal re-integration from the released gross throughput, % of that drive's released throughput; a description of agreement between two numerical methods on the same samples, no interval",
           "nDrives": tt["n"], "nDays": int(dates[[r["file"] for r in rows if "grid" in r]].nunique()), "nDrivesWithPercentage": len(p),
           "trueTrapezoidal": tt, "largestDriveShareOfSum": round(share, 4), "singleDriveCriteria": crit, "singleDriveSentenceAllowed": all(crit.values()),
           "medianUnrounded": float(np.median(p)), "largestPct": [round(float(x), 4) for x in s[:8]],
           "payloadChanges": [{"path": a, "old": b, "new": c} for a, b, c in diff(before, A)]}
    if not res["payloadChanges"] and os.path.exists("analyses/M971_result.json"):      # an idempotent re-run keeps the recorded change list
        with open("analyses/M971_result.json", encoding="utf-8") as f:
            res["payloadChanges"] = json.load(f)["payloadChanges"]
    with open("analyses/M971_result.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in res if k not in ("provenance", "estimand")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
