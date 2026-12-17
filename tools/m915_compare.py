#!/usr/bin/env python3
"""M915 (analyses/M915_spec.md section 3 / 4): comparison of the per-era-stream rebuild of `socCeilingView` with the block before it.
Reads the before block (json of the `socCeilingView` key), the rebuilt block (analyses/M847_soc_ceiling.json, written by `m847_soc_ceiling.py --build`)
and optionally the carried 796-drive block. Writes analyses/M915_comparison.json. Reports only; nothing is tuned.
Usage: python tools/m915_compare.py <before.json> <rebuilt.json> [<carried796.json>]"""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ERA_LEAVES = ("cellsByEra", "contrastByEra")


def load(p):
    return json.load(open(p, encoding="utf-8"))


def strip_ci(o):
    """copy of o with every ci95 key removed (interval-free view)."""
    if isinstance(o, dict):
        return {k: strip_ci(v) for k, v in o.items() if k != "ci95"}
    if isinstance(o, list):
        return [strip_ci(v) for v in o]
    return o


def walk(o, path=()):
    if isinstance(o, dict):
        if "ci95" in o and ("est" in o or "diff" in o):
            yield path, o
        for k, v in o.items():
            if isinstance(v, (dict, list)):
                yield from walk(v, path + (k,))


def excl0(ci):
    return None if not ci else bool(ci[0] > 0 or ci[1] < 0)


def main():
    old, new = load(sys.argv[1]), load(sys.argv[2])
    car = load(sys.argv[3]) if len(sys.argv) > 3 else None
    out = {"milestone": "M915", "spec": "analyses/M915_spec.md", "stop": {}, "rows": [], "triggers": {"b_pointOutsideNewInterval": [], "c_zeroExclusionFlip": [], "d_nullFlip": [], "a_supportChanged": []}}
    ign = {"method", "_provenance", "decimationBracket", "milestone"}
    out["stop"]["S2_nonEraLeavesIdentical"] = {k: json.dumps(old[k], sort_keys=True) == json.dumps(new[k], sort_keys=True) for k in old if k not in ERA_LEAVES and k not in ign and k in new}
    out["stop"]["S2_keysOnlyInOneSide"] = sorted((set(old) ^ set(new)) - ign)
    out["stop"]["S3_eraLeavesIdenticalExceptCi95"] = {k: json.dumps(strip_ci(old[k]), sort_keys=True) == json.dumps(strip_ci(new[k]), sort_keys=True) for k in ERA_LEAVES}
    out["stop"]["methodStringChanged"] = old.get("method") != new.get("method")
    ok = all(out["stop"]["S2_nonEraLeavesIdentical"].values()) and all(out["stop"]["S3_eraLeavesIdenticalExceptCi95"].values()) and not out["stop"]["S2_keysOnlyInOneSide"]
    out["stop"]["allPass"] = bool(ok)
    ncmp = nsame = 0
    for leaf in ERA_LEAVES:
        O = {"/".join(p): d for p, d in walk(old[leaf], (leaf,))}
        N = {"/".join(p): d for p, d in walk(new[leaf], (leaf,))}
        C = {"/".join(p): d for p, d in walk(car[leaf], (leaf,))} if car else {}
        for p in sorted(set(O) | set(N)):
            o, n = O.get(p), N.get(p)
            if o is None or n is None:
                out["triggers"]["a_supportChanged"].append({"path": p, "note": "metric present on one side only"}); continue
            oc, nc = o.get("ci95"), n.get("ci95")
            est = n.get("diff", n.get("est"))
            if isinstance(est, dict):
                est = None
            row = {"path": p, "est": est, "oldCi": oc, "newCi": nc}
            if car and p in C:
                row["carried796Ci"] = C[p].get("ci95")
            if oc and nc:
                row["boundShift"] = [round(nc[0] - oc[0], 6), round(nc[1] - oc[1], 6)]
                wo, wn = oc[1] - oc[0], nc[1] - nc[0]
                row["relWidthChange"] = round(wn / wo - 1, 4) if wo > 0 else None
            nsame += int(oc == nc)
            ncmp += 1
            if (oc is None) != (nc is None):
                out["triggers"]["d_nullFlip"].append(row)
            if "diff" in n:
                row["zeroExclusionOld"], row["zeroExclusionNew"] = excl0(oc), excl0(nc)
                if excl0(oc) is not None and excl0(oc) != excl0(nc):
                    out["triggers"]["c_zeroExclusionFlip"].append(row)
            if isinstance(est, (int, float)) and nc and not (nc[0] <= est <= nc[1]):
                out["triggers"]["b_pointOutsideNewInterval"].append(row)
            out["rows"].append(row)
    out["nIntervalsCompared"] = ncmp
    out["nIntervalsUnchanged"] = nsame
    shifts = [max(abs(r["boundShift"][0]), abs(r["boundShift"][1])) for r in out["rows"] if r.get("boundShift")]
    out["maxAbsBoundShift"] = max(shifts) if shifts else None
    out["counts"] = {k: len(v) for k, v in out["triggers"].items()}
    json.dump(out, open(os.path.join(ROOT, "analyses", "M915_comparison.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print(json.dumps({"stop": out["stop"], "counts": out["counts"], "n": ncmp, "unchanged": nsame, "maxAbsBoundShift": out["maxAbsBoundShift"]}, indent=1))


if __name__ == "__main__":
    main()
