"""Shared helpers (independent code) for the exposure-scenario study 2026-11-16."""
import os, re, json
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SCR = os.environ.get("XT_EXPO_SCRATCH", HERE)
OUT = os.path.join(HERE, "results")
FIG = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True); os.makedirs(FIG, exist_ok=True)

CAP_AH_RATED = 5.0      # Nissan Article-10 rated capacity, documentary, verified:false
CAP_KWH_LEGACY = 2.1    # legacy reference, verified:false
RGAS = 8.314462618
SEED = 42
NBOOT = 4000
TBINS = [-np.inf, 0, 5, 10, 15, 20, 25, 30, 35, 40, 45, np.inf]
TLAB = ['<0', '0-5', '5-10', '10-15', '15-20', '20-25', '25-30', '30-35', '35-40', '40-45', '>=45']
SOCBINS = [0, 45, 50, 55, 60, 65, 70, 75, 101]
SOCLAB = ['<45', '45-50', '50-55', '55-60', '60-65', '65-70', '70-75', '>=75']


def load_grid():
    g = pd.read_pickle(os.path.join(SCR, 'grid1hz.pkl'))
    g['key'] = g['key'].astype(str)
    for c in ['T1', 'T2', 'T3', 'T4']:
        g[c] = g[c].where(g[c] <= 70)      # 107 C sentinel values of the logger are dropped
    tp = g[['T1', 'T2', 'T3', 'T4']]
    g['Tm'] = tp.mean(axis=1, skipna=True).where(tp.notna().sum(axis=1) >= 2)
    g['Tmin'] = tp.min(axis=1); g['Tmax'] = tp.max(axis=1)
    return g


def key_to_date(key):
    return pd.Timestamp(f"{key[:4]}-{key[4:6]}-{key[6:8]}")


def arrh(Tc, Ea_kj=50.0, Tref=25.0):
    """Arrhenius acceleration factor relative to Tref (dimensionless). ASSUMPTION: Ea range 40-60 kJ/mol."""
    T = np.asarray(Tc, dtype=float) + 273.15
    return np.exp(Ea_kj * 1000.0 / RGAS * (1.0 / (Tref + 273.15) - 1.0 / T))


def boot_weights(n_days, nboot=NBOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    return rng.multinomial(n_days, np.ones(n_days) / n_days, size=nboot).astype(float)


def day_boot_ratio(df, num, den, day='day', scale=1.0, nboot=NBOOT, seed=SEED):
    """Ratio of sums with a day-clustered percentile bootstrap. df rows = drives (or any unit) with a day column."""
    d = df[[day, num, den]].dropna()
    a = d.groupby(day)[[num, den]].sum()
    if len(a) == 0 or a[den].sum() == 0:
        return {'est': None, 'lo': None, 'hi': None, 'nDays': int(len(a)), 'n': int(len(d))}
    W = boot_weights(len(a), nboot, seed)
    r = (W @ a[num].values) / (W @ a[den].values)
    est = a[num].sum() / a[den].sum()
    lo, hi = np.nanpercentile(r, [2.5, 97.5])
    return {'est': float(est * scale), 'lo': float(lo * scale), 'hi': float(hi * scale), 'nDays': int(len(a)), 'n': int(len(d))}


def day_boot_stat(df, col, stat='median', day='day', nboot=NBOOT, seed=SEED):
    """Pooled statistic over units with whole days resampled."""
    d = df[[day, col]].dropna()
    days = d[day].unique()
    groups = [d.loc[d[day] == x, col].values for x in days]
    f = np.median if stat == 'median' else np.mean
    rng = np.random.default_rng(seed)
    n = len(days); out = np.empty(nboot)
    for b in range(nboot):
        idx = rng.integers(0, n, n)
        out[b] = f(np.concatenate([groups[i] for i in idx]))
    lo, hi = np.percentile(out, [2.5, 97.5])
    return {'est': float(f(d[col].values)), 'lo': float(lo), 'hi': float(hi), 'nDays': int(n), 'n': int(len(d))}


def day_boot_sum_per_day(df, col, day='day', nboot=NBOOT, seed=SEED):
    a = df.groupby(day)[col].sum()
    W = boot_weights(len(a), nboot, seed)
    r = (W @ a.values) / len(a)
    lo, hi = np.percentile(r, [2.5, 97.5])
    return {'est': float(a.mean()), 'lo': float(lo), 'hi': float(hi), 'nDays': int(len(a))}


def jdump(obj, name):
    def conv(o):
        if isinstance(o, (np.floating,)):
            return None if not np.isfinite(o) else float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, (pd.Timestamp,)):
            return str(o)
        return str(o)
    p = os.path.join(OUT, name)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, indent=1, default=conv)
    return p


def r(x, n=3):
    try:
        return None if x is None or not np.isfinite(x) else round(float(x), n)
    except Exception:
        return x
