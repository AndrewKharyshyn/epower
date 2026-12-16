"""M829 (R2, spec analyses/M829_spec.md): tools/raw_prescan.py on synthetic raw files in a temp dir (never the real raw/). The channel registry is generated from the pipeline's own tables;
every check has a negative control: renamed / unknown / oil-like column, guard-zone and missing cadence, unit or scale change, encoding and structure faults, missing ambient entry, ODO below the configured value,
timestamp key conflict, an alias table that moved."""
import json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
import raw_prescan as P

REG = P.channel_registry(REPO)
CH = REG["channels"]


def col(channel, nth=0):
    return [c for c, n in CH.items() if n == channel][nth]


I_COL, V_COL, SOC_COL, SPD_COL = col("I"), col("V"), col("soc"), col("speed_obd")
OIL_OLD, OIL_NEW = P.module_consts(os.path.join(REPO, "recon_engine.py"), ["CH", "OIL_ALIAS"])["CH"]["oil"], P.module_consts(os.path.join(REPO, "recon_engine.py"), ["OIL_ALIAS"])["OIL_ALIAS"]


def make(path, period=0.9, n=300, oil=OIL_OLD, extra=None, v=380.0, soc=60.0, drop=(), eol="\r\n", encoding="utf-8-sig", raw_bytes=None):
    cols = ["time", I_COL, V_COL, SOC_COL, SPD_COL] + ([oil] if oil else []) + list((extra or {}))
    cols = [c for c in cols if c not in drop]
    rows = []
    for i in range(n):
        s = 36000 + i * period
        t = "%02d:%02d:%06.3f" % (int(s // 3600), int(s % 3600 // 60), s % 60)
        vals = {"time": t, I_COL: "%.1f" % (10 + (i % 7)), V_COL: "%.1f" % v, SOC_COL: "%.1f" % soc, SPD_COL: "%.1f" % (40 + i % 5), oil: "80.0"}
        for k in (extra or {}):
            vals[k] = extra[k]
        rows.append(",".join(vals[c] for c in cols))
    data = (eol.join([",".join(cols)] + rows) + eol).encode(encoding)
    with open(path, "wb") as fh:
        fh.write(raw_bytes if raw_bytes is not None else data)
    return path


def scan(tmp, name="2026-12-01 10-00-00.csv", hist=None, **kw):
    p = make(os.path.join(tmp, name), **kw)
    return P.scan_file(p, REG, hist or {"columns": {}})


def has(rep, cid, text=""):
    return any(e["check"] == cid and text in e["msg"] for e in rep.errors)


def part_registry():
    assert REG["aliasOf"][OIL_NEW] == "T_oil" and CH[OIL_OLD] == "T_oil" and CH[OIL_NEW] == "T_oil", "oil old and new names bind to one channel"
    assert "recon:flow" in CH.values() and any(v == "recon:flow" for v in REG["aliasOf"].values()), "fuel-rate alias present"
    assert REG["regime"]["threshold"] == 1.10 and REG["regime"]["guardZone"] == [1.06, 1.135], REG["regime"]
    assert len(CH) > 30
    tmp = tempfile.mkdtemp()                                  # negative control: a moved table must stop the scan, not silently shrink the registry
    try:
        shutil.copy(os.path.join(REPO, "recon_engine.py"), os.path.join(tmp, "recon_engine.py"))
        txt = open(os.path.join(tmp, "recon_engine.py"), encoding="utf-8").read().replace("OIL_ALIAS=", "OIL_ALIAS_RENAMED=")
        open(os.path.join(tmp, "recon_engine.py"), "w", encoding="utf-8", newline="\n").write(txt)
        try:
            P.module_consts(os.path.join(tmp, "recon_engine.py"), ["OIL_ALIAS"])
            raise AssertionError("a moved alias constant must raise")
        except RuntimeError:
            pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_columns():
    tmp = tempfile.mkdtemp()
    try:
        r = scan(tmp)
        assert not r.errors, r.errors
        assert r.info["regime"] == "fast" and r.info["periodS"] == 0.9
        r = scan(tmp, oil=OIL_NEW)
        assert not r.errors, "the renamed oil column resolves through the alias table: %s" % r.errors
        r = scan(tmp, oil="Oil temperature X (℃)")
        assert has(r, "P2", "oil-like") and has(r, "P2", "T_oil"), r.errors          # control: an unknown oil name is never mapped and never silently dropped
        r = scan(tmp, oil=None)
        assert has(r, "P2", "T_oil"), "a file without any oil column stops"
        r = scan(tmp, drop=(I_COL,), extra={"[BMS] HV Battery Current NEW (A)": "1.0"})
        assert has(r, "P2", "BMS] HV Battery Current NEW"), "a renamed HV-current column stops and is named as an unmapped candidate: %s" % r.errors
        r = scan(tmp, extra={"Fuel flow renamed (L/h)": "1.0"})
        assert has(r, "P2", "fuel-like"), "an unknown fuel-like column without a mapped fuel-rate column stops"
        r = scan(tmp, extra={"Mystery PID (%)": "1.0"})
        assert not r.errors and any("reported, not mapped" in w["msg"] for w in r.warnings), (r.errors, r.warnings)      # unknown extra column: reported, not an error, never mapped
        r = scan(tmp, extra={OIL_NEW: "79.0"})
        assert any("carried under 2 names" in w["msg"] for w in r.warnings), "both oil names in one file warn"
        r = scan(tmp, hist={"columns": {}, "lastFileColumns": ["Some old PID (%)"]})
        assert any("absent here" in w["msg"] for w in r.warnings)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_cadence():
    tmp = tempfile.mkdtemp()
    try:
        for per, want in ((0.9, "fast"), (1.087, "fast"), (1.092, "fast"), (1.135, "slow"), (1.2, "slow"), (1.137, "slow")):
            r = scan(tmp, period=per)
            assert not r.errors and r.info["regime"] == want, (per, r.errors, r.info.get("regime"))
        for per, want in ((1.095, "fast"), (1.10, "slow"), (1.11, "slow"), (1.13, "slow")):          # M908: the boundary band flags (warning), the strict rule assigns, nothing stops
            r = scan(tmp, period=per)
            assert not r.errors and r.info["regime"] == want and r.info.get("boundaryBand") is True, (per, r.errors, r.info)
            assert any(w["check"] == "P5" and "boundary band" in w["msg"] for w in r.warnings), (per, r.warnings)
        r = scan(tmp, n=2)
        assert has(r, "P5"), "too few current samples: no regime ('unclassified' not allowed)"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_scale_and_structure():
    tmp = tempfile.mkdtemp()
    try:
        assert has(scan(tmp, v=380000.0), "P3", "channel V"), "pack voltage in mV"
        assert has(scan(tmp, soc=0.6), "P3", "soc"), "soc as a fraction"
        assert not scan(tmp, v=350.0, soc=100.0).errors
        r = scan(tmp, raw_bytes="time,a\r\n10:00:00.0,1\r\n".encode("cp1251") + "\xe9".encode("latin-1") + b"\r\n")
        assert has(r, "P1", "utf-8"), r.errors
        assert has(scan(tmp, raw_bytes=b"time,a\r\n10:00:00.0,\x00\r\n"), "P1", "NUL")
        assert has(scan(tmp, raw_bytes=b"time,a\r\n"), "P1", "header only")
        assert has(scan(tmp, raw_bytes=b""), "P1", "empty")
        r = scan(tmp, raw_bytes=b"time,a,b\r\n10:00:00.0,1,2\r\n10:00:01.0,1\r\n")
        assert has(r, "P1", "field count"), r.errors
        r = scan(tmp, eol="\n")
        assert not r.errors and not any("mixed" in w["msg"] for w in r.warnings), "plain LF is accepted"
        p = make(os.path.join(tmp, "mixed.csv"))
        open(p, "ab").write(b"10:59:00.000,1,380,60,40,80\n")
        assert any("mixed line endings" in w["msg"] for w in P.scan_file(p, REG, {"columns": {}}).warnings)
        r = scan(tmp, raw_bytes=("time,%s\r\n" % I_COL).encode("utf-8") + b"zz,1\r\nzz,2\r\nzz,3\r\n")
        assert has(r, "P4", "time"), "unparseable time column: %s" % r.errors
        p = make(os.path.join(tmp, "dup.csv"), period=0.0)
        assert has(P.scan_file(p, REG, {"columns": {}}), "P4", "repeat"), "all timestamps identical"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_run():
    tmp = tempfile.mkdtemp()
    try:
        raw = os.path.join(tmp, "raw")
        os.makedirs(raw)
        f1, f2 = "2026-12-01 10-00-00.csv", "2026-12-01 12-00-00.csv"
        make(os.path.join(raw, f1))
        make(os.path.join(raw, f2), oil=OIL_NEW)
        man = os.path.join(tmp, "m.json")
        json.dump({"files": []}, open(man, "w", encoding="utf-8"))
        cfg = os.path.join(tmp, "c.json")
        amb = {f1.replace(" ", "_"): [5.0, 5.0], f2.replace(" ", "_"): [6.0, 7.0]}
        json.dump({"ambientByDrive": amb, "vehicle": {"odometerKm": 1000, "odometerAsOf": "2026-11-30"}}, open(cfg, "w", encoding="utf-8"))
        hist = os.path.join(tmp, "h.json")
        out = P.prescan(raw, man, cfg, 1500, hist)
        assert out["summary"]["verdict"] == "GO" and out["nNewFiles"] == 2 and out["odo"]["asOf"] == "2026-12-01", out["summary"]
        assert out["regimes"] == {"fast": 2} and out["ambientCoverage"]["2026-12-01"] == {"files": 2, "entries": 2}
        assert P.main(["--raw-dir", raw, "--manifest", man, "--config", cfg, "--odo", "1500", "--history", hist, "--quiet"]) == 0
        # negative controls
        amb.pop(f2.replace(" ", "_"))
        json.dump({"ambientByDrive": amb, "vehicle": {"odometerKm": 1000}}, open(cfg, "w", encoding="utf-8"))
        out = P.prescan(raw, man, cfg, 1500, hist)
        assert out["summary"]["verdict"] == "NO-GO" and any(e["check"] == "P6" for f in out["files"] for e in f["errors"])
        assert out["ambientCoverage"]["2026-12-01"] == {"files": 2, "entries": 1}
        assert P.main(["--raw-dir", raw, "--manifest", man, "--config", cfg, "--history", hist, "--quiet"]) == 1
        amb[f2.replace(" ", "_")] = "garbage"
        json.dump({"ambientByDrive": amb, "vehicle": {"odometerKm": 1000}}, open(cfg, "w", encoding="utf-8"))
        assert any("not canonical" in e["msg"] for f in P.prescan(raw, man, cfg, None, hist)["files"] for e in f["errors"])
        amb[f2.replace(" ", "_")] = [6.0, 7.0]
        json.dump({"ambientByDrive": amb, "vehicle": {"odometerKm": 2000}}, open(cfg, "w", encoding="utf-8"))
        out = P.prescan(raw, man, cfg, 1500, hist)
        assert any(e["check"] == "P7" for e in out["global"]["errors"]), "ODO below the configured value"
        # two files with one timestamp key and different bytes: the resolver stops (never a pick)
        make(os.path.join(raw, "2026-12-01_10-00-00.csv"), n=250)
        out = P.prescan(raw, man, cfg, 1500, hist)
        assert out["summary"]["verdict"] == "NO-GO" and any("raw resolution failed" in e["msg"] for e in out["global"]["errors"]), out["global"]
        assert P.main(["--bogus"]) == 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_history():
    tmp = tempfile.mkdtemp()
    try:
        raw = os.path.join(tmp, "raw")
        os.makedirs(raw)
        make(os.path.join(raw, "2026-11-01 10-00-00.csv"), extra={"Old extra (%)": "1"})
        make(os.path.join(raw, "2026-12-01 10-00-00.csv"))
        man = os.path.join(tmp, "m.json")
        json.dump({"files": [{"record_id": "20261101_100000.csv", "raw_name": "2026-11-01_10-00-00.csv", "canonical": "20261101_100000.csv"}]}, open(man, "w", encoding="utf-8"))
        h = os.path.join(tmp, "h.json")
        b = P.build_history(raw, man, h)
        assert b["nFiles"] == 1 and "Old extra (%)" in b["columns"] and b["lastFile"] == "2026-11-01 10-00-00.csv", b["nFiles"]
        out = P.prescan(raw, man, os.path.join(tmp, "c.json") if False else _cfg(tmp), None, h)
        assert out["nNewFiles"] == 1 and out["files"][0]["file"] == "2026-12-01 10-00-00.csv"
        assert any("absent here" in w["msg"] for w in out["files"][0]["warnings"]), out["files"][0]["warnings"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _cfg(tmp):
    p = os.path.join(tmp, "c.json")
    json.dump({"ambientByDrive": {"2026-12-01_10-00-00.csv": [4.0, 4.0]}, "vehicle": {}}, open(p, "w", encoding="utf-8"))
    return p


def part_real_tables_in_sync():
    """The registry equals the imported alias tables (drift control): the same names the pipeline modules hold at import time."""
    import recon_engine as RE
    assert REG["aliasOf"][RE.OIL_ALIAS] == "T_oil" and RE.FLOW_ALIAS in REG["aliasOf"]
    assert CH[RE.CH["oil"]] == "T_oil" and CH[RE.CH["I"]] == "I"


def main():
    part_registry()
    part_columns()
    part_cadence()
    part_scale_and_structure()
    part_run()
    part_history()
    part_real_tables_in_sync()
    print("OK test_raw_prescan")


if __name__ == "__main__":
    main()
