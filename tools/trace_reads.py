#!/usr/bin/env python3
"""M929c (analyses/M929bc_spec.md Rev 2, item c2): declared read-before-write tracing of ONE ingestion stage in a DISPOSABLE copy of the tree.

The stage command runs with a sitecustomize in a temporary directory on PYTHONPATH, so the audit hook (sys.addaudithook: open, os.scandir, os.listdir) is installed in the
stage's Python process AND in every Python child process it starts (the environment is inherited). Every event is appended to a log as one JSON line; the analysis maps the
events to repo-relative paths and compares them with the stage declaration of tools/ingest_stages.json (reads / writes / outputs) and with the file-level baseline of
analyses/M610_stage_needs.json (fileLevelBaseline), which is only EVIDENCE for the review of those findings: this tool never edits the baseline.

Blind spots (a path not seen is NOT proof of no read): node and any non-Python process (dump_tabs.js, validate_jsdom.js), git subprocesses (git show reads objects, not
working-tree files), I/O done inside C extensions that bypass Python's open (pyarrow / parquet readers), a Python started with -I or -S (no sitecustomize), an
existing sitecustomize earlier on the path, and reads of files by file descriptors inherited from the parent. A stage that also fails in the copy is reported with its return code.
The tool refuses to run in the live tree (it executes the stage, which writes its outputs): give it --root of a copy (cp -r / robocopy), or use --allow-live for a stage
that is known to be read-only.
Usage: python tools/trace_reads.py --stage <id> --root <copy> [--out report.json] [--json]"""
import argparse, json, os, subprocess, sys, tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(TOOLS)

# the variable is deliberately NOT XT_-prefixed: ingest_checkpoint / run_fingerprint hash every XT_* variable into the stage keys, so a traced run would never match an untraced one
INSTALL_SRC = r'''
import os, sys
_p = os.environ.get("TRACE_READS_LOG")
if _p:
    import json, threading
    _fd = os.open(_p, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    _busy = threading.local()
    def _hook(event, args):
        if event not in ("open", "os.scandir", "os.listdir"):
            return
        if getattr(_busy, "on", False):
            return
        _busy.on = True
        try:
            p = args[0]
            if p is None or isinstance(p, int):
                return
            rec = {"e": event, "p": os.path.abspath(os.fsdecode(p))}
            if event == "open":
                rec["m"] = args[1] if isinstance(args[1], str) else None
                rec["f"] = args[2] if len(args) > 2 and isinstance(args[2], int) else None
            os.write(_fd, (json.dumps(rec) + "\n").encode("utf-8"))
        except Exception:
            pass
        finally:
            _busy.on = False
    sys.addaudithook(_hook)
'''


def _is_write(rec):
    m, f = rec.get("m"), rec.get("f")
    if isinstance(m, str) and any(c in m for c in "wax+"):
        return True
    if isinstance(f, int) and f & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC):
        return True
    return False


def read_events(log_path):
    out = []
    if os.path.exists(log_path):
        for line in open(log_path, encoding="utf-8"):
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out


def summarise(events, root):
    """Events -> repo-relative sets. code = .py / .sh / .js files under the root (the stage's own code and imports, not data); ignored = runs/, __pycache__, .git,
    node_modules. Paths outside the root (the interpreter, site-packages) are dropped. A path both read and written is reported in both sets."""
    root = os.path.normcase(os.path.realpath(root))
    reads, writes, listed, code = set(), set(), set(), set()
    for r in events:
        p = os.path.normcase(os.path.realpath(r["p"])) if os.path.exists(r["p"]) else os.path.normcase(r["p"])
        if not (p == root or p.startswith(root + os.sep)):
            continue
        rel = os.path.relpath(p, root).replace(os.sep, "/")
        parts = rel.split("/")
        if rel == "." or parts[0] in ("runs", ".git", "node_modules") or "__pycache__" in parts or rel.endswith(".pyc"):
            continue
        if r["e"] != "open":
            listed.add(rel)
        elif _is_write(r):
            writes.add(rel)
        elif rel.endswith((".py", ".sh", ".js")) and not os.path.isdir(p):
            code.add(rel)
        elif not os.path.isdir(p):
            reads.add(rel)
    return {"reads": sorted(reads), "writes": sorted(writes), "listed": sorted(listed), "code": sorted(code)}


