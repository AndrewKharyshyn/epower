#!/usr/bin/env python3
"""M995/M996 (owner 2026-12-29 and 2026-12-30): ingestion stage that recomputes the formerly carried studies under their unchanged rules:
socCeilingView (M847), reverseInference (M698), engineStartHazard with its speed-band view (M701, M854), oemCrossCheckC1/C2 (M705) and stepResistance (M702).
The registered blind audits cover their former basis only: every rebuilt block says so (audit_note). Content withheld by an audit stays withheld.
Stops (exit 3), until an audit or Director file is named in XT_ACK_STUDY_REFRESH, when a status word no longer holds or a verdict or direction changes."""
import hashlib, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
ARR = os.path.join(ROOT, "summary_arrays.json")
MASTER = os.path.join(ROOT, "drive_" + "master.csv")
AUDIT = "analyses/M996_audit.json"


def verdicts(block):
    v = (block or {}).get("verdict") or {}
    return {k: (x.get("text") if isinstance(x, dict) else x) for k, x in v.items()}


def changed_verdicts(old, new):
    a, b = verdicts(old), verdicts(new)
    return ["%s: %s -> %s" % (k, a[k], b.get(k)) for k in sorted(a) if a[k] != b.get(k)]


def status_breaks(hazard, step):
    """The fixed status words of the two study blocks, checked against the new numbers."""
    out = []
    c = hazard["pedalContrast"]
    if not (c["sandwichCi95"][0] <= 1.0 <= c["sandwichCi95"][1]) or c["monotonicity"]["nondecreasing"]:
        out.append("hazard: 'not established' needs an interval including 1 and a non-monotone curve")
    if not hazard["simulation"]["gatedCriteriaPass"]:
        out.append("hazard: a gated simulation criterion failed")
    sim = step["simulation"]["strata"]
    if not (all(v["nullFalsePositive"] > 0.075 and not v["gatePass"] for v in sim.values()) and sim["slow"]["plantedCoverage95"] < 0.90):
        out.append("step resistance: the simulation gate reading no longer holds")
    if not all(v["trendDescriptive"]["includesZero"] for v in step["strata"].values() if "trendDescriptive" in v):
        out.append("step resistance: a descriptive trend interval excludes zero")
    return out


def audit_note(name, md5, root=ROOT):
    """What the audits cover, for the master `md5`."""
    p = os.path.join(root, AUDIT)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            if json.load(f).get("masterMd5") == md5:
                return "Blind audit verdict on this basis: revise; the conclusions agree, some values and counts differ (%s)." % AUDIT
    return "Recalculated automatically; not blind-audited on this basis (the registered audit, analyses/%s, was made on an earlier one)." % name


CAVEATS = {
    "engineStartHazard": "Not established: the interval includes 1, which is not evidence of no effect. Estimated from logged channels; the value depends on how the data grid is built, and the pedal is logged only from mid-August.",
    "speedBandContrast": "No direction stated: the sign of the fitted speed contrast differs between SoC tertiles. Status not established.",
    "oemCrossCheck": "Descriptive occupancy of app-logged engine speed around a quoted manufacturer point; no agreement with the manufacturer is inferred; strata are not compared.",
    "stepResistance": "Apparent step resistance (estimated), dependent on the sampling gap and the post-step sample rule; a blind rebuild did not reproduce the event counts. Simulation gate failed: no trend inference. Strata are not compared.",
}


def tertile_sign_differs(leaf):
    """M854 spec 6 and 7(b): a direction that depends on the SoC tertile is not stated."""
    signs = {v.get("sign") for m in (leaf.get("socTertiles") or {}).values() if isinstance(m, dict) for v in m.values() if isinstance(v, dict) and v.get("sign")}
    return len(signs) > 1


def relabel(A, md5, root=ROOT):
    """Replace the audit-bound sentences of the rebuilt blocks and attach the ruled caveats."""
    h, s, c1, c2 = A["engineStartHazard"], A["stepResistance"], A["oemCrossCheckC1"], A["oemCrossCheckC2"]
    nh, ns, no = audit_note("M701_audit.json", md5, root), audit_note("M702_audit.json", md5, root), audit_note("M705_audit.json", md5, root)
    h["auditNote"], h["caveat"] = nh, CAVEATS["engineStartHazard"]
    h["reading"][1] = "the two-point contrast is fragile because pedal mass sits at 0 and the fitted curve is not monotone"
    leaf = h["speedBandContrast"]
    leaf["audit"] = {"verdict": "not audited at this basis", "record": "analyses/M854_audit.json", "note": nh}
    leaf["directionCaveat"] = "descriptive, within this vehicle; the pedal model is epoch-confounded (pedal logged only from mid-August)"
    if tertile_sign_differs(leaf):
        leaf["direction"] = "mixed (disagreement): no direction stated"
        leaf["directionCaveat"] = CAVEATS["speedBandContrast"]
        if isinstance(leaf.get("ladder"), dict):
            leaf["ladder"]["direction"] = leaf["direction"]
            leaf["ladder"].setdefault("parts", {})["tertileSignDiffers"] = True
    leaf["provenance"].pop("carriedBlockBasis", None)
    leaf["provenance"]["stampNote"] = "recomputed at ingestion by stage study_refresh"
    s["auditNote"], s["caveat"] = ns, CAVEATS["stepResistance"]
    s["reading"][1] = "at the first version's basis a blind audit diagnosed issues of the simulation generator; the gate result is kept as run, not rewritten"
    for b in (c1, c2):
        b["auditNote"], b["caveat"] = no, CAVEATS["oemCrossCheck"]
        b["audit"] = {"status": no}
    c1["withheld"]["zoneCells"] = "withheld: the registered audit's interval tolerance was not met for speed-zone cells; they stay in analyses/M705_study.json only"
    c1["c1b"]["status"] = "withheld: the registered audit failed its interval tolerance for this share; the figures are not shown"
    c1["c1b"].pop("audit", None)
    return A


