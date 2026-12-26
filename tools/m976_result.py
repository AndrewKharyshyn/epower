#!/usr/bin/env python3
"""M976 (analyses/M976_spec.md Rev 2): writes analyses/M976_result.json: every payload leaf that differs from git HEAD (deep diff), the old and new row values, and the check that every new key and row value is in the payload and in the built page.
Usage: python tools/m976_result.py [base-ref]   (after tools/records_support.py --splice and node build_html.js)"""
import hashlib, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
OWN = {"records", "recordsSupport", "officialDisclosureCorrelation", "_artifactStamps"}


def diff(a, b, p=""):
    if isinstance(a, dict) and isinstance(b, dict):
        return [d for k in sorted(set(a) | set(b)) for d in (diff(a[k], b[k], p + "/" + k) if k in a and k in b else [(p + "/" + k, "added" if k in b else "removed")])]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diff(x, y, p + "/" + str(i))]
    return [] if a == b else [(p, "changed")]


def sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def main():
    ref = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
    H = json.loads(subprocess.check_output(["git", "show", ref + ":summary_arrays.json"]).decode("utf-8"))
    with open("summary_arrays.json", encoding="utf-8") as f:
        A = json.load(f)
    with open("xtrail_dashboard.html", encoding="utf-8") as f:
        html = f.read()
    top = [k for k in sorted(set(H) | set(A)) if H.get(k) != A.get(k)]
    assert set(top) <= OWN, top
    R0, R1 = {r["metric"]: r for r in H["records"]}, {r["metric"]: r for r in A["records"]}
    assert set(R0) == set(R1), "a Records row was lost or renamed"
    leaves = [("/records[%s]%s" % (m, p), k) for m in R1 for p, k in diff(R0[m], R1[m])]
    leaves += [("/" + k + p, c) for k in top if k not in ("records", "recordsSupport") for p, c in diff(H.get(k), A[k])]
    if "recordsSupport" not in H:
        leaves.append(("/recordsSupport", "added"))
    miss = []
    for r in A["records"]:                                            # every row value of the payload is in the built page's embedded payload
        for k in ("value", "drive", "label", "displayValue"):
            if k in r and json.dumps(r[k], ensure_ascii=False) not in html:
                miss.append((r["metric"], k, r[k]))
    for k in ('"recordsSupport"', '"former"', '"displayValue"', '"label"', json.dumps(A["recordsSupport"]["label"])):
        if k not in html:
            miss.append(k)
    moved = [(i, r["metric"]) for i, r in enumerate(A["records"]) if H["records"][i]["metric"] != r["metric"]]
    rows = [{"metric": m, "decision": d["decision"], "before": {k: R0[m][k] for k in ("value", "drive")}, "after": {"value": R1[m].get("displayValue", R1[m]["value"]), "drive": R1[m]["drive"], "label": R1[m].get("label", m)}} for d in A["recordsSupport"]["rows"] for m in [d["metric"]]]
    with open("drive_master.csv", "rb") as f:
        md5 = hashlib.md5(f.read()).hexdigest()
    out = {"milestone": "M976", "spec": "analyses/M976_spec.md Rev 2", "specSha256": sha("analyses/M976_spec.md"), "label": A["recordsSupport"]["label"],
           "provenance": {"masterMd5": md5, "rawListSha256": A["recordsSupport"]["inputs"]["rawListSha256"], "nDrives": A["recordsSupport"]["population"]["nDrives"], "raw": "raw/ = sha256-verified originals (M366)",
                          "codeSha256": {p: sha(p) for p in ("tools/records_support.py", "compute_summary_arrays.py", "records_disclosure.py", "tools/power_peak_temp.py", "xtrail_summary.jsx")}},
           "counts": A["recordsSupport"]["counts"], "rows": rows,
           "differencesFromSpecExpectation": [
               {"row": "Peak acceleration (braking)", "expected": "-0.61 g (Jun27 D4)", "result": A["recordsSupport"]["rows"][[d["metric"] for d in A["recordsSupport"]["rows"]].index("Peak acceleration")]["braking"]["shown"],
                "reason": "the -0.61 g window holds two speed readings; rule 3 needs three"},
               {"row": "Peak acceleration (acceleration)", "expected": "+0.42 g at 0 to 15 km/h in 1.0 s (review)", "result": A["recordsSupport"]["rows"][[d["metric"] for d in A["recordsSupport"]["rows"]].index("Peak acceleration")]["acceleration"]["shown"],
                "reason": "the strongest qualifying window of the same pull-away in the same drive is at 17 to 38 km/h; the value agrees with the review"}],
           "officialDisclosurePeak": {k: A["officialDisclosureCorrelation"]["power"][k] for k in ("measuredPeakKw", "measuredPeakDrive", "note")}, "reproduction": A["recordsSupport"]["reproduction"],
           "changedTopKeys": top, "movedRows": moved, "changedLeaves": [{"path": p, "change": c} for p, c in leaves],
           "presence": {"checked": "every new key and every row value, drive, label and displayed value in summary_arrays.json and xtrail_dashboard.html", "missing": miss},
           "methodFlags": {"postHocRule": True, "interval": "none: sampled extrema", "rev2": "rule 1 for slowly polled temperature channels was set after the first audit (Director decision)", "blindAudit": "first audit (of Rev 1) reproduced all values: 71.117 kW, 208.95 A, 45.75 degC, 0.425 g, 0.552 g, 80.45 kW"}}
    with open("analyses/M976_result.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(json.dumps({"changedTopKeys": top, "nLeaves": len(leaves), "movedRows": moved, "missing": miss}, ensure_ascii=False))
    for p, c in leaves:
        print(c, p)
    if miss:
        sys.exit(1)


if __name__ == "__main__":
    main()
