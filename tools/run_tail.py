#!/usr/bin/env python3
"""M828 (R10): re-run the late GATE stages of tools/ingest_stages.json (stages flagged "gate": true: semantic_gate, jsdom, release_check by default) on the CURRENT tree, outside a release run.

Use after a gate stop, on the state a --keep-on-failure run left behind: fix the cause, run this until it is green (about 13 minutes), and only then start the real run (resume restores the chain up
to the failing stage). Gate stages write no data by definition, so the tool measures the data state (tools/ingest_checkpoint scan) before and after and reports exit 4 if a gate changed it
(a gate that writes files would also end the checkpoint chain: fail closed). It refuses to start while a release run is live (runs/.release.lock with a living pid).
Logs: runs/tail/<UTC timestamp>/<stage>.log and summary.json (runs/ is outside the data state).
Usage: python tools/run_tail.py [--stages semantic_gate,jsdom,release_check] [--root DIR]
Exit: 0 all green, 1 a gate failed, 4 a gate changed the data state, 5 a live run holds the lock, 2 bad arguments."""
import datetime as dt, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
DEFAULT = ("semantic_gate", "jsdom", "release_check")


def main(argv):
    root = os.path.abspath(os.path.join(HERE, ".."))
    names = list(DEFAULT)
    i = 0
    while i < len(argv):
        if argv[i] == "--stages" and i + 1 < len(argv):
            names = [x for x in argv[i + 1].split(",") if x]
            i += 2
        elif argv[i] == "--root" and i + 1 < len(argv):
            root = os.path.abspath(argv[i + 1])
            i += 2
        else:
            print(__doc__)
            return 2
    import guard_paths as GP
    run = GP.live_run(root)
    if run:
        print("run_tail: release run %s is live (runs/.release.lock): not starting" % run, file=sys.stderr)
        return 5
    stages = {s["id"]: s for s in json.load(open(os.path.join(root, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]}
    bad = [n for n in names if n not in stages or not stages[n].get("gate")]
    if bad:
        print("run_tail: not gate stages (only stages flagged \"gate\": true may run here): %s" % ", ".join(bad), file=sys.stderr)
        return 2
    import ingest_checkpoint as ICP
    cp = ICP.Checkpoints(root, [])
    before = cp.scan()[0]
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    outd = os.path.join(root, "runs", "tail", ts)
    os.makedirs(outd, exist_ok=True)
    env = dict(os.environ)
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    shim = os.path.join(root, "tools", "eol_shim")
    env["PYTHONPATH"] = shim + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    if os.path.isdir(os.path.join(root, "raw")):
        env["XT_RAW_DIR"] = os.path.join(root, "raw")
    results, rc_final = [], 0
    for n in names:
        s = stages[n]
        senv = dict(env)
        for k, v in (s.get("env") or {}).items():
            senv[k] = v.replace("$ROOT", root)
        cmd = [sys.executable if c in ("python3", "python") else c for c in s["cmd"]]
        t0 = time.time()
        with open(os.path.join(outd, n + ".log"), "w", encoding="utf-8") as lf:
            r = subprocess.run(cmd, cwd=root, env=senv, stdout=lf, stderr=subprocess.STDOUT)
        results.append({"id": n, "rc": r.returncode, "seconds": round(time.time() - t0, 1), "log": os.path.relpath(os.path.join(outd, n + ".log"), root).replace(os.sep, "/")})
        print("run_tail: %s rc=%d (%.0f s)" % (n, r.returncode, time.time() - t0), flush=True)
        if r.returncode != 0:
            rc_final = 1
            break
    after = cp.scan()[0]
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    if changed and rc_final == 0:
        rc_final = 4
    summary = {"stages": results, "dataStateChanged": changed[:20], "result": {0: "green", 1: "gate_failed", 4: "gate_changed_data_state"}[rc_final]}
    json.dump(summary, open(os.path.join(outd, "summary.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    print(json.dumps(summary))
    return rc_final


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
