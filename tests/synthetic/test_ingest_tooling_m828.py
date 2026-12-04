"""M828 (tooling milestone, spec analyses/M828_spec.md): checkpoint-chain changes of tools/run_ingest.py on a toy chain in a temp root (no real ingestion).
R1a gate stages: a stage flagged "gate": true writes no data, so its code is not part of the keys of later stages; a changed gate re-runs at its own position (restore stops before it; a gate that always
re-runs on resume, static_preflight, needs no check); a gate that writes a file ends the chain (fail closed). Audit findings (blind review 2026-12-03): the code hash stays byte-exact (a stage may write its
own source text into the payload), a decision file read through a run-time path is hashed as a declared stage input, .jsx files are followed by the closure walk, dump_tabs re-runs on resume.
R3a: the explicit ack-input list. R6: a collect pass keeps the checkpoints of its clean prefix. R7: the live-run edit guard (guard_paths). Negative controls: a data-stage edit still restarts at that stage."""
import json, os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_ingest_checkpoint as T

REPO = T.REPO


def stages(spec):
    """spec: list of (id, gate, out) -> stage dicts; a gate has no output file."""
    out = []
    for sid, gate, o in spec:
        s = {"id": sid, "title": sid, "cmd": ["python3", "tools/%s.py" % sid]}
        if o:
            s["outputs"] = [o]
        if gate:
            s["gate"] = True
        out.append(s)
    return out


C_PY = "import toylib\nfail = open('tools/c_flag.txt').read().strip() == 'FAIL'\ntoylib.run('c', 'data/b.txt', 'data/c.txt', fail)\n"      # fails while the flag says FAIL (a green run discards its chain)
B_IMPORT = "import toylib2\n"          # stage b depends on the shared module toylib2
GATE_PY = "import toylib\ntoylib.log('%s')\n"
DATA_PY = "import toylib\ntoylib.run('%s', '%s', '%s')\n"


def setup(root, spec, srcs):
    T.setup(root)
    T.write(os.path.join(root, "tools", "toylib.py"), T.STAGE + "def log(name):\n    open(LOG, 'a').write(name + '\\n')\n")
    T.write(os.path.join(root, "tools", "ingest_stages.json"), json.dumps({"stages": stages(spec)}))
    for sid, body in srcs.items():
        T.write(os.path.join(root, "tools", sid + ".py"), body)
    T.write(os.path.join(root, "tools", "c_flag.txt"), "FAIL")


