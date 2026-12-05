#!/usr/bin/env python3
"""M829 (R5): the weak-point register of the ingestion process, analyses/ingest_failure_classes.json, and its coverage matrix.
Every failure class seen so far maps to the discovery check(s) that catch it (or to the discovery run when the stop depends on the recomputed data). This module validates the register and prints the matrix:
  * every class has at least one known check; a class declared `caught` has at least one check that runs BEFORE the real run (kind other than `discovery`);
  * a class declared `partial`, `discovery_only` or `open` states what is NOT caught (`residual`);
  * every check of kind command / test / late points to a file or stage that exists;
  * every stage that ever failed (`observedFailedStages`, read from runs/*/failure.json) is named by at least one class;
  * the classes required by the owner's brief are present.
RULE (standing, recorded in the register and in analyses/M829_spec.md): every NEW failure of a real run adds a row (a class, or a stage added to an existing class) in the same change that fixes it. `--runs-dir DIR`
enforces it: a failure.json whose stage no class names is an error.
Usage: python tools/failure_register.py [--register FILE] [--runs-dir DIR] [--matrix] | --coverage [--write]   (M836: class -> discovery layer matrix, analyses/M836_failure_coverage.json)      Exit 0 valid, 1 invalid."""
import glob, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
REGISTER = os.path.join(ROOT, "analyses", "ingest_failure_classes.json")
KINDS = ("builtin", "command", "test", "late", "sandbox", "discovery")
STATUSES = ("caught", "partial", "discovery_only", "open")
REQUIRED_CLASSES = ("stamp_contradiction_m513", "gtr_flip_band_ack", "gtr_closure_escalation_ack", "urban_week_block_ack", "channel_rename_unknown_column", "oil_temperature_dropped",
                    "scenario_accepted_pattern", "leaf_guard_loss", "session_ledger_audit", "semantic_gate_float_format", "language_gate_wording", "ack_file_loss_on_recover",
                    "cadence_regime_stop")


def load(path=REGISTER):
    return json.load(open(path, encoding="utf-8"))


