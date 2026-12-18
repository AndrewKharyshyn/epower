#!/usr/bin/env python3
"""M919 (Director ruling 2026-12-18, conditions of the footprint ruling): the revised effect set of the M919 run, written by a script.
Compares the shipped summary_arrays.json with git HEAD (M918) leaf by leaf and classifies every changed top-level key:
  EFFECT     the 12 keys of the control-versus-patched core build (analyses/M919_arrays_check.json) plus the five dependents found by the control-tree experiment
             (socEpisodes, cellSpreadStep, earlyLateContrast, windowUse, windowUseCompiled);
  DRIFT      channelDependency: a stale carried block in HEAD refreshed by the run; the control tree (M918 code, M918 master) gives the same values (provenance drift, not an M919 effect);
  BOOKKEEPING keys whose changed leaves are only stamps, hashes, timestamps, staleness notes, code hashes (script-checked: any other changed value leaf is listed);
  OTHER      anything else (listed; escalates).
Checks: (1) no verdict / decision / status / support / material / label leaf changed in any key; (2) every changed estimate with a previous ci95 is compared with that interval (inside / outside);
(3) drive and day counts of windowUse, socEpisodes, earlyLateContrast are unchanged (the quarantined drive stays in); (4) re-issued KPIs old -> new.
Writes analyses/M919_footprint.json. Usage: python tools/m919_footprint_check.py"""
import json, os, re, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)

EFFECT12 = ["dissipationCensus", "dodSocLevelSensitivity", "eolBaselines", "highwayVsCity", "kLadderScenarios", "ledgerCrossCheck", "meta", "records",
            "rfCycleCumulative", "rfDodHistogram", "socBandReset", "socVcmMapping"]
DEPENDENTS = ["socEpisodes", "cellSpreadStep", "earlyLateContrast", "windowUse", "windowUseCompiled"]
DRIFT = ["channelDependency"]
STAMP_KEYS = {"_artifactStamps", "evidenceLedger", "determinism"}
BOOK_RX = re.compile(r"(masterMd5|MasterMd5|corpusHash|corpusMd5|generatedAt|generatedAtUtc|computedAt|gitCommit|sha256|Sha256|codeHashes|closureSrc|despikeSrc|rerunMilestone|_staleness|_meta|buildSeconds|history|nHonoured|additiveLeavesNotRefreshed|inputs/driveMasterMd5|corpusDrives|nDrives|nDays|basisNDrives)")
VERDICT_RX = re.compile(r"(verdict|decision|status|support|material|label|reading|classification|grade|tost|flag|state|outcome)", re.I)


# value leaves outside the 12-key effect set that were read one by one (script-listed old -> new, 2026-12-18) and classified:
EXPECTED = [
    (r"^/capacityBasis/exposure/socRainflowEFC/value$", "EFFECT: Rainflow-EFC on the energy-supported set (533.125 -> 532.89), same cause as rfEfcSum"),
    (r"^/seasonalCharts/charts/SocLevelSensitivityChart/", "EFFECT: chart data mirror of dodSocLevelSensitivity"),
    (r"/provenance/reparsedDrives$", "BOOKKEEPING: number of drives reparsed this run (cache state: 82 -> 0), not a result"),
    (r"^/exposureScenarios/sources/", "BOOKKEEPING: sha256 of sidecar files read by the scenario block"),
    (r"^/generatorTractionRecon/refreshedBlocks/\d+/(source/|status$)", "BOOKKEEPING: source hashes (recon_engine.py got the range filter) and the label 'ingestion M908' -> 'M919' in the status text"),
    (r"retention/consecutive$", "BOOKKEEPING: counter of consecutive cross-validation retentions, incremented by one more pipeline run on a new master"),
    (r"^/spreadFitProvenance/nRecords$", "BOOKKEEPING: one more provenance record appended (history of fits)"),
    (r"^/socHysteresisV2/tempLadderMonitor/generated$", "BOOKKEEPING: timestamp"),
]


def expected_reason(p):
    for rx, why in EXPECTED:
        if re.search(rx, p):
            return why
    return None


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def paths(a, b, p=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            out += paths(a.get(k), b.get(k), p + "/" + k) if (k in a and k in b) else [p + "/" + k]
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += paths(x, y, p + "/" + str(i))
        return out
    return [] if json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True) else [p]


def get(o, path):
    for s in path.strip("/").split("/"):
        if o is None:
            return None
        try:
            o = o[int(s)] if isinstance(o, list) else o.get(s)
        except (IndexError, ValueError, AttributeError):
            return None
    return o


