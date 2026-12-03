#!/usr/bin/env python3
"""PreToolUse hook: block Edit/Write on integrity-anchored files (raw drive CSVs, drive_master.csv, raw_manifest.json; M726: the frozen winter predictions and their frozen input copies).
Reads the hook JSON from stdin. Exit 2 = block (message on stderr). Pipeline scripts write these files via Bash, not via Edit.
M828 (R7): while a run holds runs/.release.lock and its pid is alive, Edit/Write on any file INSIDE the repository except the human decision files (tools/ack_inputs.json) is blocked: an edit during a run invalidates its checkpoint chain or makes the rollback fail (M827: rollback_failed, hours lost)."""
import json, os, re, sys

PROTECTED = [
    r"(^|/)raw/[^/]+\.csv$",
    r"(^|/)(20\d{6}[ _]\d{6}|20\d\d-\d\d-\d\d[ _]\d\d-\d\d-\d\d)\.csv$",
    r"(^|/)e4ORCE_[^/]+\.csv$",
    r"(^|/)drive_master\.csv$",
    r"(^|/)raw_manifest\.json$",
    r"(^|/)analyses/M717_frozen_sources/",              # M726 (G1): the frozen inputs of the winter freeze
    r"(^|/)analyses/M717_winter_predictions\.json$",    # M726 (G1): the frozen winter predictions
    r"(^|/)analyses/M726_extractor_registry\.json$",     # M727: the extractor registry of the winter freeze
    r"(^|/)tools/winter_extractors\.py$",                # M727: the frozen extractors
    r"(^|/)analyses/M728_extractor_registry\.json$",     # M728: the extractor registry (version 2)
    r"(^|/)tools/winter_extractors_b\.py$",              # M728: the frozen P4 extractor
    r"(^|/)analyses/M731_extractor_registry\.json$",     # M731: the extractor registry (version 3)
    r"(^|/)analyses/M731_frozen_engine/",                # M731: the vendored replay engine and its frozen inputs
    r"(^|/)analyses/M731_(consistency|engine)_check\.json$",   # M731: the frozen-basis checks (the P6 tolerance is read from the first)
    r"(^|/)tools/(winter_p6|winter_p2_band|winter_p2_band_run)\.py$",   # M731: the frozen P6 extractor and the realised-band tool and runner
    r"(^|/)analyses/M736_extractor_registry\.json$",     # M736: the extractor registry (version 4)
    r"(^|/)tools/winter_p2_v4\.py$",                     # M736: the frozen P2 v4 handling (path-carry bound, offset-adjusted sensitivity)
    r"(^|/)analyses/M732_extractor_registry\.json$",      # M732: the extractor registry (version 5)
    r"(^|/)tools/winter_p1\.py$",                         # M732: the frozen P1 extractor
    r"(^|/)analyses/M732_(fidelity|replay)_check\.json$",  # M732: the frozen-basis checks
]

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
NESTED_CHECKOUTS = (".claude/worktrees/",)


def _spellings(path):
    """The path as given, slash-normalised, and with an NTFS stream suffix (::$DATA) and trailing dots / spaces removed (Windows resolves those to the same file)."""
    p = path.replace(chr(92), "/")
    q = re.sub(r"[. ]+$", "", re.sub(r"::\$\w+$", "", p))
    return [path, p, q]


def pid_alive(pid):
    """Windows-safe liveness test (os.kill(pid, 0) would TERMINATE the process on Windows)."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            return bool(k.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259          # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _norm(path):
    """Canonical form of a hook path: Git-Bash /c/dir paths -> C:/dir, 8.3 short names and symlinks resolved (realpath), so one file has one spelling."""
    p = path.replace(chr(92), "/")
    m = re.match(r"^/([A-Za-z])/(.*)$", p)
    if m and sys.platform == "win32":
        p = m.group(1).upper() + ":/" + m.group(2)
    return os.path.realpath(p)


def live_run(root=ROOT):
    """-> the run id of a live release run (lock file with a living pid), else None."""
    try:
        d = json.load(open(os.path.join(root, "runs", ".release.lock"), encoding="utf-8"))
        return str(d.get("run")) if pid_alive(int(d.get("pid"))) else None
    except (OSError, ValueError, TypeError):
        return None


def blocked_by_run(path, root=ROOT):
    """-> the run id if `path` is a repository file that must not be edited while that run is live (ack / decision inputs and files outside the repository are allowed)."""
    run = live_run(root)
    if not run or not path:
        return None
    if chr(0) in path:                                   # not a real path: block while a run is live (the normalisation below would not resolve it)
        return run
    try:
        rel = os.path.relpath(_norm(path), os.path.realpath(root)).replace(os.sep, "/")
    except (ValueError, OSError):                       # a path that cannot be normalised (embedded NUL, a \\?\ path across drives): block while a run is live
        return run
    if rel.startswith("..") or os.path.isabs(rel):
        return None
    if rel.startswith(NESTED_CHECKOUTS):                 # M829: a nested git worktree (.claude/worktrees/<name>/...) is another checkout, not part of the live run's tree (.claude is excluded from its data state and journal)
        return None
    sys.path.insert(0, os.path.join(root, "tools"))
    try:
        import release_journal as RJ
        if RJ.is_ack_input(rel) or rel == "tools/ack_inputs.json":
            return None
    except Exception:
        pass
    return run


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    path = (payload.get("tool_input") or {}).get("file_path", "") or ""
    for pat in PROTECTED:
        if any(re.search(pat, c, re.I) for c in _spellings(path)):          # M829 (audit C3): Windows hook paths use backslashes, differ in case, carry trailing dots / spaces or an NTFS data-stream suffix; the original spelling is still tried first, so nothing blocked before is unblocked
            sys.stderr.write(
                f"BLOCKED: {path} is integrity-anchored (raw data / drive_master.csv / raw_manifest.json / frozen winter freeze files). "
                "Only pipeline scripts may write it; edit scripts, not data.\n")
            return 2
    run = blocked_by_run(path)
    if run:
        sys.stderr.write(f"BLOCKED: release run {run} is live (runs/.release.lock): editing {path} would invalidate its checkpoint chain or break its rollback. Wait for the run to end, or stop it first.\n")
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
