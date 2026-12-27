"""M980 known-answer tests (analyses/M980_spec.md Rev 1).
(1) missing start counts are missing, not 0; an unserved drive stops the build; (2) engineStartsByType skips a drive without rpm; (3) the day bootstrap is wider than a drive bootstrap for repeated
drives, the weighted medians / rank effect equal direct resampling; (4) the word 'raised' / 'lower' needs both cluster choices; (5) midnight wrap; (6) the 130+ run ends at a step above 5 s;
(7) a second without rpm is not a regeneration step; (8) charge without rpm; (9) the payload."""
import json, os, sys
import numpy as np
import pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import compute_summary_arrays as C
import buffer_power_band as B
import engine_start_rate as E
import rpm_unknown_charge as U

RPM = C._BUFIMP_RPM_COL
INV = {}
for k, v in C.RAW_MAP.items():
    INV.setdefault(v, k)
T0 = pd.Timestamp("2026-07-01 10:00:00")


def fr(n, rpm, **ch):
    d = {"time": T0 + pd.to_timedelta(np.arange(n), unit="s"), RPM: np.asarray(rpm, float)}
    d.update({INV[k]: np.asarray(v, float) for k, v in ch.items()})
    return pd.DataFrame(d)


# (1)
one = fr(30, [0] * 10 + [1500] * 20)
none = one.assign(**{RPM: np.nan})
zero = one.assign(**{RPM: 0.0})
single = one.assign(**{RPM: [1500.0] + [np.nan] * 29})
assert C._start_count(one) == 1 and C._start_count(zero) == 0 and C._start_count(none) is None and C._start_count(single) is None and C._start_count(one.drop(columns=[RPM])) is None
assert C._daily_fingerprints_starts_by_file(["a", "b", "c"], {"a": one, "b": none, "c": zero}.get) == {"a": 1, "b": None, "c": 0}
keep = list(C._DRIVE_ERRORS)
C._daily_fingerprints_starts_by_file(["a", "gone"], {"a": one}.get)
assert len(C._DRIVE_ERRORS) == len(keep) + 1 and C._DRIVE_ERRORS[-1][1] == "gone"
try:
    C._raise_drive_errors()
    raise SystemExit("an unserved drive must stop the build")
except C.DriveReadError:
    pass
C._DRIVE_ERRORS[:] = keep
src = open("compute_summary_arrays.py", encoding="utf-8").read()
assert "_gs = g[g['nStarts'].notna()]" in src and "eng_hours = (float((_gs['engine_on_pct']" in src      # starts and hours leave together

# (2) + (7)
speed = [50.0] * 5 + list(np.arange(49.0, 24.0, -1.0))
base = dict(speed=speed, I=[20.0] * 30, V=[350.0] * 30)


def acc(rpm):
    a = C._RawAccum()
    a.add(fr(30, rpm, **base), 10.0, "urban", None, "x.csv")
    return a, sum(z["n"] for z in a.regen_zone.values())


a0, n0 = acc([0.0] * 30)
a1, n1 = acc([np.nan] * 30)
a2, n2 = acc([0.0] * 5 + [np.nan] * 25)            # the 15-row fill (raw rows, then the 1 s grid) covers seconds 5 to 29
a3, n3 = acc([1500.0] * 30)
assert n0 == 25 and n1 == 0 and n2 == 25 and n3 == 0, (n0, n1, n2, n3)
assert a0.starts["urban"] == [0.0] and a1.starts["urban"] == [] and len(a3.starts["urban"]) == 1, (a0.starts, a1.starts, a3.starts)
assert E.has_rpm(one) and E.has_rpm(zero) and not E.has_rpm(none) and not E.has_rpm(single) and not E.has_rpm(one.drop(columns=[RPM]))

# (3)
rng = np.random.default_rng(1)
val, day, grp = [], [], []
for d in range(20):
    m = rng.normal(60 + (1 if d < 10 else 0), 4)
    val += [round(m * 2) / 2] * 10; day += [d] * 10; grp += [d < 10] * 10          # ten identical drives per day
val, day, grp = np.array(val), np.array(day), np.array(grp)
d0, dd, r0, rd = C._two_group_boot(val, day, grp, ~grp)
_, di, _, _ = C._two_group_boot(val, np.arange(len(val)), grp, ~grp)
w = lambda x: np.subtract(*np.nanpercentile(x, [97.5, 2.5]))
assert d0 == np.median(val[grp]) - np.median(val[~grp]) and w(dd) > 1.5 * w(di), (d0, w(dd), w(di))
rows = [np.flatnonzero(day == g) for g in range(20)]
for b, r in list(enumerate(C._cluster_draws(20, 4000)))[:60]:
    ix = np.concatenate([rows[j] for j in r]); x, y = val[ix][grp[ix]], val[ix][~grp[ix]]
    if len(x) and len(y):
        rk = np.mean((x[:, None] > y[None]) + 0.5 * (x[:, None] == y[None])) - 0.5
        assert abs(dd[b] - (np.median(x) - np.median(y))) < 1e-12 and abs(rd[b] - rk) < 1e-12, b
    else:
        assert np.isnan(dd[b])
