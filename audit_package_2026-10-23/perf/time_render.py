"""PF stream: wall time and peak working set of the rendering / gate steps (node build_html.js, validate_jsdom.js, dump_tabs.js,
python semantic_gate.py) in an ISOLATED copy. Usage: python time_render.py WORK OUT_JSON. Each step once, in release_check order."""
import ctypes, json, os, subprocess, sys, time
W = os.path.abspath(sys.argv[1]); OUT = os.path.abspath(sys.argv[2])


class PMC(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("a", ctypes.c_size_t), ("b", ctypes.c_size_t), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


psapi = ctypes.WinDLL("psapi"); psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
env = dict(os.environ, PYTHONUTF8="1", PYTHONPATH=os.path.join(W, "tools", "eol_shim"))
res = []
for cmd in (["node", "build_html.js"], ["node", "validate_jsdom.js"], ["node", "dump_tabs.js"], [sys.executable, "semantic_gate.py"]):
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, cwd=W, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, shell=False)
    out, _ = p.communicate()
    wall = time.perf_counter() - t0
    c = PMC(); c.cb = ctypes.sizeof(PMC)
    ok = psapi.GetProcessMemoryInfo(ctypes.c_void_p(int(p._handle)), ctypes.byref(c), c.cb)
    res.append({"cmd": " ".join(os.path.basename(x) for x in cmd), "rc": p.returncode, "wall_s": round(wall, 1), "peakWS_MiB": round(c.PeakWorkingSetSize / 2**20, 1) if ok else None,
                "tail": out.decode("utf-8", "replace").strip().splitlines()[-2:]})
    print(res[-1], flush=True)
json.dump({"steps": res, "htmlBytes": os.path.getsize(os.path.join(W, "xtrail_dashboard.html"))}, open(OUT, "w", encoding="utf-8"), indent=1)
