#!/usr/bin/env python3
"""Stage runner. Zero LLM tokens. Runs tools/ingest_stages.json in order, stops on the first failure, writes:
  runs/<UTC-ts>/status.json  (compact, <2 KB: stage results + sha256 of declared outputs)
  runs/<UTC-ts>/<stage>.log  (full output)
  runs/<UTC-ts>/failure.json (stage, returncode, last 50 log lines) on failure
Usage: python tools/run_ingest.py [--dry-run] [--from ID] [--only ID] [--skip ID ...]
Exit codes: 0 ok, 1 gate failed, 3 stage not implemented, 4 rollback/recovery failed, 5 an unfinished release journal blocks the start (run --recover), 6 collect pass done, 7 collect pass done with recorded gate failures (M722). No automatic retries, no parameter changes.
M416 (audit F20): the run is a journaled release (tools/release_journal.py): the working tree outside raw/ is snapshotted before the first stage; a failed stage, an exception or SIGINT/SIGTERM rolls every file back
and verifies the tree hash, a green run commits and records its write set. --keep-on-failure leaves the state for inspection (journal stays open until --recover); --no-journal disables it (development only);
--recover rolls an interrupted or kept release back."""
import argparse, datetime as dt, hashlib, json, os, signal, subprocess, sys, threading, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


COLLECT_HARD_STOPS = ("static_preflight", "preflight", "ingest_core", "leaf_guard_early", "leaf_guard", "ci_anchor", "release_check")      # M722: integrity gates still end a discovery pass (everything after them would run on an invalid state)


COLLECT_RELEASED = ("leaf_guard",)      # M835 (Director ruling 1 of group A, C1): leaves the hard-stop list ONLY for a run holding a collect token; a real run keeps it hard. C7 (leaf_guard_early may leave): not used, Director review of M835 (simplest reading: its non-zero rc is a crash and ends the pass)
LEAF_GUARD_COLLECT_REPORT = "leaf_guard_collect_report.json"
LEAF_GUARD_RULING = "analyses/M835_director_ruling_leaf_guard_collect.json"


def hard_stops(collect):
    """C1: the stages that end a pass at once. A real run (collect False) uses the full list."""
    return tuple(x for x in COLLECT_HARD_STOPS if not (collect and x in COLLECT_RELEASED))


def collect_cmd(cmd, report_path):
    """C3: the leaf_guard command of a collect pass writes its report under runs/<ts>/ (never analyses/leaf_guard_report.json). Same script, same rules, no skip flag. A command without --out is returned unchanged plus --out."""
    cmd = list(cmd)
    if "--out" in cmd and cmd.index("--out") + 1 < len(cmd):
        cmd[cmd.index("--out") + 1] = report_path
        return cmd
    return cmd + ["--out", report_path]


