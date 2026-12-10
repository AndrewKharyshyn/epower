#!/usr/bin/env python3
"""M879 (analyses/M879_spec.md, N-11 family 5): decimation resolution bracket b for the generator-traction reconstruction HEADLINE (generatorTractionRecon corpus / flows / driveTypeSplit / supports).
The released fuel_recon.reconstruct (per drive) and wire_gtr_seasonal.aggregate (headline) run UNCHANGED; only recon_engine.pd is replaced, scoped per process, by a shim whose read_csv thins every non-GPS column of the
files of ONE cadence stratum (tools/powerduration_decimation.thin_frame). The per-drive anchors (soc_delta_kwh, offsets, distance, canonical flags) come from the master and stay fixed: a PARTIAL bracket.
b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}. A sensitivity on data already seen: never a correction, never a cadence effect.
Modes: --cadence OUT.json | --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, tempfile, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
RAW_ONLY = os.environ.get("XT_RAW_ONLY") or next((p for p in (os.path.join(ROOT, "raw_only"), os.path.join(ROOT, "..", "xtrail-repo", "raw_only")) if os.path.isdir(p)), None)
if RAW_ONLY:
    os.environ["XT_RAW_DIR"] = os.path.abspath(RAW_ONLY)                    # recon_engine.BASE is read at import: the staged raw_only/ that fuel_recon.py itself reads
import numpy as np, pandas as pd
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M879_spec.md")
KEY, LEAF = "generatorTractionRecon", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
FLAG_PCT, FLAG_RATIO, ESCALATE_PCT = 0.01, 0.005, 0.05
RATIOS = ("corpus.fGen", "corpus.etaEng", "corpus.etaBus", "flows.etaTankToTraction")
DUPLICATE = ("flows.fuelChem", "flows.tractionGross", "flows.generatorElec", "productionCheck.distWtGenerator")     # repeat corpus.* (reported once)
SUPPORT_ONLY = ("flows.genToBatt", "flows.regenToBatt", "kmProduction", "nFuelRows", "nFgenNaN", "nLost")             # master-anchored or support counts: no flag
CHANNELS = ("rpm", "V", "I", "coolant", "boost", "oil")
ESC_FGEN_ABS = 0.02


def kind_of(k):
    if k in DUPLICATE:
        return "duplicate"
    if k in SUPPORT_ONLY or k.endswith(".km") or k.endswith(".n") or k.startswith("support.") or k in ("nProduction", "nDrives"):
        return "supportOnly"
    if k in RATIOS or k.endswith(".fGen"):
        return "ratio"
    return "rate"


class _Shim:
    """stands in for `pd` inside recon_engine: read_csv of a file of the tested stratum is thinned; every other attribute is pandas'."""
    def __init__(self, files, f, p):
        self.files, self.f, self.p = set(files), f, p
    def __getattr__(self, name):
        return getattr(pd, name)
    def read_csv(self, path, *a, **k):
        df = pd.read_csv(path, *a, **k)
        if self.f > 1 and os.path.basename(str(path)) in self.files:
            th = PDD.thin_frame(df, self.f, self.p)
            if "time" in df.columns and not th["time"].equals(df["time"]):
                raise SystemExit("STOP: thin_frame changed the time column of %s" % path)
            if len(th) != len(df):
                raise SystemExit("STOP: row count changed for %s" % path)
            return th
        return df


def flatten(d, rows):
    """leaves of spec section 3 from the aggregate output `d` and the per-drive frame `rows`."""
    o = {"nProduction": d["nProduction"], "nDrives": d["nDrives"], "kmProduction": d["kmProduction"]}
    for k, v in d["corpus"].items():
        o["corpus." + k] = v
    for k, v in d["flows"].items():
        o["flows." + k] = v
    o["productionCheck.distWtGenerator"] = d["productionCheck"]["distWtGenerator"]
    for r in d["driveTypeSplit"]:
        for k in ("n", "km", "tractionGross", "genToTraction", "battToTraction", "fGen"):
            o["split.%s.%s" % (r["type"], k)] = r.get(k)
    for s, v in (d.get("commonSupport") or {}).items():
        if isinstance(v, dict):
            for k in ("nDrives", "km"):
                if k in v:
                    o["support.%s.%s" % (s, k)] = v[k]
    o["nFuelRows"] = int(len(rows)); o["nFgenNaN"] = int(rows["f_gen"].isna().sum())
    return o


