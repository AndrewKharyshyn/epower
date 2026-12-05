#!/usr/bin/env python3
"""M836 (R3 part 2, spec analyses/M836_spec.md section 1): propose-then-ack for the human acknowledgement files of the ingestion gates.
A failing gate (or the operator) PROPOSES an ack: a draft under runs/<ts>/ack_proposed/, never read by any gate, so never active. After the recorded Director ruling, `finalize` validates the draft and installs the ack where
the gate reads it. Nothing is auto-approved: the ruling file must already exist, the ruling must cite the draft's sha256 (approvedDrafts[] with decidedAt after the draft), the master MD5 must equal the live drive_master.csv, the target must be a recognised human-input path (release_journal.is_ack_input, so a rollback / --recover keeps it), and the gate
keeps validating the ack itself (master pin, exact leaves and values).
Usage:
  python tools/ack_finalize.py propose-lost-leaf --report runs/<ts>/leaf_guard.json --target analyses/M###_lost_leaf_ack.json [--previous git:HEAD] [--run-dir runs/<ts>]
  python tools/ack_finalize.py finalize runs/<ts>/ack_proposed/<name>.json --ruling analyses/M###_director_ruling.json
Exit 0 ok, 1 refused (reasons printed).
Honest limit: a file cannot prove WHO wrote the ruling. The guarantees are procedural (a committed ruling that cites the draft digest, a master pin, a gate that still validates the ack), not authentication of the Director."""
import argparse, datetime, hashlib, json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import release_journal as RJ  # noqa: E402
import guard_paths as GP  # noqa: E402

MD5_KEYS = ("masterMd5", "driveMasterMd5")



class Refused(Exception):
    pass


def _md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def _sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def draft_digest(d):
    """sha256 of the canonical content a Director reviews (kind, gate, target, master pin, body): the ruling must cite it (M836 Director condition C1)."""
    core = {k: d.get(k) for k in ("kind", "gate", "target", "masterMd5", "createdAt", "body")}
    return hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def _committed_clean(rel, root):
    """True when the file is tracked and identical to HEAD: the ruling was committed before the ack is installed (a leaf in the git history, not a file written seconds ago)."""
    import subprocess
    g = lambda *a: subprocess.run(["git"] + list(a), cwd=root, capture_output=True).returncode
    return g("ls-files", "--error-unmatch", rel) == 0 and g("cat-file", "-e", "HEAD:" + rel) == 0 and g("diff", "--quiet", "HEAD", "--", rel) == 0


def _norm_rel(p):
    """normalised repository-relative path (forward slashes, normpath); '' when absolute, drive-qualified or escaping with '..'."""
    q = (p or "").replace(chr(92), "/")
    if not q or q.startswith("/") or re.match(r"^[A-Za-z]:", q) or ".." in q.split("/"):
        return ""
    return os.path.normpath(q).replace(os.sep, "/")


def _rel(path, root):
    return os.path.relpath(os.path.realpath(path), os.path.realpath(root)).replace(os.sep, "/")


def propose(kind, target, body, run_dir, master_md5, gate=None, root=ROOT):
    """Write a PROPOSED draft (never active) under <run_dir>/ack_proposed/. `target` is repository-relative. -> the draft path."""
    rel = _rel(os.path.join(run_dir), root)
    if not (rel == "runs" or rel.startswith("runs/")):
        raise Refused("a draft must live under runs/ (got %s)" % rel)
    draft = {"schema": 1, "proposed": True, "active": False, "kind": kind, "gate": gate, "target": target.replace(os.sep, "/"), "masterMd5": master_md5,
             "createdAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "body": body,
             "next": "needs a recorded Director ruling, then: python tools/ack_finalize.py finalize <this file> --ruling analyses/<ruling>.json"}
    draft["draftSha256"] = draft_digest(draft)
    d = os.path.join(run_dir, "ack_proposed")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, os.path.basename(target))
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(draft, indent=1, ensure_ascii=False) + "\n")
    return out


def _get(o, p):
    for k in p:
        o = o[int(k)] if isinstance(o, list) else o[k]
    return o


def lost_leaf_body(report, previous_payload, master_md5):
    """lost_leaf_ack body (analyses/M608 format) from a leaf_guard --out report: the exact unexpected leaf paths with the value each had in the previous payload (extracted here, never typed)."""
    leaves = {}
    for p in report.get("unexpected") or []:
        parts = p.split("/")
        try:
            leaves[p] = {"previous": _get(previous_payload, parts)}
        except (KeyError, IndexError, ValueError, TypeError):
            raise Refused("leaf %s not found in the previous payload" % p)
    if not leaves:
        raise Refused("the report lists no unexpected leaf: nothing to propose")
    return {"ruling": None, "masterMd5": master_md5, "leaves": leaves}


