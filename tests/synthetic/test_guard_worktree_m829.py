"""M829: the live-run edit guard (tools/guard_paths.py, M828 R7) ignores a nested git worktree under .claude/worktrees/: it is another checkout, not part of the live run's tree (.claude is excluded from the run's data
state and journal). Negative controls: other paths under .claude, a look-alike directory, a '..' escape back into the repository, and integrity-anchored files inside a nested worktree stay blocked."""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import guard_paths as GP


def main():
    tmp = tempfile.mkdtemp(prefix="xt_m829g_")
    try:
        root = os.path.join(tmp, "repo")
        os.makedirs(os.path.join(root, "runs"))
        os.makedirs(os.path.join(root, "tools"))
        os.makedirs(os.path.join(root, ".claude", "worktrees", "wt1", "tools"))
        shutil.copy(os.path.join(REPO, "tools", "ack_inputs.json"), os.path.join(root, "tools", "ack_inputs.json"))
        shutil.copy(os.path.join(REPO, "tools", "release_journal.py"), os.path.join(root, "tools", "release_journal.py"))
        json.dump({"run": "R1", "pid": os.getpid()}, open(os.path.join(root, "runs", ".release.lock"), "w", encoding="utf-8"))
        wt = os.path.join(root, ".claude", "worktrees", "wt1")
        assert GP.blocked_by_run(os.path.join(wt, "tools", "new_tool.py"), root) is None, "a file of a nested worktree is not the live run's tree"
        assert GP.blocked_by_run(os.path.join(wt, "analyses", "x.json"), root) is None
        # controls
        assert GP.blocked_by_run(os.path.join(root, "tools", "new_tool.py"), root) == "R1"
        assert GP.blocked_by_run(os.path.join(root, ".claude", "settings.json"), root) == "R1", "only .claude/worktrees/ is exempt"
        assert GP.blocked_by_run(os.path.join(root, ".claude", "worktreesX", "a.py"), root) == "R1", "a look-alike directory is not exempt"
        assert GP.blocked_by_run(os.path.join(wt, "..", "..", "..", "tools", "new_tool.py"), root) == "R1", "a .. escape back into the repository is blocked"
        assert GP.blocked_by_run(os.path.join(wt, "..", "..", "settings.json"), root) == "R1"
        # the integrity-anchored patterns still apply inside a nested worktree (the hook entry point)
        hook = os.path.join(REPO, "tools", "guard_paths.py")
        raw_csv = os.path.join(wt, "raw", "2026-12-01 10-00-00.csv")
        for p, want in ((raw_csv, 2), (raw_csv.replace(chr(92), "/"), 2), (os.path.join(wt, "drive_master.csv"), 2), (os.path.join(wt, "raw", "notes.txt"), 0),
                     (os.path.join(wt, "Drive_Master.CSV"), 2), (os.path.join(wt, "drive_master.csv."), 2), (os.path.join(wt, "drive_master.csv::$DATA"), 2),
                     (wt.replace(chr(92), "/") + "/raw/sub" + chr(92) + "x.csv", 2),            # blocked before M829 (the backslash was swallowed by [^/]+): still blocked
                     (os.path.join(wt, "drive_master.csv.bak"), 0)):
            r = subprocess.run([sys.executable, hook], input=json.dumps({"tool_input": {"file_path": p}}), capture_output=True, text=True, encoding="utf-8")
            assert r.returncode == want, (p, r.returncode, r.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("OK test_guard_worktree_m829")


if __name__ == "__main__":
    main()
