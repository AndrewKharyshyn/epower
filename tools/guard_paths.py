#!/usr/bin/env python3
"""PreToolUse hook: block Edit/Write on integrity-anchored files (raw drive CSVs, drive_master.csv, raw_manifest.json; M726: the frozen winter predictions and their frozen input copies).
Reads the hook JSON from stdin. Exit 2 = block (message on stderr). Pipeline scripts write these files via Bash, not via Edit.
M828 (R7): while a run holds runs/.release.lock and its pid is alive, Edit/Write on any file INSIDE the repository except the human decision files (tools/ack_inputs.json) is blocked: an edit during a run invalidates its checkpoint chain or makes the rollback fail (M827: rollback_failed, hours lost).
M836: the same two rules apply to a Bash command (tool_name Bash): writes by redirection, tee, sed -i, cp / mv / rm / touch / truncate / dd, mutating git verbs, PowerShell write cmdlets and a second run_ingest.py / release_check.py (see bash_block_reason). Read-only commands always pass. The Bash matcher is a TRIPWIRE on the command text, not a sandbox: variables, command substitution, globs, a cd, or a write done inside a script it runs are not resolved."""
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
    r"(^|/)docs/history/changelog/CHANGELOG_\d{4}-\d{2}\.md$",         # M942: closed change-log months are never edited (sha256 in MANIFEST.json; tools/changelog_roll.py writes them from Python)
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


# ---- M836: Bash-command matcher ------------------------------------------------------------------------------------------------------------------------------------------------
GIT_MUTATING = {"checkout", "restore", "reset", "clean", "stash", "switch", "merge", "rebase", "commit", "pull", "cherry-pick", "revert", "apply", "am", "rm", "mv"}
GIT_PATH_VERBS = {"checkout", "restore", "rm", "mv", "reset", "stash"}      # outside a live run these block only when an argument names an integrity-anchored file
PS_WRITE = {"set-content", "out-file", "add-content", "remove-item", "copy-item", "move-item", "clear-content", "new-item", "rename-item", "set-itemproperty"}
RUN_SCRIPTS = ("run_ingest.py", "release_check.py")
SHELLS = {"bash", "sh", "zsh", "dash"}
OPS = set(";&|()<>\n")


def _lex(cmd):
    """-> list of tokens (text, quoted) and operator tokens (text, None). A small POSIX-ish lexer: quotes and backslashes are honoured, so '>' inside quotes is a word, never a redirection."""
    toks, cur, quoted, i, n = [], [], False, 0, len(cmd)
    def flush():
        nonlocal cur, quoted
        if cur or quoted:
            toks.append(("".join(cur), True if quoted else False))
        cur, quoted = [], False
    while i < n:
        c = cmd[i]
        if c == "'":
            j = cmd.find("'", i + 1)
            j = n if j < 0 else j
            cur.append(cmd[i + 1:j]); quoted = True; i = j + 1
        elif c == '"':
            j, buf = i + 1, []
            while j < n and cmd[j] != '"':
                if cmd[j] == chr(92) and j + 1 < n:
                    j += 1
                buf.append(cmd[j]); j += 1
            cur.append("".join(buf)); quoted = True; i = j + 1
        elif c == chr(92) and i + 1 < n and cur and (cmd[i + 1].isalnum() or cmd[i + 1] in "_.-"):
            cur.append("/"); i += 1                                      # M947: inside a word a backslash before a name character is a Windows path separator (raw\\x.csv), not an escape
        elif c == chr(92) and i + 1 < n:
            cur.append(cmd[i + 1]); i += 2
        elif c == "#" and not cur and not quoted:                       # an unquoted word starting with # is a comment up to the newline
            j = cmd.find("\n", i)
            i = n if j < 0 else j
        elif c in " \t\r":
            flush(); i += 1
        elif c in OPS:
            if c in "<>" and cur and "".join(cur).isdigit() and not quoted:      # 2>file : the fd digit belongs to the operator
                cur = []
            else:
                flush()
            j = i
            while j < n and cmd[j] == c and c in "<>&|":
                j += 1
            op = cmd[i:max(j, i + 1)]
            if c == ">" and j < n and cmd[j] in "|&":
                op += cmd[j]; j += 1
            toks.append((op, None)); i = max(j, i + 1)
        else:
            cur.append(c); i += 1
    flush()
    return toks


