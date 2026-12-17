#!/usr/bin/env python3
"""M908 evidence writer (Director rulings analyses/M908_carry_director_ruling.json, Class B): script-written before/after tables of the
paths the final lost-leaf guard reports and that are not decimation leaves. Read-only on the payload: it writes analyses/M908_classB_evidence.json only.

Sections: regenRows (every regenDisplayV2Compiled row whose support status or ciSuppressed state changed, with per-stratum n / drives / days / status
at HEAD and now, the floor margins of the fast stratum, and whether the new point lies inside the previous day interval), heldCells (HEAD vs now),
bmsCells (cells of bmsPowerMapComposite.input whose reason changed), singles (the other lost paths with the nearest present ancestor).
No number is typed; every value is read from git:HEAD summary_arrays.json and the current summary_arrays.json."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLOORS = {"n": 200, "drives": 10, "days": 5}              # support floors (owner decision 2026-10-14); read again from the payload below
OUT = os.path.join("analyses", "M908_classB_evidence.json")


def head():
    return json.loads(subprocess.check_output(["git", "show", "HEAD:summary_arrays.json"], cwd=ROOT).decode("utf-8-sig"))


def get(o, path):
    for t in path.split("/"):
        if isinstance(o, dict) and t in o:
            o = o[t]
        elif isinstance(o, list) and t.isdigit() and int(t) < len(o):
            o = o[int(t)]
        else:
            return None
    return o


def rows_of(cohorts):
    """-> {path: row} for every row of every cohort / view / soc selection"""
    out = {}
    for coh, cv in (cohorts or {}).items():
        for view, vv in ((cv or {}).get("views") or {}).items():
            for soc, sv in ((vv or {}).get("bySoc") or {}).items():
                for lab, row in ((sv or {}).get("rows") or {}).items():
                    out["%s/%s/%s/%s" % (coh, view, soc, lab)] = row
    return out


def strat(r):
    if not isinstance(r, dict):
        return None
    g = r.get("groups") or {}
    f = {k: {x: (g.get(k) or {}).get(x) for x in ("n", "drives", "days", "status", "ciSuppressed")} for k in ("fast", "slow")}
    f["compiled"] = {x: r.get(x) for x in ("n", "drives", "days", "status", "ciSuppressed")}
    return f


def margin(s, floors):
    return {k: (None if s.get(k) is None else s[k] - floors[k]) for k in floors} if s else None


def inside(point, ci):
    return None if point is None or not ci else bool(ci[0] <= point <= ci[1])


def build_report(h, a, unexpected=None):
    """M913: the pure part of main() (unit-tested): before/after tables of the previous payload `h` and the current payload `a`; `unexpected` = the lost paths of the leaf-guard report (or None)."""
    sup = (a.get("regenDisplayV2Compiled") or {}).get("support") or {}
    floors = {"n": sup.get("minStrictIntervals", FLOORS["n"]), "drives": sup.get("minDrives", FLOORS["drives"]), "days": sup.get("minDays", FLOORS["days"])}
    H, A = rows_of(h["regenDisplayV2Compiled"]["cohorts"]), rows_of(a["regenDisplayV2Compiled"]["cohorts"])
    regen = []
    for k in sorted(set(H) | set(A)):
        hr, ar = H.get(k), A.get(k)
        hs, as_ = strat(hr), strat(ar)
        ch = (hr or {}).get("status") != (ar or {}).get("status") or any(
            (hs or {}).get(s, {}).get("ciSuppressed") != (as_ or {}).get(s, {}).get("ciSuppressed") or (hs or {}).get(s, {}).get("status") != (as_ or {}).get(s, {}).get("status")
            for s in ("fast", "slow", "compiled"))
        if not ch:
            continue
        regen.append({"cell": k, "head": hs, "now": as_,
                      "fastFloorMargins": margin((as_ or {}).get("fast"), floors), "fastMeetsFloors": bool((as_ or {}).get("fast") and all(((as_["fast"].get(x) or 0) >= floors[x]) for x in floors)),
                      "headPoint": {"eff": (hr or {}).get("eff"), "ci95": (hr or {}).get("ci95")}, "nowPoint": {"eff": (ar or {}).get("eff"), "ci95": (ar or {}).get("ci95")},
                      "newPointInsideHeadInterval": inside((ar or {}).get("eff"), (hr or {}).get("ci95"))})
    held_h = {c["key"]: c for c in h["regenDisplayV2Compiled"].get("heldCells", [])}
    held_a = {c["key"]: c for c in a["regenDisplayV2Compiled"].get("heldCells", [])}
    bh, ba = ((h.get("bmsPowerMapComposite") or {}).get("input") or {}).get("cells") or {}, ((a.get("bmsPowerMapComposite") or {}).get("input") or {}).get("cells") or {}
    bms = [{"cell": k, "headReason": (bh.get(k) or {}).get("reason"), "nowReason": (ba.get(k) or {}).get("reason")} for k in sorted(set(bh) | set(ba))
           if (bh.get(k) or {}).get("reason") != (ba.get(k) or {}).get("reason")]
    rep = {"milestone": "M908", "floors": floors,
           "regenRows": regen, "nRegenRowsChanged": len(regen),
           "heldCells": {"head": sorted(held_h), "now": sorted(held_a), "left": sorted(set(held_h) - set(held_a)), "entered": sorted(set(held_a) - set(held_h))},
           "bmsCells": bms, "nBmsCellsChanged": len(bms)}
    if unexpected is not None:
        sing = []
        for p in unexpected:
            if "/decimationBracket" in p or p.startswith(("bmsPowerMapComposite", "regenDisplayV2Compiled")):
                continue
            parts = p.split("/")
            k = len(parts)
            while k > 0 and get(a, "/".join(parts[:k])) is None:
                k -= 1
            anc = "/".join(parts[:k])
            sing.append({"path": p, "head": get(h, p), "presentAncestor": anc, "headAncestor": get(h, anc), "nowAncestor": get(a, anc) if k else None})
        rep["singles"] = sing
    return rep


def main():
    os.chdir(ROOT)
    h = head()
    a = json.load(open("summary_arrays.json", encoding="utf-8-sig"))
    lg = os.path.join("analyses", "leaf_guard_report.json")
    rep = build_report(h, a, json.load(open(lg, encoding="utf-8")).get("unexpected", []) if os.path.exists(lg) else None)
    regen, bms = rep["regenRows"], rep["bmsCells"]
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rep, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({"regenRowsChanged": len(regen), "heldLeft": rep["heldCells"]["left"], "heldEntered": rep["heldCells"]["entered"], "bmsCellsChanged": len(bms), "singles": len(rep.get("singles", []))}))


if __name__ == "__main__":
    main()
