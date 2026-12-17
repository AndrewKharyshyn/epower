#!/usr/bin/env python3
"""M914 evidence for the O7-held cells (spec analyses/M914_spec.md). Read-only: writes analyses/M914_evidence.json, touches no payload.
(1) BMS output composite cells held by F4 maxShareIntervalsDisjoint: per cell, the max-share interval at the logged-maximum flag (maxShareAtFlagCi95),
    at the period own maximum as published (13254.75 kW laterLogs) and at the own maximum with the single implausible sample's drive removed from the
    period-maximum computation only (counterfactual, same bootstrap protocol: day-clustered percentile, seed 42, 4000 draws), plus the gap.
(2) the regen compiled cell all/temperature/band 40-50/20-30C: F7 spread now vs before the M907 ingestion and the cell that moved it.
Every figure is computed here from the payload / cached per-drive statistics; nothing is typed."""
import hashlib, json, os, subprocess, sys
sys.path.insert(0, "tools")
import n06_bms_power_map as N
import n06_composite as C

OUT = "analyses/M914_evidence.json"
PREV_REV = "def976ba^"          # last commit before the M907/M908 ingestion
CELLS = ["35|55-60", "35|60-63", "35|63-66", "35|66-69", "35|69-72", "ladder|35"]
REGEN_KEY = ("all", "temperature", "band 40-50", "20–30°C")


def raw_name(f):
    """drive_master keys are 'YYYYMMDD_HHMMSS.csv' or 'YYYY-MM-DD_HH-MM-SS.csv'; raw/ files are 'YYYY-MM-DD HH-MM-SS.csv'"""
    import re
    m = re.match(r"^(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})\.csv$", f)
    if m:
        return "%s-%s-%s %s-%s-%s.csv" % m.groups()
    return f.replace("_", " ", 1)


def prev_arrays():
    raw = subprocess.run(["git", "show", PREV_REV + ":summary_arrays.json"], capture_output=True, check=True).stdout
    return json.loads(raw.decode("utf-8"))


