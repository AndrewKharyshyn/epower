#!/usr/bin/env python3
"""M982 (analyses/M982_spec.md, section 3): keep-newest-N pruning of the regenerable leftovers under runs/.

  checkpoint chains   runs/.checkpoints/<16 hex>/                                     newest 2 kept (core_sub/ prunes itself and is never touched)
  release journals    runs/<ts>/journal/ in a closed state (committed / rolled_back)  newest 5 kept
  ingest_core items   runs/ingest_core_<ts>/backup/ and candidate_*                   newest 2 kept, plus anything younger than 24 h and the backup named in tools/ingest_core_report.json
Never deleted: a runs/<ts>/ folder itself, status.json, logs, failure.json, recalibration.json, phases.json, and any name outside the patterns.
Refuses (nothing is deleted) while runs/.release.lock exists (a live run, or an interrupted one that --recover still needs), while a journal is open or unreadable, or while a journal folder younger than 24 h
has no journal.json (the snapshot of a starting run: the lock is written only after it). The guard is repeated before every deletion.
Usage: python tools/prune_runs.py [--apply] [--keep-checkpoints N] [--keep-journals N] [--keep-backups N]      (dry run by default)      Exit 0 ok, 1 a deletion failed, 5 refused."""
import argparse, datetime as dt, json, os, re, shutil, stat, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
KEEP = {"checkpoints": 2, "journals": 5, "backups": 2}
CLOSED = ("committed", "rolled_back")
MIN_AGE_S = 24 * 3600
LOCK = ".release.lock"
SUFFIX = ".pruning"                       # a folder is renamed before it is deleted: a crash never leaves a half-deleted folder under its own name; leftovers are swept by the next run
RX_RUN = re.compile(r"^\d{8}T\d{6}Z$")
RX_CORE = re.compile(r"^ingest_core_(\d{8}T\d{6}Z)$")
RX_CHAIN = re.compile(r"^[0-9a-f]{16}$")


def _is_link(p):
    """True for a symlink or a Windows junction / reparse point."""
    st = os.lstat(p)
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def _dirs(p):
    return sorted(n for n in os.listdir(p) if os.path.isdir(os.path.join(p, n)) and not _is_link(os.path.join(p, n))) if os.path.isdir(p) else []


def _size(p):
    if os.path.isfile(p):
        return 1, os.path.getsize(p)
    n = b = 0
    for d, _, fs in os.walk(p):
        for f in fs:
            n += 1
            b += os.lstat(os.path.join(d, f)).st_size
    return n, b


def _state(jdir):
    """State of a journal folder; None when journal.json is missing. An unreadable file raises (the guard refuses)."""
    p = os.path.join(jdir, "journal.json")
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        s = json.load(f)["state"]
    return s


def guard(root, now=None):
    """-> the reason why nothing may be deleted now, or None."""
    now = time.time() if now is None else now
    runs = os.path.join(root, "runs")
    if os.path.lexists(os.path.join(runs, LOCK)):
        return "runs/%s exists: a release run is live, or was interrupted and needs run_ingest.py --recover" % LOCK
    for n in _dirs(runs):
        j = os.path.join(runs, n, "journal")
        if not os.path.isdir(j):
            continue
        try:
            s = _state(j)
        except (OSError, ValueError, KeyError, TypeError) as ex:
            return "journal of run %s is unreadable: %r" % (n, ex)
        if s is None:
            if now - os.path.getmtime(j) < MIN_AGE_S:
                return "run %s has a journal folder without journal.json: a run may be taking its snapshot" % n
        elif s not in CLOSED:
            return "journal of run %s is open (state %s): run_ingest.py --recover needs it" % (n, s)
    return None


def _age(ts, now):
    return now - dt.datetime.strptime(ts, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc).timestamp()


