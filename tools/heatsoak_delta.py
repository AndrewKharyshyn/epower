#!/usr/bin/env python3
"""M797 (analyses/M797_spec.md Rev 2): next-start minus previous-end pack temperature by gap length for the three pair sets of M751 (A all pairs, C = A minus definite unlogged movement,
B = stationary-consistent by the cloud odometer) as a tracked sidecar heatsoak_pair_delta.csv and the additive payload block S.heatSoakDelta. Descriptive; the pairing, the classes and the
bins are those of the registered M751 block (706 pairs, master d514d600...), reused unchanged. No file name or date enters the payload; the sidecar keys pairs by a sha256 of the two raw files.
STOP (exit 2) unless the sidecar reproduces the published bins (G1) and the M751 set sizes (G2).
Usage: python tools/heatsoak_delta.py [--rebuild] [--check] [--dry-run]   (--check imports no heavy module: it runs where only the declared files exist)"""
import copy, datetime, hashlib, inspect, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd

ARR = os.path.join(ROOT, "summary_arrays.json")
SIDECAR = os.path.join(ROOT, "heatsoak_pair_delta.csv")
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import cloud_registration as CR  # noqa: E402  (M992)
CLASSES = os.path.join(ROOT, "analyses", "M751_heatsoak_pair_classes.csv")
BINS = ((0, 1), (1, 3), (3, 6), (6, 12), (12, 24), (24, 1e9))
SETS = ("A", "C", "B")
N_MIN, DAYS_MIN, FEW_B, PRINT_MIN, SEED, NB = 20, 10, 30, 10, 42, 4000
SPEC_REV = "analyses/M797_spec.md Rev 2"
COLS = ["pair_key", "sha_prev", "sha_next", "method_hash", "gap_h", "t_end", "t_start", "t_end_all", "t_start_all", "cls_set", "day_idx"]


# ---------------------------------------------------------------- pure kernels (unit-tested)
def bin_index(gap_h):
    for i, (lo, hi) in enumerate(BINS):
        if lo <= gap_h < hi:
            return i
    return None


def set_mask(cls_set, name):
    s = pd.Series(cls_set)
    return {"A": pd.Series(True, index=s.index), "C": s != "D", "B": s == "S"}[name].values


def quartiles(x):
    x = np.asarray(x, dtype=float)
    return {"median": round(float(np.median(x)), 2), "p25": round(float(np.percentile(x, 25)), 2), "p75": round(float(np.percentile(x, 75)), 2)}


def cluster_ci(values, days, nb=NB, seed=SEED):
    """day-clustered percentile bootstrap of the median: whole days drawn with replacement (seed 42), 2.5 and 97.5 percent."""
    v = np.asarray(values, dtype=float); d = np.asarray(days)
    ud = np.unique(d)
    groups = [v[d == u] for u in ud]
    rng = np.random.default_rng(seed)
    meds = np.empty(nb)
    for i in range(nb):
        pick = rng.integers(0, len(ud), len(ud))
        meds[i] = np.median(np.concatenate([groups[j] for j in pick]))
    return [round(float(np.percentile(meds, 2.5)), 2), round(float(np.percentile(meds, 97.5)), 2)]


def cell(values, days, nb=NB, name=None):
    """one bin x set cell. n < PRINT_MIN: a count list only; n >= PRINT_MIN: median and spread; the interval only where n >= N_MIN pairs and >= DAYS_MIN days (M751 support rule)."""
    v = np.asarray(values, dtype=float); n = int(len(v)); nd = int(len(np.unique(days))) if n else 0
    out = {"n": n, "days": nd, "median": None, "p25": None, "p75": None, "ci95": None, "supported": False, "countListOnly": bool(n < PRINT_MIN), "fewPairs": False, "values": None}
    if n == 0:
        return out
    if n < PRINT_MIN:
        out["values"] = [round(float(x), 1) for x in sorted(v)]
        return out
    out.update(quartiles(v))
    out["supported"] = bool(n >= N_MIN and nd >= DAYS_MIN)
    if out["supported"]:
        out["ci95"] = cluster_ci(v, days, nb)
    return out


# ---------------------------------------------------------------- sidecar
def method_hash():
    import compute_summary_arrays as C
    import heatsoak_gap_sensitivity as H
    parts = [inspect.getsource(f) for f in (C._battery_temp_traj, H.build_pairs, H.join_classes, H.utc_gap_hours, H.join_classes_utc)] + [repr(BINS), H.GAPS_PIN]
    return hashlib.sha256("".join(parts).encode()).hexdigest()[:16]


