"""M813 (analyses/M813_spec.md Rev 2): compute regimeTransition.permutationTestDayBlocks with the builder function and splice ONLY that leaf into summary_arrays.json.

The builder (compute_summary_arrays.py, after the hardening block) writes the same leaf at an ingestion; this script applies the current value without running the pipeline.
Refuses unless (1) the within-day plus across-day pairs equal regimeTransition.nTransitions (same chain as the published matrix) and (2) the deep diff lies inside the new leaf.
Usage: python tools/m813_splice.py [--dry-run]"""
import json, os, sys, copy
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
import compute_summary_arrays as C  # noqa: E402

ARR = "summary_arrays.json"
dry = "--dry-run" in sys.argv
A = json.load(open(ARR, encoding="utf-8"))
RT = A["regimeTransition"]
dm = pd.read_csv("drive_master.csv")
blk = C._regime_transition_daypermute(dm)
if blk is None:
    sys.exit("no block computed")
d = blk["descriptive"]
if d["nWithinDayPairs"] + d["nAcrossDayPairs"] != RT["nTransitions"]:
    sys.exit("chain mismatch: %s + %s != nTransitions %s" % (d["nWithinDayPairs"], d["nAcrossDayPairs"], RT["nTransitions"]))
rp, rw = RT.get("persistence") or {}, RT.get("permutationTest") or {}
blk["otherTests"] = {"globalShuffle": {"p": rp.get("permutationP"), "nullPreserves": "the regime marginal only (all drive types of all runs shuffled globally); not day-blocked"},
                     "withinDay": {"p": rw.get("permutationP"), "nullPreserves": "each calendar day composition and the day order (labels shuffled within a day); tests within-day order only"}}
B = copy.deepcopy(A); B["regimeTransition"]["permutationTestDayBlocks"] = blk
def diff(x, y, p=""):
    if isinstance(x, dict) and isinstance(y, dict):
        return [q for k in set(x) | set(y) for q in diff(x.get(k), y.get(k), p + "/" + k)]
    return [] if x == y else [p]
dd = diff(A, B)
if not dd or any(not (q == "/regimeTransition/permutationTestDayBlocks" or q.startswith("/regimeTransition/permutationTestDayBlocks/")) for q in dd):
    sys.exit("deep diff lies outside the new leaf: " + str(dd[:5]))
print("deep diff: only inside /regimeTransition/permutationTestDayBlocks (%d leaf paths); chain check: %d + %d = %d" % (len(dd), d["nWithinDayPairs"], d["nAcrossDayPairs"], RT["nTransitions"]))
if not dry:
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(B, f, ensure_ascii=False, indent=1)
    print("spliced", ARR)
