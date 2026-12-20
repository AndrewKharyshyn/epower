#!/usr/bin/env python3
"""M929b (analyses/M929bc_spec.md Rev 2, item b2): read-only audit of 'carried block stamped as newly computed'.

Two checks, both informational (exit 0 unless --strict):
  A. policy -> stage: every STAMP_POLICY entry of kind "regen" names the script (or the arrays build) that regenerates the block. The audit maps each script to
     the stage(s) of tools/ingest_stages.json that run it and reports, for one run (runs/<ts>/status.json), the regen keys whose stages did not run in that run.
     A stage counts as run when its status is "ok" or "restored_from_checkpoint" (a restore happens only for the same chain key, i.e. the same stage code and inputs).
     Reported classes: noScriptInNote (the note names no script and is not the arrays build), noStageForScript, stageDidNotRun.
  B. payload: a stamp whose block the policy marks "carried" must not read computationStatus "computed" in summary_arrays.json.
Nothing is written. The M930c incident (an undeclared stamp re-issued) is the 'equivalent' kind, which is not audited here: it has its own certificate."""
import argparse, glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAN = {"ok", "restored_from_checkpoint"}
ARRAYS_BUILD_STAGE = "ingest_core"


def scripts_in(text):
    return sorted(set(re.findall(r"([A-Za-z0-9_]+\.(?:py|sh))\b", text or "")))


def stage_ids_in(text, stage_ids):
    """Stage ids named as 'the <id> stage' or '(stage <id>)' in a policy note."""
    return sorted(set(re.findall(r"\bthe ([a-z0-9_]+) stage\b", text or "")) & set(stage_ids)
                  | set(re.findall(r"\(stage ([a-z0-9_]+)\)", text or "")) & set(stage_ids))


def stage_scripts(stages):
    """stage id -> set of .py basenames named in its cmd."""
    out = {}
    for s in stages:
        names = set()
        for tok in (s.get("cmd") or []):
            names.update(os.path.basename(x) for x in re.findall(r"([\w./\\-]+\.(?:py|sh))", str(tok)))
        out[s["id"]] = names
    return out


def audit_policy(policy, stages, status_stages):
    ss = stage_scripts(stages)
    ran = {x["id"] for x in status_stages if x.get("status") in RAN}
    gaps = []
    for key, (kind, note) in sorted(policy.items()):
        if kind != "regen":
            continue
        names = scripts_in(note)
        named_stages = stage_ids_in(note, ss)
        if named_stages:
            names, hit = names or ["<stage>"], named_stages
        elif not names and "arrays build" in (note or ""):
            hit = [ARRAYS_BUILD_STAGE] if ARRAYS_BUILD_STAGE in ss else []
            names = ["<arrays build>"]
        else:
            hit = sorted(i for i, n in ss.items() if n & set(names))
        if not names:
            gaps.append({"key": key, "class": "noScriptInNote"})
        elif not hit:
            gaps.append({"key": key, "class": "noStageForScript", "scripts": names})
        elif not (set(hit) & ran):
            gaps.append({"key": key, "class": "stageDidNotRun", "scripts": names, "stages": hit})
    return gaps


def audit_payload(policy, stamps):
    gaps = []
    for key, (kind, _note) in sorted(policy.items()):
        if kind != "carried":
            continue
        st = (stamps or {}).get(key)
        if isinstance(st, dict) and st.get("computationStatus") == "computed":
            gaps.append({"key": key, "class": "carriedStampedComputed"})
    return gaps


def latest_status(root):
    runs = sorted(d for d in glob.glob(os.path.join(root, "runs", "2*")) if os.path.exists(os.path.join(d, "status.json")))
    return runs[-1] if runs else None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--run", help="runs/<ts> directory (default: the newest with a status.json)")
    ap.add_argument("--strict", action="store_true", help="exit 1 when a gap is found")
    a = ap.parse_args(argv)
    sys.path.insert(0, os.path.join(a.root, "tools"))
    import restamp_ingest as RI
    stages = json.load(open(os.path.join(a.root, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]
    run = a.run or latest_status(a.root)
    status = json.load(open(os.path.join(run, "status.json"), encoding="utf-8"))["stages"] if run else []
    arr = json.load(open(os.path.join(a.root, "summary_arrays.json"), encoding="utf-8"))
    res = {"run": os.path.relpath(run, a.root) if run else None, "policyGaps": audit_policy(RI.STAMP_POLICY, stages, status),
           "payloadGaps": audit_payload(RI.STAMP_POLICY, arr.get("_artifactStamps"))}
    print(json.dumps(res, indent=1))
    return 1 if a.strict and (res["policyGaps"] or res["payloadGaps"]) else 0


if __name__ == "__main__":
    sys.exit(main())