def compare(stage, summary, baseline=()):
    """Stage declaration vs observation. declared reads that name a file (not 'arrays:<key>') and were not opened are 'declaredUnread'; opened data files that the stage
    declares neither as reads, writes nor outputs are 'undeclaredReads' (static analysis of the stage code may still know them: read stage_order.py before acting)."""
    dr = {x for x in (stage.get("reads") or []) if not x.startswith("arrays:")}
    dw = {x for x in (stage.get("writes") or []) if not x.startswith("arrays:")} | set(stage.get("outputs") or [])
    seen_r, seen_w = set(summary["reads"]), set(summary["writes"])
    return {"stage": stage["id"],
            "declaredUnread": sorted(dr - seen_r - seen_w),
            "undeclaredReads": sorted(seen_r - dr - dw),
            "writesNotDeclared": sorted(seen_w - dw),
            "baselineEvidence": [{"file": b["file"], "observedRead": b["file"] in seen_r, "observedWrite": b["file"] in seen_w}
                                 for b in baseline if b.get("stage") == stage["id"]]}


def trace_command(cmd, root, log_path, env=None, timeout=None):
    """Run cmd in `root` with the hook installed in the process and its Python children; returns the return code."""
    with tempfile.TemporaryDirectory(prefix="xt_trace_") as d:
        with open(os.path.join(d, "sitecustomize.py"), "w", encoding="utf-8") as f:
            f.write(INSTALL_SRC)
        e = dict(os.environ if env is None else env)
        e["TRACE_READS_LOG"] = log_path
        e["PYTHONPATH"] = d + (os.pathsep + e["PYTHONPATH"] if e.get("PYTHONPATH") else "")
        cmd = [sys.executable if c in ("python", "python3") else c for c in cmd]
        return subprocess.run(cmd, cwd=root, env=e, timeout=timeout).returncode


def trace_stage(root, stage_id, log_path=None, allow_live=False):
    root = os.path.abspath(root)
    if not allow_live and os.path.normcase(os.path.realpath(root)) == os.path.normcase(os.path.realpath(REPO)):
        raise SystemExit("refusing to run a stage in the live tree (%s): pass a disposable copy with --root, or --allow-live for a read-only stage" % root)
    stages = json.load(open(os.path.join(root, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]
    stage = next((s for s in stages if s["id"] == stage_id), None)
    if stage is None:
        raise SystemExit("unknown stage %r" % stage_id)
    base = []
    bp = os.path.join(root, "analyses", "M610_stage_needs.json")
    if os.path.exists(bp):
        base = json.load(open(bp, encoding="utf-8")).get("fileLevelBaseline", [])
    own = log_path or tempfile.mktemp(prefix="xt_trace_", suffix=".log")
    if os.path.exists(own):
        os.remove(own)
    rc = trace_command(stage["cmd"], root, own)
    summary = summarise(read_events(own), root)
    res = compare(stage, summary, base)
    res.update({"returncode": rc, "summary": summary, "blindSpots": "node, git subprocesses, C-extension I/O, python -I/-S; a path not seen is not proof of no read"})
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True)
    ap.add_argument("--root", required=True, help="a DISPOSABLE copy of the tree")
    ap.add_argument("--out")
    ap.add_argument("--log")
    ap.add_argument("--allow-live", action="store_true")
    a = ap.parse_args(argv)
    res = trace_stage(a.root, a.stage, a.log, a.allow_live)
    txt = json.dumps(res, indent=1, ensure_ascii=False)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt + "\n")
    print(txt)
    return 0 if res["returncode"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
