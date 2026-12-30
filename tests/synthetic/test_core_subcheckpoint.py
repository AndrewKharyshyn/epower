"""M835 (R8): sub-checkpoint of the ingest_core arrays build (tools/core_subcheckpoint.py). Known-answer tests on a toy root:
resume after an injected late failure reproduces the byte-identical result of an uninterrupted run; any input / code / env change is a miss; a corrupt entry is a miss; fail-closed paths;
volatile stamp leaves do not break the key; a green real run is the only thing that removes the entry (run_ingest); the ingest_core closure holds the path-based imports; the leaf-guard rules are a stage input of prune_carried, not of ingest_core (C5, M991)."""
import json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import core_subcheckpoint as CSC
import ingest_checkpoint as ICP


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


STAGES = [{"id": "ingest_core", "title": "t", "cmd": ["python3", "tools/core_toy.py"]}]


def mk_root(tmp, name, inp="in"):
    root = os.path.join(tmp, name)
    write(os.path.join(root, "tools", "core_toy.py"), "import helper\n")
    write(os.path.join(root, "tools", "helper.py"), "X = 1\n")
    write(os.path.join(root, "data", "in.txt"), inp)
    write(os.path.join(root, "raw_manifest.json"), json.dumps({"snapshotId": "s", "generatedUtc": "t0", "files": [1]}))
    write(os.path.join(root, "summary_config.json"), json.dumps({"auditMetadata": {"determinism": {"generatedAt": "t0", "n": 1}}}))
    return root


def attempt(root, calls, fail_late=False, args=None, **kw):
    """One execution of the toy stage: cached build, then the always-run late step that writes out.json (and may fail)."""
    def build():
        calls.append(1)
        write(os.path.join(root, "data", "side.txt"), "side:" + read(os.path.join(root, "data", "in.txt")))      # a data file the build writes (delta)
        return {"v": read(os.path.join(root, "data", "in.txt")), "k": {"1": [1, 2], "nan": None}}
    res, info = CSC.run_cached(root, "ingest_core", args or {"a": 1}, build, stages=STAGES, **kw)
    if fail_late:
        raise RuntimeError("late failure")
    write(os.path.join(root, "out.json"), json.dumps(res, sort_keys=True))
    return info


def reset(root):
    """What the runner's journal rollback does between two executions of the stage: the tree returns to its pre-stage bytes."""
    for rel in (os.path.join("data", "side.txt"), "out.json"):
        if os.path.exists(os.path.join(root, rel)):
            os.remove(os.path.join(root, rel))


def tree(root):
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in ("runs", "__pycache__")]
        for f in files:
            p = os.path.join(d, f)
            out[os.path.relpath(p, root)] = open(p, "rb").read()
    return out


