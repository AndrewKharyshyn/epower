#!/usr/bin/env python3
"""M856 shared additive splice: writes ONE OR MORE new top-level keys (+ their _artifactStamps entries) into summary_arrays.json and asserts by deep diff that nothing else changed (the isolation diff).
Library only: splice_keys({key: (block, note)})."""
import copy, datetime, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)


def _diff(a, b, p=""):
    if type(a) is not type(b):
        return [p]
    if isinstance(a, dict):
        return [x for k in sorted(set(a) | set(b)) for x in _diff(a.get(k), b.get(k), p + "/" + k)]
    if isinstance(a, list):
        return [x for i, (u, v) in enumerate(zip(a, b)) for x in _diff(u, v, p + "/%d" % i)] if len(a) == len(b) else [p + " len"]
    return [p] if a != b else []


def splice_keys(items):
    raw = open("summary_arrays.json", "rb").read().decode("utf-8")
    A = json.loads(raw)
    rt = json.dumps(A, ensure_ascii=False, indent=1)
    if rt != raw and rt + chr(10) != raw:
        raise SystemExit("serialisation round-trip differs: refusing to rewrite summary_arrays.json")
    md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    N = copy.deepcopy(A)
    for key, (blk, note) in items.items():
        blk = json.loads(json.dumps(blk, default=float))
        old = (A.get("_artifactStamps") or {}).get(key)
        if old and A.get(key) == blk and old.get("corpusHash") == md5:
            st = old
        else:
            st = copy.deepcopy(A["_artifactStamps"]["thermalSupportLedger"])
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            st.update(corpusHash=md5, generatedAt=now, computationStatus="computed", upstreamHashes={"driveMasterMd5": md5}, computationStatusNote=note)
            st["includedInReleaseAt"] = st["computedAt"] = now
            st.pop("carriedForward", None)
        N[key] = blk
        N["_artifactStamps"][key] = st
    ch = _diff(A, N)
    ok = lambda x: any(x == "/" + k or x.startswith("/" + k + "/") or x.startswith("/_artifactStamps/" + k) for k in items)
    stray = [x for x in ch if not ok(x)]
    print(json.dumps({"isolationDiff": {"nChanged": len(ch), "stray": stray[:10], "keys": sorted(items)}}))
    if stray:
        raise SystemExit("isolation diff failed: %r" % stray[:5])
    if ch:
        with open("summary_arrays.json", "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(N, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
        print("wrote summary_arrays.json")
