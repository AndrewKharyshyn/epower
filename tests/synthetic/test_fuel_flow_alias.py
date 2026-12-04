"""M827: from 2026-11-21 the logger drops 'Витрати палива (L/h)' and writes the same app-calculated rate only in 'Миттєва витрата палива (л/год) (L/h)'.
The readers must give identical results for a file carrying only the alias and a file carrying the old name."""
import os, sys, tempfile
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
import recon_engine as RE
import fuel_recon

n = 60
base = {"time": [(pd.Timestamp("2026-08-10 10:00:00") + pd.Timedelta(seconds=i)).strftime("%H:%M:%S.000") for i in range(n)],
        RE.CH["V"]: np.full(n, 350.0), RE.CH["I"]: np.full(n, 10.0)}
rate = np.linspace(0.5, 4.0, n)
with tempfile.TemporaryDirectory() as d:
    pd.DataFrame({**base, RE.CH["flow"]: rate}).to_csv(os.path.join(d, "old.csv"), index=False, encoding="utf-8")
    pd.DataFrame({**base, RE.FLOW_ALIAS: rate}).to_csv(os.path.join(d, "new.csv"), index=False, encoding="utf-8")
    RE.BASE = d + os.sep
    a, b = RE.load_drive("old.csv", 0.0), RE.load_drive("new.csv", 0.0)
    assert a is not None and b is not None, "alias-only file must load"
    assert np.array_equal(a["flow"].to_numpy(), b["flow"].to_numpy()), "flow channel differs"
    assert fuel_recon._has_fuel(os.path.join(d, "old.csv")) and fuel_recon._has_fuel(os.path.join(d, "new.csv"))

# M827 (Director): deterministic precedence. When both fuel-rate names are present (old files carry both with identical values) the OLD column is used; the alias fills only a missing one.
with tempfile.TemporaryDirectory() as d:
    both = {**base, RE.CH["flow"]: rate, RE.FLOW_ALIAS: rate * 2.0}
    pd.DataFrame(both).to_csv(os.path.join(d, "both.csv"), index=False, encoding="utf-8")
    RE.BASE = d + os.sep
    g = RE.load_drive("both.csv", 0.0)
    assert np.allclose(g["flow"].to_numpy(), rate), "old fuel-rate column must win when both names are present"
    # oil: the rename is mapped only while OIL_ALIAS_ON; the old column wins when both exist
    oil = np.linspace(20.0, 90.0, n)
    pd.DataFrame({**base, RE.CH["flow"]: rate, RE.OIL_ALIAS: oil}).to_csv(os.path.join(d, "oil_new.csv"), index=False, encoding="utf-8")
    on = RE.load_drive("oil_new.csv", 0.0)
    assert np.allclose(on["oil"].to_numpy(), oil), "oil alias must map when switched on"
    RE.OIL_ALIAS_ON = False
    try:
        off = RE.load_drive("oil_new.csv", 0.0)
    finally:
        RE.OIL_ALIAS_ON = True
    assert off["oil"].isna().all(), "oil must be absent when the rename is switched off"
print("OK test_fuel_flow_alias")
