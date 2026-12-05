"""M835 (Director ruling 1 of group A, conditions C1-C8): leaf_guard is collectable in a discovery pass (--collect-stops --continue-on-gate-failure), only as a clean finding, never in a real run.
Toy chain in a temp root with a fake leaf_guard script whose mode is set by data/lg_mode.txt. Negative tests: a crash is not collected; a real run with a failing leaf_guard exits 1 and rolls back;
no ack / rules file is written or changed; a zero / unreadable report and a failing leaf_guard_early are hard stops; a failure after a collected leaf_guard is marked as a possible consequence."""
import hashlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "tools")))
import test_ingest_checkpoint as T          # toy-chain helpers (setup files, run, write)

LG = '''import argparse, json, os, sys
ap = argparse.ArgumentParser(); ap.add_argument("--previous"); ap.add_argument("--out"); ap.add_argument("--report-only", action="store_true"); a = ap.parse_args()
mode = open("data/lg_mode.txt", encoding="utf-8").read().strip()
open(os.environ["TOY_LOG"], "a", encoding="utf-8").write("lg:" + str(a.out) + "\\n")
if mode == "ok":
    sys.exit(0)
if mode == "crash":
    raise RuntimeError("boom")
if mode == "systemexit":
    raise SystemExit("git show failed")
n = {"finding": 2, "zero": 0, "tbreport": 2, "mismatch": 1}[mode]
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
json.dump({"nUnexpected": 2 if mode == "mismatch" else n, "unexpected": ["a/b", "c/d"][:n]}, open(a.out, "w", encoding="utf-8"))
if mode == "tbreport":
    raise RuntimeError("after the report")
sys.exit(1)
'''
BH = '''import os, sys
open(os.environ["TOY_LOG"], "a", encoding="utf-8").write("build_html\\n")
sys.exit(1 if open("data/bh_mode.txt", encoding="utf-8").read().strip() == "FAIL" else 0)
'''


def setup(root, first_early=False):
    T.setup(root)
    T.write(os.path.join(root, "tools", "lg.py"), LG)
    T.write(os.path.join(root, "tools", "bh.py"), BH)
    T.write(os.path.join(root, "data", "lg_mode.txt"), "ok")
    T.write(os.path.join(root, "data", "bh_mode.txt"), "OK")
    T.write(os.path.join(root, "analyses", "leaf_guard_rules.json"), "[]")
    T.write(os.path.join(root, "analyses", "ack_toy.json"), "{}")
    T.write(os.path.join(root, "tools", "c_flag.txt"), "OK")
    stages = [{"id": i, "title": i, "cmd": ["python3", "tools/%s.py" % i], "outputs": ["data/%s.txt" % i]} for i in "ab"]
    if first_early:
        stages.append({"id": "leaf_guard_early", "title": "e", "cmd": ["python3", "tools/lg.py", "--previous", "git:HEAD", "--report-only", "--out", "analyses/leaf_guard_early_report.json"], "observer": True, "outputs": ["analyses/leaf_guard_early_report.json"]})
    stages += [{"id": "leaf_guard", "title": "lg", "cmd": ["python3", "tools/lg.py", "--previous", "git:HEAD", "--out", "analyses/leaf_guard_report.json"], "outputs": ["analyses/leaf_guard_report.json"]},
               {"id": "build_html", "title": "bh", "cmd": ["python3", "tools/bh.py"]}]
    T.write(os.path.join(root, "tools", "ingest_stages.json"), json.dumps({"stages": stages}))


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def last_run(root):
    return os.path.join(root, "runs", sorted(d for d in os.listdir(os.path.join(root, "runs")) if not d.startswith("."))[-1])


