#!/usr/bin/env python3
"""M994 (owner 2026-12-29): refresh the cloud-derived results on the live master at every ingestion (the M985 recipe, rules unchanged), before the payload stages that display them.
No-op only when the registered results stand on the live master, on the same cloud store content, and their files are intact (M998 audit, issue 04). Writes analyses/cloud_registered.json (the pins the payload tools read) and the results under analyses/cloud_refresh/<md5>/.
Stops (exit 3) when a tool or a control fails, and when a displayed verdict word or a calendar-closed month changes. XT_ACK_CLOUD_REFRESH=<audit or Director file> accepts it only when that file names the live
master MD5, the store digest and every changed line.
Usage: python tools/cloud_refresh.py [--force] [--out-root DIR]   (--out-root: a trial run that registers and splices nothing)"""
import csv, datetime as dt, hashlib, json, os, re, subprocess, sys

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
    path = os.path.join(ROOT, CR.REL)
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(reg, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(path + ".tmp", path)          # atomic: a kill never leaves a half-written registration


def store_state(store):
    """-> (store_digest, newest export day as ISO text) of a cloud store; (None, None) without a manifest."""
    p = os.path.join(store, "manifest.json")
    if not os.path.exists(p):
        return None, None
    import cloud_import
    with open(p, encoding="utf-8") as f:
        digest = json.load(f).get("store_digest")
    day = cloud_import.newest_cloud_day(store)
    return digest, day.isoformat() if day else None


def stale_reason(reg, m, basis, digest, day, root=ROOT):
    """Why the registered cloud results no longer stand, or None. `reg` may be empty (the hand registration M985): then the export end of its monthly file is compared by day."""
    if m != basis:
        return "the live master %s is not the registered one (%s)" % (m[:8], str(basis)[:8])
    for name, pin in (reg.get("monthlyPins") or {}).items():
        p = os.path.join(root, reg.get("monthlyDir", ""), name)
        if not os.path.isfile(p) or sha256(p) != pin:
            return "registered result %s is missing or changed" % name
    for key in ("gapTable", "heatsoakSource"):
        if reg.get(key) and (not os.path.isfile(os.path.join(root, reg[key])) or (reg.get(key + "Sha") and sha256(os.path.join(root, reg[key])) != reg[key + "Sha"])):
            return "registered result %s is missing or changed" % reg[key]
    if digest is None:
        return None          # no store: nothing to compare against (said by the caller)
    if not reg.get("storeDigest"):          # M1010 (audit 04): the same export end does not show the same content
        return "the registration records no store digest"
    return None if reg["storeDigest"] == digest else "the cloud store content changed (digest %s, registered %s)" % (digest[:12], reg["storeDigest"][:12])


def change_ack_ok(path, m, digest, changed, root=ROOT):
    """An acknowledgement accepts exactly this change: its file names the master MD5, the store digest and every changed line."""
    if not path or not os.path.isfile(os.path.join(root, path)):
        return False
    with open(os.path.join(root, path), encoding="utf-8") as f:
        text = f.read()
    return m in text and str(digest) in text and all(c in text for c in changed)


def month_changes(old_block, new):
    """Calendar-closed months whose displayed cloud kilometres moved by more than the tolerance."""
    prev = {r["month"]: r for r in (old_block or {}).get("months", [])}
    cur = {r["month"]: r for r in new.get("months", [])}
    out = []
    for k, a in sorted(prev.items()):
        b = cur.get(k)
        if b is None:
            out.append("%s %s km -> month missing" % (k, a["cloudOutsideKm"]))
        elif not a.get("partial") and b.get("partial"):
            out.append("%s %s km (closed) -> %s km (partial)" % (k, a["cloudOutsideKm"], b["cloudOutsideKm"]))
        elif not a.get("partial") and abs(b["cloudOutsideKm"] - a["cloudOutsideKm"]) > CLOSED_MONTH_TOL_KM:
            out.append("%s %s -> %s km" % (k, a["cloudOutsideKm"], b["cloudOutsideKm"]))
    return out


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
    return ["%s: %s -> %s" % (k, a.get(k, "absent"), b.get(k, "absent")) for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    trial = argv[argv.index("--out-root") + 1] if "--out-root" in argv else None
    master = os.path.join(ROOT, "drive_" + "master.csv")
    m = md5(master)
    import cloud_monthly_payload as CM
    basis = CR.get("masterMd5", CM.REGISTERED_MASTER)
    store = os.environ.get("XT_CLOUD_STORE") or os.path.join(ROOT, "cloud_store")
    digest, day = store_state(store)
    if CR.load().get("provisional"):          # M1010 (audit N01): a killed run must not pass as "no-op"
        print("cloud_refresh: STOP: %s is marked provisional (a killed run); restore it from git" % CR.REL)
        return 3
    why = stale_reason(CR.load(), m, basis, digest, day)
    missing_named_store = bool(os.environ.get("XT_CLOUD_STORE")) and digest is None      # a store that was named but is not there is not "nothing changed"
    if why is None and "--force" not in argv and not trial and not missing_named_store:
        print("cloud_refresh: the registered cloud results already stand on the live master %s%s (no-op)" % (m[:8], "" if digest else "; no cloud store to compare against"))
        return 0
    if why:
        print("cloud_refresh: refresh needed: " + why)
    if not os.path.exists(os.path.join(store, "manifest.json")):
        if os.environ.get("XT_ALLOW_NO_CLOUD") == "1":
            print("cloud_refresh: waived (XT_ALLOW_NO_CLOUD=1): no cloud store; the cloud-derived blocks stay on %s" % basis[:8])
            return 0
        print("cloud_refresh: STOP: no cloud store at %s (XT_CLOUD_STORE; XT_ALLOW_NO_CLOUD=1 to carry the blocks)" % store)
        return 3
    with open(master, encoding="utf-8", newline="") as f:
        n = sum(1 for _ in csv.DictReader(f))
    out = os.path.abspath(trial or os.path.join(ROOT, "analyses", "cloud_refresh", "%s_%s" % (m[:8], str(digest)[:8])))
    os.makedirs(out, exist_ok=True)
    before = CR.load()
    env = dict(os.environ, XT_CLOUD_STORE=store, PYTHONUTF8="1")
    env.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
    T = lambda s: [sys.executable, os.path.join(ROOT, "tools", s)]
    reg = {"masterMd5": m, "drives": n, "refreshedAt": os.environ.get("XT_INGEST_LABEL") or dt.date.today().isoformat(), "provisional": True, "storeDigest": digest}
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
        if changed and not trial and not change_ack_ok(ack, m, digest, changed):
            raise Stop("a closed month or a heat-soak verdict changed: blind audit and Director, then XT_ACK_CLOUD_REFRESH=<their file> (it must name master %s, store digest %s and each CHANGED line)" % (m, digest))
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
            run(T("parked_time_budget.py") + ["--out", P("parked_time_budget.json")], env)      # M1010: a trial never writes summary_arrays.json
            print("cloud_refresh: trial run in %s; registration restored" % rel(out))
        else:
            if not os.environ.get("XT_RUN_STARTED_AT"):      # under run_ingest the parked_time_budget stage follows and computes it once
                run(T("parked_time_budget.py"), env)
            run([sys.executable, "-c", "import sys; sys.path.insert(0, 'tools'); import heatsoak_delta as H; H.write_sidecar(H.build_rows())"], env)     # the pair table only; stage heatsoak_delta_payload builds and checks the block
    except Stop as e:
        print("cloud_refresh: STOP: %s" % e)
        _restore(before)
        return 3
    except BaseException:          # any other error or an interrupt must not leave the provisional registration
        _restore(before)
        raise
    if trial:
        _restore(before)
    else:
        del reg["provisional"]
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
