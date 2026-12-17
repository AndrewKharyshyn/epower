#!/usr/bin/env python3
"""M916 (analyses/M916_spec.md section 4 / 5): comparison of the recomputed M880 decimation bracket (878-drive basis) with the carried 796-drive leaf.
Reads the old leaf (json of socCeilingView.decimationBracket) and the new run result (analyses/M880_soc_ceiling_bracket.json, the tool's `run` output).
Writes analyses/M916_comparison.json. Reports only; nothing is tuned. The leaf shape is the tool's and is not changed (flags live in this file only).
Usage: python tools/m916_compare.py <old_leaf.json> <new_run_result.json>"""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
FLAG_CONTRAST, ESC_PP = 0.005, 0.05


def load(p):
    return json.load(open(p, encoding="utf-8"))


def main():
    old, new = load(sys.argv[1]), load(sys.argv[2])
    out = {"milestone": "M916", "spec": "analyses/M916_spec.md", "oldBasis": old.get("basis"), "newBasis": {"masterMd5": new["masterMd5"], "specSha256": new["specSha256"], "m847SpecSha256": new.get("m847SpecSha256"), "nativeLeafSha256": new.get("nativeLeafSha256")},
           "gatesNew": {k: (v.get("passed") if isinstance(v, dict) else v) for k, v in new["gates"].items() if k not in ("additive", "cadenceRegimeSha256")},
           "population": {"old": old.get("population"), "new": new.get("population")}, "strata": {}}
    esc_old = {json.dumps(e, sort_keys=True) for e in old.get("escalate", [])}
    esc_new = [e for e in new.get("escalate", [])]
    out["escalate"] = {"nOld": len(old.get("escalate", [])), "nNew": len(esc_new), "newNotInOld": [e for e in esc_new if json.dumps(e, sort_keys=True) not in esc_old], "goneFromOld": [e for e in old.get("escalate", []) if json.dumps(e, sort_keys=True) not in {json.dumps(x, sort_keys=True) for x in esc_new}]}
    sens = []
    for s in ("fast", "slow"):
        O, N = old["strata"][s]["leaves"], new["strata"][s]["leaves"]
        rows, turned_on, turned_off, only_new, only_old = [], [], [], [], []
        for k in sorted(set(O) | set(N)):
            o, n = O.get(k), N.get(k)
            if o is None:
                only_new.append(k); continue
            if n is None:
                only_old.append(k); continue
            ob, nb = o.get("b"), n.get("b")
            if o.get("flag") is False and n.get("flag") is True:
                turned_on.append(k)
            if o.get("flag") is True and n.get("flag") is False:
                turned_off.append(k)
            rows.append({"leaf": k, "kind": n.get("kind"), "nativeOld": o.get("native"), "nativeNew": n.get("native"), "bOld": ob, "bNew": nb, "flagOld": o.get("flag"), "flagNew": n.get("flag"), "notReachedOld": o.get("notReached", False), "notReachedNew": n.get("notReached", False)})
            # verdict-word style flags (spec 4): (i) contrast point reached by the bracket, (ii) supported-cell ppAtMaxShare change > 0.05 newly
            if n.get("kind") == "contrast" and ob is not None and nb is not None and isinstance(o.get("native"), (int, float)) and isinstance(n.get("native"), (int, float)):
                if abs(o["native"]) > ob and not (abs(n["native"]) > nb):
                    sens.append({"stratum": s, "leaf": k, "reason": "contrast point |native| > b in the 796 leaf, not in the 878 leaf", "native": n["native"], "b": nb, "flag": "verdict word resolution-sensitive"})
        out["strata"][s] = {"nLeavesCompared": len(rows), "flagTurnedOn": turned_on, "flagTurnedOff": turned_off, "leavesOnlyNew": only_new, "leavesOnlyOld": only_old,
                            "nFlaggedOld": len(old["strata"][s].get("flagged", [])), "nFlaggedNew": len(new["strata"][s].get("flagged", [])),
                            "statusFlipsOld": sorted(old["strata"][s].get("statusFlips", {})), "statusFlipsNew": sorted(new["strata"][s].get("statusFlips", {})),
                            "diagnosticsOld": old["strata"][s].get("diagnostics"), "diagnosticsNew": new["strata"][s].get("diagnostics"),
                            "maxBNew": max([r["bNew"] for r in rows if r["bNew"] is not None] or [None]), "maxBOld": max([r["bOld"] for r in rows if r["bOld"] is not None] or [None]), "rows": rows}
    ppx = []
    for s in ("fast", "slow"):
        for k, c in new["strata"][s]["leaves"].items():
            if "ppAtMaxShare" in k and c.get("kind") == "ratio" and c.get("b") is not None and not c.get("notReached"):
                chg = max([abs(v - c["native"]) for v in c["perVariant"].values() if isinstance(v, (int, float))] or [0])
                co = old["strata"][s]["leaves"].get(k)
                chg_old = max([abs(v - co["native"]) for v in co["perVariant"].values() if isinstance(v, (int, float))] or [0]) if co else None
                if chg > ESC_PP and not (chg_old is not None and chg_old > ESC_PP):
                    ppx.append({"stratum": s, "leaf": k, "maxAbsChange": round(chg, 6), "oldMaxAbsChange": None if chg_old is None else round(chg_old, 6)})
    out["resolutionSensitiveContrasts"] = sens
    out["ppAtMaxShareNewlyAbove0p05"] = ppx
    out["counts"] = {"escalateNewNotInOld": len(out["escalate"]["newNotInOld"]), "flagTurnedOn": sum(len(out["strata"][s]["flagTurnedOn"]) for s in out["strata"]), "flagTurnedOff": sum(len(out["strata"][s]["flagTurnedOff"]) for s in out["strata"]),
                     "resolutionSensitiveContrasts": len(sens), "ppAtMaxShareNewlyAbove0p05": len(ppx)}
    json.dump(out, open(sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "analyses", "M916_comparison.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, default=float)
    print(json.dumps({"gatesNew": out["gatesNew"], "counts": out["counts"], "escalate": {k: (v if k.startswith("n") else len(v)) for k, v in out["escalate"].items()}, "population": out["population"],
                      "strata": {s: {k: (v if not isinstance(v, (list, dict)) or k in ("flagTurnedOn", "flagTurnedOff") else len(v)) for k, v in out["strata"][s].items() if k != "rows"} for s in out["strata"]}}, indent=1, default=float))


if __name__ == "__main__":
    main()
