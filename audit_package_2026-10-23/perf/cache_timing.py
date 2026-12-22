"""PF stream: cold vs warm timing of the per-drive caches and full vs incremental sidecar builds, in an ISOLATED copy (WORK).
Usage: python cache_timing.py WORK OUT_JSON
C1 capacity_cache: tools/capacity_basis.load_records over all master drives, cold (empty temp cache dir) then warm (same dir).
C2 regen_cache: tools/regen_v2_cache.ensure(files, i_off, 'base', workers=5) cold (empty regen_cache/) then warm; i_off read from the shipped payload
   when present, else 0.0 (the key, not the value, is what is timed).
C3 ah_throughput sidecar: build_sidecar incremental (existing CSV) vs rebuild=True into temp paths; byte equality of the two CSVs and of the shipped CSV.
Records wall seconds and an output fingerprint for each pair (cold == warm expected)."""
import hashlib, json, os, shutil, sys, tempfile, time
if __name__ == "__main__":
    W = os.path.abspath(sys.argv[1]); OUT = os.path.abspath(sys.argv[2])
    os.chdir(W); sys.path.insert(0, W); sys.path.insert(0, os.path.join(W, "tools"))
    os.environ.setdefault("XT_RAW_DIR", os.path.join(W, "raw"))
    import pandas as pd
    import ah_throughput as AH
    res = {}
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    fp = lambda o: hashlib.sha256(json.dumps(o, sort_keys=True, default=str).encode()).hexdigest()[:16]

    # C3 first (cheap)
    t = tempfile.mkdtemp(prefix="pf_ah_")
    shutil.copy("ah_throughput.csv", os.path.join(t, "inc.csv"))
    t0 = time.perf_counter(); AH.build_sidecar(dm, AH.raw_loader(), os.path.join(t, "inc.csv"), AH.manifest_sha_lookup()); ti = time.perf_counter() - t0
    t0 = time.perf_counter(); AH.build_sidecar(dm, AH.raw_loader(), os.path.join(t, "full.csv"), AH.manifest_sha_lookup(), rebuild=True); tf = time.perf_counter() - t0
    b = lambda p: open(p, "rb").read()
    res["C3_ahThroughput"] = {"incremental_s": round(ti, 1), "fullRebuild_s": round(tf, 1), "incrementalEqualsFull": b(os.path.join(t, "inc.csv")) == b(os.path.join(t, "full.csv")),
                              "fullEqualsShipped": b(os.path.join(t, "full.csv")) == b("ah_throughput.csv"), "nRows": int(len(dm))}
    print(res, flush=True)

    # C1
    import capacity_basis as CB
    cd = tempfile.mkdtemp(prefix="pf_cap_")
    t0 = time.perf_counter(); r1 = CB.load_records(dm, AH.raw_loader(), AH.manifest_sha_lookup(), cache_dir=cd); tc = time.perf_counter() - t0
    t0 = time.perf_counter(); r2 = CB.load_records(dm, AH.raw_loader(), AH.manifest_sha_lookup(), cache_dir=cd); tw = time.perf_counter() - t0
    res["C1_capacityCache"] = {"cold_s": round(tc, 1), "warm_s": round(tw, 1), "coldEqualsWarm": fp(r1) == fp(r2), "nRecords": len(r1), "nNone": sum(v is None for v in r1.values())}
    print(res["C1_capacityCache"], flush=True)

    # C2
    import regen_v2_cache as RC
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    i_off = None
    for path in (("regenCaptureV2", "iOff"), ("regenCaptureV2", "offsetA"), ("regenDisplayV2", "iOff")):
        v = A.get(path[0], {}).get(path[1]) if isinstance(A.get(path[0]), dict) else None
        if isinstance(v, (int, float)):
            i_off = float(v); break
    i_off = -0.4 if i_off is None else i_off
    if os.path.isdir(RC.CACHE_DIR):
        shutil.rmtree(RC.CACHE_DIR)
    files = list(dm["file"].astype(str))
    t0 = time.perf_counter(); s1 = RC.ensure(files, i_off, "base", workers=5); tc = time.perf_counter() - t0
    t0 = time.perf_counter(); s2 = RC.ensure(files, i_off, "base", workers=5); tw = time.perf_counter() - t0
    res["C2_regenCacheBase"] = {"iOff": i_off, "cold_s": round(tc, 1), "warm_s": round(tw, 1), "coldStats": {k: s1[k] for k in ("nFiles", "cacheHits", "extracted", "noFrame")},
                                "warmStats": {k: s2[k] for k in ("nFiles", "cacheHits", "extracted", "noFrame")}, "workers": 5}
    print(res["C2_regenCacheBase"], flush=True)
    json.dump(res, open(OUT, "w", encoding="utf-8"), indent=1)