def outside_previous(old, new):
    """Shown estimates that left the previous block's interval."""
    out = []
    a, b = (old.get("engineStartHazard") or {}).get("pedalContrast"), new["engineStartHazard"]["pedalContrast"]
    if a and not (a["sandwichCi95"][0] <= b["hazardRatio"] <= a["sandwichCi95"][1]):
        out.append("hazard ratio %.3f outside its previous interval" % b["hazardRatio"])
    for key, win in (("oemCrossCheckC1", "C1_150"), ("oemCrossCheckC2", "C2_100")):
        for c in ("fast", "slow"):
            try:
                o, n = old[key]["rows"][c]["all"]["thr400"][win], new[key]["rows"][c]["all"]["thr400"][win]
                if not (o["ci95"][0] <= n["pct"] <= o["ci95"][1]):
                    out.append("%s %s %s outside its previous interval" % (key, c, win))
            except (KeyError, TypeError):
                pass
    return out


def acknowledged(path, md5, root=ROOT):
    """An acknowledgement file must carry the current master MD5."""
    if not path or not os.path.isfile(os.path.join(root, path)):
        return False
    with open(os.path.join(root, path), encoding="utf-8") as f:
        return md5 in f.read()


def load():
    with open(ARR, encoding="utf-8") as f:
        return json.load(f)


def save(A):
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(A, ensure_ascii=False, indent=1))          # the shipped format has no trailing newline (the post-step must stay a no-op)


def run(script, *args):
    print("study_refresh: %s %s" % (script, " ".join(args)), flush=True)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", script)] + list(args), cwd=ROOT)
    if r.returncode != 0:
        print("study_refresh: STOP: %s %s exited %s" % (script, " ".join(args), r.returncode))
        sys.exit(3)


def rebuild():
    """The registered tools, each on the live corpus; result files are replaced in place."""
    a = lambda n: "analyses/" + n
    run("rpm_window_cache.py")
    run("oem_crosscheck.py", "--study", a("M705_study.json"))
    run("oem_crosscheck.py", "--splice")
    run("start_hazard_feasibility.py", a("M701_feasibility.json"))
    run("start_hazard.py", "--study", a("M701_study.json"))
    run("start_hazard.py", "--sim", a("M701_sim.json"), "--reps", "500", "--workers", "6")
    run("start_hazard.py", "--splice")
    run("c3_speed_contrast.py", "--run", a("M854_c3.json"))
    run("c3_speed_contrast.py", "--splice")
    run("step_events.py", "--feasibility", a("M702_feasibility.json"))
    run("step_resistance.py", "--study", a("M702_study.json"))
    run("step_resistance.py", "--sim", a("M702_sim.json"), "--reps", "500", "--workers", "6")
    run("step_resistance.py", "--splice")


def recompute(skip_build=False):
    run("reverse_mask.py")
    for mode in ("--extract", "--build", "--splice"):
        run("m847_soc_ceiling.py", mode)
    if skip_build:
        for script in ("oem_crosscheck.py", "start_hazard.py", "c3_speed_contrast.py", "step_resistance.py"):
            run(script, "--splice")
    else:
        rebuild()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    with open(ARR, "rb") as f:
        before = f.read()
    old = json.loads(before.decode("utf-8"))
    keep = True
    try:
        recompute("--splice-only" in argv)          # --splice-only: the result files are already built on this master
        with open(MASTER, "rb") as f:
            md5 = hashlib.md5(f.read()).hexdigest()
        A = relabel(load(), md5)
        changed = changed_verdicts(old.get("reverseInference"), A.get("reverseInference")) + status_breaks(A["engineStartHazard"], A["stepResistance"])
        was = ((old.get("engineStartHazard") or {}).get("speedBandContrast") or {}).get("direction")
        now = A["engineStartHazard"]["speedBandContrast"]["direction"]
        if was and was != now:
            changed.append("speed-band direction: %s -> %s" % (was, now))
        changed += outside_previous(old, A)
        for c in changed:
            print("study_refresh: CHANGED " + c)
        if changed and not acknowledged(os.environ.get("XT_ACK_STUDY_REFRESH"), md5):
            keep = False
            print("study_refresh: STOP: a conclusion changed: blind audit and Director, then XT_ACK_STUDY_REFRESH=<their file, holding the master MD5>")
            return 3
        save(A)
        print("study_refresh: six blocks recomputed")
        return 0
    except BaseException:
        keep = False
        raise
    finally:
        if not keep:
            with open(ARR, "wb") as f:
                f.write(before)


if __name__ == "__main__":
    sys.exit(main())
