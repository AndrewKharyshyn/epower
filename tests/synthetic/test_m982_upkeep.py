"""M982 (analyses/M982_spec.md): cache exclusions, parallel scenario steps, pruning of runs/, LF in the post-step writers. Known answers on temporary trees only; nothing in the real runs/ is read or deleted."""
import ast, contextlib, datetime as dt, io, json, os, shutil, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ingest_checkpoint as ICP
import prune_runs as P
import release_journal as RJ
import scenario_refresh as SR


def put(root, rel, text="x", age=None):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    if age is not None:
        os.utime(p, (time.time() - age, time.time() - age))
        os.utime(os.path.dirname(p), (time.time() - age, time.time() - age))
    return p


def files(root):
    return sorted(os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/") for d, _, fs in os.walk(root) for f in fs)


# ---- 1. exclusions
NEW = {"bms_regen_cache", "cnc_cache", "exposure_vector_cache", "m588_cache", "records_cache", "reverse_tau0_cache", "reverse_tau0_cache_obd", "rpm_window_cache", "scenario_cache", "soc_events_cache",
       "torque_decoder_cache", "tp_cache"}
KEPT = {"bms_map_cache", "seasonal_fits_cache", "reverse_mask_cache"}      # no automatic code hash in the key, or a reader that ignores it
assert NEW <= RJ.EXCLUDE_TOP and not KEPT & RJ.EXCLUDE_TOP
ignored = {x.strip() for x in open(os.path.join(ROOT, ".gitignore"), encoding="utf-8")}
assert all(c + "/" in ignored for c in NEW), "an excluded cache must be git-ignored"
with tempfile.TemporaryDirectory() as t:
    put(t, "data.json", "old"); put(t, "tp_cache/a.json", "1"); put(t, "bms_map_cache/a.json", "1")
    assert sorted(RJ.tree(t)) == ["bms_map_cache/a.json", "data.json"]
    assert sorted(ICP.Checkpoints(t, []).scan()[0]) == ["bms_map_cache/a.json", "data.json"]       # the checkpoint scan follows the same list
    j = RJ.Journal(t, os.path.join(t, "runs", "20260101T000000Z")); j.begin()
    put(t, "data.json", "new"); put(t, "tp_cache/b.json", "2"); put(t, "bms_map_cache/b.json", "2")
    assert j.rollback("test")["state"] == "rolled_back"
    assert open(os.path.join(t, "data.json"), encoding="utf-8").read() == "old"
    assert os.path.exists(os.path.join(t, "tp_cache", "b.json")) and not os.path.exists(os.path.join(t, "bms_map_cache", "b.json"))

# ---- 2. parallel scenario steps
names = [n for n, _ in SR.STEPS]
grp = [n for n in names if n in SR.PARALLEL]
i = names.index(grp[0])
assert names[i:i + len(grp)] == grp and names[i - 1] == "state" and names[i + len(grp)] == "gates", "the parallel steps are neighbours between state and gates"
serial = dict(SR.STEPS)
what = [x for cmd, _ in SR.PARALLEL["validation"] for x in (["lodo"] if cmd == ["tools/scenario_lodo_parallel.py"] else cmd[cmd.index("--what") + 1].split(","))]          # M1010: the leave-one-day-out part has its own tool
assert what == serial["validation"][serial["validation"].index("--what") + 1].split(","), "the split covers exactly the serial validation"
assert SR.PARALLEL["engine_production"][0][0] == serial["engine_production"] and SR.PARALLEL["sensitivity"][0][0] == serial["sensitivity"]
cmd, out = SR.PARALLEL["engine_projectrule"][0]
assert cmd + ["--out", SR.DIR + "/" + out] == serial["engine_projectrule"]

TOY = """import json, os, sys, time
a = sys.argv; d = a[a.index('--dir') + 1]; me = a[1]
time.sleep(float(a[2]))
x = open(os.path.join(d, 'in.txt'), encoding='utf-8').read()
if me == 'peek': open(os.path.join(d, 'a.json'), encoding='utf-8').read()
if me == 'bad': sys.exit(3)
open(os.path.join(d, me + '.json'), 'w', encoding='utf-8', newline='').write(json.dumps({'me': me, 'x': x}))
"""


def toy(t, table, workers):
    d = os.path.join(t, "d%d" % len(os.listdir(t))); os.makedirs(d); put(d, "in.txt", "42")
    with contextlib.redirect_stdout(io.StringIO()) as s:
        bad = SR.run_parallel(list(table), d, workers, table, ("in.txt",))
    return bad, {f: open(os.path.join(d, f), "rb").read() for f in files(d)}, s.getvalue()


with tempfile.TemporaryDirectory() as t:
    s = put(t, "toy.py", TOY)
    ok = {"A": [([s, "a", "0.5"], "a.json")], "B": [([s, "b", "0"], "b.json"), ([s, "c", "0"], "c.json")]}
    r1, r3 = toy(t, ok, 1), toy(t, ok, 3)
    assert r1[0] is None and r3[0] is None and r1[1] == r3[1] and sorted(r3[1]) == ["a.json", "b.json", "c.json", "in.txt"]
    # negative controls: a failure publishes nothing and names the first failed step in the serial order, whatever finishes first
    bad, got, _ = toy(t, {"A": [([s, "a", "0"], "a.json")], "B": [([s, "bad", "0.8"], "b.json")], "C": [([s, "bad", "0"], "c.json")]}, 3)
    assert bad == "B" and sorted(got) == ["in.txt"], (bad, sorted(got))
    # a hidden dependence on another member's file fails even when that file already exists in the target folder
    d = os.path.join(t, "dep"); os.makedirs(d); put(d, "in.txt", "1"); put(d, "a.json", "stale")
    with contextlib.redirect_stdout(io.StringIO()):
        assert SR.run_parallel(["P"], d, 2, {"P": [([s, "peek", "0"], "peek.json")]}, ("in.txt",)) == "P"
    assert files(d) == ["a.json", "in.txt"]
    with contextlib.redirect_stdout(io.StringIO()):
        assert SR.run_parallel(["N"], d, 2, {"N": [([s, "a", "0"], "other.json")]}, ("in.txt",)) == "N", "a command that does not write its declared file is a failure"

# ---- 3. pruning
DAY = 86400
stamp = lambda days: dt.datetime.fromtimestamp(time.time() - days * DAY, dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def tree(t):
    """7 closed journals, 4 chains, 5 ingest_core folders, plus names that must never be touched."""
    runs = [stamp(10 - k) for k in range(7)]                                                  # oldest first
    for k, n in enumerate(runs):
        put(t, "runs/%s/journal/journal.json" % n, json.dumps({"state": "committed" if k % 2 else "rolled_back"})); put(t, "runs/%s/status.json" % n); put(t, "runs/%s/s1.log" % n)
    chains = ["%016x" % k for k in (9, 3, 7, 1)]                                              # oldest first; the names are not in time order
    for k, c in enumerate(chains):
        put(t, "runs/.checkpoints/%s/00_a/entry.json" % c, "{}", age=(9 - k) * DAY); put(t, "runs/.checkpoints/%s/base.json" % c, "{}", age=(9 - k) * DAY)
    put(t, "runs/.checkpoints/core_sub/abc/entry.json", "{}", age=50 * DAY)
    cores = [stamp(x) for x in (20, 15, 12, 5, 4)]
    for n in cores:
        put(t, "runs/ingest_core_%s/backup/drive_master.csv" % n, "m"); put(t, "runs/ingest_core_%s/candidate_master.csv" % n, "c"); put(t, "runs/ingest_core_%s/recalibration.json" % n)
    put(t, "tools/ingest_core_report.json", json.dumps({"status": "ok", "backup": "runs\\ingest_core_%s\\backup" % cores[1]}))
    put(t, "runs/ci_local/journal/journal.json", json.dumps({"state": "committed"})); put(t, "runs/m388c_rebuild_20261009T115505Z/backup/x"); put(t, "runs/last_green_fingerprint.json")
    return runs, chains, cores


with tempfile.TemporaryDirectory() as t:
    runs, chains, cores = tree(t)
    want = sorted(["runs/%s/journal" % n for n in runs[:2]] + ["runs/.checkpoints/%s" % c for c in chains[:2]] + ["runs/ingest_core_%s/%s" % (n, x) for n in (cores[0], cores[2]) for x in ("backup", "candidate_master.csv")])
    before = files(t)
    dry = P.prune(t)
    assert dry["status"] == "ok" and sorted(x["path"] for x in dry["wouldDelete"]) == want, (dry, want)
    assert files(t) == before and not dry["deleted"], "a dry run changes nothing"
    # guards: nothing is deleted
    lock = put(t, "runs/.release.lock", json.dumps({"run": "x", "pid": 1}))
    assert P.prune(t, apply=True)["status"] == "refused"; os.remove(lock)
    for text in (json.dumps({"state": "started"}), json.dumps({"state": "kept_for_debug"}), json.dumps({"state": "rollback_failed"}), "{", "{}"):
        p = put(t, "runs/%s/journal/journal.json" % stamp(30), text)
        assert P.prune(t, apply=True)["status"] == "refused", text
        shutil.rmtree(os.path.dirname(os.path.dirname(p)))
    p = put(t, "runs/%s/journal/files/a.txt" % stamp(0))                                       # a starting run: copies, but no journal.json and no lock yet
    assert P.prune(t, apply=True)["status"] == "refused"; shutil.rmtree(os.path.dirname(os.path.dirname(os.path.dirname(p))))
    assert files(t) == before
    try:
        P.prune(t, apply=True, keep={"journals": 0}); raise SystemExit("keep 0 must be refused")
    except ValueError:
        pass
    # a run that starts during the pruning stops it
    real, n = P._delete, []
    P._delete = lambda root, rel: (real(root, rel), n.append(rel), put(t, "runs/.release.lock", "{}"))
    r = P.prune(t, apply=True); P._delete = real; os.remove(lock)
    assert r["status"] == "stopped" and len(n) == 1 == len(r["deleted"])
    # apply: exactly the planned items go, everything else stays; a second pass finds nothing
    r = P.prune(t, apply=True)
    assert r["status"] == "ok" and sorted(n + [x["path"] for x in r["deleted"]]) == want, r
    assert files(t) == [f for f in before if not any(f == w or f.startswith(w + "/") for w in want)]
    assert P.prune(t, apply=True)["deleted"] == []
    # a folder left by an interrupted deletion is swept
    put(t, "runs/.checkpoints/%016x.pruning/base.json" % 5, "{}")
    assert [x["path"] for x in P.prune(t, apply=True)["deleted"]] == ["runs/.checkpoints/%016x.pruning" % 5]
with tempfile.TemporaryDirectory() as t:                                                       # items younger than 24 h stay, even beyond the newest N
    for h in (1, 2, 3, 4):
        put(t, "runs/ingest_core_%s/backup/a" % stamp(h / 24))
    assert P.prune(t)["wouldDelete"] == [] and P.prune(t, now=time.time() + 2 * DAY)["wouldDelete"] != []
with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as outside:             # a link inside runs/ is never followed or deleted
    put(outside, "keep.txt"); os.makedirs(os.path.join(t, "runs", ".checkpoints"))
    for k in range(4):
        dst = os.path.join(t, "runs", ".checkpoints", "%016x" % k)
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", dst, outside], capture_output=True, check=True)
        else:
            os.symlink(outside, dst, target_is_directory=True)
    assert P.prune(t, apply=True)["deleted"] == [] and files(outside) == ["keep.txt"]
    for k in range(4):
        dst = os.path.join(t, "runs", ".checkpoints", "%016x" % k)
        os.rmdir(dst) if os.name == "nt" else os.unlink(dst)

# the runner: deletion only with --prune after a green full run; the default run only lists
with tempfile.TemporaryDirectory() as t:
    for f in ("run_ingest.py", "release_journal.py", "run_fingerprint.py", "ingest_checkpoint.py", "raw_identity.py", "stop_protocol.py", "prune_runs.py"):
        os.makedirs(os.path.join(t, "tools"), exist_ok=True); shutil.copy(os.path.join(ROOT, "tools", f), os.path.join(t, "tools", f))
    old = [stamp(20 - k) for k in range(7)]
    for n in old:
        put(t, "runs/%s/journal/journal.json" % n, json.dumps({"state": "committed"}))
    left = lambda: [n for n in old if os.path.isdir(os.path.join(t, "runs", n, "journal"))]

    def run(code, *args):
        put(t, "tools/ingest_stages.json", json.dumps({"stages": [{"id": "s1", "title": "s1", "cmd": ["python3", "-c", code], "verified": True, "outputs": []}]}))
        time.sleep(1.1)                                                                        # run folders are named by the second
        r = subprocess.run([sys.executable, os.path.join(t, "tools", "run_ingest.py"), *args], cwd=t, capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stderr
    assert run("import sys; sys.exit(1)", "--prune")[0] == 1 and left() == old, "a failed run prunes nothing"
    rc, err = run("pass")
    assert rc == 0 and left() == old and "listed only" in err, (rc, err)
    rc, err = run("pass", "--prune")
    assert rc == 0 and "pruning: ok" in err and left() == old[5:], (rc, err, left())           # newest 5 = the 3 runs above + 2 old ones
    os.remove(os.path.join(t, "tools", "prune_runs.py")); shutil.rmtree(os.path.join(t, "tools", "__pycache__"), ignore_errors=True)
    rc, err = run("pass")
    assert rc == 0 and "pruning skipped" in err, "an error in the pruning never fails a green run"

# ---- 4. the post step writes LF on every platform
sh = open(os.path.join(ROOT, "apply_m284_post.sh"), encoding="utf-8").read()
import re
scripts = re.findall(r'^python3 "\$\(S ([\w/.]+\.py)\)"', sh, re.M)
assert len(scripts) == 9, scripts


def loose_writers(text):
    """Line numbers of text-mode open(..., "w") calls without an explicit newline."""
    out = []
    for n in ast.walk(ast.parse(text)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
            mode = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else next((k.value.value for k in n.keywords if k.arg == "mode" and isinstance(k.value, ast.Constant)), "r")
            if "w" in mode and "b" not in mode and not any(k.arg == "newline" for k in n.keywords):
                out.append(n.lineno)
    return out


assert loose_writers("open(p, 'w')\nopen(p, 'wb')\nopen(p, 'w', newline='')\nopen(p)") == [1]
for f in scripts:
    assert loose_writers(open(os.path.join(ROOT, f), encoding="utf-8").read()) == [], "%s writes platform line ends" % f
print("OK test_m982_upkeep")
