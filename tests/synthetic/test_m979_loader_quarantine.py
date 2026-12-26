"""M979 known-answer tests (analyses/M979_spec.md): the frame loader and three standalone readers apply the shared plausible-range table (sample_bounds.py) sample by sample.
(1) the raw-header map equals the builder's column map for every bounded channel except SoC; (2) quarantine_frame: only rejected cells become missing, the input is untouched, a clean
frame is returned as is; (3) guard: no frame served by the loader holds a sample the table rejects; (4) 1049.9 A in a 1 s grid; (5) fill order: a rejected sample between valid ones is
bridged by the last valid value (T1-T4, V, intake -100) in _RawAccum.add; (6) the standalone readers; (7) the quarantine key follows the bounds table and is part of the result-cache keys."""
import io, os, sys, tempfile
import numpy as np
import pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import sample_bounds as SB
import drive_raw_cache as drc
import compute_drive_summary_v6 as v6
import compute_summary_arrays as C

RAW = {v: k for k, v in drc.QUARANTINE_COLS.items()}

# (1) the map
assert drc.QUARANTINE_COLS == {k: v for k, v in v6.COL_MAP.items() if SB.has_bound(v) and v != "soc"}
assert C.RAW_MAP[RAW["T_eng_coolant"]] == "T_coolant" and v6.COL_MAP["[VCM] HV Coolant Temperature (\u2103)"] == "T_coolant"      # one short name, two channels: the map is keyed on raw headers

# (2) + (3) every channel: one value below, one above, every code, the bounds themselves
n = 40
def frame():
    d = {"time": ["10:00:%02d.000" % i for i in range(n)]}
    for ch, col in RAW.items():
        b = SB.BOUNDS[ch]
        v = np.full(n, (b["lo"] + b["hi"]) / 2.0)
        v[3], v[4], v[5], v[6] = b["lo"], b["hi"], b["lo"] - 1.0, b["hi"] + 1.0
        for j, code in enumerate(b["codes"]):
            v[8 + j] = code
        d[col] = v
    return pd.DataFrame(d)
f = frame(); keep = f.copy(deep=True)
q = drc.quarantine_frame(f)
pd.testing.assert_frame_equal(f, keep)
for ch, col in RAW.items():
    m = SB.quarantine_mask(ch, keep[col].to_numpy(float))
    assert m.sum() == 2 + len(SB.BOUNDS[ch]["codes"]) and (q[col].isna().to_numpy() == m).all() and (q[col].to_numpy()[~m] == keep[col].to_numpy()[~m]).all(), ch
assert drc.quarantine_frame(q) is q and drc.quarantine_frame(None) is None                       # nothing left to flag: the same object
s = pd.DataFrame({RAW["I"]: ["10", "x", "1049.9"]})                                               # text cells: unparseable is missing, as for every consumer
assert drc.quarantine_frame(s)[RAW["I"]].tolist()[0] == 10.0 and drc.quarantine_frame(s)[RAW["I"]].isna().tolist() == [False, True, True]
with tempfile.TemporaryDirectory() as td:
    buf = keep.to_csv(index=False).encode("utf-8")
    drc.add_file("20260101_100000.csv", buf, cache_dir=td)
    fr = drc.make_frame_loader(cache_dir=td)("20260101_100000.csv")
    assert len(fr) == n
    served = [c for c in drc.QUARANTINE_COLS if c in fr.columns]
    assert len(served) >= 18, served
    for col in served:
        assert not SB.quarantine_mask(drc.QUARANTINE_COLS[col], pd.to_numeric(fr[col], errors="coerce").to_numpy(float)).any(), col

# (4) 1049.9 A in a 1 s grid: 4 samples per second, one of them out of range
t = pd.date_range("2026-01-01 10:00:00", periods=40, freq="250ms")
i = np.full(40, 10.0); i[17] = 1049.9
g0 = pd.Series(i, index=t).resample("1s").mean()
g1 = drc.quarantine_frame(pd.DataFrame({RAW["I"]: i}, index=t))[RAW["I"]].resample("1s").mean()
assert abs(g0.iloc[4] - 269.975) < 1e-9 and (g1 == 10.0).all()

# (5) fill order in _RawAccum.add: 90 rows, a value every 5th row, one of them out of range
def accum(df):
    a = C._RawAccum(); a.add(df.copy(), 5.0, "urban", "x", "20260101_100000.csv"); return a
rows = 90
idx = np.arange(0, rows, 5)
def sparse(v, bad=None, at=40):
    x = np.full(rows, np.nan); x[idx] = v
    if bad is not None:
        x[at] = bad
    return x