def _variant(a):
    files, f, p, tag, force = a
    import fuel_recon as FR
    import recon_engine as RE
    import wire_gtr_seasonal as W
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    master = {r["file"]: r for _, r in dm.iterrows()}
    const, _, _ = FR.corpus_offset(dm)
    fuel_files = list(pd.read_csv("fuel_recon_master.csv")["file"])
    RE.pd = _Shim(files, 1 if force else f, p)
    cap = {"n": 0, "nan": 0, "chan": {c: 0 for c in CHANNELS}, "capdt": 0, "vol": 0.0, "volLostRpm": 0.0, "loadNone": []}
    kdkc = {}
    orig = RE.load_drive
    orig_ce = RE.central_estimate_v2
    def ld(fn, off):
        g = orig(fn, off)
        if g is None:
            cap["loadNone"].append(fn)
        else:
            cap["n"] += int(len(g)); cap["nan"] += int(g[["rpm", "V", "I"]].isna().any(axis=1).sum())
            for c in CHANNELS:
                if c in g.columns:
                    cap["chan"][c] += int(g[c].isna().sum())
            cap["capdt"] += int((g["dt"] >= RE.DT_CAP - 1e-9).sum())
            v = g["flow"].fillna(0).to_numpy() / 3600.0 * g["dt"].to_numpy()
            cap["vol"] += float(v.sum()); cap["volLostRpm"] += float(v[g["rpm"].isna().to_numpy()].sum())
        return g
    def ce(pc, mrow, scen="central"):
        Pb = np.nan_to_num(pc["Pbatt"]); dt_ = pc["dt"]
        ed = float(np.sum(np.maximum(Pb, 0.0) * dt_) / 3600.0); ec = float(np.sum(np.maximum(-Pb, 0.0) * dt_) / 3600.0)
        md, mc_ = mrow["gross_discharge_kwh"], mrow["gross_charge_kwh"]
        kdkc[mrow["file"]] = [(md / ed) if (ed > 1e-6 and md == md and md > 0) else 1.0, (mc_ / ec) if (ec > 1e-6 and mc_ == mc_ and mc_ > 0) else 1.0]
        return orig_ce(pc, mrow, scen)
    RE.load_drive = ld; RE.central_estimate_v2 = ce
    t0 = time.time(); rows, lost = [], []
    try:
        for fn in fuel_files:
            off, _ = FR.resolve_offset(master[fn], const)
            r = FR.reconstruct(fn, master[fn], off)
            if r is None:
                lost.append(fn)
            else:
                rows.append(r)
    finally:
        RE.load_drive = orig; RE.central_estimate_v2 = orig_ce; RE.pd = pd
    fr = pd.DataFrame(rows)
    tmp = os.path.join(tempfile.mkdtemp(prefix="m879_"), "fuel.csv")
    fr.sort_values(["drive_type", "date", "file"]).reset_index(drop=True).to_csv(tmp, index=False)
    merged = W.load_merged(fuel_path=tmp)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    cc = A["seasonalCharts"]["_meta"]["cohortCounts"]["all"]
    d = W.aggregate(merged, "All", cc)
    leaves = flatten(d, fr)
    leaves["nLost"] = len(lost)
    return {"tag": tag, "f": f, "p": p, "leaves": leaves, "perDrive": {r["file"]: [r["generator_kWh_100"], r["f_gen"]] for r in rows},
            "joinNanShare": cap["nan"] / cap["n"] if cap["n"] else None, "lost": lost, "lostLoadNone": [x for x in lost if x in cap["loadNone"]],
            "chanNanShare": {c: (cap["chan"][c] / cap["n"] if cap["n"] else None) for c in CHANNELS}, "dtCapShare": cap["capdt"] / cap["n"] if cap["n"] else None,
            "fuelVolShareOnRpmLostRows": cap["volLostRpm"] / cap["vol"] if cap["vol"] else None, "kdkc": kdkc, "rows": fr.to_dict("list") if tag == "native" else None, "seconds": round(time.time() - t0)}


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def cadence(out_path):
    """pre-registered mechanism check (spec section 5): native fuel-flow / rpm inter-sample intervals per stratum and the share of retained-sample gaps > 1.5 s (the merge_asof tolerance) at f = 1, 2, 3."""
    import recon_engine as RE
    fuel_files = list(pd.read_csv("fuel_recon_master.csv")["file"])
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    acc = {}
    for fn in fuel_files:
        s = reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"
        use = lambda c: c in ("time", RE.CH["flow"], RE.CH["rpm"], RE.FLOW_ALIAS)
        df = pd.read_csv(os.path.join(RAW_ONLY, fn), usecols=use, low_memory=False)
        t = RE._parse_time(df["time"])
        if RE.CH["flow"] not in df.columns and RE.FLOW_ALIAS in df.columns:
            df[RE.CH["flow"]] = df[RE.FLOW_ALIAS]
        for name, col in (("flow", RE.CH["flow"]), ("rpm", RE.CH["rpm"])):
            ser = RE._ser(df, t, col)
            if ser is None or len(ser) < 3:
                continue
            ts = pd.to_datetime(ser["t"]).to_numpy().astype("datetime64[ns]").astype("int64") / 1e9
            a = acc.setdefault((s, name), {1: [], 2: [], 3: []})
            for f in (1, 2, 3):
                for ph in range(f):
                    kept = ts[ph::f]
                    if len(kept) > 1:
                        a[f].append(np.diff(kept))
    out = {}
    for (s, name), a in acc.items():
        for f, lst in a.items():
            g = np.concatenate(lst) if lst else np.array([])
            out.setdefault(s, {}).setdefault(name, {})["f%d" % f] = {"nGaps": int(len(g)), "medianS": float(np.median(g)) if len(g) else None, "p90S": float(np.percentile(g, 90)) if len(g) else None, "shareGapOver1p5s": float((g > 1.5).mean()) if len(g) else None}
    json.dump({"note": "inter-sample interval of kept samples (all phases pooled); merge_asof tolerance 1.5 s", "strata": out}, open(out_path, "w", encoding="utf-8"), indent=1)
    print(json.dumps(out)); return 0


