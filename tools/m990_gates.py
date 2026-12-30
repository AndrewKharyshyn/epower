"""M990 gates G2 / G3 (spec analyses/M990_spec.md): published payload (origin/main) against the rebuilt one. Writes analyses/M990_gates.json."""
import collections, json, subprocess, sys

sys.path.insert(0, "tools")
import mass_sensitivity as MS
from m990_rebuild import diff

old = json.loads(subprocess.check_output(["git", "show", "origin/main:summary_arrays.json"]))
new = json.load(open("summary_arrays.json", encoding="utf-8"))
paths = [p for p in diff(old, new) if p[0] != "_artifactStamps" and not any(k in str(p[-1]) for k in ("generatedAt", "computedAt", "Sha256", "sha256"))]
by_key = collections.Counter(str(p[0]) for p in paths)
SUPPORT = ("n", "nPlateau", "nZeroCharge", "drives", "days", "status", "seconds", "chargeKwh")
support = ["/".join(map(str, p)) for p in paths if str(p[-1]) in SUPPORT and "descentBudget" not in p]
verdicts = ["/".join(map(str, p)) for p in paths if any(s in str(p[-1]).lower() for s in ("verdict", "pass", "failed", "status", "sign", "convention", "flag", "decision"))]


def get(o, p):
    for k in p:
        o = o[k]
    return o


rows = MS.compare_cells(old.get("regenDisplayV2"), new.get("regenDisplayV2"))
sm = MS.summarise_cells(rows)
out_ci = [{"path": r["path"], "before": r["pub"], "after": r["new"]} for r in rows if not r["inCi"]]
over3 = [{"path": r["path"], "before": r["pub"], "after": r["new"]} for r in rows if abs(r["relChange"]) > 0.03]
rec = {"milestone": "M990", "changedLeavesByKey": dict(by_key.most_common()), "supportChanges": support[:60], "supportChangeCount": len(support), "verdictLikeChanges": verdicts[:60],
       "regenDisplay": sm, "regenCellsOutsidePreviousInterval": out_ci, "regenCellsOver3pct": over3}
json.dump(rec, open("analyses/M990_gates.json", "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
for k in ("changedLeavesByKey", "supportChangeCount", "regenDisplay"):
    print(k, rec[k])
print("support", support[:12])
print("verdict", [(v, get(old, p), get(new, p)) for v, p in [(x, [int(s) if s.isdigit() else s for s in x.split("/")]) for x in verdicts[:12]] if True][:12])
print("outsideCI", len(out_ci), out_ci[:6])
print("over3", len(over3), over3[:6])
