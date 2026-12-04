"""M829 (R5, spec analyses/M829_spec.md): tools/dry_tail.py on a toy root (never the real tree): builtin, command, test and late checks run, the go / no-go table and the coverage matrix are printed and
summary.json is written under runs/dry_tail/. Verdicts: GO (0), NO-GO (1, a blocking check failed), INCOMPLETE (3, a blocking check was skipped), 5 with a live run, 2 for bad arguments. A non-blocking failure does not
block; a discovery check is listed and never started; the sandbox check only runs with --with-sandbox; a lost acknowledgement file is reported (ack loss on --recover). Negative controls for each verdict."""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_ingest_checkpoint as T

REPO = T.REPO
sys.path.insert(0, os.path.join(REPO, "tools"))

REGISTER = {
    "schema": 1, "title": "toy", "rule": "every new failure adds a row", "observedFailedStages": {"g_bad": 1},
    "checks": {
        "register_coverage": {"kind": "builtin", "blocking": True},
        "ci_list_sync": {"kind": "builtin", "blocking": True},
        "ack_inputs": {"kind": "builtin", "blocking": True},
        "okcmd": {"kind": "command", "cmd": ["python3", "tools/ok.py"], "blocking": True},
        "prescan": {"kind": "command", "cmd": ["python3", "tools/ok.py"], "blocking": True},
        "softfail": {"kind": "command", "cmd": ["python3", "tools/bad.py"], "blocking": False},
        "tests_ok": {"kind": "test", "tests": ["tests/synthetic/t_ok.py"], "blocking": True},
        "late_ok": {"kind": "late", "stage": "g_ok", "blocking": True},
        "sandbox": {"kind": "sandbox", "cmd": ["python3", "tools/bad.py"], "blocking": False},
        "disc": {"kind": "discovery", "cmd": ["python3", "tools/run_ingest.py", "--collect-stops"], "blocking": False}},
    "classes": [
        {"id": "c_caught", "title": "x", "stages": ["g_bad"], "checks": ["okcmd", "tests_ok", "late_ok"], "status": "caught"},
        {"id": "c_disc", "title": "y", "stages": [], "checks": ["ack_inputs", "disc"], "status": "discovery_only", "residual": "needs data"},
        {"id": "c_prescan", "title": "z", "stages": [], "checks": ["prescan"], "status": "caught"}]}


def build(tmp):
    root = os.path.join(tmp, "root")
    T.setup(root)
    for f in ("dry_tail.py", "failure_register.py", "guard_paths.py", "run_tail.py"):
        shutil.copy(os.path.join(REPO, "tools", f), os.path.join(root, "tools", f))
    T.write(os.path.join(root, "tools", "ok.py"), "print('ok')\n")
    T.write(os.path.join(root, "tools", "bad.py"), "import sys\nprint('bad')\nsys.exit(1)\n")
    T.write(os.path.join(root, "tools", "g_ok.py"), "pass\n")
    T.write(os.path.join(root, "tools", "ingest_stages.json"), json.dumps({"stages": [
        {"id": "g_ok", "title": "g", "cmd": ["python3", "tools/g_ok.py"], "gate": True}, {"id": "g_bad", "title": "g", "cmd": ["python3", "tools/bad.py"], "gate": True}]}))
    T.write(os.path.join(root, "tools", "ack_inputs.json"), json.dumps({"files": ["analyses/ack_a.json", "analyses/ack_b.json"]}))
    T.write(os.path.join(root, "analyses", "ack_a.json"), "{}")
    T.write(os.path.join(root, "tests", "synthetic", "t_ok.py"), "print('t')\n")
    T.write(os.path.join(root, ".github", "workflows", "ci.yml"), "run: |\n  python tests/synthetic/t_ok.py\n")
    import failure_register as FR
    reg = json.loads(json.dumps(REGISTER))
    reg["classes"] += [{"id": r, "title": r, "stages": [], "checks": ["okcmd"], "status": "caught"} for r in FR.REQUIRED_CLASSES]       # the toy register must satisfy the required-class rule too
    T.write(os.path.join(root, "analyses", "ingest_failure_classes.json"), json.dumps(reg))
    return root