def _protected(root):
    """Paths named by the last ingest_core report (its restore source)."""
    try:
        with open(os.path.join(root, "tools", "ingest_core_report.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return set()
    return {os.path.normcase(os.path.abspath(os.path.join(root, d[k].replace("\\", os.sep)))) for k in ("backup", "restored_from") if d.get(k)}


def candidates(root, keep=None, now=None):
    """-> [{"kind", "path" (relative)}] of everything beyond the newest N of each kind. Reads only."""
    keep = dict(KEEP, **(keep or {}))
    if min(keep.values()) < 1:
        raise ValueError("keep at least 1 of each kind: %s" % keep)
    now = time.time() if now is None else now
    runs, out = os.path.join(root, "runs"), []

    def add(kind, *parts):
        out.append({"kind": kind, "path": "/".join(("runs",) + parts)})
    store = os.path.join(runs, ".checkpoints")
    if os.path.isdir(store) and not _is_link(store):
        def last_write(n):
            p = os.path.join(store, n)
            return max([os.path.getmtime(p)] + [os.path.getmtime(os.path.join(p, x)) for x in os.listdir(p)])
        chains = sorted((n for n in _dirs(store) if RX_CHAIN.match(n)), key=last_write, reverse=True)
        for n in chains[keep["checkpoints"]:] + [n for n in _dirs(store) if n.endswith(SUFFIX) and RX_CHAIN.match(n[:-len(SUFFIX)])]:
            add("checkpoints", ".checkpoints", n)
    all_dirs = _dirs(runs)
    names = [n for n in all_dirs if RX_RUN.match(n)]
    closed = [n for n in names if "journal" in _dirs(os.path.join(runs, n)) and _state(os.path.join(runs, n, "journal")) in CLOSED]
    for n in sorted(closed, reverse=True)[keep["journals"]:]:
        add("journals", n, "journal")
    for n in names:
        if "journal" + SUFFIX in _dirs(os.path.join(runs, n)):
            add("journals", n, "journal" + SUFFIX)
    prot = _protected(root)
    held = []
    for n in sorted((n for n in all_dirs if RX_CORE.match(n)), reverse=True):
        d = os.path.join(runs, n)
        items = sorted(x for x in os.listdir(d) if x == "backup" or x == "backup" + SUFFIX or x.startswith("candidate_"))
        if items:
            held.append((n, items))
    for n, items in held[keep["backups"]:]:
        if _age(RX_CORE.match(n).group(1), now) < MIN_AGE_S or os.path.normcase(os.path.abspath(os.path.join(runs, n, "backup"))) in prot:
            continue
        for x in items:
            if not _is_link(os.path.join(runs, n, x)):
                add("backups", n, x)
    return out


def _delete(root, rel):
    p = os.path.join(root, *rel.split("/"))
    base = os.path.realpath(os.path.join(root, "runs"))
    if _is_link(p) or os.path.commonpath([base, os.path.realpath(p)]) != base or os.path.realpath(p) == base:
        raise RuntimeError("not a plain path inside runs/")
    if os.path.isfile(p):
        os.remove(p)
        return
    q = p if p.endswith(SUFFIX) else p + SUFFIX
    if q != p:
        if os.path.lexists(q):
            shutil.rmtree(q)
        os.replace(p, q)
    shutil.rmtree(q)


def prune(root, apply=False, keep=None, now=None):
    """-> report. Without apply nothing is written or deleted."""
    root = os.path.abspath(root)
    rep = {"tool": "prune_runs", "mode": "apply" if apply else "dry-run", "keep": dict(KEEP, **(keep or {})), "status": "ok", "wouldDelete": [], "deleted": [], "errors": [], "deletedBytes": 0}
    why = guard(root, now)
    if why:
        return dict(rep, status="refused", reason=why)
    items = candidates(root, keep, now)
    for it in items:
        it["files"], it["bytes"] = _size(os.path.join(root, *it["path"].split("/")))
    if not apply:
        rep["wouldDelete"], rep["wouldDeleteBytes"] = items, sum(i["bytes"] for i in items)
        return rep
    for it in items:
        why = guard(root, now)                       # a run may have started since the plan was made
        if why:
            return dict(rep, status="stopped", reason=why)
        try:
            _delete(root, it["path"])
            rep["deleted"].append(it)
            rep["deletedBytes"] += it["bytes"]
        except (OSError, RuntimeError, ValueError) as ex:
            rep["errors"].append({"path": it["path"], "error": repr(ex)})
    if rep["errors"]:
        rep["status"] = "errors"
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description="keep-newest-N pruning of runs/ (dry run by default)")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--root", default=os.path.join(HERE, ".."))
    for k, v in KEEP.items():
        ap.add_argument("--keep-" + k, type=int, default=v)
    a = ap.parse_args(argv)
    rep = prune(a.root, a.apply, {k: getattr(a, "keep_" + k) for k in KEEP})
    print(json.dumps(rep, indent=1))
    return {"ok": 0, "errors": 1}.get(rep["status"], 5)


if __name__ == "__main__":
    sys.exit(main())
