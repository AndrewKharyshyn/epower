#!/usr/bin/env python3
"""M758 (spec analyses/M758_spec.md Rev 2): additive CARRIED payload block `heatSoakGapSensitivity` (display of the registered M756 rerun of the M751 heat-soak gap sensitivity).

Reads ONLY the registered result analyses/M756_rerun/M751_heatsoak_gap_sensitivity.json, pinned by sha256 (a mismatch or a missing file writes nothing and exits 3).
Every number is copied from a registered field (tolerance 0); every string is written here except the registered overall wording (copied, spec 7.5/R2) and the registered verdict words.
Single displayed basis (spec 7.1): the M756 rerun on the M755 ambient basis. Sets shown: B and C, C first; C1 is left out (spec 7.3).
M837 D2 (analyses/M837_spec.md Rev 2): the block is recomputed once on the 796-drive master ce842f32 (gap table analyses/M837_cloud_gaps_796.csv; result analyses/M837_rerun/); it is NOT re-run at every ingestion (the next ingestion marks it carried at the 796 basis). It never fails a gate on a stale basis.
R1 (spec 7.6): the displayed set-A 6-12 h median must equal the live heatSoakCarryover 6-12 h median in summary_arrays.json while the live master is the registered one.
Writes only /heatSoakGapSensitivity and its artifact stamp in summary_arrays.json (deep-diff guarded). Idempotent.
Usage: python tools/heatsoak_gap_payload.py [--splice] [--dry-run] [--check]   (no flag = print the block)"""
import copy, hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC_REL = "analyses/M985_rerun/M751_heatsoak_gap_sensitivity.json"      # M909: the M904 rerun repeated on the 878-drive master (DST-aware UTC pair join, gap table analyses/M909_cloud_gaps_878.csv)
SRC_SHA = "0f496389cd349292c1435dce6c38c3013ebea3543a06ba9129d0ccf103895dd0"
SRC_M837_SHA = "2d94286d44a180269602b9a59d3c032d7431a0110a23eda7519140cb54097f2e"   # the M837 record (naive pair join); the carried decimationBracket leaf describes it
STAMP_NOTE = "M758/M837/M904: copied by tools/heatsoak_gap_payload.py from the registered result (M756 rerun at 717 drives; refreshed on 796 drives under analyses/M837_spec.md Rev 2; rerun with the DST-aware pair join under analyses/M904_spec.md Rev 2; refreshed on 878 drives under analyses/M909_spec.md and on 948 drives under analyses/M985_spec.md)"
REGISTERED_MASTER = "9d43013775f03224b12ac0d00da2d116"
N_DRIVES = 948
GAP_TABLE_SHA = "fbc580643fd1cbc1827353f777b5baa08420566572637822a85bd1352f3d278e"
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import cloud_registration as CR  # noqa: E402  (M994)
SRC_REL, SRC_SHA = CR.get("heatsoakSource", SRC_REL), CR.get("heatsoakSourceSha", SRC_SHA)
REGISTERED_MASTER, N_DRIVES = CR.get("masterMd5", REGISTERED_MASTER), CR.get("drives", N_DRIVES)
GAP_TABLE_SHA = CR.get("gapTableSha", GAP_TABLE_SHA)
KEY = "heatSoakGapSensitivity"
MATERIAL_BOUNDARY = "material (boundary result: the shift is below the smallest shift this support resolves; unadjusted for multiple comparisons)"
BOUNDARY = "not distinguishable (interval lower bound at 0.0; boundary case, not evidence of no shift)"
SETS = ("C", "B")           # C first (spec 7.3)


class Stop(Exception):
    pass


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load(root=ROOT, rel=SRC_REL, pin=SRC_SHA):
    p = os.path.join(root, rel)
    if not os.path.exists(p):
        raise Stop("missing registered source %s" % rel)
    if sha256(p) != pin:
        raise Stop("registered source %s differs from its pinned sha256" % rel)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def verdict_word(cell):
    """Registered verdict word; a 'not distinguishable' cell whose interval lower bound is exactly 0.0 with a positive point shift gets the Director boundary wording (spec 7.5)."""
    v = cell["verdict"]
    if v == "material" and cell.get("shiftPp") is not None and cell.get("mdePp") is not None and cell["shiftPp"] < cell["mdePp"]:
        return MATERIAL_BOUNDARY    # M837 Director condition: a material cell below its own MDE carries the qualifier
    if v == "not distinguishable" and cell.get("ci95Pp") and cell["ci95Pp"][0] == 0.0 and cell.get("shiftPp", 0) > 0:
        return BOUNDARY
    return v


