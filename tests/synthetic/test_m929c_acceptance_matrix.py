"""M929c (analyses/M929bc_spec.md Rev 2, item c1): the acceptance matrix harness verified on a TOY tree (three-stage chain, real tools/run_ingest.py), with negative controls.
Wording: harness verified on toy trees; a real-corpus matrix run is a deferred, owner-scheduled step. The scenarios that need the real corpus or a cloud store are reported
as declared, not run."""
import json, os, sys, tempfile, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import test_ingest_checkpoint as T
import acceptance_matrix as AM

tmp = tempfile.mkdtemp(prefix="xt_amt_")
try:
    tpl = os.path.join(tmp, "tpl")
    T.setup(tpl)
    T.write(os.path.join(tpl, "tools", "c_flag.txt"), "OK")                        # the toy chain succeeds
    T.write(os.path.join(tpl, "raw", "20260102_030405.csv"), "t,v\n0,1\n")        # one raw file (the raw listing is part of every stage key)
    os.environ["TOY_LOG"] = os.path.join(tmp, "toy.log")

    m = AM.matrix(tpl)
    by = {r["name"]: r for r in m["scenarios"]}
    S = m["summary"]
    assert S["nDeclared"] == 3 and by["cloud_only_change"]["status"] == "declared" and by["replay_82_drives"]["status"] == "declared", S
    ran = [r for r in m["scenarios"] if r["status"] == "run"]
    bad = [(r["name"], r.get("problems")) for r in ran if not r.get("ok")]
    assert not bad, bad
    assert by["no_change"]["executed"] == [] and by["no_change"]["skippedUnchanged"] == ["a", "b", "c"], by["no_change"]
    assert by["editorial_only"]["executed"] == [] and by["editorial_only"]["skippedUnchanged"] == ["a", "b", "c"], by["editorial_only"]
    for n in ("one_new_drive", "inserted_historical_drive", "preserved_time_replacement"):
        assert by[n]["executed"] == ["a", "b", "c"] and by[n]["outputsEqualToCold"], by[n]
    assert by["interrupt_at_b"]["restored"] == ["a"] and by["interrupt_at_b"]["executed"] == ["b", "c"], by["interrupt_at_b"]
    assert by["interrupt_at_a"]["restored"] == [] and by["interrupt_at_a"]["executed"] == ["a", "b", "c"], by["interrupt_at_a"]
    assert by["interrupt_at_c"]["restored"] == ["a", "b"] and by["interrupt_at_c"]["executed"] == ["c"], by["interrupt_at_c"]
    assert S["nFailed"] == 0 and S["medianWallSecondsResumed"] is not None and S["p95WallSecondsResumed"] is not None, S
    assert all(r["wallSecondsResumed"] >= 0 and "reExecutedSeconds" in r and "reason" in r for r in ran)

    # negative control 1: a resumed output that differs from the cold build is reported (post_resume corrupts a declared output)
    sc = AM.Scenario("corrupt", expect=AM.expect_none_executed, post_resume=lambda A: T.write(os.path.join(A, "data", "c.txt"), "TAMPERED"))
    r = AM.run_scenario(tpl, sc)
    assert r["status"] == "run" and r["outputsEqualToCold"] is False and r["outputDiffs"] == ["data/c.txt"] and not r["ok"], r
    # negative control 2: a wrong expectation (a new drive must NOT execute anything) is reported
    sc = AM.Scenario("wrong_expectation", mutate=AM.add_drive("20261231_000000.csv"), expect=AM.expect_none_executed)
    r = AM.run_scenario(tpl, sc)
    assert not r["ok"] and any("expected no stage to execute" in p for p in r["problems"]), r
    # --trace: bytes read are recorded through tools/trace_reads.py (the hook reaches run_ingest and its stage children)
    r = AM.run_scenario(tpl, AM.Scenario("traced", expect=AM.expect_none_executed, resumed_args=("--skip-unchanged",)), trace=True)
    assert r["ok"] and isinstance(r["bytesRead"], int) and r["bytesRead"] > 0, r
    # the template itself is untouched by the scenarios
    assert not os.path.exists(os.path.join(tpl, "runs")) and sorted(os.listdir(os.path.join(tpl, "raw"))) == ["20260102_030405.csv"]
    print("test_m929c_acceptance_matrix: OK (%d scenarios run, %d declared)" % (S["nRun"], S["nDeclared"]))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
