#!/usr/bin/env python3
"""M929c (analyses/M929bc_spec.md Rev 2, item c1): ingestion acceptance matrix harness.

Each scenario runs in DISPOSABLE copies of a template tree (never the live tree):
  1. baseline: `tools/run_ingest.py --fresh` (cold) in copy A, which also saves the stage checkpoints;
  2. mutate copy A (a new drive, a preserved-time replacement, an editorial edit, an interrupted stage, ...);
  3. copy A without runs/ -> copy B; B runs `--fresh` (cold, the reference output);
  4. A runs `tools/run_ingest.py` (resume is the default for a full journaled run): the RESUMED output;
  5. compare the normalised hash of every declared stage output (tools/state_hash.normalised_sha: the same exclusion of runtime metadata that the project already uses, no
     new exclusion list) of A against B, and check the scenario's expectation on which stages executed / were restored.
Recorded per scenario: stages executed / restored, the invalidation reason (status.json checkpoint.reason), wall seconds of the resumed and the cold run, the seconds of the
stages the resumed run re-executed, peak RSS of the child processes where the platform offers it (resource; None on Windows), bytes read (only with --trace: files opened by the
resumed run, through tools/trace_reads.py). Matrix-level: median and p95 wall seconds.
Scenarios that need the real corpus or a cloud store are DECLARED (requires="real") and are reported as "declared", not run, on a toy template: cloud-only change (needs
XT_CLOUD_STORE and --skip-unchanged), the 82-drive replay, and decoding one new CSV. Wording: the harness is verified on toy trees; a real-corpus run is an owner-scheduled
step (hours; a cold ingest_core build alone is about 45 minutes) and its result is recorded in the CHANGELOG, it is not a merge gate.
Usage: python tools/acceptance_matrix.py --template <tree> [--scenario NAME ...] [--trace] [--out matrix.json]"""
import argparse, json, os, shutil, statistics, subprocess, sys, tempfile, time

TOOLS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import state_hash as SH

SKIP_DIRS = ("runs", "__pycache__", ".git", "node_modules")


class Scenario:
    def __init__(self, name, mutate=None, prepare=None, expect=None, requires=None, baseline_fails=False, post_resume=None, resumed_args=(), doc=""):
        self.name, self.mutate, self.prepare, self.expect = name, mutate, prepare, expect
        self.requires, self.baseline_fails, self.post_resume, self.doc = requires, baseline_fails, post_resume, doc
        self.resumed_args = tuple(resumed_args)     # a success leaves no resumable chain (the data state moved on): an unchanged-tree rerun uses --skip-unchanged, a failed run resumes by default


def copy_tree(src, dst):
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*SKIP_DIRS))


