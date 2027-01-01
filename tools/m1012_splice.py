"""M1012 (audit 2026-12-31, published figures and text): master-only control build and leaf splice.

  python tools/m1012_splice.py build OUT.json      master-only build (no raw pass) of the affected blocks
  python tools/m1012_splice.py splice A.json B.json [--write]   (A = unchanged code, B = new code)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
BLOCKS = None          # every top-level key of the master-only build; a leaf is written only where the unchanged-code build equals the published value


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def build(out):
    import pandas as pd
    import compute_summary_arrays as csa
    cfg = jload("summary_config.json")
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    pub = jload("summary_arrays.json")
    csa._power_fade = lambda dm, raw_loader: pub["powerFade"]   # an unchanged input of fadeModes / disclosure that needs the raw pass
    a = csa.build_summary_arrays(dm, raw_loader=None, with_raw=False, odometer_km=cfg.get("vehicle", {}).get("odometerKm"),
                                 seasonal_cfg=cfg.get("seasonalAssumptions"), ambient_by_drive=cfg.get("ambientByDrive"),
                                 session_cfg=cfg, prev_arrays=jload("summary_arrays.json"))
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(a, f, default=float)


def diffs(a, b, path=""):
    """Yield (path, old, new) for every differing leaf."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                yield (path + "/" + k, a.get(k, "<absent>"), b.get(k, "<absent>"))
            else:
                yield from diffs(a[k], b[k], path + "/" + k)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from diffs(x, y, "%s/%d" % (path, i))
    elif a != b:
        yield (path, a, b)


def get(o, path):
    for k in path.strip("/").split("/"):
        if isinstance(o, list):
            o = o[int(k)]
        else:
            o = o.get(k, "<absent>")
    return o


def main():
    """splice A.json B.json [--write]: apply to the published payload every leaf the code change altered (B vs A); stop unless the
    unchanged-code build A equals the published value at each of those leaves. Leaves A could not reproduce without the raw pass
    (power trend, pack thermal) are unaffected by the change and are therefore never touched."""
    if sys.argv[1] == "build":
        return build(sys.argv[2])
    a, b = jload(sys.argv[2]), jload(sys.argv[3])
    pub = jload("summary_arrays.json")
    changed, stopped = [], []
    for k in sorted(b):
        if k not in a:
            changed.append(("/" + k, None, b[k]))
            continue
        for path, old, new in diffs(a[k], b[k], "/" + k):
            if path.startswith("/_artifactStamps") or path.endswith("/generatedAt"):     # build clock and config hash of the stamp, not a result: never written
                continue
            (changed if get(pub, path) == old else stopped).append((path, old, new))
    for path, old, new in changed:
        print(path, "|", str(old)[:60], "->", str(new)[:60])
    print("changed:", len(changed), "| stopped:", len(stopped), [x[0] for x in stopped][:8])
    if stopped:
        sys.exit(1)
    if "--write" in sys.argv:
        for path, _, new in changed:
            keys = path.strip("/").split("/")
            o = get(pub, "/".join(keys[:-1])) if len(keys) > 1 else pub
            k = int(keys[-1]) if isinstance(o, list) else keys[-1]
            o[k] = new
        with open("summary_arrays.json", "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(pub, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
