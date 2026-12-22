"""ST stream, known-answer test D: coverage of the day-clustered PERCENTILE bootstrap of a ratio of sums with few day clusters (the support floors used
in the project: regen display >= 5 days, engine-start rate interval >= 7 days, M495 fold ESS 7-22 days, cohort support >= 3 days).
Independent days (phi = 0), heterogeneous day effects; drives per day 1 + Poisson(2). Writes st_sim_fewclusters_results.json."""
import json, os
import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
SEED, REPS, BB = 20261024, 2000, 999
R = 0.30


def one(rng, G, sd_u=0.06, sd_e=0.08):
    m = 1 + rng.poisson(2, G)
    day = np.repeat(np.arange(G), m)
    x = rng.lognormal(1.0, 0.8, len(day))
    y = (R + rng.normal(0, sd_u, G)[day] + rng.normal(0, sd_e, len(day))) * x
    n, k = np.bincount(day, y), np.bincount(day, x)
    idx = rng.integers(0, G, (BB, G))
    r = n[idx].sum(1) / k[idx].sum(1)
    lo, hi = np.percentile(r, [2.5, 97.5])
    Rh = n.sum() / k.sum()
    z = n - Rh * k
    se = np.sqrt(G / (G - 1) * np.sum(z ** 2)) / k.sum()
    t = stats.t.ppf(0.975, G - 1)
    return lo <= R <= hi, Rh - t * se <= R <= Rh + t * se


def main():
    rng = np.random.default_rng(SEED)
    out = {"_meta": {"seed": SEED, "reps": REPS, "bootDraws": BB, "truth": R, "nominal": 0.95}}
    for G in (5, 7, 10, 15, 20, 40, 100):
        rs = np.array([one(rng, G) for _ in range(REPS)])
        p, q = rs[:, 0].mean(), rs[:, 1].mean()
        out[str(G)] = {"percentileCoverage": round(float(p), 4), "linearisedTCoverage": round(float(q), 4), "mcse": round(float(np.sqrt(0.95 * 0.05 / REPS)), 4)}
    json.dump(out, open(os.path.join(HERE, "st_sim_fewclusters_results.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
