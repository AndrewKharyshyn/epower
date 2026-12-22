"""ST stream (audit 2026-10-23): independent statistical helpers. Written from scratch for the audit; does not import project code.
All resampling uses numpy default_rng with an explicit seed. Pure functions."""
import numpy as np
import pandas as pd
from scipy import stats

WORK = r"C:\Users\ANDRII~1\AppData\Local\Temp\claude\C--Users-AndriiKharyshyn-Downloads-X-Trail-Investigation-Repo-xtrail-repo\c79bb726-9a5d-4cd6-a1f9-aaa18adb4ec5\scratchpad\work"


def flag(s):
    return s.astype(str).str.strip().str.lower().eq("true")


def iso_week(dates):
    iso = pd.to_datetime(pd.Series(list(dates))).dt.isocalendar()
    return (iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)).to_numpy()


# ----------------------------------------------------------------------------- ratio of sums
def ratio(num, den):
    return float(np.sum(num) / np.sum(den))


def cluster_sums(num, den, cl):
    g = pd.DataFrame({"n": num, "d": den, "c": cl}).groupby("c")[["n", "d"]].sum()
    return g.index.to_numpy(), g["n"].to_numpy(float), g["d"].to_numpy(float)


def boot_ratio(num, den, cl, B=4000, seed=42, scale=1.0):
    """Percentile bootstrap of scale*sum(num)/sum(den), resampling clusters with replacement."""
    _, n, d = cluster_sums(num, den, cl)
    G = len(n)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    r = scale * n[idx].sum(1) / d[idx].sum(1)
    return [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))], r


def lin_ratio(num, den, cl, scale=1.0):
    """Linearised (delta-method) cluster-robust SE of a ratio of sums; t(G-1) interval."""
    R = ratio(num, den)
    z = pd.Series(np.asarray(num) - R * np.asarray(den)).groupby(np.asarray(cl)).sum().to_numpy()
    G = len(z)
    X = float(np.sum(den))
    se = np.sqrt(G / (G - 1) * np.sum(z ** 2)) / X
    t = stats.t.ppf(0.975, G - 1)
    return {"est": scale * R, "se": scale * se, "ci95": [scale * (R - t * se), scale * (R + t * se)], "G": int(G)}


def hac_ratio(num, den, dates, L=7, scale=1.0):
    """Linearised ratio SE with a Bartlett (Newey-West) kernel over CALENDAR-day distance (days without drives contribute 0)."""
    R = ratio(num, den)
    z = pd.Series(np.asarray(num) - R * np.asarray(den)).groupby(pd.to_datetime(pd.Series(dates)).dt.normalize().to_numpy()).sum()
    axis = pd.date_range(z.index.min(), z.index.max(), freq="D")
    zz = z.reindex(axis).fillna(0.0).to_numpy()
    v = np.sum(zz ** 2)
    for l in range(1, L + 1):
        v += 2 * (1 - l / (L + 1)) * np.sum(zz[l:] * zz[:-l])
    se = np.sqrt(max(v, 0)) / float(np.sum(den))
    return {"est": scale * R, "se": scale * se, "ci95": [scale * (R - 1.96 * se), scale * (R + 1.96 * se)], "L": L}


# ----------------------------------------------------------------------------- linear regression
def ols(X, y):
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    return b, y - X @ b


def cr_se(X, e, cl, k=1):
    """CR1 cluster-robust SE of coefficient k."""
    XtXi = np.linalg.inv(X.T @ X)
    cl = np.asarray(cl)
    u, inv = np.unique(cl, return_inverse=True)
    G = len(u)
    S = np.zeros((G, X.shape[1]))
    np.add.at(S, inv, X * e[:, None])
    n, p = X.shape
    c = G / (G - 1) * (n - 1) / (n - p)
    V = c * XtXi @ (S.T @ S) @ XtXi
    return float(np.sqrt(V[k, k])), int(G)


def hc1_se(X, e, k=1):
    XtXi = np.linalg.inv(X.T @ X)
    n, p = X.shape
    V = n / (n - p) * XtXi @ ((X * e[:, None] ** 2).T @ X) @ XtXi
    return float(np.sqrt(V[k, k]))


def dk_se(X, e, dates, L=7, k=1):
    """Driscoll-Kraay / time-distance HAC: day-summed scores, Bartlett weights over calendar-day distance <= L."""
    XtXi = np.linalg.inv(X.T @ X)
    t = pd.to_datetime(pd.Series(dates)).dt.normalize()
    dn = ((t - t.min()).dt.days).to_numpy()
    u, inv = np.unique(dn, return_inverse=True)
    S = np.zeros((len(u), X.shape[1]))
    np.add.at(S, inv, X * e[:, None])
    M = S.T @ S
    for i in range(len(u)):
        for j in range(i + 1, len(u)):
            dd = u[j] - u[i]
            if dd > L:
                break
            w = 1 - dd / (L + 1)
            M += w * (np.outer(S[i], S[j]) + np.outer(S[j], S[i]))
    V = XtXi @ M @ XtXi
    return float(np.sqrt(V[k, k]))


def pairs_boot(X, y, cl, B=4000, seed=42, k=1):
    cl = np.asarray(cl)
    u, inv = np.unique(cl, return_inverse=True)
    G = len(u)
    A = np.zeros((G, X.shape[1], X.shape[1]))
    c = np.zeros((G, X.shape[1]))
    for g in range(G):
        r = inv == g
        A[g] = X[r].T @ X[r]
        c[g] = X[r].T @ y[r]
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(B):
        w = np.bincount(rng.integers(0, G, G), minlength=G).astype(float)
        M = np.tensordot(w, A, 1)
        v = w @ c
        try:
            out.append(np.linalg.solve(M, v)[k])
        except np.linalg.LinAlgError:
            pass
    out = np.array(out)
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))], out


def wild_cluster_boot(X, y, cl, B=4000, seed=42, k=1):
    """Unrestricted wild cluster bootstrap (Rademacher weights per cluster), percentile-t interval using the CR1 SE."""
    b, e = ols(X, y)
    se0, G = cr_se(X, e, cl, k)
    cl = np.asarray(cl)
    u, inv = np.unique(cl, return_inverse=True)
    rng = np.random.default_rng(seed)
    yhat = X @ b
    ts = []
    for _ in range(B):
        w = rng.choice([-1.0, 1.0], size=len(u))[inv]
        ys = yhat + e * w
        bs, es = ols(X, ys)
        ses, _ = cr_se(X, es, cl, k)
        ts.append((bs[k] - b[k]) / ses)
    ts = np.array(ts)
    q = np.percentile(ts, [2.5, 97.5])
    return [float(b[k] - q[1] * se0), float(b[k] - q[0] * se0)]


def tost(est, se, delta, df=None, alpha=0.05):
    dist = stats.norm if df is None else stats.t(df)
    p_lo = 1 - dist.cdf((est + delta) / se)
    p_hi = dist.cdf((est - delta) / se)
    crit = dist.ppf(1 - alpha)
    ci = [est - crit * se, est + crit * se]
    return {"pTOST": float(max(p_lo, p_hi)), "ci90": ci, "equivalent": bool(ci[0] > -delta and ci[1] < delta),
            "ci90EntirelyAboveBound": bool(ci[0] > delta), "ci90EntirelyBelowMinusBound": bool(ci[1] < -delta)}
