"""M936 known-answer test: the cold channel-family comparison kernels (cell shares, contrast point estimate, post-stratification, support / not-estimable rules, the pre-registered verdict ladder) on toy data with known answers,
and the payload block (cells partition the cold PE drives, the attribution rules do not fire)."""
import json, os, sys
import numpy as np
import pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import cold_channel_family as C
import language_gate as lg


def frame(rows):
    return pd.DataFrame(rows, columns=["day", "cell", "out_res", "km", "amb", "cad"])


# ---- day arrays and the plain share: 4 days, 10 drives, 3 outside -> 0.3 exactly
rows = [("d1", "B", True, 1.0, 0.0, 0.9), ("d1", "B", False, 3.0, 0.0, 0.9), ("d2", "B", False, 3.0, 0.0, 0.9), ("d2", "B", False, 3.0, 0.0, 0.9), ("d2", "B", True, 3.0, 0.0, 0.9),
        ("d3", "B", False, 3.0, 0.0, 0.9), ("d3", "B", False, 1.0, 0.0, 0.9), ("d4", "B", False, 3.0, 0.0, 0.9), ("d4", "B", True, 3.0, 0.0, 0.9), ("d4", "B", False, 3.0, 0.0, 0.9)]
df = frame(rows)
K, N = C.day_arrays(df, "out_res")
assert K.shape == (4, 1) and K.sum() == 3 and N.sum() == 10
assert abs(C.std_share(K, N, np.ones(1)) - 0.3) < 1e-12

# ---- post-stratified share: strata by trip length (km < 2 -> 0): stratum 0 holds 3 drives, 1 outside (1/3), stratum 1 holds 7 drives, 2 outside (2/7); reference mix (0.5, 0.5) -> 0.5/3 + 0.5*2/7
df["s"] = np.where(df.km < 2, 0, 1)
Ks, Ns = C.day_arrays(df, "out_res", "s")
assert Ks.shape == (4, 2)
hand = 0.5 * (1 / 3) + 0.5 * (2 / 7)
assert abs(C.std_share(Ks, Ns, np.array([0.5, 0.5])) - hand) < 1e-12 or abs(C.std_share(Ks, Ns, np.array([0.5, 0.5])) - (0.5 * (1 / 2) + 0.5 * (2 / 8))) < 1e-12
n0 = int((df.s == 0).sum()); k0 = int(((df.s == 0) & df.out_res).sum()); n1 = int((df.s == 1).sum()); k1 = int(((df.s == 1) & df.out_res).sum())
assert abs(C.std_share(Ks, Ns, np.array([0.5, 0.5])) - (0.5 * k0 / n0 + 0.5 * k1 / n1)) < 1e-12
assert np.isnan(C.std_share(np.zeros((2, 2)), np.array([[1.0, 0.0], [1.0, 0.0]]), np.array([0.5, 0.5])))   # an empty stratum with weight

# ---- contrast: planted difference. cell x share 0.10, cell y share 0.40, 40 days of 10 drives each, exact per-day counts (1 and 4 outside per day): the point estimate is exactly 0.30 and the interval brackets it
kx = np.ones((40, 1)); nx = np.full((40, 1), 10.0); ky = np.full((40, 1), 4.0); ny = np.full((40, 1), 10.0)
r = C.contrast(kx, nx, ky, ny, np.ones(1))
assert abs(r["est"] - 0.30) < 1e-9 and r["ci95"][0] <= 0.30 <= r["ci95"][1] and r["mde"] == round(2.8 * r["se"], 5)
assert r["ci95"] == C.contrast(kx, nx, ky, ny, np.ones(1))["ci95"]                                       # seed 42: deterministic
# a heterogeneous planted structure (days alternate 0 and 2 outside) widens the interval but keeps the point estimate
kx2 = np.tile([[0.0], [2.0]], (20, 1))
r2 = C.contrast(kx2, nx, ky, ny, np.ones(1))
assert abs(r2["est"] - 0.30) < 1e-9 and (r2["ci95"][1] - r2["ci95"][0]) > (r["ci95"][1] - r["ci95"][0])