def _strip_heredocs(cmd):
    """Drop heredoc bodies (their lines are data, not commands)."""
    out, lines, tag = [], cmd.split("\n"), None
    for ln in lines:
        if tag is not None:
            if ln.strip() == tag:
                tag = None
            continue
        out.append(ln)
        m = re.search(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1", ln)
        if m and "<<<" not in ln and ln[:m.start()].count(chr(34)) % 2 == 0 and ln[:m.start()].count(chr(39)) % 2 == 0:
            tag = m.group(2)
    return "\n".join(out)


def _segments(cmd):
    """-> list of (words, redirect_targets): one per simple command; words keep (text, quoted)."""
    segs, words, reds, expect = [], [], [], False
    for text, q in _lex(_strip_heredocs(cmd)):
        if q is None:
            if text.startswith(">") and not text.startswith(">&") and not text == ">&":
                expect = True
            elif text.startswith("<"):
                expect = "skip"
            elif text.startswith(">&"):
                expect = "skip"
            elif text in (";", "\n") or text[0] in "&|(":
                if words or reds:
                    segs.append((words, reds))
                words, reds, expect = [], [], False
            continue
        if expect is True:
            reds.append(text); expect = False
        elif expect == "skip":
            expect = False
        else:
            words.append((text, q))
    if words or reds:
        segs.append((words, reds))
    return segs


def _args(words):
    return [w for w, _ in words]


def _nonflag(args):
    return [a for a in args if not a.startswith("-") or a == "-"]


def _write_targets(words):
    """-> (targets, whole_tree) for one simple command: the paths it writes, and whether it mutates the working tree without naming paths."""
    a = _args(words)
    while a and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", a[0]):
        a = a[1:]
    if not a:
        return [], False
    name = re.sub(r"\.exe$", "", a[0].replace(chr(92), "/").rsplit("/", 1)[-1].lower())
    rest = a[1:]
    nf = _nonflag(rest)
    if name in ("env", "command", "exec", "nohup", "time", "sudo") and rest:
        return _write_targets([(x, False) for x in rest])
    if name == "tee":
        return nf, False
    if name == "sed":
        if any(x == "--in-place" or x.startswith("--in-place=") or (x.startswith("-") and not x.startswith("--") and "i" in x[1:]) for x in rest):
            has_script_flag = any(x in ("-e", "-f", "--expression", "--file") or x.startswith("-e") for x in rest)
            return (nf if has_script_flag else nf[1:]), False
        return [], False
    if name in ("cp", "install", "ln"):
        t = [rest[i + 1] for i, x in enumerate(rest[:-1]) if x in ("-t", "--target-directory")]
        return (t or nf[-1:]), False
    if name == "mv":
        return nf, False
    if name == "touch":
        return (nf[1:] if ("-r" in rest or "--reference" in rest) else nf), False       # touch -r REF FILE: REF is only read
    if name in ("rm", "rmdir", "unlink", "truncate", "shred"):
        return nf, False
    if name == "dd":
        return [x[3:] for x in rest if x.startswith("of=")], False
    if name == "git":
        i = 0
        while i < len(rest) and rest[i].startswith("-"):
            i += 2 if rest[i] in ("-C", "-c", "--git-dir", "--work-tree") else 1
        verb = rest[i] if i < len(rest) else ""
        sub = _nonflag(rest[i + 1:])
        if verb == "stash" and sub[:1] and sub[0] in ("list", "show"):
            return [], False
        if verb == "apply" and any(x in ("--check", "--stat", "--numstat", "--summary") for x in rest):
            return [], False
        if verb in GIT_MUTATING:
            return [x for x in _nonflag(rest[i + 1:])], True
        return [], False
    interp = re.fullmatch(r"(python[0-9.]*|py|node)", name) is not None
    if interp and "-c" in rest:                                                           # python -c / node code that opens a protected file for writing
        code = " ".join(rest)
        if re.search(r"(open\s*\(|write_text|to_csv|writeFileSync|copy|move|remove|unlink|rmtree)", code):
            return re.findall(r"[\w./-]*(?:drive_master\.csv|raw_manifest\.json|raw/[\w./ -]+\.csv)", code), False
    if interp and "--help" not in rest and "-h" not in rest and any(re.search(r"(^|[/\\])(%s)$" % "|".join(map(re.escape, RUN_SCRIPTS)), x) for x in rest):
        return [], "run"
    if name in PS_WRITE:
        return [x for x in nf], False
    if name in ("del", "erase", "rd", "copy", "xcopy", "move", "ren", "rename", "robocopy"):          # M947: cmd.exe built-ins (flags are /q /f ...)
        return [x for x in rest if not re.fullmatch(r"/[A-Za-z?]+(:.*)?", x)], False
    if name == "cmd" and any(x.lower() in ("/c", "/k") for x in rest):
        return [], "nested"
    if name in ("powershell", "pwsh") or (name in SHELLS and any(re.fullmatch(r"-[a-z]*c", x) for x in rest)) or name == "eval":
        return [], "nested"
    return [], False


def _is_protected(path):
    return any(any(re.search(pat, c, re.I) for c in _spellings(path)) for pat in PROTECTED)


def _inside_repo(path, root, cwd):
    p = path if os.path.isabs(path) or re.match(r"^/[A-Za-z]/", path) or re.match(r"^[A-Za-z]:", path) else os.path.join(cwd or root, path)
    try:
        rel = os.path.relpath(_norm(p), os.path.realpath(root)).replace(os.sep, "/")
    except (ValueError, OSError):
        return True
    return not (rel.startswith("..") or os.path.isabs(rel))


def bash_block_reason(command, root=ROOT, cwd=None, _depth=0):
    """-> a reason string when the Bash command would write an integrity-anchored file (always) or, while a release run is live, write any repository file other than the human decision inputs,
    mutate the working tree through git, or start a second run; None otherwise. Read-only commands (cat, git status / diff / log, python reading files, redirection to /dev/null or outside the repository) pass."""
    if not command or _depth > 3:
        return None
    run = live_run(root)
    for words, reds in _segments(command):
        targets, mode = _write_targets(words)
        targets = list(targets) + [r for r in reds if r not in ("/dev/null", "NUL", "nul", "-")]
        name = _args(words)[0] if words else ""
        for t in targets:
            if _is_protected(t):
                return "integrity-anchored file %s" % t
        if mode == "nested":
            inner = " ".join(_args(words)[1:])
            m = re.search(r"-(?:[a-z]*c|command)\s+(.*)$", inner, re.S | re.I) or re.search(r"(?:^|\s)/[ck]\s+(.*)$", inner, re.S | re.I) or re.search(r"^(.*)$", inner, re.S)
            body = m.group(1) if m else inner
            if _args(words)[0].lower().endswith(("powershell", "pwsh", "powershell.exe", "pwsh.exe")) and re.search(r"\b(%s)\b" % "|".join(PS_WRITE), body, re.I) and run:
                return "live release run %s: PowerShell write cmdlet in a nested command" % run
            r = bash_block_reason(body, root, cwd, _depth + 1)
            if r:
                return r
            continue
        if not run:
            continue
        if mode == "run":
            return "live release run %s: a second run_ingest.py / release_check.py would collide with it" % run
        if mode is True:
            return "live release run %s: git %s mutates the working tree" % (run, _args(words)[1:3])
        for t in targets:
            if "$" in t or "`" in t or chr(0) in t:
                return "live release run %s: write target %r cannot be resolved" % (run, t)
            if _inside_repo(t, root, cwd) and blocked_by_run(t if os.path.isabs(t) else os.path.join(cwd or root, t), root):
                return "live release run %s: %s writes %s" % (run, name, t)
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    ti = payload.get("tool_input") or {}
    if payload.get("tool_name") == "Bash" or (not ti.get("file_path") and ti.get("command")):          # M836: Bash-command matcher
        why = bash_block_reason(ti.get("command") or "", ROOT, payload.get("cwd"))
        if why:
            sys.stderr.write("BLOCKED (Bash): %s. Pipeline scripts write these files; edit scripts, not data, and do not touch the tree during a live run.\n" % why)
            return 2
        return 0
    path = ti.get("file_path", "") or ""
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