def leaf_guard_finding(stage_id, returncode, report_path, log_path=None):
    """C2/C7: a failing leaf_guard is a collectable finding only when it is clean: stage `leaf_guard`, rc exactly 1, a report written by this execution that parses, nUnexpected an int > 0 and a non-empty `unexpected` list.
    Traceback in the log / other rc / unreadable or empty report / nUnexpected != len(unexpected) / any other stage -> None (a hard stop). -> {"nUnexpected", "paths", "report"}."""
    if stage_id != "leaf_guard" or returncode != 1 or not report_path or not os.path.isfile(report_path):
        return None
    try:
        with open(report_path, encoding="utf-8") as f:
            rep = json.load(f)
        n, un = rep["nUnexpected"], rep["unexpected"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0 or not isinstance(un, list) or not un or n != len(un):
        return None
    if log_path and os.path.isfile(log_path):
        with open(log_path, encoding="utf-8", errors="replace") as f:
            if "Traceback (most recent call last)" in f.read():
                return None
    paths = [(u.get("path") or u.get("leaf") or "?") if isinstance(u, dict) else str(u) for u in un[:20]]
    return {"nUnexpected": n, "paths": [str(x)[:200] for x in paths], "report": os.path.relpath(report_path, ROOT)}


def sha(path):
    if not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()[:16]


def select_stages(stages, only=None, frm=None, skip=()):
    """F10 (audit 2026-10-05): every requested stage ID must exist and the selection must not be empty (an unknown --only used to run
    zero stages and exit 0)."""
    ids = [s["id"] for s in stages]
    bad = [x for x in ([only] if only else []) + ([frm] if frm else []) + list(skip or []) if x not in ids]
    if bad:
        raise ValueError("unknown stage ID(s) %s; valid IDs: %s" % (bad, ids))
    if only:
        stages = [s for s in stages if s["id"] == only]
    elif frm:
        stages = stages[ids.index(frm):]
    stages = [s for s in stages if s["id"] not in (skip or ())]
    if not stages:
        raise ValueError("the stage selection is empty (nothing would run)")
    return stages


def resolve_cmd(cmd):
    """M397: stage commands start with 'python3'. On Windows that name resolves to the Microsoft Store app-execution alias (WindowsApps\\python3.exe), which intermittently fails to launch
    (WinError 1920 in the 2026-10-11 replay: three stages started, the fourth did not) and then also runs a different interpreter than the orchestrator. Launch the stage with the
    interpreter that is running this script instead. Other commands (node, ...) are unchanged."""
    cmd = list(cmd)
    if cmd and cmd[0] in ("python3", "python"):
        cmd[0] = sys.executable
    return cmd


def launch(cmd, **kw):
    """subprocess.run, but a launch failure (OSError: the stage never started) is returned as a failed stage with the error in its log instead of crashing the whole run before status.json / failure.json are written."""
    try:
        return subprocess.run(resolve_cmd(cmd), **kw), None
    except OSError as ex:
        class _Failed:                                           # same interface as CompletedProcess for the fields used below
            returncode = 127
        return _Failed(), repr(ex)


STALL_FACTOR, STALL_MIN_S = 3.0, 600.0          # M952: alarm when a stage runs past 3x its median of earlier runs (never below 10 minutes); report only, nothing is stopped


def stage_medians(runs_dir):
    """median seconds per stage over the ok records of earlier runs/<ts>/status.json."""
    got = {}
    for d in (sorted(os.listdir(runs_dir)) if os.path.isdir(runs_dir) else []):
        try:
            with open(os.path.join(runs_dir, d, "status.json"), encoding="utf-8") as f:
                recs = json.load(f).get("stages") or []
        except (OSError, ValueError, AttributeError):
            continue
        for r in recs:
            if r.get("status") == "ok" and (r.get("seconds") or 0) > 0:
                got.setdefault(r.get("id"), []).append(r["seconds"])
    return {k: sorted(v)[len(v) // 2] for k, v in got.items()}


def stall_limit(medians, stage_id):
    m = medians.get(stage_id)
    return None if m is None else max(STALL_MIN_S, STALL_FACTOR * m)


def stall_timer(stage_id, limit):
    if limit is None:
        return None

    def alarm():
        print("run_ingest: ALARM stage %s has run for more than %.0f min (3x its median); it may be stalled (check that the machine did not sleep)" % (stage_id, limit / 60), file=sys.stderr, flush=True)
    t = threading.Timer(limit, alarm)
    t.daemon = True
    t.start()
    return t


def keep_awake():
    """M952: ask Windows not to sleep while a run is live, released when this process ends (a request: modern standby on battery can still override it). No effect elsewhere."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)


class _NoTrace:
    def before(self, sid, env):
        pass

    def after(self, sid):
        pass


def _io_trace(rd):
    try:
        import io_trace
    except ImportError:
        return _NoTrace()
    return io_trace.Trace(ROOT, rd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--from", dest="frm")
    ap.add_argument("--only")
    ap.add_argument("--skip", nargs="*", default=[])
    ap.add_argument("--skip-unchanged", action="store_true",
                    help="M385: skip every analysis stage when the run fingerprint (sources, data, outputs, raw listing, environment) equals the last fully green run; "
                         "preflight/build_html/jsdom/release_check/state always run (tools/run_fingerprint.py)")
    ap.add_argument("--no-journal", action="store_true", help="M416: no snapshot/rollback (development only)")
    ap.add_argument("--keep-on-failure", action="store_true", help="M416: on failure leave the mixed state in place for inspection (the journal stays open; the next run needs --recover)")
    ap.add_argument("--resume", action="store_true", help="M464: restore the longest valid prefix of the stage checkpoints of a previous failed full run (same data state, unchanged stage code) and execute only the first changed/failed stage and later ones; the journal still snapshots first and rolls back on any failure")
    ap.add_argument("--fresh", action="store_true", help="M609: ignore stored checkpoints and run every stage (resume is the default for a full journaled run: after a gate stop the next plain run restores the stages that already passed; the chain keys still guarantee the same data state and stage code)")
    ap.add_argument("--no-checkpoints", action="store_true", help="M464: do not save stage checkpoints (full journaled runs save them by default under runs/.checkpoints/)")
    ap.add_argument("--collect-stops", action="store_true", help="M610b: discovery pass: stages whose gate needs a ruling (acknowledgeable escalations) record a stop (runs/<ts>/stops/) and are treated as acknowledged with their splice withheld, so every escalation of the batch is found in one pass; any other failure still stops it. Never commits: the tree is always rolled back; exit code 6 = collect_done (tools/stop_protocol.py)")
    ap.add_argument("--continue-on-gate-failure", action="store_true", help="M722: with --collect-stops: a plain gate failure of a stage outside COLLECT_HARD_STOPS is recorded (runs/<ts>/gate_failures.json) and the pass goes on to the next stage (default unchanged: the first plain failure ends the pass); result collect_done_with_gate_failures, exit code 7; still never commits")
    ap.add_argument("--record-normalised", action="store_true", help="M610b pilot: record in status.json, per stage, the normalised hash of every declared output (tools/state_hash.py normalised_sha: pre-registered run-time stamp leaves dropped) so tools/collect_pass_compare.py can compare a collect pass with the real run; slower, never needed for an ordinary run")
    ap.add_argument("--prune", action="store_true", help="M982: after a green full run also DELETE old checkpoint chains, closed journals and ingest_core backups (tools/prune_runs.py); default: only list them in runs/<ts>/prune.json")
    ap.add_argument("--recover", action="store_true", help="M416: roll back an interrupted or kept release from its journal, then exit")
    ap.add_argument("--keep-code-edits", action="store_true", help="M929: with --recover, keep code files edited after the snapshot (default: stop and list them)")
    ap.add_argument("--discard-code-edits", action="store_true", help="M929: with --recover, restore the snapshot over code files edited after it")
    a = ap.parse_args()
    a.resume = not a.fresh                      # M609: resume is the default for a full journaled run (chain keys decide validity; an empty or invalid chain just runs every stage)
    explicit_resume = "--resume" in sys.argv
    import release_journal as RJ
    if a.recover:
        try:
            rep_ = RJ.Journal.recover(ROOT, code_edits="keep" if a.keep_code_edits else "discard" if a.discard_code_edits else None)
        except RJ.ReleaseError as ex:
            print(json.dumps({"error": str(ex)}), file=sys.stderr)
            return 4
        import stop_protocol as SP_
        for r_ in rep_:                                   # M610b (Director R2): the token of a recovered collect pass goes only with a successful rollback
            if r_["state"] == "rolled_back":
                SP_.close_token(os.path.join(ROOT, "runs", r_["run"]))
        print(json.dumps({"recovered": rep_}))
        return 0 if all(r["state"] == "rolled_back" for r in rep_) else 4
    if a.continue_on_gate_failure and not a.collect_stops:
        print("run_ingest: --continue-on-gate-failure needs --collect-stops", file=sys.stderr)
        return 2
    if a.collect_stops and (a.only or a.frm or a.skip or a.skip_unchanged or a.no_journal or a.keep_on_failure or a.dry_run):
        print("run_ingest: --collect-stops needs a full journaled run (no --only/--from/--skip/--skip-unchanged/--no-journal/--keep-on-failure/--dry-run): the pass must roll back and must not commit", file=sys.stderr)
        return 2
    cfg = json.load(open(os.path.join(ROOT, "tools", "ingest_stages.json"), encoding="utf-8"))
    stages = cfg["stages"]
    try:
        stages = select_stages(stages, a.only, a.frm, a.skip)
    except ValueError as e:
        print("run_ingest: " + str(e), file=sys.stderr)
        return 2

    import run_fingerprint as RF
    full_run = not (a.only or a.frm or a.skip)
    skip_ids, skip_reason = set(), "skip-unchanged not requested"
    if os.path.isdir(os.path.join(ROOT, "raw")):             # M621 (P-02b): the effective raw root (always raw/, forced again below) is resolved BEFORE the fingerprint plan reads it
        os.environ["XT_RAW_DIR"] = os.path.join(ROOT, "raw")
    if a.skip_unchanged and full_run:
        skip_ids, skip_reason, _ = RF.plan(ROOT, cfg["stages"], True)
    if a.skip_unchanged:
        print("run_ingest: skip-unchanged: %s%s" % (skip_reason, " -> skipping %d stages" % len(skip_ids) if skip_ids else ""), file=sys.stderr)
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_started_at = dt.datetime.now(dt.timezone.utc).isoformat()     # M513: ISO start of this run (XT_RUN_STARTED_AT for the stamp pass)
    rd = os.path.join(ROOT, "runs", ts)
    if a.dry_run:
        print(json.dumps([{"id": s["id"], "cmd": s["cmd"], "verified": s.get("verified"), "implemented": s.get("implemented", True)} for s in stages], indent=1))
        return 0
    os.makedirs(rd, exist_ok=True)
    journal = None
    if not a.no_journal:
        journal = RJ.Journal(ROOT, rd)
        try:
            journal.begin({"stages": [s["id"] for s in stages], "argv": sys.argv[1:]})
        except RJ.ReleaseError as ex:
            print(json.dumps({"error": str(ex)}), file=sys.stderr)
            return 5
        def _on_signal(signum, frame):                    # SIGTERM / SIGBREAK: unwind like Ctrl-C so the rollback below runs
            raise KeyboardInterrupt("signal %s" % signum)
        for _sig in ("SIGTERM", "SIGBREAK"):
            if hasattr(signal, _sig):
                signal.signal(getattr(signal, _sig), _on_signal)
    import stop_protocol as SP
    collect_token = SP.issue_token(rd) if a.collect_stops else None       # M610b: a runner-issued token tied to this run's open journal (not an XT_* variable)
    env = dict(os.environ)
    for _k in (SP.TOKEN_ENV, SP.DIR_ENV):                                   # a stale inherited token never switches a run into collect mode
        env.pop(_k, None)
    env.setdefault("PYTHONUTF8", "1")          # repo files are UTF-8; Windows default (cp1251/cp1252) breaks open() without encoding=
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("XT_TIMINGS", "1")          # M1010 (M998-18): per-analysis wall times in the arrays stage log (report only)
    shim = os.path.join(ROOT, "tools", "eol_shim")      # text-mode writes default to LF (repo canonical bytes; see tools/eol_shim/sitecustomize.py)
    env["PYTHONPATH"] = shim + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    if os.path.isdir(os.path.join(ROOT, "raw")):
        # M369: always raw/ (was setdefault: an inherited XT_RAW_DIR=raw_only, the staged view without the comparison files, failed preflight).
        # Stages that need the staged view declare it in tools/ingest_stages.json "env".
        want = os.path.join(ROOT, "raw")
        if env.get("XT_RAW_DIR") and os.path.abspath(env["XT_RAW_DIR"]) != os.path.abspath(want):
            print(f"NOTE: XT_RAW_DIR={env['XT_RAW_DIR']} overridden with {want} for run_ingest (per-stage env still applies)", file=sys.stderr)
        env["XT_RAW_DIR"] = want
    status = {"run": ts, "stages": [], "result": "ok", "runStartedAt": run_started_at}
    rc_final = 0
    medians = stage_medians(os.path.join(ROOT, "runs"))
    cp, k_restored = None, 0
    collect_nosave = False
    gate_failures = []                                            # M722: plain gate failures recorded by a collect pass
    try:
        if journal is not None and full_run and not skip_ids and not a.skip_unchanged and not a.no_checkpoints:
            import ingest_checkpoint as ICP
            cp = ICP.Checkpoints(ROOT, cfg["stages"])
        elif explicit_resume:
            print("run_ingest: --resume needs a full journaled run with checkpoints (no --only/--from/--skip/--no-journal/--skip-unchanged/--no-checkpoints): running normally", file=sys.stderr)
        if cp is not None:
            cp.begin()
            cp.run_started_at = run_started_at
            if a.resume:
                try:
                    k_restored, cinfo = cp.try_restore()
                except Exception as ex:                       # CheckpointError, or a corrupt entry / failed copy: discard the chain, roll back
                    cp.discard()                                  # a chain that cannot be restored must not fail every later --resume
                    k_restored, cinfo = -1, {"reason": "restore failed: %s" % ex}
                status["checkpoint"] = dict(cinfo, resumed=k_restored > 0)
                print("run_ingest: --resume: %s" % json.dumps(status["checkpoint"]), file=sys.stderr)
                if k_restored < 0:
                    raise RuntimeError("checkpoint restore failed: " + cinfo["reason"])
                if k_restored > 0:                                  # M611: a resumed run carries the start of the run that began the chain (stamps: computedAt = run start)
                    _orig = cp.chain_start()
                    if _orig:
                        status["resumedFromRunStart"] = _orig
                        run_started_at = _orig
                        status["runStartedAt"] = _orig
                        cp.run_started_at = _orig
        trace = None
        for idx, s in enumerate(stages):
            if idx < k_restored and not s.get("rerun_on_resume"):     # rerun_on_resume: stage writes state outside the checkpointed data state (raw_only/); idempotent, re-executed after a restore
                status["stages"].append({"id": s["id"], "rc": 0, "seconds": 0.0, "status": "restored_from_checkpoint",
                                         **({"staleObserverReport": True} if s["id"] in (status.get("checkpoint") or {}).get("staleObserverReports", []) else {}),      # M829: an observer restored although its code changed (its report is from the earlier code)
                                         "outputs": {o: sha(os.path.join(ROOT, o)) for o in s.get("outputs", [])},
                                         **({"outputsNormalised": {o: __import__("state_hash").normalised_sha(os.path.join(ROOT, o)) for o in s.get("outputs", [])}} if a.record_normalised else {})})
                continue
            if s["id"] in skip_ids:
                status["stages"].append({"id": s["id"], "rc": None, "seconds": 0.0, "status": "skipped_unchanged", "reason": skip_reason})
                continue
            t0 = time.time()
            n_stops0 = len(SP.load_records(rd)) if collect_token else 0
            log = os.path.join(rd, s["id"] + ".log")
            with open(log, "w", encoding="utf-8") as lf:
                senv = dict(env)
                senv["XT_RUN_STAGES_OK"] = ",".join(r_["id"] for r_ in status["stages"] if r_.get("status") in ("ok", "restored_from_checkpoint"))     # M513: the run record the stamp pass reads
                senv["XT_RUN_STARTED_AT"] = run_started_at
                if k_restored > 0:
                    senv["XT_RESUME_RESTORED"] = ",".join(x["id"] for x in stages[:k_restored])      # M722: which stages this run restored from the chain (read by the static preflight anchor check)
                if a.fresh or a.no_checkpoints:
                    senv["XT_INGEST_NO_SUBCHECKPOINT"] = "1"      # M835 (R8): --fresh / --no-checkpoints also bypass the sub-checkpoint of ingest_core
                if collect_token:
                    senv[SP.TOKEN_ENV], senv[SP.DIR_ENV] = collect_token, rd
                for k, v in (s.get("env") or {}).items():          # per-stage env; "$ROOT" expands to the repo root
                    senv[k] = v.replace("$ROOT", ROOT)
                lg_report, cmd_ = None, s["cmd"]
                if collect_token and s["id"] == "leaf_guard":              # M835 (C3): the discovery report lives in the run directory; a stale file never counts
                    lg_report = os.path.join(rd, LEAF_GUARD_COLLECT_REPORT)
                    if os.path.exists(lg_report):
                        os.remove(lg_report)
                    cmd_ = collect_cmd(cmd_, lg_report)
                # M991: report-only record of what the stage reads and writes (XT_IO_TRACE=0 off, =keys adds payload keys read)
                trace = trace or _io_trace(rd)
                trace.before(s["id"], senv)
                keep_awake()
                watch_ = stall_timer(s["id"], stall_limit(medians, s["id"]))
                try:
                    r, launch_error = launch(cmd_, cwd=ROOT, env=senv, stdout=lf, stderr=subprocess.STDOUT)
                finally:
                    if watch_ is not None:
                        watch_.cancel()
                if launch_error:
                    lf.write("run_ingest: the stage could not be launched: %s (command %r)\n" % (launch_error, s["cmd"]))
            trace.after(s["id"])
            rec = {"id": s["id"], "rc": r.returncode, "seconds": round(time.time() - t0, 1),
                   "outputs": {o: sha(os.path.join(ROOT, o)) for o in s.get("outputs", [])}}
            if a.record_normalised:
                import state_hash as SH
                rec["outputsNormalised"] = {o: SH.normalised_sha(os.path.join(ROOT, o)) for o in s.get("outputs", [])}
            if r.returncode == 3 and s.get("implemented") is False:
                rec["status"] = "not_implemented"
            else:
                rec["status"] = "ok" if r.returncode == 0 else "gate_failed"
            if collect_token and len(SP.load_records(rd)) > n_stops0:          # M610b (Director R2): the stage recorded a stop and withheld (or provisionally passed) its effect
                rec["collectedStops"] = len(SP.load_records(rd)) - n_stops0
            status["stages"].append(rec)
            if collect_token and s["id"] == "leaf_guard":
                collect_nosave = True                      # M835 (C2 of the design review): the collect command writes its report elsewhere, so this stage and everything after it are never checkpointed in a discovery pass
            if rec["status"] == "ok" and cp is not None and idx >= k_restored and not collect_nosave and (not a.collect_stops or (not gate_failures and not SP.load_records(rd))):      # M610b: the state after a stop is provisional; M828 (R6): a collect pass keeps the checkpoints of the clean prefix (stages before its first stop or collected failure: identical to a real run)
                cp.save(s)
            lg_finding = leaf_guard_finding(s["id"], r.returncode, lg_report, log) if (rec["status"] == "gate_failed" and collect_token and s["id"] in COLLECT_RELEASED) else None
            if rec["status"] == "gate_failed" and collect_token and a.continue_on_gate_failure and s["id"] not in hard_stops(True) and (s["id"] not in COLLECT_RELEASED or lg_finding):      # M722: a discovery pass records a plain gate failure and goes on, so every stop of the batch is found in one pass (later stages may fail only as a consequence: flagged)
                tail_ = open(log, errors="replace", encoding="utf-8").read().splitlines()[-12:]
                gate_failures.append({"stage": s["id"], "returncode": r.returncode, "log": os.path.relpath(log, ROOT), "afterEarlierFailure": bool(gate_failures), "lastLines": [x[:300] for x in tail_],
                                      **({"collectedFinding": dict(lg_finding, ruling=LEAF_GUARD_RULING, note="C4: acks drafted from this report need their own Director ruling and take effect only when the real-run leaf_guard validates them (masterMd5 bound); nothing here writes an ack or the rules")} if lg_finding else {}),
                                      **({"possibleConsequenceOf": ["leaf_guard"]} if any(g_["stage"] == "leaf_guard" for g_ in gate_failures) else {})})      # M835 (C6): a failure after a collected leaf_guard may be its consequence
                rec["status"] = "gate_failed_collected"
                continue
            if rec["status"] != "ok":
                status["result"] = rec["status"]
                tail = open(log, errors="replace", encoding="utf-8").read().splitlines()[-50:]
                json.dump({"stage": s["id"], "title": s["title"], "returncode": r.returncode, "status": rec["status"],
                           "log": os.path.relpath(log, ROOT), "last_lines": tail}, open(os.path.join(rd, "failure.json"), "w", encoding="utf-8"), indent=1)
                rc_final = 3 if rec["status"] == "not_implemented" else 1
                break
    except BaseException as ex:                                  # M416: exception or signal mid-run: roll back, then re-raise
        status["result"], status["error"] = "exception", repr(ex)[:300]      # M1010 (E9): the run is recorded even when it dies
        with open(os.path.join(rd, "status.json"), "w", encoding="utf-8") as sf:
            json.dump(status, sf, indent=1)
        if journal is not None:
            rb = journal.rollback("exception: %r" % (ex,)) if not a.keep_on_failure else journal.keep_for_debug("exception: %r" % (ex,))
            print(json.dumps({"journal": rb["state"], "run": ts}), file=sys.stderr)
            if collect_token and rb["state"] == "rolled_back":          # M610b (Director R2): the token is removed only AFTER the rollback succeeded
                SP.close_token(rd)
        raise
    if collect_token:                                             # M610b: end of the discovery pass: export provisional artifacts and briefs, close the token, never commit
        collect_summary = SP.finish_pass(rd, ROOT)
        status["collect"] = collect_summary
        if gate_failures:
            status["collect"]["gateFailures"] = gate_failures
            json.dump({"note": "plain gate failures of a collect pass (not acknowledgeable escalations); a failure after the first may be a consequence of it", "gateFailures": gate_failures},
                      open(os.path.join(rd, "gate_failures.json"), "w", encoding="utf-8"), indent=1)
        if status["result"] == "ok":
            status["result"] = "collect_done" if not gate_failures else "collect_done_with_gate_failures"
            rc_final = 6 if not gate_failures else 7              # 4 already means a failed rollback; 7 = the pass completed but at least one stage failed its gate (fix it, then run a plain run: stages before it are restored)
    if cp is not None:
        if cp.notes:
            status.setdefault("checkpoint", {})["notes"] = cp.notes[:5]
        if status["result"] == "ok":
            cp.discard()                                          # a green full run needs no chain
            if not collect_token:
                try:
                    import core_subcheckpoint as CSC_
                    CSC_.discard(ROOT)                                # M835 (R8, review R8-3): the sub-entry is removed only after a green REAL run (a collect pass leaves it for the real run after a rules change)
                except Exception as ex_:                          # an optimisation: never fails a green run (a toy root without the module, an unreadable store)
                    print("run_ingest: sub-checkpoint cleanup skipped: %r" % (ex_,), file=sys.stderr)
    if journal is not None:
        declared = {o for st in cfg["stages"] for o in (st.get("outputs") or [])}
        if collect_token:
            jd = journal.rollback("collect pass: the tree is always rolled back")
            status["journal"] = {"state": jd["state"], "restored": {k: len(v) for k, v in jd["restored"].items()}, "mismatches": jd["rollbackMismatches"][:10], "rawAdded": jd["rawAdded"][:20]}
            if jd["state"] != "rolled_back":
                rc_final = 4
            else:
                SP.close_token(rd)                               # M610b (Director R2): only after the rollback succeeded; a failed rollback leaves the token (release_check fails)
        elif status["result"] == "ok":
            jd = journal.commit(declared)
            status["journal"] = {"state": jd["state"], "nChanged": len(jd["writeSet"]["changed"]), "nCreated": len(jd["writeSet"]["created"]), "nDeleted": len(jd["writeSet"]["deleted"]),
                                 "undeclaredWrites": jd["undeclaredWrites"][:50], "rawAdded": jd["rawAdded"][:20]}
        elif a.keep_on_failure:
            jd = journal.keep_for_debug("stage failure: %s" % status["result"])
            status["journal"] = {"state": jd["state"], "note": "mixed state left in place; run tools/run_ingest.py --recover to roll back"}
        else:
            jd = journal.rollback("stage failure: %s" % status["result"])
            status["journal"] = {"state": jd["state"], "restored": {k: len(v) for k, v in jd["restored"].items()}, "mismatches": jd["rollbackMismatches"][:10], "rawAdded": jd["rawAdded"][:20]}
            if jd["state"] != "rolled_back":
                rc_final = 4
    json.dump(status, open(os.path.join(rd, "status.json"), "w", encoding="utf-8"), indent=1)
    if full_run and not skip_ids and status["result"] == "ok" and not collect_token:
        RF.save_ledger(ROOT, RF.components(ROOT, cfg["stages"]), ts)      # M385: state left by a fully green, fully executed run
        if journal is not None:                       # M982: last action of a green run: nothing it needs is left to do, the lock is released; upkeep never changes the result
            try:
                import prune_runs as PR_
                pr = PR_.prune(ROOT, apply=a.prune)
                with open(os.path.join(rd, "prune.json"), "w", encoding="utf-8", newline="\n") as f_:
                    json.dump(pr, f_, indent=1)
                print("run_ingest: pruning: %s, %d item(s) %s" % (pr["status"], len(pr["deleted" if a.prune else "wouldDelete"]), "deleted" if a.prune else "could be deleted (listed only; --prune deletes)"), file=sys.stderr)
            except Exception as ex_:                              # a toy root without the module, an unreadable folder
                print("run_ingest: pruning skipped: %r" % (ex_,), file=sys.stderr)
    print(json.dumps({"run": ts, "result": status["result"], "status_path": os.path.relpath(os.path.join(rd, "status.json"), ROOT)}))
    return rc_final


if __name__ == "__main__":
    sys.exit(main())
