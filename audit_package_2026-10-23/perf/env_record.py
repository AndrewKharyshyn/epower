"""PF stream: record the execution environment. Usage: python env_record.py WORK OUT_JSON"""
import ctypes, json, os, platform, subprocess, sys
from importlib import metadata

W = sys.argv[1]; OUT = sys.argv[2]


def ver(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, shell=os.name == "nt").stdout.strip()
    except Exception as e:
        return repr(e)


class MS(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


m = MS(); m.dwLength = ctypes.sizeof(MS)
try:
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); ram = round(m.ullTotalPhys / 2**30, 1)
except Exception:
    ram = None
pk = {}
for p in ("numpy", "pandas", "scipy", "scikit-learn", "statsmodels", "rainflow", "psutil"):
    try:
        pk[p] = metadata.version(p)
    except Exception:
        pk[p] = None
pins = [l.strip() for l in open(os.path.join(W, "requirements.pinned.txt"), encoding="utf-8") if "==" in l and not l.startswith("#")]
res = {"os": platform.platform(), "cpu": platform.processor(), "logicalCpus": os.cpu_count(), "ramGiB": ram,
       "python": sys.version.split()[0], "pinnedPython": "3.11.x (CI: setup-python 3.11; recorded 3.11.15)", "packages": pk, "pins": pins,
       "pinsSatisfied": all(pk.get(p.split("==")[0]) == p.split("==")[1] for p in pins),
       "node": ver(["node", "--version"]), "ciNode": "22", "npm": ver(["npm", "--version"]), "git": ver(["git", "--version"]),
       "jsdom": json.load(open(os.path.join(W, "node_modules", "jsdom", "package.json"), encoding="utf-8")).get("version") if os.path.exists(os.path.join(W, "node_modules", "jsdom", "package.json")) else None,
       "notes": ["psutil not installed: peak memory via Windows GetProcessMemoryInfo (PeakWorkingSetSize)", "shell: Git Bash on Windows; CI runs ubuntu-latest"]}
open(OUT, "w", encoding="utf-8").write(json.dumps(res, indent=1)); print(json.dumps(res))