def all_sensor_pm(raw_bytes):
    """sensitivity (Director ruling, spec section 9): the pack mean of the registered 1 s grid (gate -40..80 C, resample mean, ffill limit 3) taken only at grid seconds where ALL four pack sensors have a value; start = first such second, end = last, each int(round()). Returns (start, end) or (None, None)."""
    import io
    import compute_summary_arrays as C
    cols = list(C._T_SENS_RAW)
    try:
        df = pd.read_csv(io.BytesIO(raw_bytes), nrows=0)
        use = [c for c in cols if c in df.columns]
        if len(use) < len(cols) or "time" not in df.columns:
            return None, None
        df = pd.read_csv(io.BytesIO(raw_bytes), usecols=["time"] + use, low_memory=False)
        g = pd.DataFrame({"t": C._ft(df["time"], mixed=True)})
        for c in use:
            v = pd.to_numeric(df[c], errors="coerce")
            v[(v < -40) | (v > 80)] = np.nan
            g[c] = v
        g = g.dropna(subset=["t"]).set_index("t")
        al = g[use].resample("1s").mean().ffill(limit=3)
        pm = al.dropna(how="any").mean(axis=1)
    except Exception:
        return None, None
    if not len(pm):
        return None, None
    return int(round(pm.iloc[0])), int(round(pm.iloc[-1]))


def load_sidecar():
    if not os.path.exists(SIDECAR):
        return pd.DataFrame(columns=COLS)
    return pd.read_csv(SIDECAR, dtype={"pair_key": str, "sha_prev": str, "sha_next": str, "method_hash": str, "cls_set": str}, keep_default_na=False, na_values=[""])


def build_rows():
    """recompute the registered pairs through the M751 functions (reused, not re-implemented) and key them by the raw sha256 of both files."""
    import compute_summary_arrays as C
    import heatsoak_gap_sensitivity as H
    import ambient_protocol as AP
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    idx = {re.sub(r"[^0-9]", "", p): os.path.join(raw_dir, p) for p in os.listdir(raw_dir) if p.lower().endswith(".csv")}

    def loader(fn):
        with open(idx[re.sub(r"[^0-9]", "", fn)], "rb") as f:
            return f.read()
    cfg = json.load(open("summary_config.json", encoding="utf-8"))
    traj = C._battery_temp_traj(dm, loader)
    amb = {}
    for fn, pair in (cfg.get("ambientByDrive") or {}).items():
        m = AP.mean_reading(pair)
        if m is not None:
            amb[fn] = m
    d = C._full_datetimes(dm).dropna(subset=["ts_full"]).sort_values("ts_full").reset_index(drop=True)
    pf = H.build_pairs(d, traj, amb)
    gaps = pd.read_csv(os.path.join(ROOT, *CR.get("gapTable", "analyses/M985_cloud_gaps_948.csv").split("/")))   # M985: the gap table on the 948-drive corpus (the M751 tool pin; the M837 796-drive table analyses/M837_cloud_gaps_796.csv stays on disk)
    m, _ = H.join_classes_utc(pf, d, gaps)       # M904 (Rev 2 R1): the shared DST-aware join, so the set sizes stay coupled to heatSoakGapSensitivity.unloggedPairCounts (G2)
    sha = {}

    def h(fn):
        if fn not in sha:
            sha[fn] = hashlib.sha256(loader(fn)).hexdigest()
        return sha[fn]
    allpm = {}

    def ap(fn):
        if fn not in allpm:
            allpm[fn] = all_sensor_pm(loader(fn))
        return allpm[fn]
    days = sorted(m["dayArrival"].unique()); di = {x: i for i, x in enumerate(days)}
    mh = method_hash()
    rows = []
    for r in m.itertuples():
        rows.append({"pair_key": hashlib.sha256(f"{h(r.prev)}|{h(r.next)}".encode()).hexdigest()[:16], "sha_prev": h(r.prev), "sha_next": h(r.next), "method_hash": mh, "gap_h": round(float(r.gapH), 4),
                     "t_end": float(r.tEnd), "t_start": float(r.tStart), "t_end_all": ap(r.prev)[1], "t_start_all": ap(r.next)[0], "cls_set": r.set, "day_idx": di[r.dayArrival]})
    return pd.DataFrame(rows, columns=COLS)


def write_sidecar(df):
    df.to_csv(SIDECAR, index=False, lineterminator="\n", encoding="utf-8", float_format="%.10g")


