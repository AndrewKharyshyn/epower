"""M896 (wave 2 of the family-7 bracket audits): prepare the blind-audit sandbox inputs and run the R8 control.
(1) eligible_trips.csv = the iteration of the released fuel_analytics2.main() loop: master rows in master order (multiplicity kept), kept when the
    key (digits form) is a non-reset trip of the carried `fuelAnalytics` block AND resolves to a raw file name; cohort = seasonal master `thermal_regime`
    by the key (last duplicate wins, missing -> "unknown"). Scripted, never read from `fuelWarmup.tripRows`.
(2) R8 control: the released source (capture seam of tools/fuel_warmup_decimation.py) is run natively at the current master MD5; the captured
    `fuelWarmup` must equal the stored block without its `decimationBracket` leaf, else STOP (nothing is written).
Usage (repo root): python tools/m896_prepare.py SANDBOX_DIR"""
import json, os, sys, hashlib
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd
import fuel_analytics as fa
import fuel_warmup_decimation as FWD


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def eligible():
    dm = pd.read_csv("drive_master.csv")
    sm = pd.read_csv("seasonal_drive_master.csv")[["file", "thermal_regime"]]
    cohort = dict(zip(sm.file.map(fa.key_digits), sm.thermal_regime))
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    ok_ids = {t["id"] for t in A["fuelAnalytics"]["trips"] if not t["reset"]}
    names = {fa.key_digits(n): n for n in os.listdir("raw") if fa.key_digits(n)}
    rows = []
    for _, m in dm.iterrows():
        k = fa.key_digits(m["file"])
        if k not in ok_ids or k not in names:
            continue
        rows.append({"id": k, "rawFile": names[k], "day": k[:4] + "-" + k[4:6] + "-" + k[6:8], "cohort": cohort.get(k, "unknown")})
    return pd.DataFrame(rows), A


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    df, A = eligible()
    stored = {k: v for k, v in A["fuelWarmup"].items() if k != "decimationBracket"}
    w, src_sha, _ = FWD._run_main(None)
    same = json.dumps(w, sort_keys=True) == json.dumps(json.loads(json.dumps(stored)), sort_keys=True)
    ids_stored = [r["id"] for r in A["fuelWarmup"]["tripRows"]]
    info = {"masterMd5": md5("drive_master.csv"), "nEligible": int(len(df)), "nUnique": int(df["id"].nunique()), "nativeEqualsStoredBlock": bool(same),
            "eligibleIdsEqualStoredTripRowIds(consistency only)": df["id"].tolist() == ids_stored, "releasedSourceSha256": src_sha}
    print(json.dumps(info, indent=1))
    if not same:
        raise SystemExit("STOP: the released native run does not equal the stored fuelWarmup block")
    df.to_csv(os.path.join(out_dir, "eligible_trips.csv"), index=False, encoding="utf-8")
    json.dump(info, open("analyses/M896_control.json", "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