def stages_of(root):
    return json.load(open(os.path.join(root, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]


def declared_outputs(root):
    out = []
    for s in stages_of(root):
        for o in s.get("outputs") or []:
            if o not in out:
                out.append(o)
    return out


def output_hashes(root):
    return {o: SH.normalised_sha(os.path.join(root, o)) for o in declared_outputs(root)}


def run_ingest(root, args=(), env=None, trace=None):
    """Runs tools/run_ingest.py in root; returns (returncode, status.json of the newest run or None, wall seconds, peak RSS KB of children or None)."""
    e = dict(os.environ if env is None else env)
    e.pop("XT_RAW_DIR", None)
    cmd = [sys.executable, os.path.join(root, "tools", "run_ingest.py")] + list(args)
    t0 = time.time()
    if trace:
        import trace_reads as TR
        rc = TR.trace_command(cmd, root, trace, env=e)
    else:
        rc = subprocess.run(cmd, cwd=root, env=e, capture_output=True, text=True).returncode
    wall = time.time() - t0
    peak = None
    try:
        import resource
        peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    except ImportError:
        pass
    st = None
    rd = os.path.join(root, "runs")
    if os.path.isdir(rd):
        for n in sorted(os.listdir(rd), reverse=True):
            p = os.path.join(rd, n, "status.json")
            if os.path.isfile(p):
                st = json.load(open(p, encoding="utf-8"))
                break
    return rc, st, wall, peak


def classify(st):
    """(executed, restored, skipped) stage ids of a status.json; restored = from the checkpoint chain, skipped = skipped_unchanged (fingerprint)."""
    ex, re_, sk = [], [], []
    for s in (st or {}).get("stages", []):
        if s.get("status") == "ok":
            ex.append(s["id"])
        elif s.get("status") == "restored_from_checkpoint":
            re_.append(s["id"])
        elif s.get("status") == "skipped_unchanged":
            sk.append(s["id"])
    return ex, re_, sk


def bytes_read(trace_log, root):
    import trace_reads as TR
    s = TR.summarise(TR.read_events(trace_log), root)
    total = 0
    for rel in set(s["reads"]) | set(s["code"]):
        try:
            total += os.path.getsize(os.path.join(root, rel))
        except OSError:
            pass
    return total


def run_scenario(template, sc, run_args=(), trace=False, env=None):
    if sc.requires == "real":
        return {"name": sc.name, "status": "declared", "reason": "needs the real corpus / a cloud store: run with --template pointing at a copy of the real tree", "doc": sc.doc}
    tmp = tempfile.mkdtemp(prefix="xt_am_")
    try:
        A, B = os.path.join(tmp, "A"), os.path.join(tmp, "B")
        copy_tree(template, A)
        if sc.prepare:
            sc.prepare(A)
        rc0, st0, w0, _ = run_ingest(A, ("--fresh",) + tuple(run_args), env)
        res = {"name": sc.name, "status": "run", "doc": sc.doc, "baselineRc": rc0}
        if (rc0 != 0) != bool(sc.baseline_fails):
            res.update(status="error", problems=["baseline run rc=%s (expected %s)" % (rc0, "failure" if sc.baseline_fails else "success")])
            return res
        if sc.mutate:
            sc.mutate(A)
        copy_tree(A, B)
        rcB, stB, wallB, _ = run_ingest(B, ("--fresh",) + tuple(run_args), env)
        tl = os.path.join(tmp, "trace.log") if trace else None
        rcA, stA, wallA, peak = run_ingest(A, tuple(sc.resumed_args) + tuple(run_args), env, trace=tl)
        if sc.post_resume:
            sc.post_resume(A)
        ex, rs, sk = classify(stA)
        hA, hB = output_hashes(A), output_hashes(B)
        diffs = sorted(k for k in set(hA) | set(hB) if hA.get(k) != hB.get(k))
        secs = {s["id"]: s.get("seconds", 0.0) for s in (stA or {}).get("stages", [])}
        res.update({"resumedRc": rcA, "coldRc": rcB, "executed": ex, "restored": rs, "skippedUnchanged": sk,
                    "reason": ((stA or {}).get("checkpoint") or {}).get("reason"),
                    "wallSecondsResumed": round(wallA, 2), "wallSecondsCold": round(wallB, 2),
                    "reExecutedSeconds": round(sum(secs.get(i, 0.0) for i in ex), 2), "peakRssKbChildren": peak,
                    "bytesRead": bytes_read(tl, A) if tl else None,
                    "outputsEqualToCold": not diffs, "outputDiffs": diffs})
        problems = []
        if rcA != 0 or rcB != 0:
            problems.append("resumed rc=%s, cold rc=%s" % (rcA, rcB))
        if diffs:
            problems.append("resumed output differs from the cold build: %s" % diffs)
        if sc.expect:
            problems += sc.expect(res, [s["id"] for s in stages_of(A)]) or []
        res["problems"] = problems
        res["ok"] = not problems
        return res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- mutations (generic: they only touch raw/ and an unreferenced note file)
def _raw_files(root):
    d = os.path.join(root, "raw")
    return sorted(os.listdir(d)) if os.path.isdir(d) else []


def add_drive(name):
    def f(root):
        os.makedirs(os.path.join(root, "raw"), exist_ok=True)
        open(os.path.join(root, "raw", name), "w", encoding="utf-8", newline="\n").write("t,v\n0,1\n")
    return f


def replace_preserving_time(root):
    """Same size, different bytes, the old size and mtime restored (the case that a (size, mtime) key cannot see)."""
    p = os.path.join(root, "raw", _raw_files(root)[0])
    st = os.stat(p)
    data = open(p, "rb").read()
    new = bytes((b + 1) % 256 if i == len(data) - 1 else b for i, b in enumerate(data))
    open(p, "wb").write(new)
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert os.stat(p).st_size == st.st_size


def editorial_edit(root):
    p = os.path.join(root, "EDITORIAL_NOTE.md")
    open(p, "a", encoding="utf-8", newline="\n").write("an editorial note that no stage reads\n")


def interrupt_prepare(stage_id):
    def f(root):
        p = os.path.join(root, "tools", "ingest_stages.json")
        d = json.load(open(p, encoding="utf-8"))
        for s in d["stages"]:
            if s["id"] == stage_id:
                s["_orig_cmd"] = s["cmd"]
                s["cmd"] = ["python3", "-c", "import sys; sys.exit(1)"]
        json.dump(d, open(p, "w", encoding="utf-8"))
    return f


def interrupt_restore(root):
    p = os.path.join(root, "tools", "ingest_stages.json")
    d = json.load(open(p, encoding="utf-8"))
    for s in d["stages"]:
        if "_orig_cmd" in s:
            s["cmd"] = s.pop("_orig_cmd")
    json.dump(d, open(p, "w", encoding="utf-8"))


# ---------------------------------------------------------------- expectations
def expect_none_executed(res, ids):
    return [] if not res["executed"] else ["expected no stage to execute, executed %s (reason: %s)" % (res["executed"], res["reason"])]


def expect_all_executed(res, ids):
    return [] if res["executed"] == ids else ["expected every stage to execute, executed %s of %s (restored %s)" % (res["executed"], ids, res["restored"])]


def expect_interrupt(k_index):
    def f(res, ids):
        want_restored, want_exec = ids[:k_index], ids[k_index:]
        return [] if (res["restored"] == want_restored and res["executed"] == want_exec) else \
            ["expected restored %s and executed %s, got restored %s executed %s" % (want_restored, want_exec, res["restored"], res["executed"])]
    return f


def default_scenarios(stage_ids):
    sc = [Scenario("no_change", expect=expect_none_executed, resumed_args=("--skip-unchanged",), doc="a second run on an unchanged tree executes no stage"),
          Scenario("editorial_only", mutate=editorial_edit, expect=expect_none_executed, resumed_args=("--skip-unchanged",), doc="an edit of a file no stage reads executes no stage"),
          Scenario("one_new_drive", mutate=add_drive("20261231_235959.csv"), expect=expect_all_executed, resumed_args=("--skip-unchanged",), doc="the raw listing is part of every stage key: a new drive re-runs the chain"),
          Scenario("inserted_historical_drive", mutate=add_drive("20260101_000001.csv"), expect=expect_all_executed, resumed_args=("--skip-unchanged",), doc="a drive that sorts before the existing ones"),
          Scenario("preserved_time_replacement", mutate=replace_preserving_time, expect=expect_all_executed, resumed_args=("--skip-unchanged",),
                   doc="same size and mtime, different bytes (content hash, M929a D1)"),
          Scenario("cloud_only_change", requires="real", doc="a changed XT_CLOUD_STORE manifest with --skip-unchanged must still run dump_tabs, semantic_gate and release_identity (M929a)"),
          Scenario("replay_82_drives", requires="real", doc="the 82-drive December batch replayed on a copy of the pre-batch tree"),
          Scenario("decode_one_new_csv", requires="real", doc="one new real CSV through ingest_core")]
    for k, sid in enumerate(stage_ids):
        sc.append(Scenario("interrupt_at_%s" % sid, prepare=interrupt_prepare(sid), mutate=interrupt_restore, baseline_fails=True, expect=expect_interrupt(k),
                           doc="the run stops at stage %s; the resume restores the stages before it and executes it and the rest" % sid))
    return sc


def matrix(template, names=None, run_args=(), trace=False, env=None):
    ids = [s["id"] for s in stages_of(template)]
    scs = [s for s in default_scenarios(ids) if not names or s.name in names]
    results = [run_scenario(template, s, run_args, trace, env) for s in scs]
    walls = [r["wallSecondsResumed"] for r in results if r.get("status") == "run" and "wallSecondsResumed" in r]
    agg = {"nScenarios": len(results), "nRun": sum(1 for r in results if r["status"] == "run"), "nDeclared": sum(1 for r in results if r["status"] == "declared"),
           "nFailed": sum(1 for r in results if r["status"] == "error" or (r["status"] == "run" and not r.get("ok"))),
           "medianWallSecondsResumed": round(statistics.median(walls), 2) if walls else None,
           "p95WallSecondsResumed": round(sorted(walls)[min(len(walls) - 1, int(0.95 * len(walls)))], 2) if walls else None}
    return {"summary": agg, "scenarios": results}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True, help="a tree to copy for every scenario (a toy tree, or a copy of the real tree: hours)")
    ap.add_argument("--scenario", nargs="*")
    ap.add_argument("--trace", action="store_true", help="record bytes read through tools/trace_reads.py")
    ap.add_argument("--out")
    ap.add_argument("run_args", nargs="*", help="extra arguments for run_ingest.py (after --)")
    a = ap.parse_args(argv)
    if os.path.normcase(os.path.realpath(a.template)) == os.path.normcase(os.path.realpath(REPO)):
        print("note: the template is the live tree; scenarios still run in copies, but the copy of a real tree needs hours and disk", file=sys.stderr)
    res = matrix(a.template, a.scenario, a.run_args, a.trace)
    txt = json.dumps(res, indent=1, ensure_ascii=False)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt + "\n")
    print(txt)
    return 1 if res["summary"]["nFailed"] else 0


if __name__ == "__main__":
    sys.exit(main())
