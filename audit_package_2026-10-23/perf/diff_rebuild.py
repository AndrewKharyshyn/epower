"""PF stream: leaf-level diff of a full build_summary_arrays rebuild (profile_arrays.py output) against the shipped summary_arrays.json,
for the top-level keys present in both. Leaves whose path contains a time-stamp-like key are counted separately.
Usage: python diff_rebuild.py REBUILD_JSON SHIPPED_JSON OUT_JSON"""
import json, re, sys
A = json.load(open(sys.argv[1], encoding="utf-8")); B = json.load(open(sys.argv[2], encoding="utf-8"))
STAMP = re.compile(r"generatedAt|computedAt|timestamp|generatedUtc|_seconds|seconds|elapsed|wall", re.I)


def leaves(a, b, p, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in set(a) | set(b):
            if k not in a or k not in b:
                out.append((p + "/" + k, "only-shipped" if k not in a else "only-rebuild", None)); continue
            leaves(a[k], b[k], p + "/" + k, out)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            leaves(x, y, p + "[%d]" % i, out)
    elif a != b and not (isinstance(a, float) and isinstance(b, float) and a != a and b != b):
        rel = None
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
            rel = abs(a - b) / max(abs(b), 1e-12)
        out.append((p, repr(a)[:60] + " | " + repr(b)[:60], rel))


res = {}
for k in sorted(set(A) & set(B)):
    if json.dumps(A[k], sort_keys=True) == json.dumps(B[k], sort_keys=True):
        continue
    out = []; leaves(A[k], B[k], k, out)
    st = [x for x in out if STAMP.search(x[0])]
    nonst = [x for x in out if not STAMP.search(x[0])]
    rels = [x[2] for x in nonst if x[2] is not None]
    res[k] = {"nLeafDiffs": len(out), "nStampLike": len(st), "nOther": len(nonst), "maxRelNumeric": max(rels) if rels else None,
              "examples": [list(x) for x in nonst[:6]]}
json.dump(res, open(sys.argv[3], "w", encoding="utf-8"), indent=1)
for k, v in res.items():
    print(k, v["nLeafDiffs"], v["nStampLike"], v["nOther"], v["maxRelNumeric"], v["examples"][:2])
