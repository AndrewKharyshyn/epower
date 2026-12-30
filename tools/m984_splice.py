"""M984 (analyses/M984_spec.md): splice analyses/M984_refit_948.json into summary_arrays.json -> socHysteresisV2, and nothing else.
The fitted keys come from the refit; the carried side blocks (out-of-time, rolling-origin evaluation, prospective protocol, bootstrap, ladder monitor, decimation bracket, backlog, policies) are kept.
Gates checked here: master MD5 and row count of the refit equal the live ones, control G1 (606-row counts equal the carried block), every adopted fit converged (G2), frozen M495 fit unchanged (G6)."""
import hashlib, json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
COUNTS = ("nDrivesCovered", "nDays", "nStartAtRisk", "nStartEvents", "nStopAtRisk", "nStopEvents")
STALE = ("staleWaiver", "currentCorpusSize", "methodologyCorrectionNote")


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _converged(o):
    if isinstance(o, dict):
        return all(v is True if k == "converged" else _converged(v) for k, v in o.items())
    return all(_converged(v) for v in o) if isinstance(o, list) else True


def main():
    arrays = _load("summary_arrays.json")
    old = arrays["socHysteresisV2"]
    new, c1 = _load("analyses/M984_refit_948.json"), _load("analyses/M984_refit_606.json")
    with open("drive_master.csv", "rb") as fh:
        raw = fh.read()
    assert new["provenance"]["masterMd5"] == hashlib.md5(raw).hexdigest() and new["provenance"]["nFirstRows"] == len(raw.splitlines()) - 1
    assert old["corpusSizeAtRecompute"] == 606, "expected the carried 606-drive block"
    assert [c1["block"][k] for k in COUNTS] == [old[k] for k in COUNTS], "G1"
    b = new["block"]
    assert _converged(b), "G2"
    with open("analyses/M495_frozen_fit.json", "rb") as fh:
        assert hashlib.sha256(fh.read()).hexdigest() == old["prospectiveProtocol"]["frozenFitSha256"], "G6"
    out = {k: v for k, v in old.items() if k not in STALE}
    out.update(b)
    out["medianProfilePredictions"] = b["partialDependence"]
    out["sensitivity"] = dict(b["sensitivity"], rollingOrigin=new["rollingOrigin"])
    out.update(recomputeMode="fresh", corpusSizeAtRecompute=len(raw.splitlines()) - 1, frozenBasis=False, recomputeBlockedReason=None)
    rec = dict(old["detectorReconciliation"])
    trig = arrays["startEventChain"]["attritionFunnel"]["nTrig"]
    rec.update(modelNStartEvents=b["nStartEvents"], modelNStopEvents=b["nStopEvents"], startEventChainNTrig=trig,
               startVsTrigDivergence=trig - b["nStartEvents"], startVsTrigDivergencePct=round(100.0 * (trig - b["nStartEvents"]) / trig, 1))
    out["detectorReconciliation"] = rec
    arrays["socHysteresisV2"] = out
    before = _load("summary_arrays.json")
    assert [k for k in arrays if arrays[k] != before[k]] == ["socHysteresisV2"]
    with open("summary_arrays.json", "w", encoding="utf-8", newline="\n") as fh:      # the payload's own serialisation (as tools/m320_ladder.py apply)
        fh.write(json.dumps(arrays, ensure_ascii=False, indent=1))
    print("spliced socHysteresisV2 on", out["corpusSizeAtRecompute"], "drives; keys", sorted(set(out) ^ set(old)))


if __name__ == "__main__":
    main()
