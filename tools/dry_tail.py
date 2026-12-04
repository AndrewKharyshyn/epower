#!/usr/bin/env python3
"""M829 (R5): the dry tail. Runs, against the CURRENT tree and state and BEFORE the real ingestion run, every discovery check of analyses/ingest_failure_classes.json that can be decided without the full corpus rebuild,
and prints a go / no-go table plus the coverage matrix (failure class -> its checks -> this run's result). Nothing here replaces a gate: the real run still runs every gate stage.
Check kinds: builtin (register coverage, ci.yml list sync, ack-input files), command (tools/raw_prescan.py, tools/ingest_static_preflight.py, the report-only leaf guard), test (the tooling and gate tests of the register),
late (semantic_gate, jsdom, release_check through tools/run_tail.py: they need the rebuilt dashboard and dumps of a kept state, otherwise they fail honestly), sandbox (tools/ingest_preflight.py, only with --with-sandbox),
discovery (the --collect-stops run itself: listed, never started here).
Refuses to start while a release run holds runs/.release.lock with a living pid (exit 5). Writes only under runs/dry_tail/ (outside the data state).
Verdict: NO-GO if a blocking check fails (exit 1); INCOMPLETE if a blocking check was skipped (exit 3); GO otherwise (exit 0). GO is not a promise: classes marked discovery_only / partial still wait for the discovery run.
Usage: python tools/dry_tail.py [--root DIR] [--register FILE] [--raw-dir DIR] [--config FILE] [--odo KM] [--only a,b] [--skip a,b] [--fast] [--with-sandbox] [--list] [--accept-ack-state]
  --fast: builtin and command checks only (seconds); default adds the test and late checks."""
import datetime as dt, hashlib, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, OSError):
    pass
ORDER = ("builtin", "command", "test", "late", "sandbox", "discovery")


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------ builtin checks
def b_register_coverage(ctx):
    import failure_register as FR
    reg = json.load(open(ctx["register"], encoding="utf-8"))
    errs = FR.validate(reg, ctx["root"])
    runs = os.path.join(ctx["root"], "runs")
    if os.path.isdir(runs):
        errs += FR.check_runs(reg, runs)
    return (not errs), "; ".join(errs[:5]) or "%d classes, %d checks" % (len(reg["classes"]), len(reg["checks"]))


def b_ci_list_sync(ctx):
    root = ctx["root"]
    ci = os.path.join(root, ".github", "workflows", "ci.yml")
    if not os.path.isfile(ci):
        return None, "no ci.yml"
    text = open(ci, encoding="utf-8").read()
    listed = sorted(set(re.findall(r"(tests/[\w./-]+\.py)", text)))
    missing = [t for t in listed if not os.path.isfile(os.path.join(root, t))]
    reg = json.load(open(ctx["register"], encoding="utf-8"))
    unlisted = sorted({t for c in reg["checks"].values() if c.get("kind") == "test" for t in c.get("tests", []) if t not in text})
    probs = ["ci.yml names a missing test: %s" % ", ".join(missing[:4])] if missing else []
    probs += ["register test not in the ci.yml list: %s" % ", ".join(unlisted[:4])] if unlisted else []
    return (not probs), "; ".join(probs) or "%d test paths listed, all exist" % len(listed)


def b_ack_inputs(ctx):
    root = ctx["root"]
    spec = json.load(open(os.path.join(root, "tools", "ack_inputs.json"), encoding="utf-8"))
    sp = os.path.join(root, "runs", "dry_tail", "ack_state.json")
    prev = json.load(open(sp, encoding="utf-8")) if os.path.isfile(sp) else {}
    now, probs, notes = {}, [], []
    for f in spec["files"]:
        p = os.path.join(root, f)
        if not os.path.isfile(p):
            if f in prev:
                probs.append("%s existed at the last dry tail and is now missing (lost on a rollback / --recover?)" % f)
            else:
                notes.append("%s absent (none written yet)" % f)
            continue
        if f.endswith(".json"):
            try:
                json.load(open(p, encoding="utf-8"))
            except ValueError as ex:
                probs.append("%s does not parse: %s" % (f, str(ex)[:60]))
        now[f] = _sha(p)
        if f in prev and prev[f] != now[f]:
            notes.append("%s changed since the last dry tail" % f)
    if not probs or ctx.get("accept_ack_state"):
        os.makedirs(os.path.dirname(sp), exist_ok=True)
        merged = dict(prev) if not ctx.get("accept_ack_state") else {}
        merged.update(now)
        json.dump(merged, open(sp, "w", encoding="utf-8", newline="\n"), indent=1, sort_keys=True)
    return (not probs), "; ".join(probs + notes) or "%d ack input file(s) recorded" % len(now)


