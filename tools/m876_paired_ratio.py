#!/usr/bin/env python3
"""M876 (analyses/M876_spec.md Rev 2, R2): the paired log(R_rule / R_former500) of the M497 start ratio on SHARED day-bootstrap draws (seed 42, 4000 draws, the M497 scheme: day clusters, frozen eligible bins per gate),
with its percentile interval. Reuses tools/m497_start_ratio.py unchanged (per_drive_counts, eligible, mh); the former gate is run through the named sensitivity constant (compute_summary_arrays.SOCHYST_FORMER_RPM).
Consistency checks (STOP on a miss): the unpaired R and day interval of each gate equal the stored values (former500.startRatioClustered and startRatioClustered).
Usage: python tools/m876_paired_ratio.py [--out analyses/M876_paired_ratio.json]"""
import datetime, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import m497_start_ratio as M
import compute_summary_arrays as C


def counts(dm, gate):
    orig = C._soc_hysteresis_transitions
    if gate is not None:
        C._soc_hysteresis_transitions = lambda fr, g=None, _o=orig, _g=gate: _o(fr, _g)
    try:
        rows, n_cov = M.per_drive_counts(dm)
    finally:
        C._soc_hysteresis_transitions = orig
    dates = pd.to_datetime(pd.Series([r[1] for r in rows])).dt.strftime("%Y-%m-%d").values
    cnt = np.stack([r[2] for r in rows])
    days = sorted(set(dates))
    cd = np.stack([cnt[dates == d].sum(axis=0) for d in days])
    return days, cd, cnt.sum(axis=0), n_cov


def main():
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "analyses/M876_paired_ratio.json"
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    d4, cd4, p4, n4 = counts(dm, None)
    d5, cd5, p5, n5 = counts(dm, C.SOCHYST_FORMER_RPM)
    assert d4 == d5 and n4 == n5, "the two gates must cover the same drives and days"
    ok4, ok5 = M.eligible(p4), M.eligible(p5)
    R4, R5 = M.mh(p4, ok4), M.mh(p5, ok5)
    rng = np.random.default_rng(M.SEED)
    G = cd4.shape[0]
    r4, r5 = np.empty(M.B), np.empty(M.B)
    for b in range(M.B):
        idx = rng.integers(0, G, G)
        r4[b] = M.mh(cd4[idx].sum(axis=0), ok4)
        r5[b] = M.mh(cd5[idx].sum(axis=0), ok5)
    lr = np.log(r4 / r5)
    lo4, hi4 = M.order_ci(r4); lo5, hi5 = M.order_ci(r5)
    new = A["socHysteresis"]["startRatioClustered"]; old = A["socHysteresis"]["former500"]["startRatioClustered"]
    chk = {"ruleR": [round(R4, 2), new["R"]], "formerR": [round(R5, 2), old["R"]], "ruleDayInterval": [[round(float(lo4), 2), round(float(hi4), 2)], [new["dayBootstrap"]["lo"], new["dayBootstrap"]["hi"]]],
           "formerDayInterval": [[round(float(lo5), 2), round(float(hi5), 2)], [old["dayBootstrap"]["lo"], old["dayBootstrap"]["hi"]]]}
    ok = (chk["ruleR"][0] == chk["ruleR"][1] and chk["formerR"][0] == chk["formerR"][1] and chk["ruleDayInterval"][0] == chk["ruleDayInterval"][1] and chk["formerDayInterval"][0] == chk["formerDayInterval"][1])
    res = {"milestone": "M876", "specSha256": hashlib.sha256(open("analyses/M876_spec.md", "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(), "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(), "seed": M.SEED, "B": M.B,
           "nDays": len(d4), "nDrivesCovered": n4, "consistencyWithStored": chk, "consistent": bool(ok),
           "pairedLogRatio": {"point": float(np.log(R4 / R5)), "ratioOfRatios": float(R4 / R5), "ci95Log": [float(np.percentile(lr, 2.5)), float(np.percentile(lr, 97.5))], "ci95Ratio": [float(np.exp(np.percentile(lr, 2.5))), float(np.exp(np.percentile(lr, 97.5)))],
                              "nDraws": int(len(lr)), "scheme": "shared day-cluster draws, the M497 percentile scheme; log(R_rule / R_former500)"},
           "note": "descriptive; the move of the engine-on gate is a change of definition, never a correction"}
    json.dump(res, open(out, "w", encoding="utf-8", newline="\n"), indent=1)
    print(json.dumps({"consistent": ok, "pairedLogRatio": res["pairedLogRatio"]}, default=float))
    if not ok:
        print("STOP: unpaired values differ from the stored ones", json.dumps(chk))
        sys.exit(2)


if __name__ == "__main__":
    main()
