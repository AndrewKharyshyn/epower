"""PF stream: targeted cache-invalidation tests. Every test runs in a FRESH copy of a small isolated tree (TEMPLATE: code + 2 raw
files, never the canonical repo) and in fresh Python subprocesses, so a source edit on disk is a real code change.
Usage: python cache_tests.py TEMPLATE_DIR OUT_JSON
Per test: 'expected' (what a correct cache must do), 'observed', 'verdict' (OK = invalidated / key changed as required;
GAP = stale entry served or key unchanged although the output changes)."""
import json, os, shutil, subprocess, sys, tempfile, textwrap, time
from pathlib import Path

TPL = Path(sys.argv[1]).resolve(); OUT = Path(sys.argv[2])
F1 = "20260830_192834.csv"           # master key; raw_only/<key> is a copy of raw/'2026-08-30 19-28-34.csv'
RAWNAME = "2026-08-30 19-28-34.csv"
results = []


def fresh():
    d = Path(tempfile.mkdtemp(prefix="pf_cache_"))
    shutil.copytree(TPL, d / "t", ignore=shutil.ignore_patterns("raw_cache", "capacity_cache", "regen_cache", "pair_cache", "__pycache__"))
    return d / "t"


def py(work, code, env_extra=None):
    env = dict(os.environ, PYTHONUTF8="1", XT_RAW_DIR=str(work / "raw"), PYTHONDONTWRITEBYTECODE="1")
    env.update(env_extra or {})
    pre = "import sys, os, json; sys.path.insert(0, %r); sys.path.insert(0, %r); os.chdir(%r)\n" % (str(work / "tools"), str(work), str(work))
    r = subprocess.run([sys.executable, "-c", pre + textwrap.dedent(code)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=1800)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def append(work, rel, text):
    with open(work / rel, "a", encoding="utf-8", newline="\n") as f:
        f.write("\n" + textwrap.dedent(text) + "\n")


def mutate_raw(work):
    """change one numeric HV-current cell of the staged raw copy (same length when possible)"""
    for p in (work / "raw_only" / F1, work / "raw" / RAWNAME):
        b = p.read_bytes().decode("utf-8")
        lines = b.split("\n"); hdr = lines[0].split(",")
        ci = [i for i, h in enumerate(hdr) if "HV Battery Current" in h][0]
        for k in range(1, len(lines)):
            c = lines[k].split(",")
            if len(c) > ci and c[ci].strip() not in ("", "nan"):
                try:
                    v = float(c[ci])
                except ValueError:
                    continue
                c[ci] = repr(v + 7.0); lines[k] = ",".join(c); break
        p.write_bytes("\n".join(lines).encode("utf-8"))


def rec(tid, cache, change, expected, observed, ok, extra=None):
    v = "OK" if ok else "GAP"
    if isinstance(observed, dict) and {"before", "fresh"} <= set(observed) and observed["before"] == observed["fresh"]:
        v = "INCONCLUSIVE (the change does not alter this drive's output)"
    r = {"id": tid, "cache": cache, "change": change, "expected": expected, "observed": observed, "verdict": v}
    if extra:
        r.update(extra)
    results.append(r); print(tid, r["verdict"], observed, flush=True)


DRC_BUILD = """
import drive_raw_cache as drc
raw = open(os.path.join('raw_only', %r), 'rb').read()
drc.add_file(%r, raw, cache_dir='raw_cache')
""" % (F1, F1)
DRC_LOAD = """
import drive_raw_cache as drc, hashlib, pandas as pd
L = drc.make_frame_loader(cache_dir='raw_cache', raw_dir='raw_only')
df = L(%r)
fresh = None
import io
raw = open(os.path.join('raw_only', %r), 'rb').read()
d2 = pd.read_csv(io.BytesIO(raw), low_memory=False)
t_fresh = drc.unwrap_clock(pd.to_datetime(d2['time'], format='%%H:%%M:%%S.%%f', errors='raise'))
print(json.dumps({'served': df is not None, 'stats': L.stats,
  'servedTime0': None if df is None else str(df['time'].iloc[0]), 'freshTime0': str(t_fresh.iloc[0]),
  'servedEqualsFresh': None if df is None else bool((df['time'].reset_index(drop=True) == t_fresh.reset_index(drop=True)).all())}))
""" % (F1, F1)

# ---- DRC-1 raw content change
w = fresh(); py(w, DRC_BUILD + "print('{}')"); mutate_raw(w); o = py(w, DRC_LOAD)
rec("DRC-1", "raw_cache (drive_raw_cache.make_frame_loader, raw_dir set)", "one HV-current cell of the raw file changed on disk", "entry not served", o, not o["served"])
# ---- DRC-2 schema bump
w = fresh(); py(w, DRC_BUILD + "print('{}')")
s = (w / "drive_raw_cache.py").read_text(encoding="utf-8").replace("SCHEMA_VERSION = 7", "SCHEMA_VERSION = 8"); (w / "drive_raw_cache.py").write_text(s, encoding="utf-8", newline="\n")
o = py(w, DRC_LOAD)
rec("DRC-2", "raw_cache", "SCHEMA_VERSION bumped 7 -> 8", "entry not served", o, not o["served"])
# ---- DRC-3 helper code change used at cache-build time (clock_unwrap.unwrap_clock)
w = fresh(); py(w, DRC_BUILD + "print('{}')")
append(w, "clock_unwrap.py", """
_pf_orig_unwrap = unwrap_clock
def unwrap_clock(t):
    import pandas as _pd
    return _pf_orig_unwrap(t) + _pd.Timedelta(seconds=1)   # PF-audit artificial helper change
""")
o = py(w, DRC_LOAD)
rec("DRC-3", "raw_cache", "clock_unwrap.unwrap_clock (applied inside add_file at cache build) changed on disk; SCHEMA_VERSION not bumped",
    "entry not served (the cached frame no longer equals what add_file now produces)", o, (not o["served"]) or o["servedEqualsFresh"])
# ---- DRC-4 add_file body change (column handling) not keyed
w = fresh(); py(w, DRC_BUILD + "print('{}')")
s = (w / "drive_raw_cache.py").read_text(encoding="utf-8")
s = s.replace("    slim = df[keep].copy()\n", "    slim = df[keep].copy()\n    slim = slim.iloc[1:]   # PF-audit artificial change: drop first row\n", 1)
(w / "drive_raw_cache.py").write_text(s, encoding="utf-8", newline="\n")
o = py(w, """
import drive_raw_cache as drc, io, pandas as pd
L = drc.make_frame_loader(cache_dir='raw_cache', raw_dir='raw_only'); df = L(%r)
raw = open(os.path.join('raw_only', %r), 'rb').read(); drc.add_file('x_' + %r, raw, cache_dir='rc2'); L2 = drc.make_frame_loader(cache_dir='rc2'); d2 = L2('x_' + %r)
print(json.dumps({'served': df is not None, 'servedRows': None if df is None else len(df), 'freshRows': len(d2)}))
""" % (F1, F1, F1, F1))
rec("DRC-4", "raw_cache", "add_file body changed (first row dropped); SCHEMA_VERSION not bumped", "entry not served", o, (not o["served"]) or o["servedRows"] == o["freshRows"])
# ---- DRC-5 clock dependence of fast_time and cached-vs-raw absolute dates
w = fresh()
o = py(w, """
import pandas as pd, drive_raw_cache as drc, io
raw = open(os.path.join('raw_only', %r), 'rb').read(); s = pd.read_csv(io.BytesIO(raw), low_memory=False)['time']
a = drc.fast_time(s)
real_now = pd.Timestamp.now
pd.Timestamp.now = classmethod(lambda cls, tz=None: real_now() - pd.Timedelta(days=1))
b = drc.fast_time(s)
pd.Timestamp.now = real_now
drc.add_file(%r, raw, cache_dir='raw_cache'); c = drc.make_frame_loader(cache_dir='raw_cache', raw_dir='raw_only')(%r)['time']
inf = pd.to_datetime(s.head(5), errors='coerce')
print(json.dumps({'fastTimeToday0': str(a.iloc[0]), 'fastTimeYesterday0': str(b.iloc[0]), 'sameValues': bool((a == b).all()),
  'sameDurations': bool(((a - a.iloc[0]) == (b - b.iloc[0])).all()), 'cachedTime0': str(c.iloc[0]), 'inferredParse0': str(inf.iloc[0])}))
""" % (F1, F1, F1))
rec("DRC-5", "drive_raw_cache.fast_time / cached 'time'", "process run on a different calendar day (pd.Timestamp.now shifted by -1 day)",
    "absolute timestamps independent of the run date, or never persisted", o, o["sameValues"],
    {"note": "durations identical; absolute dates differ between run days and between the cached path (1900-01-01) and the inferring parse (today)"})

# ---- CAP-1..3 capacity_cache
CAP_RUN = """
import pandas as pd, capacity_basis as CB, ah_throughput as AH, hashlib
m = pd.DataFrame({'file': [%r]})
r = CB.load_records(m, AH.raw_loader(), AH.manifest_sha_lookup(), cache_dir='capacity_cache')
x = r[%r]
print(json.dumps({'nI': None if x is None else x['nI'], 'h': hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:16]}))
""" % (F1, F1)
CAP_FRESH = CAP_RUN.replace("cache_dir='capacity_cache'", "cache_dir='capacity_cache_fresh', rebuild=True")
w = fresh(); a = py(w, CAP_RUN); mutate_raw(w); b = py(w, CAP_RUN); f = py(w, CAP_FRESH)
rec("CAP-1", "capacity_cache (tools/capacity_basis.load_records)", "raw file content changed", "record recomputed", {"before": a, "after": b, "fresh": f}, b["h"] == f["h"])
w = fresh(); a = py(w, CAP_RUN)
append(w, "compute_drive_summary_v6.py", """
_pf_orig_series = _series
def _series(df, t, col, lo=None, hi=None):
    s = _pf_orig_series(df, t, col, lo, hi)
    if s is not None and col == 'I':
        s = s.assign(v=s['v'] * 1.01)   # PF-audit artificial helper change
    return s
""")
b = py(w, CAP_RUN); f = py(w, CAP_FRESH)
rec("CAP-2", "capacity_cache", "helper compute_drive_summary_v6._series changed on disk (current x 1.01); METHOD_VERSION unchanged", "record recomputed", {"before": a, "after": b, "fresh": f}, b["h"] == f["h"])
w = fresh(); a = py(w, CAP_RUN)
s = (w / "tools" / "capacity_basis.py").read_text(encoding="utf-8").replace("GAP_S, GAP3_S = 10.0, 3.0", "GAP_S, GAP3_S = 1.0, 3.0"); (w / "tools" / "capacity_basis.py").write_text(s, encoding="utf-8", newline="\n")
b = py(w, CAP_RUN); f = py(w, CAP_FRESH)
rec("CAP-3", "capacity_cache", "extraction parameter GAP_S 10 -> 1 s in capacity_basis.py; METHOD_VERSION unchanged", "record recomputed", {"before": a, "after": b, "fresh": f}, b["h"] == f["h"])

# ---- AH-1..3 ah_throughput sidecar rows (same pattern in timing_support, powerfade density, pair_cache)
AH_RUN = """
import pandas as pd, ah_throughput as AH
m = pd.DataFrame({'file': [%r], 'date': ['2026-08-30']})
s = AH.build_sidecar(m, AH.raw_loader(), path='ah_test.csv', sha_lookup=AH.manifest_sha_lookup())
lk = AH.manifest_sha_lookup()
print(json.dumps({'ah_throughput': float(s['ah_throughput'].iloc[0]), 'sha': s['raw_sha256'].iloc[0][:12], 'manifestLookup': lk(%r)}))
""" % (F1, F1)
AH_FRESH = AH_RUN.replace("path='ah_test.csv'", "path='ah_fresh.csv', rebuild=True")
w = fresh(); a = py(w, AH_RUN); mutate_raw(w); b = py(w, AH_RUN); f = py(w, AH_FRESH)
rec("AH-1", "ah_throughput.csv row reuse", "raw file content changed", "row recomputed", {"before": a, "after": b, "fresh": f}, b == f)
w = fresh(); a = py(w, AH_RUN)
append(w, "tools/ah_throughput.py", """
_pf_orig_ah = ah_from_bytes
def ah_from_bytes(csv_bytes):
    r = _pf_orig_ah(csv_bytes)
    for k in ('ah_discharge', 'ah_charge', 'ah_throughput'):
        if r.get(k) is not None: r[k] = r[k] * 1.01   # PF-audit artificial estimator change
    return r
""")
b = py(w, AH_RUN); f = py(w, AH_FRESH)
rec("AH-2", "ah_throughput.csv row reuse", "estimator ah_from_bytes changed on disk; METHOD_VERSION unchanged", "row recomputed", {"before": a, "after": b, "fresh": f}, b == f)
rec("AH-3", "ah_throughput.manifest_sha_lookup (shared by ah_throughput, timing_support, capacity_basis, pair_cache, powerfade_equivalence)",
    "none (inspection of the lookup on the current raw_manifest.json)", "returns the recorded sha256 of a canonical file", {"lookup": a["manifestLookup"]}, a["manifestLookup"] is not None,
    {"note": "the lookup reads raw_manifest.json['records'] but the manifest stores its list under 'files'; the fast path is dead and every run reads and hashes all raw files (correct, but the 'recorded sha' shortcut would trust the append-only manifest instead of disk if re-enabled)"})

# ---- REGEN-1..3 regen_cache key (code_hashes) sensitivity
REGEN_KEY = """
import regen_v2_cache as RC
print(json.dumps(RC.code_hashes()))
"""
w = fresh(); k0 = py(w, REGEN_KEY)
append(w, "clock_unwrap.py", "WRAP_BACK_S_PF = 1  # PF-audit comment-level constant (no behaviour change)\n")
w2 = fresh(); py(w2, "print('{}')")
append(w2, "clock_unwrap.py", """
_pf_orig_unwrap = unwrap_clock
def unwrap_clock(t):
    import pandas as _pd
    return _pf_orig_unwrap(t) + _pd.Timedelta(seconds=1)
""")
k2 = py(w2, REGEN_KEY)
rec("REGEN-1", "regen_cache key (tools/regen_v2_cache.code_hashes)", "clock_unwrap.unwrap_clock changed (it shapes every cached raw_cache frame the extractor reads)",
    "key changes", {"closureSrc0": k0["closureSrc"], "closureSrc1": k2["closureSrc"]}, k0 != k2)
w3 = fresh()
s = (w3 / "drive_raw_cache.py").read_text(encoding="utf-8").replace("    slim = df[keep].copy()\n", "    slim = df[keep].copy()\n    slim = slim.iloc[1:]\n", 1); (w3 / "drive_raw_cache.py").write_text(s, encoding="utf-8", newline="\n")
k3 = py(w3, REGEN_KEY)
rec("REGEN-2", "regen_cache key", "drive_raw_cache.add_file body changed (frames the extractor consumes change)", "key changes", {"closureSrc0": k0["closureSrc"], "closureSrc1": k3["closureSrc"]}, k0 != k3)
w4 = fresh()
s = (w4 / "tools" / "regen_v2.py").read_text(encoding="utf-8").replace('"dtMaxS": 5.0', '"dtMaxS": 4.0', 1); (w4 / "tools" / "regen_v2.py").write_text(s, encoding="utf-8", newline="\n")
k4 = py(w4, REGEN_KEY)
rec("REGEN-3", "regen_cache key", "policy constant dtMaxS 5 -> 4 in tools/regen_v2.py", "key changes", {"policyHash0": k0["policyHash"], "policyHash1": k4["policyHash"]}, k0["policyHash"] != k4["policyHash"])

OUT.write_text(json.dumps({"generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S"), "python": sys.version, "template": str(TPL), "tests": results,
                           "nOK": sum(r["verdict"] == "OK" for r in results), "nGAP": sum(r["verdict"] == "GAP" for r in results)}, indent=1, default=str), encoding="utf-8")
print("done", sum(r["verdict"] == "GAP" for r in results), "gaps of", len(results))