base = {"time": pd.date_range("2026-01-01 10:00:00", periods=rows, freq="1s"), RAW["speed"]: np.full(rows, 50.0), RAW["I"]: np.full(rows, -20.0), RAW["V"]: np.full(rows, 350.0), RAW["eng_rpm"]: np.zeros(rows)}
for k, v in zip(("T1", "T2", "T3", "T4"), (30.0, 28.0, 27.0, 27.0)):
    base[RAW[k]] = sparse(v)
base[RAW["T_intake"]] = sparse(20.0)
def nrows(df):
    a = accum(df); return int(sum(len(x) for x in a.eol_s1d)), int(sum(len(x) for x in a.eol_intkd)), float(sum(a.cy_ah)), float(sum(a.cy_km)), a
clean = nrows(pd.DataFrame(base))
assert clean[0] == rows and clean[1] == rows
for ch, bad in (("T1", 107.0), ("T2", 107.0), ("T3", 107.0), ("T4", 107.0)):
    d = pd.DataFrame({**base, RAW[ch]: sparse({"T1": 30.0, "T2": 28.0}.get(ch, 27.0), bad)})
    old, new = nrows(d), nrows(drc.quarantine_frame(d))
    assert old[0] == rows - 5 and new[0] == rows, (ch, old[0], new[0])                               # before: the bad value fills 4 empty rows, all 5 are dropped; now the last valid value is carried
    assert np.allclose(np.concatenate(new[4].eol_s1d), np.concatenate(clean[4].eol_s1d))
d = pd.DataFrame({**base, RAW["T_intake"]: sparse(20.0, -100.0)})
assert nrows(d)[1] == rows - 5 and nrows(drc.quarantine_frame(d))[1] == rows
d = pd.DataFrame({**base, RAW["V"]: sparse(350.0, 529.96)})
old, new = nrows(d), nrows(drc.quarantine_frame(d))
assert abs(new[2] - clean[2]) < 1e-9 and new[3] >= old[3]                                           # pack voltage: same Ah as the clean drive
d = pd.DataFrame({**base, RAW["I"]: sparse(-20.0, 1049.9)})
old, new = nrows(d), nrows(drc.quarantine_frame(d))
assert old[2] > new[2] + 1.0 and abs(new[2] - clean[2]) < 1e-9, (old[2], new[2], clean[2])           # current has no limit in add(): the 1049.9 A sample used to be integrated over 5 s

# (6) standalone readers
import dissipation_events as DE, engine_context_fields as ECF, m560_window_keys as W
ts = ["10:00:%02d.%03d" % (k // 4, 250 * (k % 4)) for k in range(160)]
cur = np.full(160, 10.0); cur[50] = 1049.9
vx, vn = np.full(160, 3.70), np.full(160, 3.68); vx[60], vn[61] = 52.997, 52.998
b = pd.DataFrame({"time": ts, RAW["I"]: cur, RAW["Vcell_max"]: vx, RAW["Vcell_min"]: vn, RAW["eng_rpm"]: 1500.0, RAW["speed"]: 40.0, "[BMS] HV State of charge (%)": 60.0}).to_csv(index=False).encode("utf-8")
r = W.read_frame(b)
assert r[W.CUR].max() == 10.0 and r[W.MAXV].max() == 3.70 and r[W.MINV].max() == 3.68
assert (DE.grid_from_csv_bytes(b)["I"] == 10.0).all()
rec = ECF.drive_record(b)
assert rec["ok"] and rec["variants"]["base"]["counts"].get("flow_charging") == 40 and "flow_discharging" not in rec["variants"]["base"]["counts"], rec["variants"]["base"]["counts"]

# (7) cache keys
import cell_spread_support as CS, csr_sensitivity as CSR, probe_ranking as PR, regen_v2_cache as K, rpm_window_cache as RW, temp_complete_set as TC
keys = lambda: {"probe_ranking": PR._src_hash(), "cell_spread_support": CS._src_hash(), "temp_complete_set": TC._src_hash(), "csr_sensitivity": CSR._src_hash(), "engine_context_fields": ECF._src_hash(), "rpm_window_cache": RW.code_hash()}
k0, q0 = keys(), drc.quarantine_key()
hi = SB.BOUNDS["I"]["hi"]; SB.BOUNDS["I"]["hi"] = 501.0
k1, q1 = keys(), drc.quarantine_key()
SB.BOUNDS["I"]["hi"] = hi
assert q0 != q1 and all(k0[x] != k1[x] for x in k0) and keys() == k0
import dep_hash
fu, _, fi = dep_hash.closure([drc.make_frame_loader], modules=(C, drc))                              # the regeneration cache key hashes the loader closure
assert any(x.endswith("quarantine_frame") for x in fu) and any(os.path.basename(x) == "sample_bounds.py" for x in fi)
print("OK test_m979_loader_quarantine")
