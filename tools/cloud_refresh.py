#!/usr/bin/env python3
"""M994 (owner 2026-12-29): refresh the cloud-derived results on the live master at every ingestion (the M985 recipe, rules unchanged), before the payload stages that display them.
No-op when the registered results already stand on the live master. Writes analyses/cloud_registered.json (the pins the payload tools read) and the results under analyses/cloud_refresh/<md5>/.
Stops (exit 3) when a tool or a control fails, and when a displayed verdict word or a calendar-closed month changes (XT_ACK_CLOUD_REFRESH=<audit or Director file> accepts it).
Usage: python tools/cloud_refresh.py [--force] [--out-root DIR]   (--out-root: a trial run that registers and splices nothing)"""
import csv, datetime as dt, hashlib, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import cloud_registration as CR  # noqa: E402

CLOSED_MONTH_TOL_KM = 0.5


class Stop(Exception):
    pass


def sha256(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def md5(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def run(cmd, env):
    print("cloud_refresh: " + " ".join(os.path.basename(c) if c.endswith(".py") else c for c in cmd[1:]), flush=True)
    r = subprocess.run(cmd, cwd=ROOT, env=env)
    if r.returncode != 0:
        raise Stop("%s exited %s" % (os.path.basename(cmd[1]) if cmd[1] != "-c" else "pair-table rebuild", r.returncode))


def register(reg):
    with open(os.path.join(ROOT, CR.REL), "w", encoding="utf-8", newline="\n") as f:
        json.dump(reg, f, indent=1, sort_keys=True)
        f.write("\n")


def month_changes(old_block, new):
    """Calendar-closed months whose displayed cloud kilometres moved by more than the tolerance."""
    prev = {r["month"]: r for r in (old_block or {}).get("months", [])}
    return ["%s %s -> %s km" % (r["month"], prev[r["month"]]["cloudOutsideKm"], r["cloudOutsideKm"]) for r in new.get("months", [])
            if r["month"] in prev and not r.get("partial") and not prev[r["month"]].get("partial")
            and abs(r["cloudOutsideKm"] - prev[r["month"]]["cloudOutsideKm"]) > CLOSED_MONTH_TOL_KM]


def verdict_changes(old_res, new_res):
    """Heat-soak verdict words that differ between the former and the new sensitivity result, cell by cell."""
    def cells(res):
        out = {}
        for key, rows in (res.get("E2_retained_fraction_shift") or {}).items():
            for r in rows:
                for s in ("B", "C"):
                    if isinstance(r.get(s), dict):
                        out["%s %s %s" % (key, r.get("gapLoH"), s)] = r[s].get("verdict")
        return out
    a, b = cells(old_res), cells(new_res)
    return ["%s: %s -> %s" % (k, a[k], b[k]) for k in sorted(a) if k in b and a[k] != b[k]]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    trial = argv[argv.index("--out-root") + 1] if "--out-root" in argv else None
    master = os.path.join(ROOT, "drive_" + "master.csv")
    m = md5(master)
    import cloud_monthly_payload as CM
    basis = CR.get("masterMd5", CM.REGISTERED_MASTER)
    if m == basis and "--force" not in argv and not trial:
        print("cloud_refresh: the registered cloud results already stand on the live master %s (no-op)" % m[:8])
        return 0
    store = os.environ.get("XT_CLOUD_STORE") or os.path.join(ROOT, "cloud_store")
    if not os.path.exists(os.path.join(store, "manifest.json")):
        if os.environ.get("XT_ALLOW_NO_CLOUD") == "1":
            print("cloud_refresh: waived (XT_ALLOW_NO_CLOUD=1): no cloud store; the cloud-derived blocks stay on %s" % basis[:8])
            return 0
        print("cloud_refresh: STOP: no cloud store at %s (XT_CLOUD_STORE; XT_ALLOW_NO_CLOUD=1 to carry the blocks)" % store)
        return 3
    with open(master, encoding="utf-8", newline="") as f:
        n = sum(1 for _ in csv.DictReader(f))
    out = os.path.abspath(trial or os.path.join(ROOT, "analyses", "cloud_refresh", m[:8]))
    os.makedirs(out, exist_ok=True)
    before = CR.load()
    env = dict(os.environ, XT_CLOUD_STORE=store, PYTHONUTF8="1")
    env.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
    T = lambda s: [sys.executable, os.path.join(ROOT, "tools", s)]
    reg = {"masterMd5": m, "drives": n, "refreshedAt": os.environ.get("XT_INGEST_LABEL") or dt.date.today().isoformat()}
    P = lambda name: os.path.join(out, name)
    try:
        register(reg)          # provisional: the producers accept the live master; restored or completed below
        run(T("mynissan_coverage.py") + ["--store", store, "--out-dir", out], env)
        reg.update(gapTable=rel(P("M729_cloud_gaps.csv")), gapTableSha=sha256(P("M729_cloud_gaps.csv")))
        register(reg)
        run(T("mynissan_unlogged.py") + ["--store", store, "--out-dir", out], env)
        run(T("cloud_monthly_coverage.py") + ["--store", store, "--out", P("M776_cloud_monthly.json")], env)
        run(T("heatsoak_gap_sensitivity.py") + ["--out-dir", out, "--gaps", P("M729_cloud_gaps.csv")], env)
        reg.update(monthlyDir=rel(out), monthlyPins={f: sha256(P(f)) for f in ("M776_cloud_monthly.json", "M739_unlogged_exposure.json")},
                   heatsoakSource=rel(P("M751_heatsoak_gap_sensitivity.json")), heatsoakSourceSha=sha256(P("M751_heatsoak_gap_sensitivity.json")))
        register(reg)
        with open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8") as f:
            A = json.load(f)
        with open(P("M776_cloud_monthly.json"), encoding="utf-8") as f:
            months = json.load(f)["months"]
        with open(P("M751_heatsoak_gap_sensitivity.json"), encoding="utf-8") as f:
            new_hs = json.load(f)
        old_rel = before.get("heatsoakSource") or "analyses/M985_rerun/M751_heatsoak_gap_sensitivity.json"
        with open(os.path.join(ROOT, old_rel), encoding="utf-8") as f:
            old_hs = json.load(f)
        changed = month_changes(A.get("cloudMonthlyCoverage"), {"months": months}) + verdict_changes(old_hs, new_hs)
        for c in changed:
            print("cloud_refresh: CHANGED " + c)
        ack = os.environ.get("XT_ACK_CLOUD_REFRESH")
        if changed and not trial and not (ack and os.path.isfile(os.path.join(ROOT, ack))):
            raise Stop("a closed month or a heat-soak verdict changed: blind audit and Director, then XT_ACK_CLOUD_REFRESH=<their file>")
        if os.environ.get("XT_DEM_DIR"):
            run(T("cloud_stage.py") + ["--only", "grade_shares", "--out-root", P("grade"), "--status", P("grade_status.json")], env)
            found = [os.path.join(d, f) for d, _, fs in os.walk(P("grade")) for f in fs if f == "grade_shares_retest.json"]
            if not found:
                raise Stop("the grade-share retest wrote no result (see %s)" % rel(P("grade_status.json")))
            if not trial:
                run(T("grade_shares_payload.py") + ["--source", rel(found[0]), "--splice"], env)
        elif os.environ.get("XT_ALLOW_NO_DEM") != "1":
            raise Stop("XT_DEM_DIR is not set: the grade-class shares cannot be refreshed (XT_ALLOW_NO_DEM=1 to carry them)")
        if trial:
            print("cloud_refresh: trial run in %s; registration restored" % rel(out))
        else:
            run([sys.executable, "-c", "import sys; sys.path.insert(0, 'tools'); import heatsoak_delta as H; H.write_sidecar(H.build_rows())"], env)     # the pair table only; stage heatsoak_delta_payload builds and checks the block
    except Stop as e:
        print("cloud_refresh: STOP: %s" % e)
        _restore(before)
        return 3
    if trial:
        _restore(before)
    else:
        register(reg)
        print("cloud_refresh: registered on %s (%d drives) in %s" % (m[:8], n, rel(out)))
    return 0


def _restore(before):
    if before:
        register(before)
    elif os.path.exists(os.path.join(ROOT, CR.REL)):
        os.remove(os.path.join(ROOT, CR.REL))


if __name__ == "__main__":
    sys.exit(main())