# ---- sign status
assert C.sign_status({"ci95": [0.01, 0.4]}) == "pos" and C.sign_status({"ci95": [-0.4, -0.01]}) == "neg" and C.sign_status({"ci95": [-0.1, 0.2]}) == "incl0" and C.sign_status({}) is None

# ---- the verdict ladder (spec section 4, Rev 2 R4)
P, Z, Ng = {"ci95": [0.02, 0.4]}, {"ci95": [-0.1, 0.2]}, {"ci95": [-0.4, -0.02]}
rule, s = C.verdict(Z, P, "ci", "ci"); assert rule == "1" and "higher in the later set" in s[0]
rule, s = C.verdict(Z, Ng, "ci", "ci"); assert rule == "1" and "lower in the later set" in s[0]
rule, s = C.verdict(P, Z, "ci", "ci"); assert rule == "2" and "not separable" in s[0] and "higher in the earlier alias-only" in s[0]
rule, s = C.verdict(Ng, P, "ci", "ci"); assert rule == "3" and len(s) == 3
rule, s = C.verdict(Z, Z, "ci", "ci"); assert rule == "4" and "not established" in s[0]
rule, s = C.verdict(P, P, "points", "ci"); assert rule == "5" and "later set" in s[0]                       # only the supported contrast gets a sentence
rule, s = C.verdict(P, P, "ci", "low-cluster"); assert rule == "5" and "earlier alias-only files than in the earlier primary" in s[0]
rule, s = C.verdict(P, P, "low-cluster", "points"); assert rule == "points-only"
for x in s:
    assert lg.scan_text(x) == [], x

# ---- run_contrast: not estimable when a stratum holds fewer than 5 drives in a cell
cold = pd.DataFrame({"day": [f"d{i % 8}" for i in range(40)], "cell": ["B"] * 20 + ["C"] * 20, "out_res": [i % 4 == 0 for i in range(40)], "km": [3.0] * 38 + [1.0, 1.0], "amb": 0.0, "cad": 0.9})
cold["s"] = np.where(cold.km < 2, 0, 1)
ne = C.run_contrast(cold, "B", "C", "s", np.array([0.5, 0.5]))
assert ne["estimable"] is False and "fewer than 5" in ne["reason"]
ok = C.run_contrast(cold, "B", "C")
assert ok["estimable"] and ok["nX"] == 20 and ok["nY"] == 20
dd = C.run_contrast(cold, "B", "C", drop_days=("d0",))
assert dd["nX"] < 20 and dd["nY"] < 20

# ---- the payload block: cells A, B and C partition the cold PE drives; later cells are alias-only; the attribution rules do not fire
A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
b = A["coldChannelFamily"]
p = b["partition"]
assert p["nA"] + p["nB"] + p["nC"] == p["nColdPE"] and b["cells"]["AB"]["n"] == p["nA"] + p["nB"] and b["cells"]["C"]["n"] == p["nC"]
assert [b["contrasts"][k]["x"] + b["contrasts"][k]["y"] for k in ("K1", "K2", "K3")] == ["AB", "BC", "ABC"]
assert b["verdict"]["rule"] in ("1", "2", "3", "4", "5", "points-only") and b["verdict"]["label"].startswith("Exploratory and outcome-informed")
assert "coldChannelFamily" in A["_artifactStamps"]
assert b["contrasts"]["K3"]["support"] and "no verdict sentence" in b["contrasts"]["K3"]["label"]
def strings(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)
    elif isinstance(o, str):
        yield o
for t in strings(b):
    assert not any(h.startswith("M936") for h in [x if isinstance(x, str) else getattr(x, "rid", str(x)) for x in lg.scan_text(t)]), t
print("test_m936_cold_channel_family: OK")
