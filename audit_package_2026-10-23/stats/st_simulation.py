"""ST stream: synthetic known-answer tests.
  A  coverage of the day-clustered percentile bootstrap (and alternatives) for a ratio of sums when day effects follow AR(1) over CALENDAR days
  B  coverage of trend-slope intervals (CR1 t(G-1), day-pairs bootstrap, ISO-week CR1, Driscoll-Kraay L7) under AR(1) day effects, and TOST size at the bound
  C  paired cohort contrast with shared dates: joint vs independent day bootstrap coverage
Geometry mimics the corpus (156-day calendar span; ~75 % of days observed; drives per observed day ~5 for rates, ~2.8 for the trend designs).
Usage: python st_simulation.py [--reps N]  -> st_simulation_results.json"""
import json, os, sys, time
import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
REPS = int(sys.argv[sys.argv.index("--reps") + 1]) if "--reps" in sys.argv else 1000
BB = 999
SEED = 20261023
D = 156
PHIS = (0.0, 0.3, 0.6, 0.9)


def ar1(rng, n, phi, sd):
    u = np.empty(n)
    u[0] = rng.normal(0, sd)
    s = sd * np.sqrt(1 - phi ** 2)
    for t in range(1, n):
        u[t] = phi * u[t - 1] + rng.normal(0, s)
    return u


def geometry(rng, p_obs=0.75, lam=4.0):
    obs = np.where(rng.random(D) < p_obs)[0]
    nper = 1 + rng.poisson(lam, len(obs))
    day = np.repeat(obs, nper)
    return obs, day


def week_of(day):
    return day // 7


def cover(ci, truth):
    return ci[0] <= truth <= ci[1]


def mcse(p, n):
    return float(np.sqrt(p * (1 - p) / n))


# ------------------------------------------------------------------ A
def sim_A(rng, phi, R=0.30, sd_u=0.06, sd_e=0.08):
    obs, day = geometry(rng)
    u = ar1(rng, D, phi, sd_u)
    x = rng.lognormal(1.0, 0.8, len(day))
    y = (R + u[day] + rng.normal(0, sd_e, len(day))) * x
    res = {}
    # cluster sums
    def boot(cl):
        uq, inv = np.unique(cl, return_inverse=True)
        n = np.bincount(inv, y); k = np.bincount(inv, x)
        G = len(uq)
        idx = rng.integers(0, G, (BB, G))
        r = n[idx].sum(1) / k[idx].sum(1)
        return np.percentile(r, [2.5, 97.5])
    res["dayPercentile"] = cover(boot(day), R)
    res["drivePercentile"] = cover(boot(np.arange(len(day))), R)
    res["weekPercentile"] = cover(boot(week_of(day)), R)
    Rh = y.sum() / x.sum()
    z = np.bincount(day, y - Rh * x, minlength=D)
    G = len(obs)
    se = np.sqrt(G / (G - 1) * np.sum(z[obs] ** 2)) / x.sum()
    t = stats.t.ppf(0.975, G - 1)
    res["dayLinearisedT"] = cover([Rh - t * se, Rh + t * se], R)
    v = np.sum(z ** 2) + sum(2 * (1 - l / 8) * np.sum(z[l:] * z[:-l]) for l in range(1, 8))
    se7 = np.sqrt(v) / x.sum()
    res["hacL7"] = cover([Rh - 1.96 * se7, Rh + 1.96 * se7], R)
    return res


# ------------------------------------------------------------------ B
def fit_slope(t, y, day):
    X = np.column_stack([np.ones_like(t), t])
    XtXi = np.linalg.inv(X.T @ X)
    b = XtXi @ X.T @ y
    e = y - X @ b
    return X, XtXi, b, e


def cr1(X, XtXi, e, cl):
    uq, inv = np.unique(cl, return_inverse=True)
    G = len(uq)
    S = np.zeros((G, 2))
    np.add.at(S, inv, X * e[:, None])
    n = len(e)
    V = G / (G - 1) * (n - 1) / (n - 2) * XtXi @ (S.T @ S) @ XtXi
    return np.sqrt(V[1, 1]), G