BUILTINS = {"register_coverage": b_register_coverage, "ci_list_sync": b_ci_list_sync, "ack_inputs": b_ack_inputs}


# ------------------------------------------------------------------------------------------------ runners
def _env(ctx):
    env = dict(os.environ)
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if ctx.get("raw_dir"):
        env["XT_RAW_DIR"] = ctx["raw_dir"]
    return env


def _run(cmd, ctx, log):
    cmd = [sys.executable if c in ("python3", "python") else c for c in cmd]
    with open(log, "w", encoding="utf-8") as lf:
        return subprocess.run(cmd, cwd=ctx["root"], env=_env(ctx), stdout=lf, stderr=subprocess.STDOUT).returncode


def _tail(log, n=3):
    try:
        return " | ".join(x.strip()[:160] for x in open(log, encoding="utf-8", errors="replace").read().splitlines()[-n:])
    except OSError:
        return ""


def run_check(cid, c, ctx):
    """-> (status, detail). status in PASS FAIL SKIP DISCOVERY."""
    k = c["kind"]
    out = ctx["outdir"]
    log = os.path.join(out, cid + ".log")
    if k == "discovery":
        return "DISCOVERY", "the --collect-stops run on the real data: " + " ".join(c.get("cmd", []))
    if k == "builtin":
        ok, detail = BUILTINS[cid](ctx)
        return ("SKIP" if ok is None else "PASS" if ok else "FAIL"), detail
    if k in ("command", "sandbox"):
        cmd = list(c["cmd"])
        if cid == "prescan":
            if not ctx.get("raw_dir") or not os.path.isdir(ctx["raw_dir"]):
                return "SKIP", "no raw directory (pass --raw-dir or set XT_RAW_DIR)"
            cmd += ["--raw-dir", ctx["raw_dir"], "--json", os.path.join(out, "prescan.json")]
            if ctx.get("config"):
                cmd += ["--config", ctx["config"]]
            if ctx.get("odo"):
                cmd += ["--odo", str(ctx["odo"])]
        elif cid == "static_preflight":
            cmd += ["--root", ctx["root"]]
        elif cid == "leaf_guard_report":
            cmd += ["--out", os.path.join(out, "leaf_guard_report.json")]
        rc = _run(cmd, ctx, log)
        return ("PASS" if rc == 0 else "FAIL"), ("rc=%d %s" % (rc, _tail(log))) if rc else ("rc=0 " + _tail(log, 1))
    if k == "test":
        bad = []
        for t in c["tests"]:
            rc = _run(["python3", t], ctx, os.path.join(out, "%s_%s.log" % (cid, os.path.basename(t)[:-3])))
            if rc:
                bad.append("%s rc=%d" % (t, rc))
        return ("FAIL" if bad else "PASS"), "; ".join(bad) or "%d test file(s)" % len(c["tests"])
    if k == "late":
        rc = _run(["python3", "tools/run_tail.py", "--stages", c["stage"], "--root", ctx["root"]], ctx, log)
        return ("PASS" if rc == 0 else "FAIL"), ("rc=%d %s" % (rc, _tail(log))) if rc else "green"
    return "SKIP", "unknown kind %s" % k


def verdict(results, checks):
    blocking = [r for r in results if checks[r["id"]].get("blocking")]
    if any(r["status"] == "FAIL" for r in blocking):
        return "NO-GO", 1
    if any(r["status"] == "SKIP" for r in blocking):
        return "INCOMPLETE", 3
    return "GO", 0