def main():
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    P = prev_arrays()
    raw_dir = os.environ["XT_RAW_DIR"]
    meta, _ = N.canonical_meta()
    stats = {}
    for f in sorted(meta):
        p = os.path.join(raw_dir, raw_name(f))
        if not os.path.isfile(p):
            p = os.path.join(raw_dir, f)
        if not os.path.isfile(p):
            continue
        cp = N._cache_path(N._file_sha(p))
        r = json.load(open(cp, encoding="utf-8"))["result"] if os.path.isfile(cp) else N.extract_drive(open(p, "rb").read(), f)
        if r is not None:
            stats[f] = r
    d = "output"
    files = [f for f in sorted(stats) if f in meta and d in stats[f]["dir"]]
    e_of = {f: stats[f]["dir"][d]["era"] for f in files}
    day_of = {f: meta[f]["date"] for f in files}
    own = {e: max(stats[f]["dir"][d]["maxValue"] for f in files if e_of[f] == e) for e in ("hp", "kW")}
    top = sorted(((stats[f]["dir"][d]["maxValue"], f) for f in files if e_of[f] == "kW"), reverse=True)[:3]
    bad_f = top[0][1]
    own_cf = dict(own)
    own_cf["kW"] = max(stats[f]["dir"][d]["maxValue"] for f in files if e_of[f] == "kW" and f != bad_f)
    cell_parts = {}
    for f in files:
        for key, c in stats[f]["dir"][d]["cells"].items():
            cell_parts.setdefault(key, []).append((day_of[f], f, c["s"], c["h"]))
    comp = A["bmsPowerMapComposite"][d]
    res = {}
    for cell in CELLS:
        if cell.startswith("ladder|"):
            tbs = cell.split("|")[1]
            parts = []
            for sb in N.SOC_LADDER:
                parts += cell_parts.get("%s|%s" % (tbs, sb), [])
            rec = comp["ladderSoc55to66"][tbs]
        else:
            parts = cell_parts.get(cell, [])
            rec = comp["cells"][cell]
        v = rec.get("valuesPayloadOnly") or rec
        out = {"flagCi95": v.get("maxShareAtFlagCi95"), "publishedOwn": v.get("maxShareAtOwnMaximum")}
        for nm, om in (("recomputedOwn", own), ("counterfactualOwn", own_cf)):
            tot, atm = C.own_max_share(parts, om, e_of)
            pt, ci = C.boot_ratio(tot, atm)
            out[nm] = {"value": None if pt is None else round(pt, 4), "ci95": ci}
        for nm in ("recomputedOwn", "counterfactualOwn"):
            ci, fl = out[nm]["ci95"], out["flagCi95"]
            out[nm]["disjointFromFlag"] = C.intervals_disjoint(fl, ci)
            out[nm]["gap"] = None if not (ci and fl) else round(max(fl[0] - ci[1], ci[0] - fl[1], 0.0), 4)
        mix = rec.get("mix") or {}
        out["earlierLogSecondsSharePct"] = mix.get("earlierLogSecondsSharePct")
        out["nDays"] = rec.get("nDays"); out["nDrives"] = rec.get("nDrives")
        pe = A["bmsPowerMap"]["eras"]["hp"][d]["cells"].get(cell) if not cell.startswith("ladder") else None
        pl = A["bmsPowerMap"]["eras"]["kW"][d]["cells"].get(cell) if not cell.startswith("ladder") else None
        out["earlierPeriodMaxShareCi95"] = None if not pe else (pe.get("ci95") or {}).get("maxShare")
        out["laterPeriodMaxShareCi95"] = None if not pl else (pl.get("ci95") or {}).get("maxShare")
        pv = P["bmsPowerMapComposite"][d]
        prec = pv["ladderSoc55to66"][cell.split("|")[1]] if cell.startswith("ladder|") else pv["cells"][cell]
        out["beforeIngestionOwn"] = prec.get("maxShareAtOwnMaximum")
        out["beforeIngestionFlags"] = (prec.get("flags") or {}).get("F4")
        out["nowFlags"] = (rec.get("flags") or {}).get("F4")
        res[cell] = out
    bms = {"badSampleDrive": bad_f, "badSampleDate": day_of[bad_f], "laterLogOwnMaxKw": own["kW"], "laterLogOwnMaxExcludingDriveKw": own_cf["kW"],
           "earlierLogOwnMaxKw": own["hp"], "topLaterLogDriveMaxima": [[round(a, 3), b] for a, b in top],
           "loggedMaximumFlagKw": N.MAX_FLAG_KW, "cells": res}
    # regen F7
    def regen_view(X):
        b = X["regenDisplayV2Compiled"]["cohorts"][REGEN_KEY[0]]["views"][REGEN_KEY[1]]["bySoc"][REGEN_KEY[2]]
        return {"flags": b["flags"], "cells": {l: {"status": r.get("status"), "fastKeSharePct": (r.get("mix") or {}).get("fastKeSharePct"),
                                                   "fastN": r["groups"]["fast"].get("n"), "slowN": r["groups"]["slow"].get("n"), "compiledN": r.get("n")} for l, r in b["rows"].items()}}
    now_v, prev_v = regen_view(A), regen_view(P)
    pc = P["regenDisplayV2Compiled"]["cohorts"][REGEN_KEY[0]]["views"][REGEN_KEY[1]]["bySoc"][REGEN_KEY[2]]["rows"][REGEN_KEY[3]]
    nc = A["regenDisplayV2Compiled"]["cohorts"][REGEN_KEY[0]]["views"][REGEN_KEY[1]]["bySoc"][REGEN_KEY[2]]["rows"][REGEN_KEY[3]]
    nvals = nc.get("valuesPayloadOnly") or nc
    cell = {"before": {"eff": pc.get("eff"), "ci95": pc.get("ci95"), "n": pc.get("n"), "drives": pc.get("drives"), "days": pc.get("days"), "fast": pc["groups"]["fast"], "slow": pc["groups"]["slow"]},
            "now": {"eff": nvals.get("eff"), "ci95": nvals.get("ci95"), "n": nc.get("n"), "drives": nc.get("drives"), "days": nc.get("days"), "fast": nc["groups"]["fast"], "slow": nc["groups"]["slow"]}}
    movers = [l for l in now_v["cells"] if now_v["cells"][l]["fastKeSharePct"] != prev_v["cells"][l]["fastKeSharePct"]]
    regen = {"key": "/".join(REGEN_KEY), "viewBefore": prev_v, "viewNow": now_v, "cellsWhoseFastKeShareMoved": movers, "cell": cell}
    out = {"milestone": "M914", "spec": "analyses/M914_spec.md", "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "script": "tools/m914_o7_evidence.py", "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(), "bms": bms, "regen": regen}
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print(json.dumps({"bad": bms["badSampleDrive"], "own": own, "cf": own_cf["kW"], "cells": {k: [v["recomputedOwn"], v["counterfactualOwn"]] for k, v in res.items()}, "regenMovers": movers}, ensure_ascii=False))


if __name__ == "__main__":
    main()
