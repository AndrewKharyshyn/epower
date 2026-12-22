"""Count the audit v3 triage ledger (analyses/audit_v3_triage/ledger_all.tsv) by class and verification flag. Read-only."""
import csv, json, os, sys, collections
root = sys.argv[1]
rows = list(csv.DictReader(open(os.path.join(root, "analyses/audit_v3_triage/ledger_all.tsv"), encoding="utf-8"), delimiter="\t"))
out = {"nRows": len(rows), "byClass": dict(collections.Counter(r["class"] for r in rows)), "byVer": dict(collections.Counter(r["ver"] for r in rows)),
       "fixNowNotVerified": sum(1 for r in rows if r["class"] == "FIX-NOW" and r["ver"] != "V")}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger_summary.json"), "w", encoding="utf-8"), indent=1)
print(json.dumps(out))