def run(out_path, workers=4):
    t0 = time.time()
    st_all = pd.read_csv("fuel_recon_master.csv")
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in st_all["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    jobs = [([], 1, 0, "native", False), ([], 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r); print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    stored_rows = st_all.set_index("file")
    row_miss = []
    nr = pd.DataFrame(nat["rows"]).set_index("file")
    for c in stored_rows.columns:
        if c in nr.columns and pd.api.types.is_numeric_dtype(stored_rows[c]):
            a_ = stored_rows[c].reindex(nr.index).to_numpy(float); b_ = nr[c].to_numpy(float)
            if not np.allclose(a_, b_, rtol=0, atol=1e-9, equal_nan=True):
                row_miss.append(c)
    stored = {"nProduction": A[KEY]["nProduction"], "nDrives": A[KEY]["nDrives"], "kmProduction": A[KEY]["kmProduction"], "productionCheck.distWtGenerator": A[KEY]["productionCheck"]["distWtGenerator"]}
    for k, v in A[KEY]["corpus"].items():
        stored["corpus." + k] = v
    for k, v in A[KEY]["flows"].items():
        stored["flows." + k] = v
    for r in A[KEY]["driveTypeSplit"]:
        for k in ("n", "km", "tractionGross", "genToTraction", "battToTraction", "fGen"):
            stored["split.%s.%s" % (r["type"], k)] = r.get(k)
    for s_, v in A[KEY]["commonSupport"].items():
        if isinstance(v, dict):
            for k in ("nDrives", "km"):
                if k in v:
                    stored["support.%s.%s" % (s_, k)] = v[k]
    miss = [k for k in stored if stored[k] != nat["leaves"].get(k)]
    g1 = [k for k in nat["leaves"] if nat["leaves"][k] != w1["leaves"].get(k)] + (["perDrive"] if json.dumps(w1["perDrive"], sort_keys=True) != json.dumps(nat["perDrive"], sort_keys=True) else [])
    gates = {"G2a": {"passed": not miss and not row_miss, "leafMisses": miss[:8], "rowColumnMisses": row_miss, "nStoredRows": int(len(st_all)), "nNativeRows": int(len(nr))},
             "G1": {"passed": not g1, "misses": g1[:8], "note": "a full f = 1 run through the shim equals native on every leaf and per-drive row"},
             "additive": {r_["tag"]: {"nDrives+nFgenNaN": r_["leaves"]["nDrives"] + r_["leaves"]["nFgenNaN"], "nProduction": r_["leaves"]["nProduction"], "holds": r_["leaves"]["nDrives"] + r_["leaves"]["nFgenNaN"] == r_["leaves"]["nProduction"]} for r_ in res},
             "cadenceRegimeSha256": hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest()}
    man = {r["canonical"]: r["sha256"] for r in json.load(open("raw_manifest.json", encoding="utf-8"))["files"]}
    shamatch = sum(1 for fn in st_all["file"] if fn in man and hashlib.sha256(open(os.path.join(RAW_ONLY, fn), "rb").read()).hexdigest() == man[fn])
    prov = {"rawOnlyFilesInManifest": sum(1 for fn in st_all["file"] if fn in man), "rawOnlySha256MatchesManifest": shamatch, "nFuelRows": int(len(st_all)),
            "rawOnlyDriveMasterMd5": (hashlib.md5(open(os.path.join(RAW_ONLY, "drive_master.csv"), "rb").read()).hexdigest() if os.path.exists(os.path.join(RAW_ONLY, "drive_master.csv")) else None),
            "rootDriveMasterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()}
    out = {"milestone": "M879", "rawSourceCheck": prov, "basis": {"nFuelRows": int(len(st_all)), "nDrives": int(A[KEY]["nDrives"]), "fuelReconMasterSha256": hashlib.sha256(open("fuel_recon_master.csv", "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()}, "block": "generatorTractionRecon headline", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "rawSource": "staged raw_only/ (the directory fuel_recon.py itself reads)", "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("gtr_recon_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate = []
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        leaves = {}
        for k, v in nat["leaves"].items():
            per = {fp: vs[fp]["leaves"].get(k) for fp in vs}
            c = {"native": v, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            c["kind"] = kind_of(k)
            if c["b"] is None or v is None or c["kind"] not in ("rate", "ratio"):
                c["flag"] = None
            elif k in RATIOS or k.endswith(".fGen"):
                c["flag"] = bool(c["b"] > FLAG_RATIO)
            else:
                c["flag"] = bool(v and c["b"] / abs(v) > FLAG_PCT)
            leaves[k] = c
        for k in ("corpus.generator", "corpus.tractionGross", "corpus.fuelL", "flows.battToTraction", "flows.genToBatt"):
            mx = max(abs(vs[fp]["leaves"][k] - nat["leaves"][k]) / abs(nat["leaves"][k]) for fp in vs)
            if mx > ESCALATE_PCT:
                escalate.append({"stratum": s, "leaf": k, "maxRelChange": mx})
        mxg = max(abs(vs[fp]["leaves"]["corpus.fGen"] - nat["leaves"]["corpus.fGen"]) for fp in vs)
        if mxg > ESC_FGEN_ABS:
            escalate.append({"stratum": s, "leaf": "corpus.fGen", "maxAbsChange": mxg, "rule": "|dfGen| > 0.02 (buffer share = 1 - fGen)"})
        diag = {}
        for fp, r in vs.items():
            kr = [(r["kdkc"][fn][0] / v[0], r["kdkc"][fn][1] / v[1]) for fn, v in nat["kdkc"].items() if fn in r["kdkc"] and v[0] and v[1]]
            kd_rel = [abs(a - 1.0) for a, _ in kr]; kc_rel = [abs(b - 1.0) for _, b in kr]
            fg = [(abs(r["perDrive"][fn][1] - v[1])) for fn, v in nat["perDrive"].items() if fn in r["perDrive"] and v[1] == v[1] and r["perDrive"][fn][1] == r["perDrive"][fn][1]]
            rel = [abs(r["perDrive"][fn][0] - v[0]) / abs(v[0]) for fn, v in nat["perDrive"].items() if fn in r["perDrive"] and v[0]]
            diag["%d,%d" % fp] = {"drivesFgenMovedOver0p01": int(sum(1 for x in fg if x > 0.01)), "generatorRelChangeMedian": float(np.median(rel)) if rel else None, "generatorRelChangeP95": float(np.percentile(rel, 95)) if rel else None,
                                  "joinNanShare": r["joinNanShare"], "joinNanShareNative": nat["joinNanShare"], "chanNanShare": r["chanNanShare"], "chanNanShareNative": nat["chanNanShare"],
                                  "dtCapShare": r["dtCapShare"], "dtCapShareNative": nat["dtCapShare"], "fuelVolShareOnRpmLostRows": r["fuelVolShareOnRpmLostRows"], "fuelVolShareOnRpmLostRowsNative": nat["fuelVolShareOnRpmLostRows"],
                                  "anchorKdRelChangeMedian": float(np.median(kd_rel)) if kd_rel else None, "anchorKdRelChangeP95": float(np.percentile(kd_rel, 95)) if kd_rel else None,
                                  "anchorKcRelChangeMedian": float(np.median(kc_rel)) if kc_rel else None, "anchorKcRelChangeP95": float(np.percentile(kc_rel, 95)) if kc_rel else None,
                                  "lost": r["lost"][:10], "nLost": len(r["lost"]), "nLostLoadNone": len(r["lostLoadNone"])}
        sf = st_all[st_all["file"].isin(st[s])]
        dil = {"driveShareOfFuelRows": len(sf) / len(st_all), "kmShareOfFuelRows": float(sf["distance_km"].sum() / st_all["distance_km"].sum()), "dayShareOfFuelRows": float(sf["date"].nunique() / st_all["date"].nunique())}
        out["strata"][s] = {"dilution": dil, "nFuelDrives": len(st[s]), "leaves": leaves, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and all(v["holds"] for v in gates["additive"].values())
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "escalate": escalate}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/gtr_recon_decimation.py (M879, spec analyses/M879_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released fuel_recon.reconstruct and wire_gtr_seasonal.aggregate run on files thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
           "wording": "decimation resolution bracket (thinned), partial: battery anchors fixed (per-drive discharge and charge energies are rescaled to the master gross energies and regen / gen-to-battery come from master columns); the frame-derived energies only; the per-drive battery anchors, offsets, distances and canonical flags come from the drive master and are not reached; the total sensitivity may be larger or smaller; generator and traction quantities remain estimated / model-derived",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the fuel-instrumented files of one stratum are thinned (every column), all others stay native; the headline is re-aggregated by the released aggregate()",
           "gates": res["gates"], "population": res["population"], "rawSource": res["rawSource"], "rawSourceCheck": res["rawSourceCheck"], "basis": res["basis"], "strata": {}, "escalate": res["escalate"],
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
    for s, v in res["strata"].items():
        L = {}
        for k, c in v["leaves"].items():
            c = dict(c)
            if c.get("b") is not None:
                c["b"] = round(c["b"], 6)
            L[k] = c
        out["strata"][s] = {"dilution": v["dilution"], "nFuelDrives": v["nFuelDrives"], "leaves": L, "diagnostics": v["diagnostics"], "flagged": v["flagged"]}
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not (g["G1"]["passed"] and g["G2a"]["passed"]):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    old = copy.deepcopy(A)
    A[KEY][LEAF] = leaf_from(res)
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert changed == [KEY], changed
    sub = [k for k in A[KEY] if json.dumps(A[KEY][k], sort_keys=True) != json.dumps(old[KEY].get(k), sort_keys=True)]
    assert sub == [LEAF], sub
    with open("summary_arrays.json", "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed, sub)


def main(argv):
    if "--cadence" in argv:
        return cadence(argv[argv.index("--cadence") + 1])
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1]); return 0
    if "--run" in argv:
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
        return run(argv[argv.index("--run") + 1], workers=wk)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
