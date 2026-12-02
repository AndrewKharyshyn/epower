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
print("OK test_fuel_flow_alias")