# ---------------------------------------------------------------- block and identity gates
def make_block(side, A, full=True, nb=NB):
    car, sens = A["heatSoakCarryover"], A["heatSoakGapSensitivity"]
    side = side.copy()
    side["delta"] = side["t_start"] - side["t_end"]
    side["bin"] = side["gap_h"].map(bin_index)
    miss = []
    if len(side) != sens["pairsRegistered"]:
        miss.append(("pairs", len(side), sens["pairsRegistered"]))
    live = car["nPairs"] == sens["pairsRegistered"]      # G1 against the live published bins only while the live block still has the registered pairs (frozen basis)
    masks = {k: set_mask(side["cls_set"].fillna("X").tolist(), k) for k in SETS}
    for k, want in (("B", sens["unloggedPairCounts"]["S"]), ("C", len(side) - sens["unloggedPairCounts"]["D"])):
        if int(masks[k].sum()) != want:
            miss.append(("setSize", k, int(masks[k].sum()), want))
    bins = []
    for i, (lo, hi) in enumerate(BINS):
        sel = side["bin"] == i
        pub = car["gapBins"][i] if (live and i < len(car["gapBins"])) else None
        sb = sens["bins"][i] if i < len(sens["bins"]) else None
        cells = {}
        for k in SETS:
            sub = side[sel & masks[k]]
            cells[k] = cell(sub["delta"].values, sub["day_idx"].values, nb)
        if sb is None or int(sel.sum()) != sb["pairsInBin"]:
            miss.append(("bin", i, int(sel.sum()), None if sb is None else sb["pairsInBin"]))
        if live and (pub is None or int(sel.sum()) != pub["n"] or round(-float(side.loc[sel, "delta"].median()), 2) != pub["medShedC"]):
            miss.append(("binLive", i, int(sel.sum()), None if pub is None else (pub["n"], pub["medShedC"])))
        if sb is not None and (cells["B"]["n"] != sb["pairsStationaryConsistent"]):
            miss.append(("setBin", i, cells["B"]["n"], sb["pairsStationaryConsistent"]))
        cells["B"]["fewPairs"] = bool(0 < cells["B"]["n"] < FEW_B)
        bins.append({"gapLoH": lo, "gapHiH": None if hi > 1e8 else hi, "label": sb["label"] if sb else None, "sets": cells})
    n = len(side)
    sa = side.dropna(subset=["t_end_all", "t_start_all"]).copy()
    sa["delta"] = sa["t_start_all"] - sa["t_end_all"]
    sa["bin"] = sa["gap_h"].map(bin_index)
    smasks = {k: set_mask(sa["cls_set"].fillna("X").tolist(), k) for k in SETS}
    both = side.dropna(subset=["t_end_all", "t_start_all"])
    sens_bins = []
    for i, (lo, hi) in enumerate(BINS):
        sel = sa["bin"] == i
        cells = {k: cell(sa[sel & smasks[k]]["delta"].values, sa[sel & smasks[k]]["day_idx"].values, nb) for k in SETS}
        for k in SETS:
            cells[k]["fewPairs"] = bool(k == "B" and 0 < cells[k]["n"] < FEW_B)
        bsel = both["gap_h"].map(bin_index) == i
        changed = int(((both.loc[bsel, "t_start_all"] - both.loc[bsel, "t_end_all"]) != (both.loc[bsel, "t_start"] - both.loc[bsel, "t_end"])).sum())
        sens_bins.append({"gapLoH": lo, "gapHiH": None if hi > 1e8 else hi, "sets": cells, "pairsChangedVsPrimary": changed, "pairsInBinWithBoth": int(bsel.sum())})
    sensitivity = {"label": "sensitivity: start and end taken at grid seconds where all four pack sensors have a value", "pairsUsed": int(len(sa)), "pairsExcludedNoAllSensorValue": int(n - len(sa)),
                   "pairsChangedTotal": int(sum(b["pairsChangedVsPrimary"] for b in sens_bins)), "bins": sens_bins,
                   "reading": "the primary convention takes the first logged grid second, a mean of the pack sensors reporting at that second (may be fewer than four); this sensitivity requires all four. Neither version is presented as the better value; the gap between them is the size of the start-sample convention effect"}
    block = {"_provenance": "GENERATED by tools/heatsoak_delta.py (M797). Do not hand-edit.", "schemaVersion": 1, "specRev": SPEC_REV, "registeredMasterMd5": sens["registeredMasterMd5"], "corpusDrives": sens["corpusDrives"],   # M837: top-level basis evidence for the leaf-guard carried-to-computed rule
            
             "definition": "per pair of consecutive logged drives: pack temperature at the start of the next drive minus pack temperature at the end of the previous drive, degrees C (negative = cooler start, positive = warmer start), by the published gap bins. Pairs, pack-temperature convention and bins are those of S.heatSoakCarryover; the sets are those of S.heatSoakGapSensitivity (M751): A all pairs, C = A minus pairs with definite estimated unlogged movement (unclassified pairs stay in C), B = pairs consistent with a stationary car by the cloud odometer (needs cloud coverage)",
             "setLabels": {"A": "All gaps", "C": "No definite unlogged movement (set C)", "B": "Stationary-consistent by cloud odometer (set B)"},
             "coverage": {k: {"pairs": int(masks[k].sum()), "share": round(float(masks[k].sum()) / n, 4) if n else None} for k in SETS},
             "bins": bins, "sensitivityAllSensors": sensitivity,
             "primaryConvention": "start = first logged grid second, mean of the pack sensors reporting at that second (may be fewer than four); end = last such second; the 1 s bins are aligned to whole clock seconds (bin edges at xx:xx:xx.000, not at the first sample's sub-second offset), so which samples share the first bin depends on that alignment; same function as the heat-soak carryover block above",
             "interval": {"method": "day-clustered percentile bootstrap of the median, cluster = calendar day of the next drive's start, 4000 draws, seed 42", "printedWhen": f"n >= {N_MIN} pairs and >= {DAYS_MIN} days of the quantity shown (M751 support rule); otherwise 'exploratory, no interval'", "nMin": N_MIN, "daysMin": DAYS_MIN, "spread": "p25 to p75 is the spread of the pairs, not an interval", "countListBelow": PRINT_MIN, "fewPairsB": FEW_B},
             "resolution": "pack temperature is logged at 1 C resolution, so deltas and their quartiles are mostly whole degrees with ties; the median delta is not medTStart minus medTEnd",
             "basis": {"registeredPairs": sens["pairsRegistered"], "corpusDrives": sens["corpusDrives"], "registeredMasterMd5": sens["registeredMasterMd5"], "note": "frozen to the M751 registered pairs; pairs added by later ingestions are not classified and are not drawn until the M751 block is refreshed"},
             "reconciliation": {"identityMisses": len(miss), "identityOk": not miss, "pairs": int(n)},
             "provenance": {"driveMasterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "methodHash": method_hash() if full else None,
                            "sidecar": {"file": "heatsoak_pair_delta.csv", "sha256": hashlib.sha256(open(SIDECAR, "rb").read()).hexdigest(), "rows": int(n)}},
             "limits": ["B and C do not bracket the truth: cloud recall is below 1, and B also excludes pairs without cloud coverage, so B versus C mixes movement with coverage", "no contrast of the delta between sets is drawn (nested sets, not pre-registered)",
                        "descriptive; pairs share days and the interval accounts for that; not a battery-life statement; the retained fraction is model-derived from the manual driving-time ambient field"]}
    return json.loads(json.dumps(block, default=float)), miss