def main():
    new = load("summary_arrays.json")
    old = json.loads(subprocess.run(["git", "show", "HEAD:summary_arrays.json"], capture_output=True, check=True).stdout.decode("utf-8"))
    ps = paths(old, new)
    by = {}
    for p in ps:
        by.setdefault(p.split("/")[1], []).append(p)
    cls = {}
    other, book_value_leaves = {}, {}
    for k, L in by.items():
        if k in STAMP_KEYS:
            cls[k] = "BOOKKEEPING(stamps)"
        elif k in EFFECT12:
            cls[k] = "EFFECT"
        elif k in DEPENDENTS:
            cls[k] = "EFFECT(dependent, control-tree attributed)"
        elif k in DRIFT:
            cls[k] = "DRIFT"
        else:
            val = [p for p in L if not BOOK_RX.search(p) and expected_reason(p) is None]
            if val:
                cls[k] = "OTHER"; other[k] = val[:6]
            else:
                cls[k] = "BOOKKEEPING"
    # (1) verdict-type leaves among changed paths of the effect/dependent/other keys (stamp and bookkeeping paths excluded)
    verdict_changed = []
    for k, L in by.items():
        if k in STAMP_KEYS or cls[k] == "BOOKKEEPING":
            continue
        for p in L:
            leaf = p.split("/")[-1]
            if VERDICT_RX.search(leaf) and not BOOK_RX.search(p) and expected_reason(p) is None and not re.fullmatch(r"[0-9a-f]{40,64}", str(get(new, p))) and isinstance(get(new, p), (str, bool)):
                verdict_changed.append({"path": p, "old": str(get(old, p))[:60], "new": str(get(new, p))[:60]})
    # (2) changed estimates against their previous ci95
    ci = {"inside": 0, "outside": []}
    for k, L in by.items():
        if cls[k] in ("BOOKKEEPING", "BOOKKEEPING(stamps)"):
            continue
        for p in L:
            if p.endswith("/est"):
                base = p[:-4]
                lo_hi = get(old, base + "/ci95")
                e = get(new, p)
                if isinstance(lo_hi, list) and len(lo_hi) == 2 and isinstance(e, (int, float)) and all(isinstance(x, (int, float)) for x in lo_hi):
                    if lo_hi[0] <= e <= lo_hi[1]:
                        ci["inside"] += 1
                    else:
                        ci["outside"].append({"path": p, "old": get(old, p), "oldCi95": lo_hi, "new": e})
    # (3) drive and day counts
    counts = {}
    for key in ("windowUse", "windowUseCompiled", "socEpisodes", "earlyLateContrast"):
        o, n = old.get(key), new.get(key)
        def collect(x, acc, pre=""):
            if isinstance(x, dict):
                for kk, vv in x.items():
                    if re.fullmatch(r"(n|N)?(Drives|Days|drives|days|nDrives|nDays|n_drives|n_days)", kk) and isinstance(vv, (int, float)):
                        acc[pre + "/" + kk] = vv
                    collect(vv, acc, pre + "/" + kk)
            elif isinstance(x, list):
                for i, vv in enumerate(x[:40]):
                    collect(vv, acc, pre + "/" + str(i))
        a, b = {}, {}
        collect(o, a); collect(n, b)
        diff = {p: [a.get(p), b.get(p)] for p in sorted(set(a) | set(b)) if a.get(p) != b.get(p)}
        counts[key] = {"nCountLeaves": len(a), "changed": diff}
    kpis = {"meta.rfEfcSum": [old["meta"].get("rfEfcSum"), new["meta"].get("rfEfcSum")], "meta.rfDamageK2Sum": [old["meta"].get("rfDamageK2Sum"), new["meta"].get("rfDamageK2Sum")],
            "eolBaselines.socWindow": [old["eolBaselines"].get("socWindow"), new["eolBaselines"].get("socWindow")]}
    res = {"milestone": "M919", "comparedWith": "git HEAD (M918) summary_arrays.json", "changedLeaves": len(ps), "changedTopKeys": len(by),
           "classes": {c: sorted(k for k, v in cls.items() if v.startswith(c.split("(")[0]) and v == c) for c in sorted(set(cls.values()))},
           "leafCountByKey": {k: len(v) for k, v in sorted(by.items(), key=lambda x: -len(x[1]))},
           "otherKeysWithValueLeaves": other, "expectedValueLeaves": {r: sorted({p for p in ps if re.search(r, p)})[:6] for r, _ in EXPECTED}, "expectedValueLeafReasons": {r: w for r, w in EXPECTED}, "verdictLikeLeavesChanged": verdict_changed[:40], "nVerdictLikeLeavesChanged": len(verdict_changed),
           "estimatesVsPreviousCi95": {"inside": ci["inside"], "outside": ci["outside"][:40], "nOutside": len(ci["outside"])},
           "driveAndDayCounts": counts, "reissuedKpis": kpis,
           "controlTreeAttribution": {"tree": "git worktree at origin/main (M918 code, M918 master 68d1189870cf86c8155ce248af29a465)", "stagesRunAlone": ["cell_spread_step", "early_late_contrast", "dependency_audit", "window_use", "m850_refresh"],
                                      "reproducesHead": ["cellSpreadStep", "earlyLateContrast", "windowUse", "windowUseCompiled", "socEpisodes"], "doesNotReproduceHead": ["channelDependency"],
                                      "note": "channelDependency in HEAD was a stale carried block: the control gives the values the M919 run gives (provenance drift, not an M919 effect)"}}
    with open("analyses/M919_footprint.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, ensure_ascii=False, default=str)
    print(json.dumps({k: res[k] for k in ("changedLeaves", "changedTopKeys", "classes", "nVerdictLikeLeavesChanged", "otherKeysWithValueLeaves")}, ensure_ascii=False)[:1500])
    print("ci inside/outside:", ci["inside"], len(ci["outside"]), "| count diffs:", {k: len(v["changed"]) for k, v in counts.items()})


if __name__ == "__main__":
    main()