def bin_label(lo, hi):
    return "%g h and longer" % lo if hi is None else "%g-%g h" % (lo, hi)


def audit_note(res):
    """M985 (Director ruling analyses/M985_director_ruling.json): audit record and the fragility of the boundary cells, every figure read from a file."""
    if CR.get("heatsoakSource", None):      # M994: recomputed at an ingestion: the M985 audit does not cover these figures
        return ("Recomputed automatically at ingestion under the unchanged rules. The blind reproduction of analyses/M985_heatsoak_audit.json was made on the 948-drive basis "
                "and does not cover the current figures. The shifts are read against the smallest shift the support resolves and no correction for multiple comparisons is applied.")
    a = json.load(open(os.path.join(ROOT, "analyses", "M985_heatsoak_audit.json"), encoding="utf-8"))
    old = json.load(open(os.path.join(ROOT, "analyses", "M909_rerun", "M751_heatsoak_gap_sensitivity.json"), encoding="utf-8"))
    cell = lambda r, key, lo, s: next(x for x in r["E2_retained_fraction_shift"][key] if x["gapLoH"] == lo)[s]
    x = cell(res, "sensitivityInitExcessAbove3C", 12, "B")
    c = cell(old, "primaryArrivalDay", 6, "C")
    seeds = a["cell12to24B_ciLowerBySeed"]
    return ("A blind reproduction (analyses/M985_heatsoak_audit.json) reproduced the pair counts, day counts, shifts and intervals of the 6-12 h and 12-24 h cells. "
            "The 12-24 h stationary-only cell is a boundary result that depends on the bootstrap seed (interval lower bound %s), and with an initial excess above 3 C it reads %s "
            "(shift %.2f pp, interval %.2f to %.2f). The 6-12 h cell without definite unlogged movement read %s on the 878-drive basis (%.2f pp), near the 5 pp threshold. "
            "The shifts are below the smallest shift this support resolves and no correction for multiple comparisons is applied. The tau fit conditions on the outcome (residual excess above 0.5 C)."
            % (", ".join("%.2f at seed %s" % (v, k) for k, v in seeds.items()), x["verdict"], x["shiftPp"], x["ci95Pp"][0], x["ci95Pp"][1], c["verdict"], c["shiftPp"]))