def part_chain():
    tmp = tempfile.mkdtemp(prefix="xt_m828_")
    try:
        root, logd = os.path.join(tmp, "root"), os.path.join(tmp, "log")
        os.makedirs(logd)
        L = lambda n: os.path.join(logd, n + ".log")
        spec = [("a", False, "data/a.txt"), ("g", True, None), ("b", False, "data/b.txt"), ("c", False, "data/c.txt")]
        srcs = {"a": DATA_PY % ("a", "data/in.txt", "data/a.txt"), "g": GATE_PY % "g", "b": B_IMPORT + DATA_PY % ("b", "data/a.txt", "data/b.txt"), "c": C_PY}
        setup(root, spec, srcs)
        rc, st, _ = T.run(root, L("1"))
        assert rc == 1 and T.executed(L("1")) == ["a", "g", "b", "c"], (rc, T.executed(L("1")))
        # (1) edit the gate's code: restore stops before it (a is restored), g, b, c re-run: the gate is re-decided at its own position
        T.write(os.path.join(root, "tools", "g.py"), GATE_PY % "g" + "toylib.log('g-edited')\n")
        rc, st, _ = T.run(root, L("2"))
        assert rc == 1 and T.executed(L("2")) == ["g", "g-edited", "b", "c"] and st["checkpoint"]["restoredStages"] == 1, (T.executed(L("2")), st["checkpoint"])
        # (2) a later edit of a DATA stage restores a and g (the gate's code term is constant) and re-runs b and c only
        T.write(os.path.join(root, "tools", "b.py"), B_IMPORT + DATA_PY % ("b", "data/a.txt", "data/b.txt") + "# not a comment-only edit below\nX = 2\n")
        rc, st, _ = T.run(root, L("3"))
        assert rc == 1 and T.executed(L("3")) == ["b", "c"] and st["checkpoint"]["restoredStages"] == 2, (T.executed(L("3")), st["checkpoint"])
        # (3) negative control: a data stage edit before the gate still re-runs everything from that stage, including the later gate-free stages
        T.write(os.path.join(root, "tools", "a.py"), DATA_PY % ("a", "data/in.txt", "data/a.txt") + "Y = 3\n")
        rc, st, _ = T.run(root, L("4"))
        assert rc == 1 and T.executed(L("4")) == ["a", "g", "g-edited", "b", "c"], T.executed(L("4"))     # g.py still carries the step-1 edit (its second log line)
        # (4) audit: the code hash is byte-exact: a comment-only edit re-runs the stage (a stage may write its own source text or docstring into the payload)
        T.write(os.path.join(root, "tools", "a.py"), '"""a docstring"""\n# a comment\n' + DATA_PY % ("a", "data/in.txt", "data/a.txt") + "Y = 3  # trailing comment\n")
        rc, st, _ = T.run(root, L("5"))
        assert rc == 1 and T.executed(L("5")) == ["a", "g", "g-edited", "b", "c"], T.executed(L("5"))
        # (5) a code change in a shared module re-runs its dependants only (a and the gate are restored)
        T.write(os.path.join(root, "tools", "toylib2.py"), "X = 2\n")
        rc, st, _ = T.run(root, L("6"))
        assert rc == 1 and T.executed(L("6")) == ["b", "c"] and st["checkpoint"]["restoredStages"] == 2, (T.executed(L("6")), st["checkpoint"])
        # (6) a gate flagged "gate" that WRITES a file ends the chain (fail closed): its later stages are not checkpointed
        shutil.rmtree(os.path.join(root, "data")); T.write(os.path.join(root, "data", "in.txt"), "in")
        T.write(os.path.join(root, "tools", "g.py"), GATE_PY % "g" + "os = __import__('os'); os.makedirs('data', exist_ok=True); open('data/gate_wrote.txt', 'w').write('x')\n")
        rc, st, _ = T.run(root, L("7"), "--fresh")
        assert rc == 1 and any("gate stage g wrote" in n for n in st["checkpoint"]["notes"]), st.get("checkpoint")
        rc, st, _ = T.run(root, L("8"))
        assert rc == 1 and T.executed(L("8")) == ["g", "b", "c"] and st["checkpoint"]["restoredStages"] == 1, (T.executed(L("8")), st["checkpoint"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_pre_data_gate():
    tmp = tempfile.mkdtemp(prefix="xt_m828b_")
    try:
        root, logd = os.path.join(tmp, "root"), os.path.join(tmp, "log")
        os.makedirs(logd)
        L = lambda n: os.path.join(logd, n + ".log")
        spec = [("pg", True, None), ("a", False, "data/a.txt"), ("b", False, "data/b.txt"), ("c", False, "data/c.txt")]
        srcs = {"pg": GATE_PY % "pg", "a": DATA_PY % ("a", "data/in.txt", "data/a.txt"), "b": DATA_PY % ("b", "data/a.txt", "data/b.txt"), "c": C_PY}
        setup(root, spec, srcs)
        sj = os.path.join(root, "tools", "ingest_stages.json")
        sd = json.load(open(sj, encoding="utf-8"))
        sd["stages"][0]["rerun_on_resume"] = True               # like static_preflight: a pre-data gate that always runs on a resume
        T.write(sj, json.dumps(sd))
        rc, st, _ = T.run(root, L("1"))
        assert rc == 1 and T.executed(L("1")) == ["pg", "a", "b", "c"], T.executed(L("1"))
        # the gate always re-runs on a resume and its edit does not cut the restored prefix
        T.write(os.path.join(root, "tools", "pg.py"), GATE_PY % "pg" + "toylib.log('pg-edited')\n")
        rc, st, _ = T.run(root, L("2"))
        assert rc == 1 and T.executed(L("2")) == ["pg", "pg-edited", "c"] and st["checkpoint"]["restoredStages"] == 3, (T.executed(L("2")), st["checkpoint"])
        assert [s["status"] for s in st["stages"]] == ["ok", "restored_from_checkpoint", "restored_from_checkpoint", "gate_failed"], st["stages"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_collect_prefix():
    tmp = tempfile.mkdtemp(prefix="xt_m828c_")
    try:
        root, logd = os.path.join(tmp, "root"), os.path.join(tmp, "log")
        os.makedirs(logd)
        L = lambda n: os.path.join(logd, n + ".log")
        spec = [("a", False, "data/a.txt"), ("b", False, "data/b.txt"), ("c", False, "data/c.txt"), ("d", False, "data/d.txt")]
        srcs = {"a": DATA_PY % ("a", "data/in.txt", "data/a.txt"), "b": DATA_PY % ("b", "data/a.txt", "data/b.txt"),
                "c": "import toylib\ntoylib.run('c', 'data/b.txt', 'data/c.txt', True)\n", "d": DATA_PY % ("d", "data/a.txt", "data/d.txt")}
        setup(root, spec, srcs)
        pre = T.tree_hash(root)
        rc, st, _ = T.run(root, L("1"), "--collect-stops", "--continue-on-gate-failure")
        assert rc == 7 and T.tree_hash(root) == pre, (rc, "collect pass rolls back")
        # the prefix before the first collected failure (a, b) was checkpointed; c and d (at / after it) were not: a real run after the fix restores a and b
        T.write(os.path.join(root, "tools", "c.py"), DATA_PY % ("c", "data/b.txt", "data/c.txt"))          # the fix is a code edit of stage c
        rc, st, _ = T.run(root, L("2"))
        assert rc == 0 and T.executed(L("2")) == ["c", "d"] and st["checkpoint"]["restoredStages"] == 2, (T.executed(L("2")), st.get("checkpoint"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_ack_and_guard():
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import release_journal as RJ, guard_paths as GP
    assert RJ.is_ack_input("analyses/M713/accepted_failure_pattern.json") and RJ.is_ack_input("analyses/leaf_guard_rules.json")
    assert RJ.is_ack_input("analyses/M827_gtr_flip_ack.json")
    assert not RJ.is_ack_input("analyses/M713/other_result.json") and not RJ.is_ack_input("summary_arrays.json")           # negative controls
    assert GP.pid_alive(os.getpid()) and not GP.pid_alive(2 ** 22 + 12345) and not GP.pid_alive(0)
    tmp = tempfile.mkdtemp(prefix="xt_m828d_")
    try:
        root = os.path.join(tmp, "repo")
        os.makedirs(os.path.join(root, "runs"))
        os.makedirs(os.path.join(root, "tools"))
        T.write(os.path.join(root, "tools", "ack_inputs.json"), "{}")
        p = os.path.join(root, "runs", ".release.lock")
        outside = os.path.join(tmp, "elsewhere.txt")
        T.write(p, json.dumps({"run": "R1", "pid": os.getpid()}))
        assert GP.blocked_by_run(os.path.join(root, "semantic_gate.py"), root) == "R1"                    # a live run blocks an edit of repository code
        assert GP.blocked_by_run(os.path.join(root, "tools", "ack_inputs.json"), root) is None and GP.blocked_by_run(outside, root) is None
        assert GP.blocked_by_run(os.path.join(root, "analyses", "M827_gtr_flip_ack.json"), root) is None   # ack inputs stay editable
        T.write(p, json.dumps({"run": "R2", "pid": 2 ** 22 + 12345}))
        assert GP.blocked_by_run(os.path.join(root, "semantic_gate.py"), root) is None                    # a dead pid (a crashed run) does not block
        os.remove(p)
        assert GP.blocked_by_run(os.path.join(root, "semantic_gate.py"), root) is None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_run_tail():
    import subprocess
    tmp = tempfile.mkdtemp(prefix="xt_m828e_")
    try:
        root = os.path.join(tmp, "root")
        T.setup(root)
        for f in ("run_tail.py", "guard_paths.py", "ack_inputs.json"):
            shutil.copy(os.path.join(REPO, "tools", f), os.path.join(root, "tools", f))
        T.write(os.path.join(root, "tools", "g_ok.py"), "pass\n")
        T.write(os.path.join(root, "tools", "g_bad.py"), "import sys\nsys.exit(1)\n")
        T.write(os.path.join(root, "tools", "g_wr.py"), "open('data/written_by_gate.txt', 'w').write('x')\n")
        T.write(os.path.join(root, "tools", "ingest_stages.json"), json.dumps({"stages": [
            {"id": "g_ok", "title": "g", "cmd": ["python3", "tools/g_ok.py"], "gate": True}, {"id": "g_bad", "title": "g", "cmd": ["python3", "tools/g_bad.py"], "gate": True},
            {"id": "g_wr", "title": "g", "cmd": ["python3", "tools/g_wr.py"], "gate": True}, {"id": "dat", "title": "d", "cmd": ["python3", "tools/a.py"]}]}))
        R = lambda *a: subprocess.run([sys.executable, os.path.join(root, "tools", "run_tail.py")] + list(a), cwd=root, capture_output=True, text=True).returncode
        assert R("--stages", "g_ok") == 0
        assert R("--stages", "g_ok,g_bad") == 1                         # a failing gate
        assert R("--stages", "g_wr") == 4                               # a gate that changes the data state: fail closed
        assert R("--stages", "dat") == 2                                # a non-gate stage is refused
        T.write(os.path.join(root, "runs", ".release.lock"), json.dumps({"run": "R", "pid": os.getpid()}))
        assert R("--stages", "g_ok") == 5                               # a live run: not started
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_audit_regressions():
    """Findings of the blind review (2026-12-03), each with a negative control."""
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import ingest_checkpoint as ICP
    # (a) a decision file read through a run-time path is a declared stage input: an edit changes the code term of that stage and of no other stage
    tmp = tempfile.mkdtemp(prefix="xt_m828f_")
    try:
        T.write(os.path.join(tmp, "tools", "s.py"), "pass")
        T.write(os.path.join(tmp, ICP.ACCEPTED_PATTERN), '{"gates": ["G-S2"]}')
        T.write(os.path.join(tmp, "analyses", "other.json"), "{}")
        sr = {"id": "scenario_refresh", "cmd": ["python3", "tools/s.py"]}
        ot = {"id": "other_stage", "cmd": ["python3", "tools/s.py"]}
        h1, o1 = ICP.Checkpoints(tmp, [sr]).code_hash(sr), ICP.Checkpoints(tmp, [ot]).code_hash(ot)
        T.write(os.path.join(tmp, ICP.ACCEPTED_PATTERN), '{"gates": ["G-S2", "G-S2b"]}')
        h2, o2 = ICP.Checkpoints(tmp, [sr]).code_hash(sr), ICP.Checkpoints(tmp, [ot]).code_hash(ot)
        assert h1 != h2 and o1 == o2, "pattern edit must change scenario_refresh only"
        T.write(os.path.join(tmp, "analyses", "other.json"), '{"x": 1}')
        assert ICP.Checkpoints(tmp, [sr]).code_hash(sr) == h2                       # control: an unrelated data file does not
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # (b) real repository: every listed decision file is covered by at least one stage (closure, declared input or masked input), so an edit can never be restored over
    stg = json.load(open(os.path.join(REPO, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]
    cp = ICP.Checkpoints(REPO, stg)
    covered = set(f for v in ICP.STAGE_INPUTS.values() for f in v) | set(f for v in ICP.MASKED_INPUTS.values() for f in v)
    for s in stg:
        for a in s["cmd"]:
            r = cp._resolve(a.replace(chr(92), "/")) if ICP._PATH_RE.match(a) else None
            if r and ICP.is_codelike(r) and r not in ICP.NO_CODE_HASH:
                covered |= set(cp.closure(r, tuple(ICP.NARROW_VIEWS.get(s["id"], {}))))
    for f in json.load(open(os.path.join(REPO, "tools", "ack_inputs.json"), encoding="utf-8"))["files"]:
        assert f in covered, "ack input %s is in no stage code hash: an edit would be restored over" % f
    assert "analyses/M713/accepted_failure_pattern.json" in covered and "xtrail_summary.jsx" in covered      # .jsx is followed (build_html, dump_tabs, jsdom read it)
    # (c) the stage that writes tabtext/ (outside the data state) re-runs on every resume; the gate stages are the ones declared
    ds = [s for s in stg if s["id"] == "dump_tabs"][0]
    assert ds.get("rerun_on_resume") is True
    assert [s["id"] for s in stg if s.get("gate")] == ["static_preflight", "preflight", "semantic_gate", "jsdom", "release_check"]
    # (d) the edit guard blocks a path it cannot normalise while a run is live (and lets it through without a run)
    import guard_paths as GP
    tmp = tempfile.mkdtemp(prefix="xt_m828g_")
    try:
        root = os.path.join(tmp, "repo")
        T.write(os.path.join(root, "runs", ".release.lock"), json.dumps({"run": "R9", "pid": os.getpid()}))
        assert GP.blocked_by_run(os.path.join(root, "x" + chr(0) + "y.py"), root) == "R9"
        assert GP.blocked_by_run(os.path.join(root, "tools", "..", "semantic_gate.py"), root) == "R9"        # a spelling with ..
        os.remove(os.path.join(root, "runs", ".release.lock"))
        assert GP.blocked_by_run(os.path.join(root, "x" + chr(0) + "y.py"), root) is None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    part_chain()
    part_pre_data_gate()
    part_collect_prefix()
    part_ack_and_guard()
    part_run_tail()
    part_audit_regressions()
    print("OK test_ingest_tooling_m828")


if __name__ == "__main__":
    main()
