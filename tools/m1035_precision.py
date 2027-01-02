#!/usr/bin/env python3
"""M1035 (analyses/M1035_spec.md): how far net battery energy moves under a 0.2 A current offset and under the other current channel.

python tools/m1035_precision.py            # writes analyses/M1035_result.json
python tools/m1035_precision.py --splice   # also splices the additive payload block precisionBudget (+ stamp)"""
import copy, datetime, hashlib, json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import compute_drive_summary_v6 as V6
import sample_bounds as SB

OFFSET_A = 0.2
HIGH = "[BMS] HV Battery Current (High)"
OUT = os.path.join(ROOT, "analyses", "M1035_result.json")
ARR = os.path.join(ROOT, "summary_arrays.json")
GATE_KWH = 0.001


def integrate(cur, volt):
    """cur: (t, v) charge-positive current; volt: (t, V). Returns net kWh (discharge positive), gross kWh and volt-hours (kV h) of the integrated steps."""
    e = V6._asof(cur.copy(), volt, "V", V6.V_ALIGN_TOL).dropna(subset=["V"])
    if len(e) < 2:
        return None
    p = (-e["v"] * e["V"] / 1000.0).to_numpy(float)
    dt = e["t"].diff().dt.total_seconds().clip(lower=0, upper=V6.DT_CAP_S).fillna(0).to_numpy(float) / 3600.0
    p0 = np.nan_to_num(np.concatenate([[np.nan], p[:-1]]), nan=0.0)
    net = float(np.sum(dt * (p0 + p) / 2.0))
    cross = (p0 * p) < 0
    absum = np.abs(p0) + np.abs(p)
    gross = float(np.sum(np.where(cross, dt * (p0 ** 2 + p ** 2) / np.where(absum > 0, 2.0 * absum, 1.0), dt * np.abs(p0 + p) / 2.0)))
    return {"net": net, "gross": gross, "kVh": float(np.sum(dt * e["V"].to_numpy(float)) / 1000.0)}


def channels(raw):
    df, t = V6._prep_bytes(raw)
    main, volt = V6._series(df, t, "I"), V6._series(df, t, "V", lo=200, hi=450)
    col = next((c for c in df.columns if str(c).startswith(HIGH)), None)
    high = None if col is None else V6._series(df, t, col)
    if high is not None:
        high = high[~SB.quarantine_mask("I", high["v"].to_numpy())].reset_index(drop=True)
    if main is None or volt is None:
        return None, None
    return integrate(main, volt), (integrate(high, volt) if high is not None and len(high) > 2 else None)


def run():
    from ah_throughput import raw_loader
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    d = dm[dm["net_draw_kwh"].notna()]
    load = raw_loader()
    rows, bad = [], []
    for fn, published in zip(d["file"], d["net_draw_kwh"]):
        raw = load(fn)
        a, b = channels(raw) if raw is not None else (None, None)
        if a is None or abs(round(a["net"], 4) - float(published)) > GATE_KWH:
            bad.append((fn, float(published), None if a is None else round(a["net"], 4)))
            continue
        rows.append((a, b))
    if bad:
        raise SystemExit("STOP: the main channel does not reproduce net_draw_kwh on %d drives, first %s" % (len(bad), bad[:3]))
    both = [(a, b) for a, b in rows if b is not None]
    s = lambda k, i: round(float(sum(r[i][k] for r in both)), 3)
    with open(os.path.join(ROOT, "drive_master.csv"), "rb") as fh:
        md5 = hashlib.md5(fh.read()).hexdigest()
    return {"spec": "analyses/M1035_spec.md", "nDrives": len(rows), "netKwh": round(float(sum(a["net"] for a, _ in rows)), 3),
            "offsetA": OFFSET_A, "offsetShiftKwh": round(float(OFFSET_A * sum(a["kVh"] for a, _ in rows)), 3),
            "channel": {"nDrives": len(both), "withoutHighChannel": len(rows) - len(both), "netMainKwh": s("net", 0), "netHighKwh": s("net", 1),
                        "netDifferenceKwh": round(s("net", 1) - s("net", 0), 3), "grossMainKwh": s("gross", 0), "grossHighKwh": s("gross", 1),
                        "grossDifferencePct": round(100.0 * (s("gross", 1) - s("gross", 0)) / s("gross", 0), 3)},
            "provenance": {"masterMd5": md5}}


def splice(res):
    with open(ARR, encoding="utf-8") as fh:
        A = json.load(fh)
    old = copy.deepcopy(A)
    A["precisionBudget"] = {k: v for k, v in res.items() if k not in ("spec", "provenance")}
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    st = copy.deepcopy(A["_artifactStamps"]["engineStartRate"])
    st.update(corpusHash=res["provenance"]["masterMd5"], generatedAt=now, computedAt=now, includedInReleaseAt=now, computationStatus="computed",
              computationStatusNote="M1035: computed by tools/m1035_precision.py (analyses/M1035_spec.md)")
    A["_artifactStamps"]["precisionBudget"] = st
    changed = [k for k in A if k != "_artifactStamps" and json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert set(changed) <= {"precisionBudget"}, changed
    with open(ARR, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(A, fh, ensure_ascii=False, indent=1)
    print("spliced", changed)


def main(argv):
    res = run()
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    print(json.dumps(res))
    if "--splice" in argv:
        splice(res)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
