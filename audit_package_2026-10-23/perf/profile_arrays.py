"""PF stream: profile the full arrays build exactly as tools/ingest_core.step4_arrays calls it (no master change, no write of
summary_arrays.json; the result goes to OUT_DIR/arrays_rebuild.json), in an ISOLATED copy.
Usage: python profile_arrays.py WORK OUT_DIR [--cprofile] [--tag cold|warm]
Phases timed separately: (a) drc.add_missing (raw_cache build; cold when raw_cache/ is empty), (b) build_summary_arrays.
Records wall, process CPU (time.process_time), peak working set (Windows GetProcessMemoryInfo), cProfile top functions (cumulative and
self), and a JSON-round-trip comparison of every top-level key with the shipped summary_arrays.json (identical / differing)."""
import cProfile, ctypes, io, json, os, pstats, sys, time
from pathlib import Path

W = Path(sys.argv[1]).resolve(); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
tag = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else "run"
os.chdir(W); sys.path.insert(0, str(W)); sys.path.insert(0, str(W / "tools"))
os.environ.setdefault("XT_RAW_DIR", str(W / "raw"))


def peak_ws():
    try:
        class PMC(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        c = PMC(); c.cb = ctypes.sizeof(PMC)
        k32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
        if not psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return None
        return round(c.PeakWorkingSetSize / 2**20, 1)
    except Exception:
        return None


import pandas as pd
import compute_summary_arrays as csa
import drive_raw_cache as drc
res = {"tag": tag, "python": sys.version, "work": str(W)}
dm = pd.read_csv("drive_master.csv", low_memory=False)
cfg = json.load(open("summary_config.json", encoding="utf-8"))
prev = json.load(open("summary_arrays.json", encoding="utf-8"))
raw_stage = str(W / "raw_only")
res["rawCacheEntriesBefore"] = len([f for f in os.listdir("raw_cache") if f.endswith(".pkl.gz")]) if os.path.isdir("raw_cache") else 0
t0, c0 = time.perf_counter(), time.process_time()
na, npend = drc.add_missing(list(dm["file"].astype(str)), raw_stage, verbose=False)
res["addMissing"] = {"added": na, "pending": npend, "wall_s": round(time.perf_counter() - t0, 1), "cpu_s": round(time.process_time() - c0, 1), "peakWS_MiB": peak_ws()}
print("add_missing", res["addMissing"], flush=True)


def loader(fn):
    with open(os.path.join(raw_stage, fn), "rb") as f:
        return f.read()


def build():
    return csa.build_summary_arrays(dm, loader, with_raw=True, odometer_km=cfg.get("vehicle", {}).get("odometerKm"), seasonal_cfg=cfg.get("seasonalAssumptions"),
                                    ambient_by_drive=cfg.get("ambientByDrive"), frame_loader=drc.make_frame_loader(raw_dir=raw_stage), session_cfg=cfg, raw_dir=raw_stage,
                                    recompute_m119v2=False, prev_arrays=prev, recompute_energy_mc=True)


pr = cProfile.Profile() if "--cprofile" in sys.argv else None
t0, c0 = time.perf_counter(), time.process_time()
if pr:
    pr.enable()
arrays = build()
if pr:
    pr.disable()
res["build"] = {"wall_s": round(time.perf_counter() - t0, 1), "cpu_s": round(time.process_time() - c0, 1), "peakWS_MiB": peak_ws(), "cprofile": bool(pr)}
print("build", res["build"], flush=True)
if pr:
    st = pstats.Stats(pr); st.sort_stats("cumulative")
    rows = []
    for (f, ln, fn), (cc, nc, tt, ct, _) in st.stats.items():
        rows.append({"fn": fn, "file": os.path.basename(f), "line": ln, "calls": nc, "selfS": round(tt, 2), "cumS": round(ct, 2)})
    csa_rows = [r for r in rows if r["file"] == "compute_summary_arrays.py"]
    res["topCumulativeCsa"] = sorted(csa_rows, key=lambda r: -r["cumS"])[:40]
    res["topSelfAll"] = sorted(rows, key=lambda r: -r["selfS"])[:40]
    res["readCsv"] = [r for r in rows if r["fn"] in ("read_csv", "to_datetime", "loads", "load", "dumps", "median", "percentile", "concatenate", "choice")][:20]
    st.dump_stats(str(OUT / f"arrays_{tag}.prof"))
rt = json.loads(json.dumps(arrays, default=float))
same, diff = [], []
for k in sorted(set(rt) | set(prev)):
    (same if json.dumps(rt.get(k), sort_keys=True) == json.dumps(prev.get(k), sort_keys=True) else diff).append(k)
res["vsShipped"] = {"nKeys": [len(rt), len(prev)], "identical": len(same), "differing": diff, "missingInRebuild": sorted(set(prev) - set(rt)), "extraInRebuild": sorted(set(rt) - set(prev))}
(OUT / f"arrays_rebuild_{tag}.json").write_text(json.dumps(rt), encoding="utf-8")
(OUT / f"profile_arrays_{tag}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
print(json.dumps({k: res[k] for k in ("addMissing", "build", "vsShipped")}, default=str)[:3000])
