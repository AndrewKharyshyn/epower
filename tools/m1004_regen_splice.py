#!/usr/bin/env python3
"""M1004 A13 (spec analyses/M1004_spec.md): refresh the four legacy regeneration keys after the adjacent-pairs rule, without an arrays rebuild. One pass over the
cached frames feeds two accumulators: the control (former rule) must reproduce the published keys exactly, the second (adjacent pairs only) is spliced.
Writes analyses/M1004_regen_adjacency.json. Usage: python tools/m1004_regen_splice.py [--dry-run]"""
import copy, datetime, hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import pandas as pd
import compute_summary_arrays as C
import drive_raw_cache as DC

KEYS = ("regenByZone", "regenCaptureMeasured", "regenCaptureMeasuredMassUncertainty", "regenByTempMeasured")
STOP_PP, N_FLOOR = 0.5, 200


def norm(x):
    return json.loads(json.dumps(x, default=lambda v: v.item()))


def bins(rows):
    """{bin label: (eff, n)} of one published list: dicts keyed by zone / label, or the fine curve [mid km/h, eff, n]."""
    out = {}
    for r in rows:
        if isinstance(r, dict):
            out[str(r.get("zone", r.get("label")))] = (r.get("eff"), r.get("n"))
        else:
            out[str(r[0])] = (r[1], r[2])
    return out


def main(argv):
    assert bins([{"zone": "a", "eff": 1.0, "n": 2}, [5, 9.5, 3]]) == {"a": (1.0, 2), "5": (9.5, 3)}
    with open("summary_arrays.json", encoding="utf-8", newline="") as f:
        raw = f.read()
    A = json.loads(raw)
    dm = pd.read_csv("drive_master.csv")
    raw_dir = os.environ.get("XT_RAW_DIR_STAGED") or os.path.join(ROOT, "raw_only")      # the staged view with master file names (tools/ingest_core.stage_raw)
    load = DC.make_frame_loader(raw_dir=raw_dir)
    old, new = C._RawAccum(), C._RawAccum()
    old.regen_adjacent_only = False
    dist, cond = dict(zip(dm["file"], dm["distance_km"])), dict(zip(dm["file"], dm["drive_type"]))
    label = {fn: C._day_label(dm, dm.index[dm["file"] == fn][0]) for fn in dm["file"]}
    for k, fn in enumerate(dm["file"]):
        df = load(fn)
        if df is None:
            raise SystemExit("STOP: no current cached frame for %s (stale raw_cache)" % fn)
        for acc in (old, new):
            acc.add(df.copy(), dist.get(fn), cond.get(fn), label.get(fn), fn)
        if k % 100 == 0:
            print("drive %d of %d" % (k, len(dm)), flush=True)
    o, n = norm(old.finalize()), norm(new.finalize())
    drift = [k for k in KEYS if o[k] != A[k]]
    result = {"spec": "analyses/M1004_spec.md", "nDrives": int(len(dm)), "nDays": int(dm["date"].nunique()), "pairsRemoved": new.regen_pairs_removed,
              "controlReproducesPublished": not drift, "controlDiffers": drift, "keys": {k: {"before": o[k], "after": n[k]} for k in KEYS}}
    with open("analyses/M1004_regen_adjacency.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=1, ensure_ascii=False)
    if drift:
        raise SystemExit("STOP: the control pass does not reproduce the published %s" % drift)
    worst, lost = 0.0, []
    for k in ("regenByZone", "regenCaptureMeasured", "regenByTempMeasured"):
        b0, b1 = bins(o[k]), bins(n[k])
        for lab, (e0, n0) in b0.items():
            e1, n1 = b1.get(lab, (None, 0))
            if e0 is not None and e1 is not None:
                worst = max(worst, abs(e1 - e0))
            if (n0 or 0) >= N_FLOOR and (n1 or 0) < N_FLOOR:
                lost.append((k, lab, n0, n1))
    print(json.dumps({"pairsRemoved": new.regen_pairs_removed, "maxMovePp": round(worst, 4), "lostSupport": lost}))
    if worst > STOP_PP or lost:
        raise SystemExit("STOP: a published bin moves more than %s pp or loses support" % STOP_PP)
    if "--dry-run" in argv:
        return
    B = copy.deepcopy(A)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for k in KEYS:
        B[k] = n[k]
        st = B["_artifactStamps"][k]
        st["computedAt"] = st["generatedAt"] = st["includedInReleaseAt"] = now
        st["computationStatus"] = "computed"
        st["computationStatusNote"] = "M1004: legacy apparent KE recovery with adjacent 1 s pairs only (tools/m1004_regen_splice.py)"
    stray = [k for k in B if k != "_artifactStamps" and k not in KEYS and B[k] != A[k]]
    assert not stray, stray
    with open("summary_arrays.json", "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(B, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
    print("spliced", KEYS)


if __name__ == "__main__":
    main(sys.argv[1:])
