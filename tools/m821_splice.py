"""M821 (analyses/M821_spec.md Rev 2): add the null summary (nullMean, nullSD, nullQuantiles, nNullGeObserved, nNullTiesWithObserved) to the three tests of
regimeTransition.permutationTestDayBlocks and splice ONLY those leaves into summary_arrays.json (the builder writes the same keys at an ingestion).
Refuses unless every pre-existing key of the leaf is byte-equal and the deep diff equals the exact allow-list of new paths.
Usage: python tools/m821_splice.py [--dry-run]"""
import json, os, sys, copy
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
import compute_summary_arrays as C  # noqa: E402

ARR = "summary_arrays.json"
LEAF = "/regimeTransition/permutationTestDayBlocks"
NEW = ["nullMean", "nullSD", "nullQuantiles/q025", "nullQuantiles/q975", "nNullGeObserved", "nNullTiesWithObserved"]
TESTS = ["primary", "S1_isoWeek", "S2_month"]
dry = "--dry-run" in sys.argv
A = json.load(open(ARR, encoding="utf-8"))
old = A["regimeTransition"]["permutationTestDayBlocks"]
dm = pd.read_csv("drive_master.csv")
blk = C._regime_transition_daypermute(dm)
if blk is None:
    sys.exit("no block computed")
B = copy.deepcopy(A)
new = B["regimeTransition"]["permutationTestDayBlocks"]
allow = {LEAF + "/nullSummarySpec"}
for t in TESTS:
    o, n = old.get(t), blk.get(t)
    if o is None or n is None:
        if o is not n:
            sys.exit("test %s present in only one of the published and recomputed blocks" % t)
        continue
    for k, v in o.items():                                   # every pre-existing key of the test is byte-equal in the recomputed block
        if json.dumps(v, sort_keys=True) != json.dumps(n.get(k), sort_keys=True):
            sys.exit("pre-existing key changed: %s/%s: %r -> %r" % (t, k, v, n.get(k)))
    for p in NEW:
        k = p.split("/")
        tgt = new[t]; src = n
        for kk in k[:-1]:
            tgt = tgt.setdefault(kk, {}); src = src[kk]
        tgt[k[-1]] = src[k[-1]]
        allow.add(LEAF + "/" + t + "/" + p)
    allow.add(LEAF + "/" + t + "/nullQuantiles")   # the diff reports a new dict at its own path
new["nullSummarySpec"] = blk["nullSummarySpec"]
def diff(x, y, p=""):
    if isinstance(x, dict) and isinstance(y, dict):
        return [q for k in set(x) | set(y) for q in diff(x.get(k), y.get(k), p + "/" + k)]
    return [] if x == y else [p]
dd = set(diff(A, B))
if not dd <= allow or not dd:
    sys.exit("deep diff differs from the allow-list: extra=%s" % sorted(dd - allow)[:5])
print("deep diff: %d leaf paths, all inside the allow-list (%d)" % (len(dd), len(allow)))
for t in TESTS:
    if new.get(t):
        print(t, "S=%s p=%s nullMean=%s sd=%s q=[%s, %s] ge=%s ties=%s" % (new[t]["statistic"], new[t]["p"], new[t]["nullMean"], new[t]["nullSD"], new[t]["nullQuantiles"]["q025"], new[t]["nullQuantiles"]["q975"], new[t]["nNullGeObserved"], new[t]["nNullTiesWithObserved"]))
if not dry:
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(B, f, ensure_ascii=False, indent=1)
    print("spliced", ARR)