def run(root, *args, env=None):
    e = dict(os.environ, PYTHONUTF8="1")
    e.pop("XT_RAW_DIR", None)
    e.update(env or {})
    r = subprocess.run([sys.executable, os.path.join(root, "tools", "dry_tail.py"), "--root", root] + list(args), cwd=root, env=e, capture_output=True, text=True, encoding="utf-8")
    d = os.path.join(root, "runs", "dry_tail")
    runs = sorted(x for x in os.listdir(d) if x[0].isdigit()) if os.path.isdir(d) else []
    summ = json.load(open(os.path.join(d, runs[-1], "summary.json"), encoding="utf-8")) if runs and os.path.isfile(os.path.join(d, runs[-1], "summary.json")) else None
    return r.returncode, r.stdout + r.stderr, summ


def status(summ, cid):
    return next(r["status"] for r in summ["results"] if r["id"] == cid)


def part_verdicts():
    tmp = tempfile.mkdtemp(prefix="xt_m829d_")
    try:
        root = build(tmp)
        raw = os.path.join(tmp, "raw")
        os.makedirs(raw)
        rc, out, s = run(root, "--raw-dir", raw)
        assert rc == 0 and s["verdict"] == "GO", (rc, out[-900:])
        assert status(s, "softfail") == "FAIL" and status(s, "disc") == "DISCOVERY" and "sandbox" not in [r["id"] for r in s["results"]], "non-blocking failure, discovery listed, sandbox opt-in"
        assert {c["id"]: c["state"] for c in s["classes"]}["c_disc"] == "awaits discovery run" or "awaits" in {c["id"]: c["state"] for c in s["classes"]}["c_disc"]
        assert "failure class" in out and "dry_tail verdict: GO" in out
        # --with-sandbox starts the sandbox check (a failing non-blocking one: verdict unchanged)
        rc, out, s = run(root, "--raw-dir", raw, "--with-sandbox")
        assert rc == 0 and status(s, "sandbox") == "FAIL"
        # NO-GO: a blocking check fails (a failing late gate) ; the class that names it shows the failure
        T.write(os.path.join(root, "tools", "g_ok.py"), "import sys\nsys.exit(1)\n")
        rc, out, s = run(root, "--raw-dir", raw)
        assert rc == 1 and s["verdict"] == "NO-GO" and status(s, "late_ok") == "FAIL", (rc, out[-600:])
        assert {c["id"]: c["state"] for c in s["classes"]}["c_caught"].startswith("FAIL (late_ok")
        T.write(os.path.join(root, "tools", "g_ok.py"), "pass\n")
        # INCOMPLETE: a blocking check is skipped (no raw directory)
        rc, out, s = run(root, "--raw-dir", os.path.join(tmp, "no_such_raw"))
        assert rc == 3 and s["verdict"] == "INCOMPLETE" and status(s, "prescan") == "SKIP", (rc, out[-600:])
        assert {c["id"]: c["state"] for c in s["classes"]}["c_prescan"].startswith("NOT RUN")
        # --fast leaves out the test and late checks; --only / --skip / --list
        rc, out, s = run(root, "--raw-dir", raw, "--fast")
        assert rc == 0 and "tests_ok" not in [r["id"] for r in s["results"]] and "late_ok" not in [r["id"] for r in s["results"]]
        rc, out, s = run(root, "--raw-dir", raw, "--only", "okcmd")
        assert rc == 0 and [r["id"] for r in s["results"]] == ["okcmd"]
        rc, out, _ = run(root, "--list")
        assert rc == 0 and "okcmd" in out and "disc" in out
        assert run(root, "--bogus")[0] == 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_builtins():
    tmp = tempfile.mkdtemp(prefix="xt_m829e_")
    try:
        root = build(tmp)
        raw = os.path.join(tmp, "raw")
        os.makedirs(raw)
        # ack loss: the file existed at the first dry tail, then disappears (a rollback deleted it)
        rc, out, s = run(root, "--raw-dir", raw, "--fast")
        assert rc == 0 and "ack_b.json absent (none written yet)" in next(r["detail"] for r in s["results"] if r["id"] == "ack_inputs"), out[-500:]      # a never-written file is a note, not a failure
        os.remove(os.path.join(root, "analyses", "ack_a.json"))
        rc, out, s = run(root, "--raw-dir", raw, "--fast")
        assert rc == 1 and status(s, "ack_inputs") == "FAIL" and "now missing" in next(r["detail"] for r in s["results"] if r["id"] == "ack_inputs"), out[-500:]
        rc, out, s = run(root, "--raw-dir", raw, "--fast")                 # the loss is reported again (the recorded state is not overwritten by a failing run)
        assert rc == 1
        rc, out, s = run(root, "--raw-dir", raw, "--fast", "--accept-ack-state")
        assert rc == 1                                                        # accepting writes the new state, this run still reports
        rc, out, s = run(root, "--raw-dir", raw, "--fast")
        assert rc == 0, out[-500:]
        # a file that never existed is a note, not a failure; an unparseable ack file is a failure
        T.write(os.path.join(root, "analyses", "ack_b.json"), "{not json")
        rc, out, s = run(root, "--raw-dir", raw, "--fast")
        assert rc == 1 and "does not parse" in next(r["detail"] for r in s["results"] if r["id"] == "ack_inputs")
        T.write(os.path.join(root, "analyses", "ack_b.json"), "{}")
        # ci list sync: a register test missing from ci.yml, a ci.yml line naming a missing file
        T.write(os.path.join(root, ".github", "workflows", "ci.yml"), "run: |\n  python tests/synthetic/other.py\n")
        rc, out, s = run(root, "--raw-dir", raw, "--fast")
        d = next(r["detail"] for r in s["results"] if r["id"] == "ci_list_sync")
        assert rc == 1 and "names a missing test" in d and "not in the ci.yml list" in d, d
        T.write(os.path.join(root, ".github", "workflows", "ci.yml"), "run: |\n  python tests/synthetic/t_ok.py\n")
        # register coverage: a check removed from a class breaks the builtin
        reg = json.load(open(os.path.join(root, "analyses", "ingest_failure_classes.json"), encoding="utf-8"))
        reg["classes"][0]["checks"] = []
        T.write(os.path.join(root, "analyses", "ingest_failure_classes.json"), json.dumps(reg))
        rc, out, s = run(root, "--raw-dir", raw, "--fast")
        assert rc == 1 and status(s, "register_coverage") == "FAIL"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_live_lock():
    tmp = tempfile.mkdtemp(prefix="xt_m829l_")
    try:
        root = build(tmp)
        T.write(os.path.join(root, "runs", ".release.lock"), json.dumps({"run": "R1", "pid": os.getpid()}))
        rc, out, s = run(root, "--fast")
        assert rc == 5 and "is live" in out and not os.path.isdir(os.path.join(root, "runs", "dry_tail")), (rc, out)
        T.write(os.path.join(root, "runs", ".release.lock"), json.dumps({"run": "R2", "pid": 2 ** 22 + 12345}))
        assert run(root, "--fast")[0] in (0, 3), "a dead pid does not block"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_real_register():
    """The real register has a check for every class and the dry tail lists them (no run: the real tree is not touched)."""
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "dry_tail.py"), "--list"], cwd=REPO, capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PYTHONUTF8="1"))
    assert r.returncode == 0, r.stderr
    for cid in ("prescan", "static_preflight", "ack_inputs", "semantic_gate", "jsdom", "release_check", "chain_keys", "collect_pass"):
        assert cid in r.stdout, cid
    assert "sandbox_preflight" not in r.stdout, "the sandbox check is opt-in"


def main():
    part_verdicts()
    part_builtins()
    part_live_lock()
    part_real_register()
    print("OK test_dry_tail")


if __name__ == "__main__":
    main()