def class_rows(reg, results):
    by = {r["id"]: r["status"] for r in results}
    rows = []
    for c in reg["classes"]:
        pre = [k for k in c["checks"] if reg["checks"][k]["kind"] != "discovery"]
        st = [by.get(k, "NOT-RUN") for k in pre]
        if any(s == "FAIL" for s in st):
            state = "FAIL (" + ", ".join(k for k, s in zip(pre, st) if s == "FAIL") + ")"
        elif pre and all(s == "PASS" for s in st):
            state = "ok" + (" + awaits discovery run" if c["status"] != "caught" else "")
        elif not pre:
            state = "awaits discovery run"
        else:
            state = "NOT RUN (" + ", ".join(k for k, s in zip(pre, st) if s != "PASS") + ")"
        rows.append((c["id"], c["status"], state))
    return rows


def main(argv):
    opts, flags, i = {}, set(), 0
    with_val = {"--root", "--register", "--raw-dir", "--config", "--odo", "--only", "--skip"}
    bool_flags = {"--fast", "--with-sandbox", "--list", "--accept-ack-state"}
    while i < len(argv):
        if argv[i] in with_val and i + 1 < len(argv):
            opts[argv[i]] = argv[i + 1]
            i += 2
        elif argv[i] in bool_flags:
            flags.add(argv[i])
            i += 1
        else:
            print(__doc__)
            return 2
    root = os.path.abspath(opts.get("--root") or os.path.join(HERE, ".."))
    register = opts.get("--register") or os.path.join(root, "analyses", "ingest_failure_classes.json")
    import guard_paths as GP
    live = GP.live_run(root)
    if live:
        print("dry_tail: release run %s is live (runs/.release.lock): not starting" % live, file=sys.stderr)
        return 5
    reg = json.load(open(register, encoding="utf-8"))
    checks = reg["checks"]
    only = [x for x in opts.get("--only", "").split(",") if x]
    skip = set(x for x in opts.get("--skip", "").split(",") if x)
    chosen = [k for k in sorted(checks, key=lambda k: (ORDER.index(checks[k]["kind"]), list(checks).index(k)))
              if (not only or k in only) and k not in skip
              and not ("--fast" in flags and checks[k]["kind"] in ("test", "late")) and not (checks[k]["kind"] == "sandbox" and "--with-sandbox" not in flags)]
    if "--list" in flags:
        for k in chosen:
            print("%-18s %-9s %s" % (k, checks[k]["kind"], checks[k].get("description", "")[:100]))
        return 0
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    outdir = os.path.join(root, "runs", "dry_tail", ts)
    os.makedirs(outdir, exist_ok=True)
    ctx = {"root": root, "register": register, "outdir": outdir, "raw_dir": opts.get("--raw-dir") or os.environ.get("XT_RAW_DIR") or (os.path.join(root, "raw") if os.path.isdir(os.path.join(root, "raw")) else None),
           "config": opts.get("--config"), "odo": opts.get("--odo"), "accept_ack_state": "--accept-ack-state" in flags}
    results = []
    for k in chosen:
        t0 = time.time()
        try:
            status, detail = run_check(k, checks[k], ctx)
        except Exception as ex:                                  # a check that crashes is a failed check, never a silent pass
            status, detail = "FAIL", "crashed: %r" % (ex,)
        results.append({"id": k, "kind": checks[k]["kind"], "status": status, "seconds": round(time.time() - t0, 1), "detail": detail[:400], "blocking": bool(checks[k].get("blocking"))})
        print("dry_tail: %-18s %-9s %-9s %5.0f s  %s" % (k, checks[k]["kind"], status, time.time() - t0, detail[:110]), flush=True)
    v, rc = verdict(results, checks)
    print("\n%-18s %-9s %-9s %s" % ("check", "kind", "result", "blocking"))
    for r in results:
        print("%-18s %-9s %-9s %s" % (r["id"], r["kind"], r["status"], "yes" if r["blocking"] else "no"))
    rows = class_rows(reg, results)
    print("\n%-38s %-15s %s" % ("failure class", "declared", "state in this run"))
    for r in rows:
        print("%-38s %-15s %s" % r)
    print("\ndry_tail verdict: %s (exit %d). %d class(es) still wait for the discovery run." % (v, rc, sum(1 for r in rows if "awaits discovery" in r[2])))
    json.dump({"verdict": v, "exit": rc, "results": results, "classes": [{"id": a, "declared": b, "state": c} for a, b, c in rows]}, open(os.path.join(outdir, "summary.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