def splice(block):
    A2 = json.load(open(ARR, encoding="utf-8"))
    skip = ("heatSoakDelta", "_artifactStamps")
    before = {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in skip}
    stamps_before = {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != "heatSoakDelta"}
    keep = (A2.get("heatSoakDelta") or {}).get("decimationBracket")                 # M881: the one-shot bracket leaf survives a re-splice of the block (carried, keyed to its basis stamp)
    A2["heatSoakDelta"] = block
    if keep:
        A2["heatSoakDelta"]["decimationBracket"] = keep
    st = copy.deepcopy(A2["_artifactStamps"]["fuelContract"])
    st.update(corpusHash=block["provenance"]["driveMasterMd5"], generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M797: computed by tools/heatsoak_delta.py from the raw bytes through the M751 pairing functions; additive, no published value recomputed; not M299-reproducible.", upstreamHashes={"driveMasterMd5": block["provenance"]["driveMasterMd5"]})
    st.pop("carriedForward", None)
    st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
    A2["_artifactStamps"]["heatSoakDelta"] = st
    assert before == {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in skip}
    assert stamps_before == {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != "heatSoakDelta"}
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A2, f, ensure_ascii=False, indent=1)


def main():
    A = json.load(open(ARR, encoding="utf-8"))
    if "--check" in sys.argv:
        side = load_sidecar()
        block, miss = make_block(side, A, full=False)
        pub = A.get("heatSoakDelta")
        same = pub is not None and json.dumps({k: v for k, v in pub.items() if k not in ("provenance", "decimationBracket")}, sort_keys=True) == json.dumps({k: v for k, v in block.items() if k not in ("provenance", "decimationBracket")}, sort_keys=True)
        print(json.dumps({"check": "heatSoakDelta", "identityOk": not miss, "misses": miss[:3], "matchesPayload": same, "rows": int(len(side))}, default=float))
        sys.exit(0 if (not miss and same) else 2)
    if "--rebuild" in sys.argv or not os.path.exists(SIDECAR):
        write_sidecar(build_rows())
    side = load_sidecar()
    block, miss = make_block(side, A)
    print(json.dumps({"rows": int(len(side)), "identityOk": not miss, "misses": miss[:5], "coverage": block["coverage"]}, default=float))
    if miss:
        print("STOP: the sidecar does not reproduce the published heat-soak bins or the M751 set sizes"); sys.exit(2)
    if "--dry-run" not in sys.argv:
        splice(block); print(json.dumps({"heatSoakDelta": "written"}))


if __name__ == "__main__":
    main()