def build(res, pin=SRC_SHA):
    if res.get("masterMd5") != REGISTERED_MASTER or res.get("registeredMasterMd5") != REGISTERED_MASTER:
        raise Stop("the registered result was not computed on the registered master")
    if res.get("m729GapsSha256") != GAP_TABLE_SHA:
        raise Stop("the registered result does not carry the pinned M729 gap table sha256")
    if res["control_V0"]["status"] != "reproduced":
        raise Stop("control V0 is not reproduced in the registered result")
    shifts = res["E2_retained_fraction_shift"]["primaryArrivalDay"]
    comp = res["E1_composition_by_gap_bin"]
    rows = []
    for b in shifts:
        lo, hi = b["gapLoH"], b["gapHiH"]
        key = "%s-%s" % (lo, "" if hi is None else hi)
        c = comp[key]
        row = {"gapLoH": lo, "gapHiH": hi, "label": bin_label(lo, hi), "allPairs": {"nAmb": b["nAmbA"], "med": b["medA"]},
               "pairsInBin": c["n"], "pairsStationaryConsistent": c["S"], "pairsWithMovementOrUnknown": c["n"] - c["S"]}
        for s in SETS:
            cell = b[s]
            out = {"nAmb": cell["nAmb"], "days": cell["days"], "med": cell["med"], "supported": bool(cell["supported"])}
            if cell["supported"]:
                out.update(shiftPp=cell["shiftPp"], ci95Pp=list(cell["ci95Pp"]), mdePp=cell["mdePp"])
            out["verdict"] = verdict_word(cell)
            row[s] = out
        rows.append(row)
    tau = {}
    for s in ("A",) + SETS:
        t = res["E3_tau"][s]
        d = {"nPairsWithAmbient": t["nAmbBeforeFilter"], "nFit": t["nFit"], "tauH": t["tauH"], "tauCI": list(t["tauCI"]),
             "decayRateK": t["decayRateK"], "decayRateKCI": list(t["decayRateKCI"])}
        if s != "A":
            d.update(kShiftVsA=t["kShiftVsA"], kShiftCI95=list(t["kShiftCI95"]), verdictK=t["verdictK"])
        tau[s] = d
    n_pairs = sum(r["pairsInBin"] for r in rows)
    basis = ("recomputed on the corpus of %d drives (master MD5 %s...; all pairs, set A), cloud gap table regenerated on the same corpus (sha256 %s...), ambient read through the shared reader (M755 basis); "
             "recomputed at M837, rerun at M904 with the pair-to-cloud join compared in UTC (DST-aware) and refreshed at M985 on the larger corpus (previously at M909), not at every ingestion" % (N_DRIVES, REGISTERED_MASTER[:8], GAP_TABLE_SHA[:8]))
    block = {
        "basis": basis, "registeredMasterMd5": REGISTERED_MASTER, "corpusDrives": N_DRIVES, "pairsRegistered": res["reconciliation"]["pairs"],
        "sourceFile": SRC_REL, "sourceSha256": pin, "resultToolSha256": res["toolSha256"], "seed": res["seed"], "nBoot": res["nBoot"],
        "status": "estimated sensitivity block, auxiliary; not an article figure; recomputed once on the current corpus, not re-run at every ingestion",
        "staleness": {"carried": False, "corpusDrives": N_DRIVES, "refreshedAt": "M985"},
        "setLabels": {"A": "all pairs, registered corpus", "C": "pairs without definite estimated unlogged movement (set C)",
                      "B": "stationary-consistent pairs only (set B)"},
        "bins": rows, "tau": tau, "overall": res["overall"], "unloggedPairCounts": {k: int(v) for k, v in res["unlogged_shares"].items()},
        "pairsTotal": n_pairs,
        "notes": {
            "lead": "Sensitivity of the retained-heat medians in the gap bins above to estimated unlogged driving between logged drives (estimated, lower bound). The explanation above is unchanged.",
            "unlogged": "Unlogged means no OBD record. The classes come from the cloud odometer and geolocation gap table (estimated, not an OBD record); undetected unlogged driving stays in the subsets, so the shifts are lower bounds.",
            "setB": "Set B also selects on cloud coverage; B and C do not bracket the truth (cloud recall is below 1), so both are lower bounds.",
            "ambient": "Ambient is the hand-entered driving-time value, as in the table above.",
            "sensitivity": "A sensitivity of the registered-corpus median, not a replacement of any displayed figure.",
            "audit": audit_note(res),
            "days": "Day counts are the calendar days of the arrival clusters in the registered result.",
            "unsupported": "not estimable at this support",
            "join": "The pair-to-cloud-gap join compares the gap in UTC (DST-aware, M904); the bins and the published pairing use the local-time gap. One pair across the 25 Oct 2026 clock change is re-labelled from no cloud row to driving observed; only the 24 h and longer bin changes.",
            "decimationBracket": "The decimationBracket leaf (M887) was recomputed at M912 on the 878-drive result and is carried on that basis, not recomputed for this %d-drive block: a partial decimation resolution bracket, payload-only, never a correction." % N_DRIVES,
        },
    }
    return block


