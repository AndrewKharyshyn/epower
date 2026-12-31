#!/usr/bin/env python3
"""M980 (analyses/M980_spec.md Rev 1, item 4b): pack charge that arrived while the engine speed was unknown -> energyPath.rpmUnknown (one additive leaf).
The master columns count a sample without rpm as engine-off (compute_drive_summary_v6.py, engine-state split); they keep that rule. This leaf states the size of that part, calculated from raw with the
master's own frame, integration rule and tolerances. Self-check: the same pass must give the master's charge_eng_off_kwh and charge_pure_regen_kwh for every drive, otherwise it stops.
Usage: python tools/rpm_unknown_charge.py --check|--splice"""
import datetime, hashlib, json, os, sys
from concurrent.futures import ProcessPoolExecutor
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import numpy as np
import pandas as pd
from engine_on_rule import engine_on
ARR = os.path.join(ROOT, "summary_arrays.json")
NEED = ["gross_discharge_kwh", "gross_charge_kwh", "charge_eng_only_kwh", "charge_dual_kwh", "charge_pure_regen_kwh", "charge_lowtq_engoff_kwh"]      # the population of energyPath
NOTE = "calculated from the logged current, voltage and rpm timing; a sample without an rpm reading in the alignment window is counted as engine-off in the bar"


def _rule_frame(dm):
    """M999 (M951 S2): gross energy on the active throughput integration rule (tools/exposure_frame.py, loaded by path); under r0 the same object."""
    import importlib.util, os
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(here, "exposure_frame.py") if os.path.basename(here) == "tools" else os.path.join(here, "tools", "exposure_frame.py")
    spec = importlib.util.spec_from_file_location("exposure_frame", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.TF.throughput_frame(dm)


def split_unknown(chg, rpm, braking):
    """charge (kWh per step), aligned rpm (NaN = no reading), braking flag -> engine-off charge by the master rule and the part of it without rpm"""
    miss = np.isnan(rpm)
    off = ~engine_on(rpm)
    return {"off": float(chg[off].sum()), "offBraking": float(chg[off & braking].sum()), "unknown": float(chg[miss].sum()), "unknownBraking": float(chg[miss & braking].sum())}


def one(f):
    import ah_throughput as AH
    import compute_drive_summary_v6 as D
    import throughput_rule as TR
    b = AH.raw_loader()(f)
    if b is None:
        raise LookupError("no raw file for " + f)
    df, t = D._prep_bytes(b)
    I, V = D._series(df, t, "I"), D._series(df, t, "V", lo=200, hi=450)
    e = D._asof(I.copy(), V, "V", D.V_ALIGN_TOL).dropna(subset=["V"])
    e = D._asof(e, D._series(df, t, "eng_rpm", lo=0), "eng_rpm", D.ENG_ALIGN_TOL)
    dt = e["t"].diff().dt.total_seconds().fillna(0).clip(0, D.DT_CAP_S).to_numpy()
    _, chg = TR.split(dt / 3600, (-e["v"] * e["V"] / 1000).to_numpy(), TR.rule_from_env())
    tq = D._series(df, t, "target_torque")
    brk = (D._asof(e.copy(), tq, "tq", "1500ms")["tq"].fillna(0) < -15).to_numpy()
    return dict(split_unknown(chg, e["eng_rpm"].to_numpy(float), brk), file=f)


def compute():
    path = os.path.join(ROOT, "drive_master.csv")
    dm = pd.read_csv(path, low_memory=False, encoding="utf-8")
    dm = _rule_frame(dm)
    d = dm.dropna(subset=NEED)
    d = d[~d["ens_outlier_v2"].astype(str).str.lower().isin(["true", "1", "1.0"])]
    with ProcessPoolExecutor(int(os.environ.get("XT_WORKERS", "4"))) as ex:
        r = pd.DataFrame(list(ex.map(one, d["file"], chunksize=8)))
    bad = [f for f, a, b, x, y in zip(d["file"], r["off"], r["offBraking"], d["charge_eng_off_kwh"], d["charge_pure_regen_kwh"]) if abs(a - x) > 1e-4 or abs(max(b, 0) - y) > 1e-4]
    if bad:
        sys.exit("STOP: engine-off charge does not reproduce the master for %d drives: %s" % (len(bad), bad[:5]))
    u = r[r["unknown"] > 0]
    tot, gross = float(r["unknown"].sum()), float(d["gross_charge_kwh"].sum())
    days = d.set_index("file")["date"].astype(str)
    leaf = {"kwh": round(tot, 3), "pct": round(tot / gross * 100, 3), "nDrives": int(len(u)), "nDays": int(days[u["file"]].nunique()), "inResidualKwh": round(tot - float(r["unknownBraking"].sum()), 3),
            "inBrakingKwh": round(float(r["unknownBraking"].sum()), 3), "nDrivesChecked": int(len(r)), "note": NOTE}
    with open(path, "rb") as f:
        return leaf, hashlib.md5(f.read()).hexdigest(), round(gross, 2)


def main():
    if not {"--check", "--splice"} & set(sys.argv):
        sys.exit("usage: python tools/rpm_unknown_charge.py --check|--splice")
    leaf, md5, gross = compute()
    with open(ARR, encoding="utf-8") as f:
        text = f.read()
    A = json.loads(text)
    if A["energyPath"]["n"] != leaf["nDrivesChecked"] or A["energyPath"]["chargeKwh"] != gross:
        sys.exit("STOP: energyPath was built on another population")
    print(json.dumps({"rpmUnknown": leaf, "masterMd5": md5, "equalsPayload": A["energyPath"].get("rpmUnknown") == leaf}, ensure_ascii=False))
    if "--splice" in sys.argv and A["energyPath"].get("rpmUnknown") != leaf:
        A["energyPath"]["rpmUnknown"] = leaf
        st = A["_artifactStamps"].get("energyPath")
        if st:
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            st.update(corpusHash=md5, generatedAt=now, computedAt=now, includedInReleaseAt=now, computationStatusNote="M980: additive energyPath.rpmUnknown written by tools/rpm_unknown_charge.py; the other leaves are unchanged")
        with open(ARR, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
        print("wrote energyPath.rpmUnknown")


if __name__ == "__main__":
    main()
