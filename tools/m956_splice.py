"""M956 (analyses/M956_spec.md): write the corrected sentences and flags into summary_arrays.json leaf by leaf, from the producers' own functions. No estimate is recomputed. Run once with --splice; without it, prints the changes."""
import json
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import compute_summary_arrays as C  # noqa: E402
import m573_cell_spread_step as M573  # noqa: E402
from derived_literals import gtr_limitations_head  # noqa: E402

OLD_MIXED = " Both metrics' own SECONDARY method (day random-intercept mixed-effects, statsmodels 0.15.0) failed to converge (LinAlgError: Singular matrix) -- disclosed here rather than omitted; cluster-robust OLS is authoritative for both, as already documented in degradationTrends.cellSpread/resistanceVreg themselves."


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield o, k, v, path + "/" + str(k)
            yield from walk(v, path + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield o, i, v, path + "/%d" % i
            yield from walk(v, path + "/%d" % i)


def apply(A, dm):
    changed = []

    def put(obj, key, new, path):
        if obj[key] != new:
            obj[key] = new
            changed.append(path)

    c = A["cellSpreadStep"]
    note = M573.month_fe_note(c["models"])
    if note and note not in c["statement"]:
        put(c, "statement", c["statement"] + note, "/cellSpreadStep/statement")
    for i, text in zip((1, 2), M573.computed_limits(c["models"], c["dependence"], c["matchedContrast"])):
        put(c["limits"], i, text, "/cellSpreadStep/limits/%d" % i)
    d = A["dependenceSensitivity"]
    put(d["limits"], 0, d["limits"][0].replace("about 20 weeks", "%d ISO weeks" % max(v["nWeeks"] for v in d["thesisKpis"].values())), "/dependenceSensitivity/limits/0")
    s = A["serialDependence"]
    i = next(i for i, x in enumerate(s["limits"]) if x.startswith("HAC and block"))
    put(s["limits"], i, s["limits"][i].replace("about 22 effective weeks", "%d ISO week clusters" % s["trendSlopes"]["cellSpread"]["nWeeks"]), "/serialDependence/limits/%d" % i)
    for obj, key, v, path in list(walk(A)):
        if not isinstance(v, str):
            continue
        new = v.replace("hottest-probe figure by the fixed ~9\u00b0C spatial gradient", "hottest-probe figure")
        new = new.replace("bulk-cell temperature, always below the hottest-probe", "bulk-cell temperature, never above the hottest-probe")
        new = new.replace("never leaves ~44-82 % SoC in normal use", "never leaves its observed SoC range in normal use")
        if OLD_MIXED in new:
            new = new.replace(OLD_MIXED, " " + C._mixed_effects_sentence(A["degradationTrends"]) + " Cluster-robust OLS is authoritative for both, as already documented in degradationTrends.cellSpread/resistanceVreg themselves.")
        put(obj, key, new, path)
    l1 = gtr_limitations_head(A, float(dm["distance_km"].sum()), dm["drive_type"].value_counts().to_dict())[0]
    put(A["generatorTractionRecon"]["limitations"], 0, l1, "/generatorTractionRecon/limitations/0")
    fresh, b = C._soc_band_reset(dm), A["socBandReset"]
    for w, n in zip(b["windows"], fresh["windows"]):
        assert {k: w[k] for k in w if k != "elevated"} == {k: n[k] for k in n if k != "elevated"}, ("socBandReset windows moved", w, n)
        put(w, "elevated", n["elevated"], "/socBandReset/windows/%dh" % w["withinH"])
    put(b, "persistenceH", fresh["persistenceH"], "/socBandReset/persistenceH")
    put(b["retracted"], "reason", fresh["retracted"]["reason"], "/socBandReset/retracted/reason")
    return changed


def main():
    path = os.path.join(ROOT, "summary_arrays.json")
    text = open(path, encoding="utf-8").read()
    A = json.loads(text)
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    changed = apply(A, dm)
    print("\n".join(changed))
    if "--splice" in sys.argv and changed:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
        print("spliced", len(changed))


if __name__ == "__main__":
    main()
