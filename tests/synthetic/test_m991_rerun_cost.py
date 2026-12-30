"""M991 (rerun-cost step 1) known-answer tests: (a) prune_carried applies the loss rules late with the same result as the former in-stage carry and leaves later-stage values alone;
(b) a finished scenario result is restored only for the same inputs and only when complete and unaltered; (c) the arrays-build key follows the builder code, not the calling stage."""
import copy, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))
import core_subcheckpoint as CSC
import ingest_core as IC
import leaf_guard as LG
import prune_carried as PC


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def test_prune():
    prev = {"a": {"gone": 1, "keep": 2, "later": 3}, "b": {"x": 1}}
    built = {"a": {}, "b": {"x": 1}}
    cond = "m991_test"
    LG.CONDITIONS[cond] = lambda *a: True
    try:
        rules = [{"pathTemplate": "a.gone", "condition": cond}]
        rules[0]["pathTemplate"] = "a/gone" if LG.match("a/gone", ("a", "gone"), False) is not None else "a.gone"
        assert LG.match(rules[0]["pathTemplate"], ("a", "gone"), False) is not None
        old_way = copy.deepcopy(built)
        IC.carry_lost_leaves(old_way, prev, rules)
        now = copy.deepcopy(built)
        nodes = IC.carry_lost_leaves(now, prev, [])
        assert now == {"a": {"gone": 1, "keep": 2, "later": 3}, "b": {"x": 1}}
        new, removed = PC.prune(now, prev, rules, nodes)
        assert new == old_way == {"a": {"keep": 2, "later": 3}, "b": {"x": 1}}, new
        assert removed == ["a/gone"], removed
        now["a"]["gone"] = 9                                    # a later stage wrote it: it stays
        assert PC.prune(now, prev, rules, nodes)[0]["a"]["gone"] == 9
    finally:
        del LG.CONDITIONS[cond]


def test_scenario_cache(tmp):
    cwd = os.getcwd()
    import scenario_refresh as SR      # changes the directory to the repository root on import
    os.chdir(cwd)
    d, c = os.path.join(tmp, "M713"), os.path.join(tmp, "cache")
    write(os.path.join(d, "a.json"), "new")
    write(os.path.join(d, "pass_flip_ack.json"), "ack")
    SR.save_outputs({"k": 1}, d, c)
    write(os.path.join(d, "a.json"), "rolled back")
    assert not SR.restore_outputs({"k": 2}, d, c)
    assert SR.restore_outputs({"k": 1}, d, c)
    assert open(os.path.join(d, "a.json"), encoding="utf-8").read() == "new"
    write(os.path.join(d, "pass_flip_ack.json"), "another ruling")
    assert not SR.restore_outputs({"k": 1}, d, c)              # a changed decision file is another entry
    write(os.path.join(d, "pass_flip_ack.json"), "ack")
    write(os.path.join(SR.cache_dir({"k": 1}, d, c), "a.json"), "altered")
    assert not SR.restore_outputs({"k": 1}, d, c)


def test_builder_key(tmp):
    root = os.path.join(tmp, "root")
    write(os.path.join(root, "tools", "stage.py"), "import builder\n")
    write(os.path.join(root, "tools", "builder.py"), "X = 1\n")
    write(os.path.join(root, "raw_manifest.json"), "{}")
    write(os.path.join(root, "summary_config.json"), "{}")
    stages = [{"id": "ingest_core", "title": "t", "cmd": ["python3", "tools/stage.py"]}]
    key = lambda **a: CSC.make_key(root, "ingest_core", a, stages, ("tools/builder.py",))[0]
    k = key(caller="f")
    write(os.path.join(root, "tools", "stage.py"), "import builder\nY = 2\n")
    data_changed = key(caller="f") != k                          # the stage script is code, not data
    assert not data_changed, "an edit of the calling stage outside the builder must keep the key"
    assert key(caller="g") != k
    write(os.path.join(root, "tools", "builder.py"), "X = 2\n")
    assert key(caller="f") != k


def test_io_trace(tmp):
    import io_trace as IT
    root = os.path.join(tmp, "tr")
    write(os.path.join(root, "summary_arrays.json"), '{"a": 1, "b": 2}')
    t = IT.Trace(root, root)
    env = {}
    t.before("s1", env)
    assert env["PYTHONPATH"].startswith(IT.HOOK) and env["XT_IO_TRACE_FILE"].endswith("s1.io.jsonl")
    write(env["XT_IO_TRACE_FILE"], '{"reads": ["x.csv"], "writes": [], "keysRead": ["a"]}\n')
    write(os.path.join(root, "summary_arrays.json"), '{"a": 1, "b": 3, "c": 0}')
    t.after("s1")
    assert t.stages["s1"] == {"reads": ["x.csv"], "writes": [], "keysRead": ["a"], "keysWritten": ["b", "c"]}, t.stages
    # the hook, in a real child process under the repository root
    out = os.path.join(tmp, "child.jsonl")
    code = "import json; open('CHANGELOG.md', encoding='utf-8').readline(); json.loads('{\\\"_artifactStamps\\\": {}, \\\"k\\\": 1}')['k']"
    e = dict(os.environ, XT_IO_TRACE_FILE=out, XT_IO_TRACE="keys", PYTHONPATH=IT.HOOK)
    subprocess.run([sys.executable, "-c", code], cwd=REPO, env=e, check=True)
    rec = json.loads(open(out, encoding="utf-8").read().splitlines()[-1])
    assert "CHANGELOG.md" in rec["reads"] and rec["keysRead"] == ["k"], rec


def main():
    tmp = tempfile.mkdtemp(prefix="xt_m991_")
    try:
        test_prune()
        test_scenario_cache(tmp)
        test_builder_key(tmp)
        test_io_trace(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("test_m991_rerun_cost: OK")


if __name__ == "__main__":
    main()