def main():
    tmp = tempfile.mkdtemp(prefix="xt_csc_")
    try:
        # 1. uninterrupted run vs run resumed after an injected late failure: byte-identical result and tree
        ref = mk_root(tmp, "ref"); c0 = []
        attempt(ref, c0)
        assert len(c0) == 1
        r = mk_root(tmp, "r"); c1 = []
        try:
            attempt(r, c1, fail_late=True)
            raise AssertionError("expected the injected failure")
        except RuntimeError:
            pass
        # journal rollback of the failed run (the runner restores the tree): remove what the failed attempt wrote
        os.remove(os.path.join(r, "data", "side.txt"))
        info = attempt(r, c1)
        assert len(c1) == 1 and info["hit"] and info["builtAt"], (c1, info)
        a, b = tree(ref), tree(r)
        assert {k: v for k, v in a.items()} == {k: v for k, v in b.items()}, sorted(set(a) ^ set(b))
        # 2. any input change is a miss: data file, code in the closure, build args, env
        for label, mut in (("data", lambda x: write(os.path.join(x, "data", "in.txt"), "other")),
                           ("code", lambda x: write(os.path.join(x, "tools", "helper.py"), "X = 2\n")),
                           ("closure-comment-free code edit of the stage script", lambda x: write(os.path.join(x, "tools", "core_toy.py"), "import helper\nY = 1\n"))):
            x = mk_root(tmp, "m_" + label.split()[0]); attempt(x, []); reset(x)
            mut(x); cc = []; i = attempt(x, cc)
            assert cc and not i["hit"], label
        x = mk_root(tmp, "m_args"); attempt(x, []); reset(x)
        cc = []; assert not attempt(x, cc, args={"a": 2})["hit"] and cc
        x = mk_root(tmp, "m_env"); attempt(x, []); reset(x)
        os.environ["XT_M835_TEST_VAR"] = "1"
        try:
            cc = []; assert not attempt(x, cc)["hit"] and cc
        finally:
            del os.environ["XT_M835_TEST_VAR"]
        # run-specific variables do not break the key
        x = mk_root(tmp, "m_runenv"); attempt(x, []); reset(x)
        os.environ["XT_RUN_STARTED_AT"] = "now"
        try:
            cc = []; assert attempt(x, cc)["hit"] and not cc
        finally:
            del os.environ["XT_RUN_STARTED_AT"]
        # 3. volatile stamp leaves (manifest generatedUtc, determinism generatedAt) do not change the key; any other leaf does
        x = mk_root(tmp, "m_vol"); attempt(x, []); reset(x)
        write(os.path.join(x, "raw_manifest.json"), json.dumps({"snapshotId": "s", "generatedUtc": "t1", "files": [1]}))
        write(os.path.join(x, "summary_config.json"), json.dumps({"auditMetadata": {"determinism": {"generatedAt": "t1", "n": 1}}}))
        cc = []; assert attempt(x, cc)["hit"] and not cc
        assert json.loads(read(os.path.join(x, "raw_manifest.json")))["generatedUtc"] == "t1" and json.loads(read(os.path.join(x, "summary_config.json")))["auditMetadata"]["determinism"]["generatedAt"] == "t1", "a hit must keep the CURRENT run's stamps, not restore the earlier ones"
        write(os.path.join(x, "raw_manifest.json"), json.dumps({"snapshotId": "s2", "generatedUtc": "t1", "files": [1]}))
        cc = []; assert not attempt(x, cc)["hit"] and cc
        # 4. corrupt entry (arrays bytes, delta file, missing entry.json) is a miss, never an error
        for victim in ("arrays.json", os.path.join("files", "data", "side.txt"), "entry.json"):
            x = mk_root(tmp, "c_" + victim.replace(os.sep, "_")); attempt(x, []); reset(x)
            ed = os.path.join(x, CSC.SUBDIR); ed = os.path.join(ed, os.listdir(ed)[0])
            if victim == "entry.json":
                os.remove(os.path.join(ed, victim))
            else:
                write(os.path.join(ed, victim), "corrupt")
            cc = []; i = attempt(x, cc)
            assert cc and not i["hit"], victim
        # 5. fail closed: a build that mutates its watched input saves nothing; a code-like file written by the build saves nothing; bypass (enabled=False) neither reads nor writes
        x = mk_root(tmp, "f_watch"); w = {"k": 1}
        def mut_build():
            w["k"] = 2
            return {"a": 1}
        _res, i = CSC.run_cached(x, "ingest_core", {}, mut_build, stages=STAGES, watch=w)
        assert not i["hit"] and any("mutated" in n for n in i["notes"]) and not os.path.isdir(os.path.join(x, CSC.SUBDIR)) or not os.listdir(os.path.join(x, CSC.SUBDIR))
        x = mk_root(tmp, "f_code")
        def code_build():
            write(os.path.join(x, "tools", "extra.py"), "Z = 1\n")
            return {"a": 1}
        _res, i = CSC.run_cached(x, "ingest_core", {}, code_build, stages=STAGES)
        assert any("code-like" in n for n in i["notes"]), i
        x = mk_root(tmp, "f_bypass"); cc = []
        i = attempt(x, cc, enabled=False); reset(x); i2 = attempt(x, cc, enabled=False)
        assert len(cc) == 2 and not os.path.isdir(os.path.join(x, CSC.SUBDIR))
        # a key error is a miss (no stages file / bad stage id), the build still runs
        x = mk_root(tmp, "f_key"); cc = []
        res, i = CSC.run_cached(x, "no_such_stage", {}, lambda: cc.append(1) or {"a": 1}, stages=STAGES)
        assert res == {"a": 1} and cc and not i["hit"]
        # 6. retention: at most MAX_ENTRIES entries; discard removes them (run_ingest calls it only after a green real run)
        x = mk_root(tmp, "ret")
        for n in range(4):
            attempt(x, [], args={"n": n}); reset(x)
        assert len(os.listdir(os.path.join(x, CSC.SUBDIR))) <= CSC.MAX_ENTRIES
        CSC.discard(x)
        assert not os.listdir(os.path.join(x, CSC.SUBDIR))
        src = read(os.path.join(REPO, "tools", "ingest_core.py"))
        assert "CSC_.discard" not in src and "discard(ROOT)" not in src, "ingest_core must not discard the sub-entry (R8-3)"
        assert "CSC_.discard(ROOT)" in read(os.path.join(REPO, "tools", "run_ingest.py")) and "if not collect_token" in read(os.path.join(REPO, "tools", "run_ingest.py"))
        # 7. real repo: the ingest_core closure holds the path-based imports (review R8-6); the leaf-guard rules are a stage input of the late stage (C5); the key ignores the stage inputs
        with open(os.path.join(REPO, "tools", "ingest_stages.json"), encoding="utf-8") as f:
            stages = json.load(f)["stages"]
        cp = ICP.Checkpoints(REPO, stages)
        st = next(s for s in stages if s["id"] == "ingest_core")
        clo = set(cp.closure("tools/ingest_core.py"))
        for need in ("tools/engine_on_blocks.py", "tools/exposure_frame.py", "compute_summary_arrays.py", "tools/leaf_guard.py"):
            if os.path.exists(os.path.join(REPO, need)) and need != "tools/leaf_guard.py":
                assert need in clo, ("closure misses " + need)
        # M991: the rules are an input of the late stage prune_carried, not of ingest_core; an edit must not restart the chain at ingest_core
        assert ICP.LEAF_RULES not in ICP.STAGE_INPUTS.get("ingest_core", ()) and ICP.LEAF_RULES in ICP.STAGE_INPUTS["prune_carried"]
        late = next(s for s in stages if s["id"] == "prune_carried")
        rules_p = os.path.join(REPO, ICP.LEAF_RULES)
        h_core, h_late = cp.code_hash(st), cp.code_hash(late)
        orig = open(rules_p, "rb").read()
        try:
            with open(rules_p, "wb") as f:
                f.write(orig + b" ")
            cp2 = ICP.Checkpoints(REPO, stages)
            assert cp2.code_hash(st) == h_core and cp2.code_hash(late) != h_late
        finally:
            with open(rules_p, "wb") as f:
                f.write(orig)
        # M983: int dict keys of a fresh build must not make carry_lost_leaves re-add stale string-key values
        import ingest_core as IC
        prev = {"a": {"lag": {"-2": 80}}}
        fresh = CSC.canonical({"a": {"lag": {-2: 127}}})
        assert IC.carry_lost_leaves(fresh, prev, []) == [] and json.loads(json.dumps(fresh))["a"]["lag"] == {"-2": 127}
        assert "arrays = CSC.canonical(arrays)" in open(IC.__file__, encoding="utf-8").read()
        print("test_core_subcheckpoint OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
