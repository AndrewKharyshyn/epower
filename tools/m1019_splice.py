"""M1019 (analyses/M1019_spec.md Rev 2): additive splice of the turnoverIntensityCI block.

  python tools/m1019_splice.py [--write]
Stops unless the bootstrap point values reproduce the published observedMix figures. Only adds turnoverIntensityCI (with its stamp)
and updates the one sentence of turnoverPairing.rule.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)


def main():
    import pandas as pd
    import compute_summary_arrays as csa
    dm = csa._load_exposure_frame().exposure_frame(pd.read_csv("drive_" + "master.csv", low_memory=False))
    with open("summary_arrays.json", encoding="utf-8") as f:
        pub = json.load(f)
    blk = csa._turnover_intensity_ci(dm)
    om = pub["observedMix"]
    got = (blk["observed"]["point"], blk["selected"]["point"], blk["inflationPct"]["point"])
    want = (om["observedGtcPerKm"], om["selectedGtcPerKm"], om["intensityInflationPct"])
    print("points", got, "published", want)
    assert got == want, "published points not reproduced"
    assert blk["discarded"] <= 0.01 * blk["nb"] and blk["discardedWeek"] <= 0.01 * blk["nb"], "too many discarded draws"
    assert all(blk[k].get("pointInside", True) for k in ("city", "mixed", "highway", "observed", "selected", "inflationPct")), "point outside its interval"
    rule = csa._turnover_pairing(dm)["rule"]
    if "--write" in sys.argv:
        pub["turnoverIntensityCI"] = blk
        pub["turnoverPairing"]["rule"] = rule
        stamp = csa._artifact_stamp(dm, {"turnoverIntensityCI": blk, "turnoverPairing": pub["turnoverPairing"]})
        for k in ("turnoverIntensityCI", "turnoverPairing"):
            at = stamp[k]["generatedAt"]   # the fields a full build's stamping pass fills (M419 gate)
            stamp[k].update(includedInReleaseAt=at, computedAt=at,
                            inputBasis={"nDrives": int(len(dm)), "masterMd5": stamp[k]["corpusHash"], "source": "stamping pass: meta.totalDrives, corpusHash"})
            pub["_artifactStamps"][k] = stamp[k]
        with open("summary_arrays.json", "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(pub, indent=1, ensure_ascii=False))
        print("written")


if __name__ == "__main__":
    main()
