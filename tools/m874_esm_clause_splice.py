#!/usr/bin/env python3
"""M874 (analyses/M874_spec.md Rev 2): additive splice of the M858 state-machine clause into the four season-cohort
copies of EngineStateMachine.methodology. No pipeline run. Writes analyses/M874_isolation_diff.json.
Usage: PYTHONUTF8=1 python tools/m874_esm_clause_splice.py --check|--splice"""
import copy, datetime, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT)
import compute_summary_arrays as C

ARR = os.path.join(ROOT, "summary_arrays.json")
OUT = os.path.join(ROOT, "analyses", "M874_isolation_diff.json")
COHORTS = ("all", "warm", "shoulder", "cold")
NONSTRICT_HEADER = "off rpm<%d; " % C._ESM_EDGES[0]


def md5(p):
    return hashlib.md5(open(os.path.join(ROOT, p), "rb").read()).hexdigest()


def leaves(a, b, path=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(path + "/" + k)
            else:
                out += leaves(a[k], b[k], path + "/" + k)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(path + "[len]")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out += leaves(x, y, path + "[%d]" % i)
    elif a != b:
        out.append(path)
    return out


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--check"
    md5_before = md5("drive_master.csv")
    raw = open(ARR, encoding="utf-8").read()
    S = json.loads(raw)
    new = copy.deepcopy(S)
    data = new["seasonalCharts"]["charts"]["EngineStateMachine"]["data"]
    paths = []
    for c in COHORTS:
        m = data[c]["methodology"]
        assert m.count(C._ESM_OFF_CLAUSE_FORMER) == 1, c
        assert m.count(NONSTRICT_HEADER) == 1, c       # the stored copy is the non-strict build
        data[c]["methodology"] = m.replace(C._ESM_OFF_CLAUSE_FORMER, C._ESM_OFF_CLAUSE)
        assert C._ESM_OFF_CLAUSE in data[c]["methodology"] and C._ESM_OFF_CLAUSE_FORMER not in data[c]["methodology"]
        paths.append("/seasonalCharts/charts/EngineStateMachine/data/%s/methodology" % c)
    st = new["_artifactStamps"]["seasonalCharts"]
    t = datetime.datetime.now(datetime.timezone.utc).isoformat()
    st["generatedAt"] = t; st["computedAt"] = t; st["includedInReleaseAt"] = t
    st["computationStatusNote"] = (st.get("computationStatusNote", "") + " | M874: four EngineStateMachine cohort methodology strings replaced with the M858 clause (additive splice, analyses/M874_isolation_diff.json)")
    diff = leaves(S, new)
    expected_stamp = {"/_artifactStamps/seasonalCharts/" + k for k in ("generatedAt", "computedAt", "includedInReleaseAt", "computationStatusNote")}
    stamp_leaves = [p for p in diff if p.startswith("/_artifactStamps")]
    other = [p for p in diff if p not in paths and p not in expected_stamp]
    res = {"spec": "analyses/M874_spec.md", "payloadLeavesChanged": [p for p in diff if p in paths], "artifactStampLeavesChanged": stamp_leaves,
           "otherChangedLeaves": other, "passed": bool(sorted(p for p in diff if p in paths) == sorted(paths) and not other),
           "driveMasterMd5Before": md5_before}
    res["driveMasterMd5After"] = md5("drive_master.csv")
    assert res["driveMasterMd5After"] == md5_before
    json.dump(res, open(OUT, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print(json.dumps({k: res[k] for k in ("passed", "otherChangedLeaves")}), len(res["payloadLeavesChanged"]), "leaves")
    if mode == "--splice":
        if not res["passed"]:
            print("STOP: isolation failed"); sys.exit(2)
        with open(ARR, "w", encoding="utf-8", newline="\n") as f:
            json.dump(new, f, ensure_ascii=False, indent=1)
        print("spliced")


if __name__ == "__main__":
    main()
