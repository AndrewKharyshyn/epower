"""M961 (analyses/M961_spec.md item 1): the one payload leaf that moves when highway-to-urban gaps are taken in UTC (one gap spans the 2026-10-25 clock change): socBandReset.pHoursVsCeiling.
Recomputes the block, asserts that nothing else in it differs, and writes that leaf."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    sys.path.insert(0, ROOT)
    os.chdir(ROOT)
    import pandas as pd
    import compute_summary_arrays as C
    new = C._soc_band_reset(pd.read_csv("drive_master.csv", encoding="utf-8"))
    path = os.path.join(ROOT, "summary_arrays.json")
    text = open(path, encoding="utf-8").read()
    A = json.loads(text)
    old = A["socBandReset"]
    new = json.loads(json.dumps(new))
    moved = [k for k in set(old) | set(new) if old.get(k) != new.get(k)]
    assert moved in ([], ["pHoursVsCeiling"]), moved
    old["pHoursVsCeiling"] = new["pHoursVsCeiling"]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
    print("moved", moved, new["pHoursVsCeiling"])


if __name__ == "__main__":
    main()
