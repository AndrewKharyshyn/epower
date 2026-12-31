#!/usr/bin/env python3
"""M1004 A8 known answers: fuel-log coverage of engine-on time (spec analyses/M1004_spec.md)."""
import os, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
import fuel_support as FS
import fuel_recon as FR

t = list(range(0, 101))
rpm = [0] * 50 + [1500] * 51
on, cov, c = FS.coverage_from_series(t, rpm, t)
assert (on, cov, c) == (51.0, 51.0, 1.0), (on, cov, c)
assert FS.coverage_from_series(t, rpm, [])[2] == 0.0                      # no fuel sample at all
assert FS.coverage_from_series(t, rpm, [0, 1, 2])[2] == 0.0               # fuel logged only before the engine ran
assert FS.coverage_from_series(t, [0] * 101, [])[2] is None               # engine never ran: nothing to reconstruct
half = FS.coverage_from_series(t, rpm, list(range(50, 71)))[2]
assert abs(half - 26 / 51) < 1e-9, half                                   # 50..70 s logged, plus the 5 s window


def write(path, fuel):
    with open(path, "w", encoding="utf-8") as f:
        f.write("time,%s,%s\n" % (FS.RE.CH["rpm"], FS.RE.CH["flow"]))
        for s in range(60):
            f.write("10:00:%02d.000,1500,%s\n" % (s, "2.0" if fuel else ""))


with tempfile.TemporaryDirectory() as d:
    write(os.path.join(d, "a.csv"), True)
    write(os.path.join(d, "b.csv"), False)
    assert FR._has_fuel(os.path.join(d, "a.csv")) is True
    assert FR._has_fuel(os.path.join(d, "b.csv")) is False
print("M1004 fuel support: PASS")
