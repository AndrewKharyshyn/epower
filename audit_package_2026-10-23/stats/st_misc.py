"""ST stream: small checks -> st_misc_results.json (collinearity literal, interval-leaf count, status tokens, sentence presence)."""
import json, os, re, sys
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import st_common as C
W = C.WORK
S = json.load(open(os.path.join(W, "summary_arrays.json"), encoding="utf-8"))
n = [0]
def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if re.match(r"ci9[05]", k) and isinstance(v, list) and len(v) == 2:
                n[0] += 1
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)
walk(S)
s = json.dumps(S).lower()
dm = pd.read_csv(os.path.join(W, "drive_master.csv"), low_memory=False)
c = dm[~C.flag(dm.ens_outlier_v2)].dropna(subset=["cell_spread_loaded_p95_mv", "T_pack_mean_avg", "peak_I_discharge"])
jsx = open(os.path.join(W, "xtrail_summary.jsx"), encoding="utf-8").read()
html = open(os.path.join(W, "xtrail_dashboard.html"), encoding="utf-8", errors="ignore").read()
ph = "the data cannot yet distinguish"
out = {"intervalLeaves": n[0], "tokenCounts": {k: s.count(k) for k in ("exploratory", "preregistered", "confirmatory", "genuine null result")},
       "corrTpackIpeak": round(float(c.T_pack_mean_avg.corr(c.peak_I_discharge)), 3), "nRows": int(len(c)),
       "jsxLiteral063Present": "corr(T_pack, I_peak)=0.63" in jsx, "sentenceInJsx": ph in jsx, "sentenceInHtml": ph in html,
       "ledgerM119Status": [r["validationStatus"] for r in S["evidenceLedger"]["rows"] if r["topic"].startswith("M119")]}
json.dump(out, open(os.path.join(HERE, "st_misc_results.json"), "w", encoding="utf-8"), indent=1)
print(out)
