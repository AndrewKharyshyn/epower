#!/usr/bin/env python3
"""M939 (spec analyses/M939_spec.md section 5): arrays-only additive leaf splice after the one-row master resplice (tools/m939_resplice_drive.py). Precedent: tools/m388c_splice_arrays.py.
Inputs: two pure arrays builds written by tools/m939_arrays_build.py: CONTROL (M918 code, M918 master) and PATCHED (M939 code, re-derived master). The M939 effect is the set of leaves where
CONTROL and PATCHED differ (provenance drift that is common to both is therefore excluded by construction). Only those leaves are written into the live summary_arrays.json.
Gates (STOP, nothing written):
  S1 every effect leaf of the live payload still equals the CONTROL value (no later stage rewrote it);
  S2 stamp leaves (_artifactStamps, evidenceLedger identity) are NOT spliced: the stamp stages re-issue them; every other changed top key must be on the allow list below;
  S3 the live payload round-trips byte-identically through json.dumps(indent=1, ensure_ascii=False) (so the splice cannot reformat anything);
  S4 the determinism block (master MD5) is re-issued through tools/ingest_core.step3_determinism as M388c did.
Modes: --check (writes analyses/M939_arrays_check.json, no write) | --splice. Never writes drive_master.csv or raw files.
Usage: python tools/m939_splice_arrays.py --control <control.json> --patched <patched.json> --check|--splice"""
import argparse, copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))

ALLOW = {"dissipationCensus", "dodSocLevelSensitivity", "eolBaselines", "highwayVsCity", "kLadderScenarios", "ledgerCrossCheck", "meta", "records",
         "rfCycleCumulative", "rfDodHistogram", "socBandReset", "socVcmMapping"}
STAMPS = {"_artifactStamps", "evidenceLedger"}
OUT = os.path.join(ROOT, "analyses", "M939_arrays_check.json")
cn = lambda o: json.dumps(o, sort_keys=True, ensure_ascii=False, default=float)
LF = chr(10)


def paths(a, b, p=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            out += paths(a.get(k), b.get(k), f"{p}/{k}") if (k in a and k in b) else [f"{p}/{k}"]
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += paths(x, y, f"{p}/{i}")
        return out
    return [] if cn(a) == cn(b) else [p]


def get(o, path):
    for s in path.strip("/").split("/"):
        o = o[int(s)] if isinstance(o, list) else o[s]
    return o


def put(o, path, val):
    parts = path.strip("/").split("/")
    for s in parts[:-1]:
        o = o[int(s)] if isinstance(o, list) else o[s]
    last = parts[-1]
    if isinstance(o, list):
        o[int(last)] = val
    else:
        o[last] = val


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--control", required=True); ap.add_argument("--patched", required=True)
    ap.add_argument("--splice", action="store_true"); ap.add_argument("--check", action="store_true")
    ap.add_argument("--stamps", action="store_true", help="also splice the core-build stamp leaves (_artifactStamps, evidenceLedger identity): the PATCHED build recomputed every core block on the new master, so its stamps are the ones a core build would write")
    a = ap.parse_args()
    import ingest_core as IC
    C, P = load(a.control), load(a.patched)
    with open("summary_arrays.json", encoding="utf-8") as f:
        raw_live = f.read()
    live = json.loads(raw_live)
    effect = paths(C, P)
    sub = [p for p in effect if a.stamps or p.split("/")[1] not in STAMPS]
    outside = sorted({p.split("/")[1] for p in sub} - ALLOW - (STAMPS if a.stamps else set()))
    conflicts = [p for p in sub if p.split("/")[1] not in STAMPS and cn(get(live, p)) not in (cn(get(C, p)), cn(get(P, p)))]      # idempotent: a leaf already spliced equals the PATCHED value      # stamp leaves are overwritten by design (generatedAt differs per build)
    roundtrip = json.dumps(live, ensure_ascii=False, indent=1) == raw_live
    new = copy.deepcopy(live)
    for p in sub:
        put(new, p, copy.deepcopy(get(P, p)))
    block, _ = IC.step3_determinism(os.path.join(ROOT, "drive_master.csv"))
    new["determinism"] = block
    res = {"milestone": "M939", "mode": "--splice" if a.splice else "--check", "effectLeaves": len(effect), "splicedLeaves": len(sub), "stampLeavesNotSpliced": len(effect) - len(sub),
           "topKeysSpliced": sorted({p.split("/")[1] for p in sub}), "outsideAllowList": outside, "conflictsWithLive": conflicts[:10], "liveRoundTripByteIdentical": roundtrip,
           "ok": bool(not outside and not conflicts and roundtrip)}
    if a.splice and res["ok"]:
        with open("summary_config.json", encoding="utf-8") as f:
            cfg = json.load(f)
        cfg.setdefault("auditMetadata", {})["determinism"] = block
        for path, obj in (("summary_arrays.json", new), ("summary_config.json", cfg)):
            IC._atomic(os.path.join(ROOT, path), lambda tt, obj=obj: open(tt, "w", encoding="utf-8", newline=LF).write(json.dumps(obj, ensure_ascii=False, indent=1)))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, default=float)
    print(json.dumps(res, default=float), flush=True)
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