h, s = np.arange(200.0), np.arange(200.0) + rng.normal(0, 40, 200)
e, bd, nd = C._spearman_boot(h, s, np.arange(200) // 10, B=200)
assert abs(e - pd.Series(h).corr(pd.Series(s), method="spearman")) < 1e-12 and nd == 20
mo = np.where(np.arange(200) < 100, "a", "b")      # two months that differ in level only: the adjusted rho loses the between-month part
e2 = C._spearman_boot(np.r_[rng.permutation(100), rng.permutation(100) + 1000.0], np.r_[rng.permutation(100), rng.permutation(100) + 1000.0], np.arange(200) // 10, mo, B=50)[0]
assert abs(e2) < 0.3, e2

# (4)
V = C._ceiling_verdict
assert V([1, 3], [0.5, 4]) == "raised" and V([-3, -1], [-4, -0.5]) == "lower" and V([1, 3], [-0.5, 4]) == V([1, 3], [-4, -1]) == V([-3, -1], [-4, 0]) == V(None, [1, 2]) == V([0, 2], [1, 2]) == "not resolved"

# (5) a highway drive 23:30 -> 00:20: an urban drive at 01:20 is 1 h later, not 25 h
dm = pd.DataFrame([dict(date="2026-07-01", time_start="23:30:00", time_end="00:20:00", drive_type="highway", soc_max=70.0, soc_min=60.0)]
                  + [dict(date="2026-07-02", time_start="01:%02d:00" % (20 + i), time_end="01:%02d:30" % (20 + i), drive_type="urban", soc_max=60.0 + i % 3, soc_min=55.0) for i in range(12)]
                  + [dict(date="2026-06-%02d" % (1 + i), time_start="10:00:00", time_end="10:20:00", drive_type="urban", soc_max=61.0 + i % 3, soc_min=55.0) for i in range(25)])
dm["file"], dm["ens_outlier_v2"], dm["ens_invalid"] = ["f%d" % i for i in range(len(dm))], False, False
b = C._soc_band_reset(dm)
w6 = b["windows"][0]
assert w6["withinH"] == 6 and w6["n"] == 12 and b["baselineN"] == 25 and b["baselineNIntervals"] == 1 and w6["nDays"] == 1, (w6, b["baselineN"])

# (6)
F = lambda raw: {"raw": np.array(raw, float), "dt": np.clip(raw, 0, 5.0), "speed": np.full(len(raw), 135.0), "rpm": np.full(len(raw), 2000.0), "Id": np.full(len(raw), 5.0)}
assert B.capped_run(F([0, 1, 1, 4, 1])) == 7.0 and B.capped_run(F([0, 1, 1, 6, 1])) == 2.0 and B.capped_run(F([0, 1, 6, 1, 1, 1])) == 3.0
import compute_drive_summary_v6 as D


def master_run(step):
    t = [0, 1, 2]
    for q in (step, 1, 1, 1):
        t.append(t[-1] + q)
    t += [t[-1] + i for i in range(1, 60)]
    v = np.array([140.0] * 7 + [50.0] * 59)
    ts = [(T0 + pd.Timedelta(seconds=x)).strftime("%H:%M:%S.000") for x in t]
    df = pd.DataFrame({"time": ts, "[VCM] Vehicle Speed (km/h)": v, RPM: 2000.0, "[BMS] HV Battery Current (A)": -20.0, "[BMS] HV Battery voltage (V)": 350.0})
    return D._v5_analyze_bytes(df.to_csv(index=False).encode("utf-8"), "x")["highspeed_discharge_longest_run_s_130p"]


assert master_run(4) == 9.0 and master_run(8) == 3.0, (master_run(4), master_run(8))

# (8)
u = U.split_unknown(np.array([1.0, 2.0, 4.0, 8.0]), np.array([np.nan, 0.0, 1500.0, np.nan]), np.array([True, False, False, False]))
assert u == {"off": 11.0, "offBraking": 1.0, "unknown": 9.0, "unknownBraking": 1.0}, u

# (9) payload: the words follow the intervals; the leaf adds up; the former texts are caught
A = json.load(open("summary_arrays.json", encoding="utf-8"))
S = A["socBandReset"]
for w in S["windows"] + S["canonicalClean"]["windows"]:
    assert w["verdict"] == V(w["diffCi95"], w["diffCi95Interval"]) and w["nDays"] and w["nIntervals"], w
assert all(w["elevated"] == (w["verdict"] == "raised") for w in S["windows"]) and "monotonic" not in S["retracted"]["reason"]
r = A["energyPath"]["rpmUnknown"]
assert abs(r["inResidualKwh"] + r["inBrakingKwh"] - r["kwh"]) < 0.002 and r["nDrivesChecked"] == A["energyPath"]["n"] and r["nDays"] <= r["nDrives"]
import language_gate as LG
OLD = ["capped timeline steps are summed across log gaps, so a gap does not break a run", "the hours since highway driving do not predict the later urban ceiling in a steady (monotonic) way", "the ceiling is lower than the baseline (unadjusted p)"]
assert all(any(x.rid.startswith("M980-") and x.hits(t) for x in LG.RULES) for t in OLD)
assert not any("log gaps" in str(x.get("note")) + str((x.get("former") or {}).get("note")) for x in A["records"])
print("OK test_m980_missing_and_clusters")