def walk(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            yield from walk(a.get(k), b.get(k), path + "/" + k)
    elif a != b:
        yield path


def r1_check(arrays, block):
    """Spec 7.6: displayed set-A 6-12 h median equals the live heatSoakCarryover value while the live master is the registered one."""
    live_md5 = ((arrays.get("_artifactStamps") or {}).get("heatSoakCarryover") or {}).get("corpusHash")
    if live_md5 != REGISTERED_MASTER:
        return True, "live master differs from the registered one (carried block disclosed; R1 not applicable)"
    live = next(b for b in arrays["heatSoakCarryover"]["gapBins"] if b["gapLoH"] == 6 and b["gapHiH"] == 12)["medRetainedFrac"]
    shown = next(r for r in block["bins"] if r["gapLoH"] == 6 and r["gapHiH"] == 12)["allPairs"]["med"]
    return live == shown, "live %s vs shown %s" % (live, shown)


LEAF = "decimationBracket"      # M887: a carried sensitivity leaf written by tools/heatsoak_gap_decimation.py, not part of the registered copy


def with_leaf(old_block, block):
    """M887: the block to write keeps an existing decimationBracket leaf of the stored block (the producer never rewrites it)"""
    out = copy.deepcopy(block)
    if isinstance(old_block, dict) and LEAF in old_block:
        out[LEAF] = copy.deepcopy(old_block[LEAF])
    return out


def without_leaf(stored):
    return {k: v for k, v in stored.items() if k != LEAF} if isinstance(stored, dict) else stored


def splice(block, dry=False, path=None):
    P = path or os.path.join(ROOT, "summary_arrays.json")
    with open(P, encoding="utf-8", newline="") as f:
        raw = f.read()
    A = json.loads(raw)
    ok, msg = r1_check(A, block)
    if not ok:
        raise Stop("R1: displayed set-A 6-12 h median differs from the live heatSoakCarryover (%s)" % msg)
    B = copy.deepcopy(A)
    B[KEY] = with_leaf(A.get(KEY), block)
    if KEY not in (B.get("_artifactStamps") or {}) or (B["_artifactStamps"][KEY] or {}).get("carriedForward") or (B["_artifactStamps"][KEY] or {}).get("corpusHash") != REGISTERED_MASTER or (B["_artifactStamps"][KEY] or {}).get("computationStatusNote") != STAMP_NOTE:   # M837: a carried stamp is rebuilt as computed on the live master
        import datetime
        old = B["_artifactStamps"].get(KEY)
        if old:    # M837: keep the existing stamp (lineage, declared identity) and move it from carried to computed
            st = copy.deepcopy(old)
            for k in ("carriedForward", "basisNDrives"):
                st.pop(k, None)
        else:
            st = copy.deepcopy(B["_artifactStamps"]["powerFadeTemperatureSpecs"])
            for k in ("declaredIdentity", "stampLineage", "carriedForward", "basisNDrives", "upstreamHashes"):
                st.pop(k, None)
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        st.update(corpusHash=REGISTERED_MASTER, generatedAt=now, includedInReleaseAt=now, computedAt=now, computationStatus="computed",
                  computationStatusNote=STAMP_NOTE)
        B["_artifactStamps"][KEY] = st
    bad = [d for d in walk(A, B) if not d.startswith("/" + KEY) and not d.startswith("/_artifactStamps/" + KEY)]
    if bad:
        raise Stop("deep diff outside %s: %s" % (KEY, bad[:4]))
    run_at = os.environ.get("XT_RUN_STARTED_AT")      # M837 (as M830 cloud_payload): inside an ingestion run the stamp pass sets computedAt to the run start, so the inclusion time must not precede it (semantic gate M419)
    cur_st = (B.get("_artifactStamps") or {}).get(KEY)
    if run_at and isinstance(cur_st, dict) and str(cur_st.get("includedInReleaseAt") or "") < run_at:
        import datetime as _dt
        cur_st["generatedAt"] = cur_st["includedInReleaseAt"] = _dt.datetime.now(_dt.timezone.utc).isoformat()   # stamp_basis keeps includedInReleaseAt == generatedAt
    if B == A:
        return False
    if not dry:
        with open(P, "w", encoding="utf-8", newline="") as f:
            f.write(json.dumps(B, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
    return True


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        block = build(load())
        if "--check" in argv:
            with open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8") as f:
                A = json.load(f)
            ok = without_leaf(A.get(KEY)) == block
            print("heatsoak_gap_payload: block %s" % ("present and equal to the registered result" if ok else "MISSING or different"))
            return 0 if ok else 1
        if "--splice" in argv:
            dry = "--dry-run" in argv
            ch = splice(block, dry)
            print("heatsoak_gap_payload: %s" % (("would write" if dry else "written") if ch else "unchanged"))
        else:
            print(json.dumps(block, indent=1)[:4000])
        return 0
    except Stop as e:
        print("heatsoak_gap_payload: STOP (%s); nothing written" % e)
        return 3


if __name__ == "__main__":
    sys.exit(main())