def dk(X, XtXi, e, day, L=7):
    S = np.zeros((D, 2))
    np.add.at(S, day, X * e[:, None])
    M = S.T @ S
    for l in range(1, L + 1):
        w = 1 - l / (L + 1)
        C = S[l:].T @ S[:-l]
        M += w * (C + C.T)
    V = XtXi @ M @ XtXi
    return np.sqrt(V[1, 1])


def pairs_boot(t, y, day, rng):
    uq, inv = np.unique(day, return_inverse=True)
    G = len(uq)
    s1 = np.bincount(inv, minlength=G); st = np.bincount(inv, t); stt = np.bincount(inv, t * t)
    sy = np.bincount(inv, y); sty = np.bincount(inv, t * y)
    W = np.stack([np.bincount(rng.integers(0, G, G), minlength=G) for _ in range(BB)]).astype(float)
    n, T, TT, Y, TY = W @ s1, W @ st, W @ stt, W @ sy, W @ sty
    den = n * TT - T * T
    ok = den > 1e-9
    bs = (n[ok] * TY[ok] - T[ok] * Y[ok]) / den[ok]
    return np.percentile(bs, [2.5, 97.5])


def sim_B(rng, phi, beta, sd_u=1.0, sd_e=1.5, delta=None, lam=1.8):
    obs, day = geometry(rng, 0.63, lam)        # ~98 observed days, ~2.8 drives/day (powerFade-like)
    u = ar1(rng, D, phi, sd_u)
    t = day / 30.44
    y = beta * t + u[day] + rng.normal(0, sd_e, len(day))
    X, XtXi, b, e = fit_slope(t, y, day)
    se_d, G = cr1(X, XtXi, e, day)
    se_w, Gw = cr1(X, XtXi, e, week_of(day))
    se_k = dk(X, XtXi, e, day, 7)
    tG, tW = stats.t.ppf(0.975, G - 1), stats.t.ppf(0.975, Gw - 1)
    pb = pairs_boot(t, y, day, rng)
    r = {"CR1_day_t": cover([b[1] - tG * se_d, b[1] + tG * se_d], beta),
         "CR1_week_t": cover([b[1] - tW * se_w, b[1] + tW * se_w], beta),
         "DK_L7_normal": cover([b[1] - 1.96 * se_k, b[1] + 1.96 * se_k], beta),
         "dayPairsBootstrap": cover(pb, beta), "se_day": se_d, "est": b[1]}
    if delta is not None:
        c = stats.t.ppf(0.95, G - 1)
        r["tostEquiv_CR1day"] = bool(b[1] - c * se_d > -delta and b[1] + c * se_d < delta)
        cw = stats.t.ppf(0.95, Gw - 1)
        r["tostEquiv_CR1week"] = bool(b[1] - cw * se_w > -delta and b[1] + cw * se_w < delta)
        r["tostEquiv_DK7"] = bool(b[1] - 1.645 * se_k > -delta and b[1] + 1.645 * se_k < delta)
    return r


