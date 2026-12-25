"""M970 (analyses/M970_spec.md): the daily-profile stability index counts each bootstrap day once. Known answers: two separated groups stay at 1; on an unstructured cloud the duplicate-free index is below the former one."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
import numpy as np
from sklearn.cluster import KMeans
import compute_summary_arrays as C


def run(X, k, seed):
    lab = KMeans(n_clusters=k, random_state=42, n_init=10).fit(X).labels_
    r = C._ari_stability(X, lab, k, n_boot=60, seed=seed)
    return float(np.mean(r["distinct"])), float(np.mean(r["withDup"])), float(np.mean(r["oob"]))


gen = np.random.default_rng(1)
two = np.vstack([gen.normal(0, 0.2, (40, 3)), gen.normal(8, 0.2, (40, 3))])
d, w, o = run(two, 2, 42)
assert d > 0.999 and w > 0.999 and o > 0.999, (d, w, o)
rows = [run(np.random.default_rng(s).normal(size=(60, 6)), 4, s) for s in range(4)]
d, w, o = np.mean(rows, axis=0)
assert d < w and o < w, (d, w, o)
print("OK test_m970_ari")