def validate(reg, root=ROOT, required=REQUIRED_CLASSES):
    """-> list of error strings (empty = valid)."""
    errs = []
    checks, classes = reg.get("checks", {}), reg.get("classes", [])
    stages = None
    try:
        stages = {s["id"] for s in json.load(open(os.path.join(root, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]}
    except (OSError, ValueError, KeyError):
        pass
    for cid, c in checks.items():
        k = c.get("kind")
        if k not in KINDS:
            errs.append("check %s: unknown kind %r" % (cid, k))
        if k in ("command", "sandbox"):
            script = next((a for a in c.get("cmd", []) if str(a).endswith((".py", ".js"))), None)
            if not script or not os.path.isfile(os.path.join(root, script)):
                errs.append("check %s: script %r does not exist" % (cid, script))
        if k == "test":
            ts = c.get("tests") or []
            if not ts:
                errs.append("check %s: a test check lists no test files" % cid)
            for t in ts:
                if not os.path.isfile(os.path.join(root, t)):
                    errs.append("check %s: test file %s does not exist" % (cid, t))
        if k == "late":
            if stages is not None and c.get("stage") not in stages:
                errs.append("check %s: stage %r is not in tools/ingest_stages.json" % (cid, c.get("stage")))
    seen = set()
    for c in classes:
        cid = c.get("id", "?")
        if cid in seen:
            errs.append("class %s: duplicate id" % cid)
        seen.add(cid)
        if c.get("status") not in STATUSES:
            errs.append("class %s: status %r not in %s" % (cid, c.get("status"), STATUSES))
        cks = c.get("checks") or []
        if not cks:
            errs.append("class %s: no check (every failure class needs a discovery check or the discovery run)" % cid)
        for k in cks:
            if k not in checks:
                errs.append("class %s: unknown check %r" % (cid, k))
        pre = [k for k in cks if k in checks and checks[k].get("kind") != "discovery"]
        if c.get("status") == "caught" and not pre:
            errs.append("class %s: declared caught but no check runs before the real run" % cid)
        if c.get("status") != "caught" and not (c.get("residual") or "").strip():
            errs.append("class %s: status %s needs a residual (what is NOT caught)" % (cid, c.get("status")))
        if c.get("status") == "discovery_only" and not any(k in checks and checks[k].get("kind") == "discovery" for k in cks):
            errs.append("class %s: discovery_only needs the discovery run among its checks" % cid)
        for s in c.get("stages") or []:
            if stages is not None and s not in stages:
                errs.append("class %s: stage %r is not in tools/ingest_stages.json" % (cid, s))
    named = {s for c in classes for s in (c.get("stages") or [])}
    for s in sorted(reg.get("observedFailedStages", {})):
        if s not in named:
            errs.append("observed failed stage %s is named by no class (add a row)" % s)
    for r in required:
        if r not in seen:
            errs.append("required class %s is missing" % r)
    if not (reg.get("rule") or "").strip():
        errs.append("the register must state the rule that every new failure adds a row")
    return errs


def check_runs(reg, runs_dir):
    """-> list of errors: failure.json files whose stage no class names (a new failure that was not added to the register)."""
    named = {s for c in reg.get("classes", []) for s in (c.get("stages") or [])}
    errs = []
    for p in sorted(glob.glob(os.path.join(runs_dir, "*", "failure.json"))):
        try:
            st = json.load(open(p, encoding="utf-8")).get("stage")
        except (OSError, ValueError):
            continue
        if st and st not in named:
            errs.append("%s: stage %s failed and no class names it: add a row to analyses/ingest_failure_classes.json" % (os.path.relpath(p, runs_dir), st))
    return errs


def matrix(reg, results=None):
    """Text matrix: class -> status, its checks (with this run's result when given: {check id: 'PASS'|'FAIL'|'SKIP'})."""
    lines = ["%-38s %-15s %s" % ("class", "declared", "checks" + (" (this run)" if results else ""))]
    for c in reg["classes"]:
        cells = ["%s%s" % (k, (":" + results[k]) if results and k in results else "") for k in c["checks"]]
        lines.append("%-38s %-15s %s" % (c["id"], c["status"], ", ".join(cells)))
    return "\n".join(lines)


COVERAGE_FILE = os.path.join(ROOT, "analyses", "M836_failure_coverage.json")
LAYERS = ("raw_prescan", "static_preflight", "dry_tail", "collect_pass", "sandbox")
CHECK_LAYER = {"prescan": "raw_prescan", "static_preflight": "static_preflight", "collect_pass": "collect_pass", "sandbox_preflight": "sandbox"}      # every other check (builtin, test, late, leaf_guard_report) runs in the dry tail


def check_layer(cid, check):
    if cid in CHECK_LAYER:
        return CHECK_LAYER[cid]
    return "collect_pass" if check.get("kind") == "discovery" else "dry_tail"


def coverage(reg):
    """M836: script-written matrix class -> discovery layers. A class is covered when at least one of its checks maps to a known layer, or it carries an acceptedException {reason, ruling}. -> dict (deterministic)."""
    rows, uncovered = [], []
    for c in reg["classes"]:
        layers = sorted({check_layer(k, reg["checks"][k]) for k in c.get("checks", []) if k in reg["checks"]}, key=LAYERS.index)
        exc = c.get("acceptedException")
        ok = bool(layers) or (isinstance(exc, dict) and (exc.get("reason") or "").strip() and (exc.get("ruling") or "").strip())
        rows.append({"id": c["id"], "status": c["status"], "layers": layers, "checks": c["checks"], "acceptedException": exc})
        if not ok:
            uncovered.append(c["id"])
    return {"schema": 1, "source": "analyses/ingest_failure_classes.json (script-written by tools/failure_register.py --coverage --write, M836)", "layers": list(LAYERS), "nClasses": len(rows),
            "uncovered": uncovered, "rows": rows}


def main(argv):
    if argv and argv[0] == "--coverage":
        cov = coverage(load())
        if "--write" in argv:
            with open(COVERAGE_FILE, "w", encoding="utf-8", newline=chr(10)) as f:
                f.write(json.dumps(cov, indent=1, ensure_ascii=False) + chr(10))
        for r in cov["rows"]:
            print("%-38s %-15s %s" % (r["id"], r["status"], ",".join(r["layers"]) or ("EXCEPTION" if r["acceptedException"] else "NONE")))
        print("coverage: %d classes, %d uncovered" % (cov["nClasses"], len(cov["uncovered"])))
        return 1 if cov["uncovered"] else 0
    path, runs, show = REGISTER, None, False
    i = 0
    while i < len(argv):
        if argv[i] == "--register" and i + 1 < len(argv):
            path = argv[i + 1]
            i += 2
        elif argv[i] == "--runs-dir" and i + 1 < len(argv):
            runs = argv[i + 1]
            i += 2
        elif argv[i] == "--matrix":
            show = True
            i += 1
        else:
            print(__doc__)
            return 2
    reg = load(path)
    errs = validate(reg) + (check_runs(reg, runs) if runs else [])
    if show:
        print(matrix(reg))
    for e in errs:
        print("ERROR " + e)
    print("register: %d classes, %d checks, %d error(s)" % (len(reg["classes"]), len(reg["checks"]), len(errs)))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
