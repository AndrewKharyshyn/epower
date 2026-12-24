"""M954 (analyses/M954_spec.md Rev 1): recompute the two thermal fuel-penalty intervals and splice only them.

Usage: python tools/m954_bootstrap_splice.py OLD_compute_summary_arrays.py [--splice]
OLD is the pre-fix module (attribution control): it must reproduce the stored block in all four populations, else STOP."""
import hashlib
import importlib.util
import json
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import compute_summary_arrays as C  # noqa: E402
import regen_seasonal_raw as R  # noqa: E402

LEAVES = (("combustionPenalty", "ci95"), ("combustionPenalty", "resolvedAboveUnity"), ("dutyCycle", "matched2040Ci95"))
CHART = "ThermalFuelPenalty"


def quantile_se(draws, q, n=300):
    rng = np.random.default_rng(1)
    return float(np.std([np.percentile(rng.choice(draws, len(draws), replace=True), q) for _ in range(n)], ddof=1))


def plain(o):
    return json.loads(json.dumps(o, default=float))


def core(block):
    return {k: v for k, v in block.items() if k in ("nColdStartDrives", "nDays", "dateSpan", "tripLevel", "combustionPenalty", "dutyCycle", "idle")}


def main():
    os.chdir(ROOT)
    spec = importlib.util.spec_from_file_location("csa_old", sys.argv[1])
    old_mod = importlib.util.module_from_spec(spec)
    old_mod.__file__ = os.path.join(ROOT, "compute_summary_arrays.py")     # the old copy resolves sibling files from its own path
    spec.loader.exec_module(old_mod)
    path = "summary_arrays.json"
    text = open(path, encoding="utf-8", newline="").read()
    A = json.loads(text)
    stored = {"top": A["thermalFuelPenalty"]}
    stored.update(A["seasonalCharts"]["charts"][CHART]["data"])
    subsets = R.load_subsets()[1]
    result = {"spec": "analyses/M954_spec.md", "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
              "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(), "seed": 42, "nBoot": 4000, "populations": {}}
    new_blocks = {}
    for pop in ("all", "warm", "shoulder", "cold"):
        sub = subsets[pop]
        before = plain(old_mod._thermal_fuel_penalty(sub, raw_loader=R.raw_loader, raw_dir=R.RAW_DIR))
        if core(before) != core(stored[pop]):
            print(json.dumps({"STOP": "attribution control: the old code does not reproduce the stored block", "population": pop}))
            return 1
        diag = {}
        after = plain(C._thermal_fuel_penalty(sub, raw_loader=R.raw_loader, raw_dir=R.RAW_DIR, diag=diag))
        masked = plain(after)
        for a, b in LEAVES:
            masked[a][b] = stored[pop][a][b]
        if core(masked) != core(stored[pop]):
            print(json.dumps({"STOP": "a leaf other than the two intervals and the flag moved", "population": pop}))
            return 1
        new_blocks[pop] = after
        entry = {"nDays": after["nDays"], "nDrives": after["nColdStartDrives"], "droppedDraws": {"combustion": diag["combDropped"], "duty": diag["dutyDropped"]}}
        for name, block, ci_key, point_key, draws in (("combustion", "combustionPenalty", "ci95", "exposureWeightedRatio", diag["combDraws"]),
                                                      ("duty", "dutyCycle", "matched2040Ci95", "matched2040Ratio", diag["dutyDraws"])):
            o, n = stored[pop][block][ci_key], after[block][ci_key]
            entry[name] = {"point": after[block][point_key], "oldCi95": o, "newCi95": n, "oldWidth": round(o[1] - o[0], 3), "newWidth": round(n[1] - n[0], 3),
                           "mcSe": [round(quantile_se(draws, 2.5), 5), round(quantile_se(draws, 97.5), 5)],
                           "includesOne": {"old": o[0] <= 1 <= o[1], "new": n[0] <= 1 <= n[1]}}
        entry["resolvedAboveUnity"] = {"old": stored[pop]["combustionPenalty"]["resolvedAboveUnity"], "new": after["combustionPenalty"]["resolvedAboveUnity"]}
        result["populations"][pop] = entry
        print(pop, json.dumps(entry), flush=True)
    if core(stored["top"]) != core(stored["all"]):
        print(json.dumps({"STOP": "stored top-level block differs from seasonal data.all"}))
        return 1
    with open("analyses/M954_result.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=1)
    if "--splice" in sys.argv:
        for pop, block in list(new_blocks.items()) + [("top", new_blocks["all"])]:
            target = A["thermalFuelPenalty"] if pop == "top" else A["seasonalCharts"]["charts"][CHART]["data"][pop]
            for a, b in LEAVES:
                target[a][b] = block[a][b]
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
        print("spliced")
    return 0


if __name__ == "__main__":
    sys.exit(main())