# ------------------------------------------------------------------ C
def sim_C(rng, phi, sd_u=0.06, sd_e=0.08, shared_share=0.25):
    obs = np.where(rng.random(D) < 0.7)[0]
    kind = rng.choice([0, 1, 2], size=len(obs), p=[(1 - shared_share) * 0.65, (1 - shared_share) * 0.35, shared_share])  # a-only, b-only, shared
    u = ar1(rng, D, phi, sd_u)
    Ra, Rb = 0.30, 0.28
    rows = []
    for dd, kk in zip(obs, kind):
        for coh, R in ((0, Ra), (1, Rb)):
            if kk == 2 or kk == coh:
                n = 1 + rng.poisson(2)
                x = rng.lognormal(1.0, 0.8, n)
                y = (R + u[dd] + rng.normal(0, sd_e, n)) * x
                rows.append((dd, coh, y.sum(), x.sum()))
    df = pd.DataFrame(rows, columns=["d", "c", "y", "x"])
    a = df[df.c == 0].set_index("d")[["y", "x"]]; b = df[df.c == 1].set_index("d")[["y", "x"]]
    U = a.index.union(b.index)
    A, Bt = a.reindex(U).fillna(0).to_numpy(), b.reindex(U).fillna(0).to_numpy()
    G = len(U)
    idx = rng.integers(0, G, (BB, G))
    j = Bt[idx, 0].sum(1) / Bt[idx, 1].sum(1) - A[idx, 0].sum(1) / A[idx, 1].sum(1)
    ia = np.where(A[:, 1] > 0)[0]; ib = np.where(Bt[:, 1] > 0)[0]
    xa = rng.integers(0, len(ia), (BB, len(ia))); xb = rng.integers(0, len(ib), (BB, len(ib)))
    i = Bt[ib][xb, 0].sum(1) / Bt[ib][xb, 1].sum(1) - A[ia][xa, 0].sum(1) / A[ia][xa, 1].sum(1)
    truth = Rb - Ra
    cj, ci = np.percentile(j, [2.5, 97.5]), np.percentile(i, [2.5, 97.5])
    return {"joint": cover(cj, truth), "independent": cover(ci, truth), "widthRatioIndOverJoint": (ci[1] - ci[0]) / (cj[1] - cj[0])}


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    out = {"_meta": {"seed": SEED, "reps": REPS, "bootDraws": BB, "calendarDays": D, "phis": PHIS,
                     "note": "AR(1) is on the CALENDAR-day axis (unobserved days still evolve the process); nominal coverage 0.95; mcse = sqrt(p(1-p)/reps)"}}
    A = {}
    for phi in PHIS:
        rs = [sim_A(rng, phi) for _ in range(REPS)]
        A[str(phi)] = {k: {"coverage": round(float(np.mean([r[k] for r in rs])), 4), "mcse": round(mcse(np.mean([r[k] for r in rs]), REPS), 4)} for k in rs[0]}
    out["A_ratioCoverage"] = A
    Bc = {}
    for phi in PHIS:
        rs = [sim_B(rng, phi, 0.2) for _ in range(REPS)]
        Bc[str(phi)] = {k: {"coverage": round(float(np.mean([r[k] for r in rs])), 4), "mcse": round(mcse(np.mean([r[k] for r in rs]), REPS), 4)}
                        for k in ("CR1_day_t", "CR1_week_t", "DK_L7_normal", "dayPairsBootstrap")}
        Bc[str(phi)]["meanSE_CR1day"] = round(float(np.mean([r["se_day"] for r in rs])), 4)
        Bc[str(phi)]["empiricalSD_slope"] = round(float(np.std([r["est"] for r in rs])), 4)
    out["B_slopeCoverage"] = Bc
    # TOST size: true slope on the bound. Bound chosen ~3x the phi=0 SE so the test has non-trivial size.
    se0 = Bc["0.0"]["empiricalSD_slope"]
    delta = round(3 * se0, 4)
    T = {"delta": delta, "basis": "3 x empirical SD of the slope at phi = 0"}
    for phi in PHIS:
        rs = [sim_B(rng, phi, delta, delta=delta) for _ in range(REPS)]
        T[str(phi)] = {"sizeAtBound": {k: round(float(np.mean([r[k] for r in rs])), 4) for k in ("tostEquiv_CR1day", "tostEquiv_CR1week", "tostEquiv_DK7")},
                       "mcseAt5pct": round(mcse(0.05, REPS), 4)}
        rs0 = [sim_B(rng, phi, 0.0, delta=delta) for _ in range(REPS // 2)]
        T[str(phi)]["powerAtZero"] = {k: round(float(np.mean([r[k] for r in rs0])), 4) for k in ("tostEquiv_CR1day", "tostEquiv_CR1week", "tostEquiv_DK7")}
    out["B_tostSize"] = T
    Cc = {}
    for phi in PHIS:
        rs = [sim_C(rng, phi) for _ in range(REPS)]
        Cc[str(phi)] = {"jointCoverage": round(float(np.mean([r["joint"] for r in rs])), 4), "independentCoverage": round(float(np.mean([r["independent"] for r in rs])), 4),
                        "medianWidthRatioIndependentOverJoint": round(float(np.median([r["widthRatioIndOverJoint"] for r in rs])), 3), "mcse": round(mcse(0.95, REPS), 4)}
    out["C_sharedDateContrast"] = Cc
    out["_meta"]["elapsedS"] = round(time.time() - t0, 1)
    json.dump(out, open(os.path.join(HERE, "st_simulation_results.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