def finalize(draft_path, ruling, root=ROOT):
    """Validate the draft and install its body at its target. -> receipt dict. Raises Refused with the reason."""
    root = os.path.abspath(root)
    drel = _rel(draft_path, root)
    if not drel.startswith("runs/"):
        raise Refused("the draft must be under runs/ (got %s)" % drel)
    try:
        d = json.load(open(draft_path, encoding="utf-8"))
    except (OSError, ValueError) as ex:
        raise Refused("draft unreadable: %r" % ex)
    if not (d.get("proposed") is True and d.get("active") is False and isinstance(d.get("body"), dict)):
        raise Refused("not a proposed ack draft (proposed true, active false, body object)")
    if GP.live_run(root):
        raise Refused("a release run is live (runs/.release.lock): the master and the tree are in flux; finalize after it ends")
    if d.get("kind") != "lost_leaf_ack":
        raise Refused("unsupported ack kind %r (only lost_leaf_ack is wired; add a kind with its own review)" % d.get("kind"))
    if d.get("draftSha256") != draft_digest(d):
        raise Refused("the draft was modified after it was proposed (digest mismatch)")
    target = _norm_rel(d.get("target"))
    if not target or target.startswith("runs/") or not re.fullmatch(r"analyses/[^/]*_ack[^/]*\.json", target, re.I):
        raise Refused("target must be analyses/*_ack*.json (got %r): never ack_inputs files, rulings or decisions" % d.get("target"))
    if not RJ.is_ack_input(target):
        raise Refused("target %s is not a recognised human input (release_journal.is_ack_input): a rollback would delete it" % target)
    if GP._is_protected(target):
        raise Refused("target %s is integrity-anchored" % target)
    try:
        rules = json.load(open(os.path.join(root, "analyses", "leaf_guard_rules.json"), encoding="utf-8"))
    except (OSError, ValueError) as ex:
        raise Refused("leaf_guard_rules.json unreadable: %r" % ex)
    declared = {_norm_rel(r.get("ackFile")).lower() for r in rules if r.get("condition") == "lost_leaf_ack"}
    if target.lower() not in declared:
        raise Refused("target %s is not the ackFile of any lost_leaf_ack rule in analyses/leaf_guard_rules.json" % target)
    ruling = _norm_rel(ruling)
    if not re.fullmatch(r"analyses/[^/]*(ruling|decision)[^/]*\.json", ruling, re.I):
        raise Refused("the ruling must be analyses/<...ruling|decision...>.json")
    rfile = os.path.join(root, ruling)
    if not os.path.isfile(rfile):
        raise Refused("ruling file %s does not exist: no ack without a recorded ruling" % ruling)
    if not _committed_clean(ruling, root):
        raise Refused("ruling %s is not committed (tracked and identical to HEAD): commit the Director ruling first" % ruling)
    try:
        rd = json.load(open(rfile, encoding="utf-8"))
    except (OSError, ValueError) as ex:
        raise Refused("ruling file unreadable: %r" % ex)
    master = _md5(os.path.join(root, "drive_master.csv"))
    pins = {k: v for k, v in list(d.items()) + list((d["body"]).items()) if k in MD5_KEYS}
    if not pins:
        raise Refused("no master MD5 pin in the draft or its body")
    for k, v in pins.items():
        if v != master:
            raise Refused("%s %s differs from the live drive_master.csv %s" % (k, v, master))
    cited = [x for x in (rd.get("approvedDrafts") or []) if isinstance(x, dict)] if isinstance(rd, dict) else []
    hit = [x for x in cited if x.get("draftSha256") == d["draftSha256"] and _norm_rel(x.get("target")) == target and x.get("masterMd5") == master]
    if not hit:
        raise Refused("the ruling does not cite this draft: it needs approvedDrafts[] with draftSha256, target and masterMd5 of exactly this draft")
    ca, dt = d.get("createdAt"), hit[0].get("decidedAt")
    try:
        later = datetime.datetime.fromisoformat(str(dt).replace("Z", "+00:00")) > datetime.datetime.fromisoformat(str(ca).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        later = False
    if not later:
        raise Refused("the ruling entry must carry decidedAt later than the draft's createdAt (a ruling written before the draft cannot approve it)")
    full = os.path.join(root, target)
    archived = None
    if os.path.exists(full):
        try:
            ex = json.load(open(full, encoding="utf-8"))
            ex_pins = [ex.get(k) for k in MD5_KEYS if ex.get(k)]
        except (OSError, ValueError, AttributeError):
            raise Refused("target %s exists and is unreadable: not overwritten" % target)
        if not ex_pins or any(v == master for v in ex_pins):
            raise Refused("target %s already exists for this master (or carries no master pin): never overwritten" % target)
        arch = os.path.join(os.path.dirname(os.path.abspath(draft_path)), "superseded_" + os.path.basename(target))
        import shutil
        shutil.copy2(full, arch)
        archived = _rel(arch, root)
    body = dict(d["body"])
    body["ruling"] = ruling
    body["draftSha256"], body["rulingSha256"] = d["draftSha256"], _sha256(rfile)
    tmp = full + ".tmp_finalize"
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(body, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, full)
    rec = {"finalizedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "draft": drel, "target": target, "ruling": ruling,
           "rulingSha256": _sha256(rfile), "archivedSuperseded": archived, "targetSha256": _sha256(full), "masterMd5": master}
    with open(os.path.splitext(draft_path)[0] + ".finalized.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, indent=1) + "\n")
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("propose-lost-leaf")
    p.add_argument("--report", required=True)
    p.add_argument("--target", required=True)
    p.add_argument("--previous", default="git:HEAD")
    p.add_argument("--run-dir")
    f = sub.add_parser("finalize")
    f.add_argument("draft")
    f.add_argument("--ruling", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "propose-lost-leaf":
            import leaf_guard as LG
            rep = json.load(open(a.report, encoding="utf-8"))
            rd = a.run_dir or os.path.dirname(os.path.abspath(a.report))
            out = propose("lost_leaf_ack", a.target, lost_leaf_body(rep, LG.load_previous(a.previous), _md5(os.path.join(ROOT, "drive_master.csv"))), rd,
                          _md5(os.path.join(ROOT, "drive_master.csv")), gate="leaf_guard")
            print("PROPOSED (not active): " + out)
        else:
            print(json.dumps(finalize(a.draft, a.ruling), indent=1))
        return 0
    except Refused as ex:
        print("REFUSED: %s" % ex)
        return 1


if __name__ == "__main__":
    sys.exit(main())
