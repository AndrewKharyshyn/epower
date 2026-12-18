#!/usr/bin/env python3
"""M919 (spec analyses/M919_spec.md section 5): the pure arrays build exactly as tools/ingest_core.step4_arrays calls it (same arguments, no gates, no carry), written to
a JSON file so a CONTROL build (unpatched code, M918 master) and the PATCHED build (range-first SoC quarantine, re-derived master row) can be deep-diffed leaf by leaf.
Run from the repository root of the tree whose code and master are to be measured. Never writes drive_master.csv, summary_arrays.json or raw files.
Usage: python tools/m919_arrays_build.py --out <file.json> [--raw-stage raw_only]"""
import argparse, io, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--raw-stage", default="raw_only")
    a = ap.parse_args()
    import pandas as pd
    import compute_summary_arrays as csa
    import drive_raw_cache as drc
    with open("summary_config.json", encoding="utf-8") as fh:
        cfg = json.load(fh)
    with open("summary_arrays.json", encoding="utf-8") as fh:
        prev = json.load(fh)
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    stage = os.path.join(ROOT, a.raw_stage)

    def loader(fn):
        with open(os.path.join(stage, fn), "rb") as f:
            return f.read()
    t0 = time.time()
    drc.add_missing(list(dm["file"].astype(str)), stage, verbose=False)
    arrays = csa.build_summary_arrays(
        dm, loader, with_raw=True, odometer_km=cfg.get("vehicle", {}).get("odometerKm"),
        seasonal_cfg=cfg.get("seasonalAssumptions"), ambient_by_drive=cfg.get("ambientByDrive"),
        frame_loader=drc.make_frame_loader(raw_dir=stage), session_cfg=cfg, raw_dir=stage,
        recompute_m119v2=False, prev_arrays=prev, recompute_energy_mc=True)
    canon = json.loads(json.dumps(arrays, ensure_ascii=False, default=float))
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(canon, fh, ensure_ascii=False, indent=1)
    print(json.dumps({"out": a.out, "topKeys": len(canon), "seconds": round(time.time() - t0, 1)}), flush=True)


if __name__ == "__main__":
    main()