def main():
    tmp = tempfile.mkdtemp(prefix="xt_clg_")
    try:
        root = os.path.join(tmp, "root")
        os.makedirs(os.path.join(tmp, "log"))
        n = [0]

        def L():
            n[0] += 1
            return os.path.join(tmp, "log", str(n[0]))
        setup(root)
        guarded = [os.path.join(root, "analyses", "leaf_guard_rules.json"), os.path.join(root, "analyses", "ack_toy.json")]
        before = [sha(p) for p in guarded]
        COLLECT = ("--collect-stops", "--continue-on-gate-failure")
        # 1. real run, leaf_guard failing: exit 1, hard gate, rolled back, nothing collected, build_html never ran
        T.write(os.path.join(root, "data", "lg_mode.txt"), "finding")
        l = L(); rc, st, _ = T.run(root, l, "--fresh")
        assert rc == 1 and st["result"] == "gate_failed" and "collect" not in st, (rc, st["result"])
        assert "build_html" not in T.executed(l) and not os.path.exists(os.path.join(root, "analyses", "leaf_guard_report.json")), "real run: hard gate, rolled back"
        assert [sha(p) for p in guarded] == before
        # 2. collect pass, clean finding + later failure: rc 7, finding recorded, consequence marked, report under runs/<ts>/, no write of analyses/leaf_guard_report.json, rules/acks untouched
        T.write(os.path.join(root, "data", "bh_mode.txt"), "FAIL")
        l = L(); rc, st, _ = T.run(root, l, "--fresh", *COLLECT)
        assert rc == 7 and st["result"] == "collect_done_with_gate_failures", (rc, st["result"])
        gf = json.load(open(os.path.join(last_run(root), "gate_failures.json"), encoding="utf-8"))["gateFailures"]
        assert [g["stage"] for g in gf] == ["leaf_guard", "build_html"], gf
        assert gf[0]["collectedFinding"]["nUnexpected"] == 2 and gf[0]["collectedFinding"]["paths"] == ["a/b", "c/d"] and "ruling" in gf[0]["collectedFinding"]
        assert "possibleConsequenceOf" not in gf[0] and gf[1]["possibleConsequenceOf"] == ["leaf_guard"], gf
        assert os.path.isfile(os.path.join(last_run(root), "leaf_guard_collect_report.json"))
        lgline = [x for x in open(l, encoding="utf-8").read().split("\n") if x.startswith("lg:")][-1]
        assert os.path.normpath(lgline[3:]).startswith(os.path.normpath(os.path.join(root, "runs"))), lgline
        assert not os.path.exists(os.path.join(root, "analyses", "leaf_guard_report.json")) and [sha(p) for p in guarded] == before, "C3: no report or ack/rules write"
        # 3. a crash is not collected (traceback, no report), a SystemExit message is not collected
        for mode in ("crash", "systemexit", "zero", "tbreport", "mismatch"):
            T.write(os.path.join(root, "data", "lg_mode.txt"), mode)
            l = L(); rc, st, _ = T.run(root, l, "--fresh", *COLLECT)
            assert rc == 1 and st["result"] == "gate_failed" and "build_html" not in T.executed(l), (mode, rc, st["result"])
        # 4. without --continue-on-gate-failure the finding stops the pass (rc 1)
        T.write(os.path.join(root, "data", "lg_mode.txt"), "finding")
        l = L(); rc, st, _ = T.run(root, l, "--fresh", "--collect-stops")
        assert rc == 1 and "build_html" not in T.executed(l)
        # 5. a clean pass (leaf_guard ok) is unchanged: rc 6 or 7 by the later failure
        T.write(os.path.join(root, "data", "lg_mode.txt"), "ok"); T.write(os.path.join(root, "data", "bh_mode.txt"), "OK")
        l = L(); rc, st, _ = T.run(root, l, "--fresh", *COLLECT)
        assert rc == 6 and st["result"] == "collect_done", (rc, st["result"])
        # 6. leaf_guard_early: a failing observer is a crash (report-only exits 0 on findings): hard stop even when its report parses
        shutil.rmtree(root); setup(root, first_early=True)
        T.write(os.path.join(root, "data", "lg_mode.txt"), "finding")
        l = L(); rc, st, _ = T.run(root, l, "--fresh", *COLLECT)
        assert rc == 1 and st["result"] == "gate_failed" and "build_html" not in T.executed(l), (rc, st["result"])
        # 7. the pure helpers
        import run_ingest as R
        assert R.hard_stops(False) == R.COLLECT_HARD_STOPS and "leaf_guard" in R.hard_stops(False) and "leaf_guard_early" in R.hard_stops(False)
        assert "leaf_guard" not in R.hard_stops(True) and "leaf_guard_early" in R.hard_stops(True) and "release_check" in R.hard_stops(True) and "ingest_core" in R.hard_stops(True)
        assert R.collect_cmd(["p", "x", "--out", "analyses/r.json"], "runs/t/r.json") == ["p", "x", "--out", "runs/t/r.json"]
        assert R.leaf_guard_finding("leaf_guard", 1, None) is None and R.leaf_guard_finding("leaf_guard_early", 1, os.path.join(last_run(root), "leaf_guard_collect_report.json")) is None
        print("test_collect_leaf_guard OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
