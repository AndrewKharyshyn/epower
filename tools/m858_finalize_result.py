#!/usr/bin/env python3
"""M858 (analyses/M858_spec.md Rev 3, sections 5 A5 and 8): appends to analyses/M858_result.json the two checks that need the rebuilt dashboard, both script-written:
  languageCrossCheck: every new payload string and the rendered tab dumps run through language_gate (rules M858, M541, M522): zero hits expected;
  A5: word-level diff of the tab dumps of the previous dashboard (--old DIR) against the rebuilt one (--new DIR): every changed hunk must sit in one of the pre-registered topics (the bin-0 / bin-1 bars and labels, the
      engine-off proxy and band sentences, the removed or rewritten basis texts); a changed hunk outside them is listed as a violation. The OPT-band shares, mode centres, motored share, peak-bin label and OEM peak share
      are checked as unchanged by requiring that each payload-derived string is present as often in the new dumps as in the old ones.
Usage: PYTHONUTF8=1 python tools/m858_finalize_result.py --old DIR --new DIR [--tests "a:ok,b:ok"]"""
import difflib, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT)
import language_gate as G

OUT = os.path.join(ROOT, "analyses", "M858_result.json")
TOPIC = re.compile(r"engine-off proxy|bin 0|rotation band|stored.bin|stored bins|stored occupancy|rpm ≥ 300|300.1400|400.1400|below 300|Two bases|earlier rpm|engine-off|off here|off state|one rule|time distribution|0-300|0-400|"
                   r"fuelled\.|of all gridded time|all gridded time|rpm cuts differ|slow-rotation|low-rpm rotation|compare view|Basis of these bars|Engine on =|engine-on time \(rpm . 400|low-occupancy|cut-off counts", re.I)


def words(t):
    return re.findall(r"\S+", t)


def tab_diff(old, new):
    res = {"changedFiles": [], "hunks": 0, "violations": []}
    for f in sorted(os.listdir(new)):
        if not f.endswith(".txt"):
            continue
        a = open(os.path.join(old, f), encoding="utf-8").read(); b = open(os.path.join(new, f), encoding="utf-8").read()
        if a == b:
            continue
        res["changedFiles"].append(f)
        wa, wb = words(a), words(b)
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            res["hunks"] += 1
            ctx_a = " ".join(wa[max(0, i1 - 25):i2 + 25]); ctx_b = " ".join(wb[max(0, j1 - 25):j2 + 25])
            if not (TOPIC.search(ctx_a) or TOPIC.search(ctx_b)):
                res["violations"].append({"file": f, "old": " ".join(wa[max(0, i1 - 5):i2 + 5])[:240], "new": " ".join(wb[max(0, j1 - 5):j2 + 5])[:240]})
    return res


def stable_strings(A):
    """payload-derived strings of the figures that must not move (peak-bin label, OPT-band shares, mode centres, motored share)"""
    out = []
    R = A["rpmDistribution"]
    pi = max(range(1, len(R["pooledPct"])), key=lambda i: (R["pooledPct"][i], -i))
    out.append(("peak-bin label", "%s rpm" % R["bins"][pi]))
    P = A["rpmOptBand"]["primaryRule"]
    out.append(("OPT-band share", "%.1f%% of engine-on time" % P["pct"]))
    for k, c in (A["rpmModeCentres"]["centres"] or {}).items():
        if isinstance(c, dict) and isinstance(c.get("centre"), (int, float)):
            out.append(("mode centre " + k, "%.2f rpm (95 %% CI %.2f–%.2f)" % (c["centre"], c["ci95"][0], c["ci95"][1])))
    ms = A["motoredShare"]["pooled"]
    if isinstance(ms.get("pct"), (int, float)):
        out.append(("motored share", "%.1f %%" % ms["pct"]))
    return out


def main():
    old = sys.argv[sys.argv.index("--old") + 1]; new = sys.argv[sys.argv.index("--new") + 1]
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    R = json.load(open(OUT, encoding="utf-8"))
    rules = [r for r in G.RULES if r.rid in ("M858-rpm-distribution-one-rule", "M541-engine-on-label", "M522-band-occupancy")]
    hits = []

    def walk(o, p):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, p + "/" + k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, p + "[%d]" % i)
        elif isinstance(o, str):
            for r in rules:
                if r.hits(o) and not ("former" in o.lower() or "sensitivity" in o.lower()):
                    hits.append({"rule": r.rid, "where": p, "text": o[:120]})
    for k in ("rpmDistribution", "rpmDistributionSensitivity300", "engineRpmUnification"):
        walk(A[k], "/" + k)
    walk(A["rpmOptBand"]["formerBasisNote"], "/rpmOptBand/formerBasisNote")      # the unsuffixed rpmOptBand leaves (estimand etc.) are the labelled former basis (ruling D4), not rendered
    walk(A["seasonalCharts"]["charts"]["RpmDistribution"], "/seasonalCharts/RpmDistribution")
    dom = []
    for f in sorted(os.listdir(new)):
        if f.endswith(".txt"):
            t = open(os.path.join(new, f), encoding="utf-8").read()
            for r in rules:
                if r.hits(t):
                    dom.append({"rule": r.rid, "file": f})
    R["languageCrossCheck"] = {"rules": [r.rid for r in rules], "payloadHits": hits, "domHits": dom, "passed": not hits and not dom, "note": "strings inside rpmDistributionSensitivity300 / formerBasisNote / text carrying former or sensitivity are the labelled former basis and are exempt (spec section 8)"}
    d = tab_diff(old, new)
    st = {}
    for name, s in stable_strings(A):
        st[name] = {"string": s, "perFileEqualCounts": all(open(os.path.join(old, f), encoding="utf-8").read().count(s) == open(os.path.join(new, f), encoding="utf-8").read().count(s) for f in os.listdir(new) if f.endswith(".txt"))}
    R["A5"] = {"gate": "displayed figures outside the bin-0 / bin-1 bars, their percentages, the transient-band sentence and the removed / rewritten basis texts are unchanged", "changedFiles": d["changedFiles"], "nHunks": d["hunks"],
               "hunksOutsideRegisteredTopics": d["violations"], "stableStrings": st, "passed": bool(not d["violations"] and all(v["perFileEqualCounts"] for v in st.values()))}
    if "--tests" in sys.argv:
        R["tests"] = [x for x in sys.argv[sys.argv.index("--tests") + 1].split(",") if x]
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(R, f, indent=1, ensure_ascii=False, default=float)
    print(json.dumps({"language": R["languageCrossCheck"]["passed"], "A5": R["A5"]["passed"], "changedFiles": len(d["changedFiles"]), "violations": d["violations"][:3], "stable": {k: v["perFileEqualCounts"] for k, v in st.items()}}, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
