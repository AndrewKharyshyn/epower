#!/usr/bin/env python3
"""M990 (spec analyses/M990_spec.md): arrays-only rebuild for the per-drive mass, additive splice.

build --mode class|drive --out FILE : run build_summary_arrays on the current corpus with the former class masses (control) or the per-drive estimate; write the result outside the repository.
splice CLASS DRIVE                  : the mass-dependent leaves are those that differ between the two builds. G1: the class build equals the published payload on every such leaf (else STOP);
                                      those leaves of summary_arrays.json are set to the per-drive values, nothing else. Record: analyses/M990_splice.json."""
import copy, hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
ARR = os.path.join(ROOT, "summary_arrays.json")


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def build(mode, out):
    if mode == "class":
        os.environ["XT_MASS_MODE"] = "class"
    else:
        os.environ.pop("XT_MASS_MODE", None)
    os.chdir(ROOT)
    import pandas as pd
    import compute_summary_arrays as csa
    import drive_raw_cache as drc
    import core_subcheckpoint as CSC
    stage = os.path.join(ROOT, "raw_only")
    dm = pd.read_csv("drive_" + "master.csv", low_memory=False)
    cfg, prev = load("summary_config.json"), load(ARR)

    def loader(fn):
        with open(os.path.join(stage, fn), "rb") as f:
            return f.read()
    a = csa.build_summary_arrays(dm, loader, with_raw=True, odometer_km=cfg.get("vehicle", {}).get("odometerKm"), seasonal_cfg=cfg.get("seasonalAssumptions"),
                                 ambient_by_drive=cfg.get("ambientByDrive"), frame_loader=drc.make_frame_loader(raw_dir=stage), session_cfg=cfg, raw_dir=stage,
                                 recompute_m119v2=False, prev_arrays=prev, recompute_energy_mc=True)
    a = CSC.canonical(a)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(a, f, ensure_ascii=False, default=float)
    with open(out + ".mass.json", "w", encoding="utf-8") as f:
        json.dump(csa._MASS_DEBUG, f)
    print("built", mode, out)


def diff(a, b, path=()):
    """Paths (tuples) at which two payloads differ; a length or type change is reported at the container."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                yield path + (k,)
            else:
                yield from diff(a[k], b[k], path + (k,))
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from diff(x, y, path + (i,))
    elif a != b or type(a) is bool and type(b) is not bool:
        yield path


def get(o, path):
    for k in path:
        o = o[k]
    return o


def splice(class_file, drive_file):
    cur, cb, db = load(ARR), load(class_file), load(drive_file)
    paths = [p for p in diff(cb, db) if "generatedAt" not in str(p[-1]) and "computedAt" not in str(p[-1])]
    bad, todo = [], []
    for p in paths:
        try:
            if get(cur, p) != get(cb, p):
                bad.append("/".join(map(str, p)))
                continue
            todo.append((p, get(cur, p), get(db, p)))
        except (KeyError, IndexError, TypeError):
            bad.append("/".join(map(str, p)) + " (absent)")
    rec = {"milestone": "M990", "spec": "analyses/M990_spec.md", "massDependentLeaves": len(paths), "g1Failures": bad[:50], "g1FailureCount": len(bad),
           "keys": sorted({str(p[0]) for p in paths}), "descentHeldMask": load(drive_file + ".mass.json").get("descentHeldMask"),
           "leaves": [{"path": "/".join(map(str, p)), "before": a, "after": b} for p, a, b in todo]}
    with open(os.path.join(ROOT, "analyses", "M990_splice.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(rec, f, indent=1, ensure_ascii=False)
    if bad:
        print("STOP G1: %d leaves of the class build differ from the published payload: %s" % (len(bad), bad[:12]))
        return 3
    for p, _, new in todo:
        get(cur, p[:-1])[p[-1]] = copy.deepcopy(new)
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(cur, ensure_ascii=False, indent=1))
    print("spliced %d leaves in keys %s" % (len(todo), rec["keys"]))
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(sys.argv[sys.argv.index("--mode") + 1], sys.argv[sys.argv.index("--out") + 1])
    else:
        sys.exit(splice(sys.argv[2], sys.argv[3]))
