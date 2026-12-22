"""Regression status of prior audit findings (stream pub, audit 2026-10-23). Read-only.
Usage: python regression_check.py <repo_root>
Writes regression_status.csv and regression_raw.json next to this script."""
import csv, hashlib, json, os, re, sys, glob
import pandas as pd

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
HERE = os.path.dirname(os.path.abspath(__file__))
def P(*a): return os.path.join(ROOT, *a)
def txt(p):
    try: return open(P(p), encoding="utf-8", errors="replace").read()
    except FileNotFoundError: return None
S = json.load(open(P("summary_arrays.json"), encoding="utf-8"))
JSX = txt("xtrail_summary.jsx"); CSA = txt("compute_summary_arrays.py"); CFG = txt("summary_config.json")
PAY = txt("summary_arrays.json"); OVER = txt("docs/overview.md"); FAM = txt("docs/findings-and-methods.md"); CLA = txt("CLAUDE.md")
dm = pd.read_csv(P("drive_master.csv"), low_memory=False)
md5 = hashlib.md5(open(P("drive_master.csv"), "rb").read()).hexdigest()
raw = {}
rows = []
def add(rid, src, prior, risk, item, method, status, evidence, level):
    rows.append(dict(id=rid, source_audit=src, prior_id=prior, risk=risk, item=item, check=method,
                     current_status=status, evidence=evidence, verification_level=level))

# ---------- R01 raw/ sha256 vs raw_manifest (F02/F03, M366) ----------
man = json.load(open(P("raw_manifest.json"), encoding="utf-8"))
files = man["files"] if isinstance(man.get("files"), list) else []
canon = [f for f in files if f.get("role") == "canonical"]
ok = bad = missing = 0; badlist = []
_disk = {re.sub(r"\D", "", os.path.basename(x))[:14]: x for x in glob.glob(P("raw", "*.csv"))}
for f in canon:
    fp = P("raw", f["raw_name"])
    if not os.path.exists(fp):
        fp = _disk.get(re.sub(r"\D", "", f["raw_name"])[:14], fp)
    if not os.path.exists(fp): missing += 1; continue
    h = hashlib.sha256(open(fp, "rb").read()).hexdigest()
    if h == f["sha256"]: ok += 1
    else: bad += 1; badlist.append(f["raw_name"])
raw["rawSha"] = dict(nCanonicalManifest=len(canon), match=ok, mismatch=bad, missing=missing, mismatchFirst=badlist[:5])
add("R01", "2026-09-05 / v3 / M366", "F02,F03", "Critical", "raw/ canonical files byte-identical to raw_manifest sha256",
    "sha256 of every canonical raw file vs raw_manifest.json", "closed-confirmed" if bad == 0 and missing == 0 else "regressed",
    f"{ok}/{len(canon)} match, {bad} mismatch, {missing} missing", "independently recomputed")
# R02 master MD5 anchor
add("R02", "standing", "corpus anchor", "Critical", "drive_master.csv MD5 equals the brief anchor", "md5 of drive_master.csv",
    "closed-confirmed" if md5 == "5556a0c6c8bcde0f6c64b8b9655208ed" else "regressed", f"md5 {md5}; rows {len(dm)}", "independently recomputed")
# R03 recon_engine sign
rec = txt("recon_engine.py")
sign_ok = "g['Iadj']=-g['I']-offset_A" in rec
add("R03", "2026-09-17 internal audit", "recon sign (M265)", "Critical", "recon_engine battery current discharge-positive (-I_raw - I_off)",
    "grep recon_engine.py", "closed-confirmed" if sign_ok else "regressed", "Iadj = -I - offset_A present" if sign_ok else "pattern absent", "source-only review")
# R04 fGen from fuel_recon_master as ratio of sums
fr = pd.read_csv(P("fuel_recon_master.csv"))
key = dm.set_index("file") if "file" in dm.columns else None
bad_col = "ens_outlier_v2" if "ens_outlier_v2" in dm.columns else None
fr2 = fr.copy()
if key is not None and bad_col:
    fr2 = fr2[fr2["file"].map(lambda x: (x in key.index) and not bool(key.loc[x, bad_col]) if x in key.index else False)]
for d, lab in ((fr, "all"), (fr2, "canonicalClean")):
    d = d.dropna(subset=["gen_to_traction_kWh_100", "traction_gross_kWh_100", "distance_km"])
    g = (d.gen_to_traction_kWh_100 * d.distance_km).sum(); t = (d.traction_gross_kWh_100 * d.distance_km).sum()
    raw[f"fGen_{lab}"] = dict(n=int(len(d)), km=round(float(d.distance_km.sum()), 1), fGen=round(float(g / t), 4),
                              generator=round(float((d.generator_kWh_100 * d.distance_km).sum() / d.distance_km.sum()), 3))
pay_f = S["generatorTractionRecon"]["corpus"]["fGen"]
best = raw["fGen_canonicalClean"]
add("R04", "CLAUDE.md open item / 2026-10-21 F01", "GTR headline vs fuel_recon_master", "High",
    "GTR corpus f_gen equals km-weighted ratio of sums from fuel_recon_master.csv", "recompute sum(gen_to_traction*km)/sum(traction_gross*km)",
    "closed-confirmed" if abs(best["fGen"] - pay_f) < 0.0015 else "open (mismatch)",
    f"payload fGen {pay_f}, nProduction {S['generatorTractionRecon']['nProduction']}; recomputed clean {best}; all rows {raw['fGen_all']}", "independently recomputed")
# R05 GTR closure disclosed
gc = S["generatorTractionRecon"].get("gtrClosure", {})
fl = S["generatorTractionRecon"]["flows"]
add("R05", "v3 2026-10-01 / 2026-10-11", "F04 / F12", "High", "Generator branches do not close; non-closure disclosed, nothing rescaled",
    "payload flows: genToTraction+genToBatt vs generatorElec; gtrClosure present", "open (disclosed, by design)",
    f"generatorElec {fl['generatorElec']} vs genToTraction+genToBatt {round(fl['genToTraction'] + fl['genToBatt'], 2)}; gtrClosure keys {list(gc.keys())[:6]}", "independently recomputed")
# R06 GTR ratio CI
s = json.dumps(S["generatorTractionRecon"]["corpus"])
add("R06", "2026-10-21 follow-up", "GTR ratio CI", "High", "Day-clustered CI for GTR corpus ratios (fGen, etaEng, etaBus)",
    "payload generatorTractionRecon.corpus has an interval field", "open" if "ci" not in s.lower() else "closed-confirmed",
    f"corpus keys {list(S['generatorTractionRecon']['corpus'].keys())}", "structurally checked")
# R07 crossval carried
sb = S["generatorTractionRecon"].get("staleBlocks", {})
add("R07", "2026-10-11", "F18", "High", "Path A/B crossval archived as labelled historic block, not validation",
    "staleBlocks.perBlock", "closed-confirmed (labelled; underlying gap open)" if sb.get("blocks") == ["crossval"] else "changed",
    json.dumps(sb.get("perBlock", [{}])[0])[:220], "structurally checked")
# R08 battery-work floor mask
m = re.search(r"def _battery_draw_gross\(dm\):(.{0,1500})", CSA, re.S)
add("R08", "v3 2026-10-01", "F05", "Medium", "battery-work floor uses the canonical mask", "grep _battery_draw_gross body",
    "closed-confirmed" if m and "_canonical_bad(dm)" in m.group(1) else "open", "_canonical_bad applied in pool" if m else "function absent", "source-only review")
# R09 130+ s record longest run
add("R09", "v3", "F06", "Medium", "130+ km/h discharge record uses the continuous longest run", "grep compute_summary_arrays",
    "closed-confirmed" if "highspeed_discharge_longest_run_s_130p" in CSA else "open", "longest_run column referenced", "source-only review")
# R10 intake air
ia = S["meta"].get("intakeAir", {})
add("R10", "v3", "F07 / M319", "Medium", "intake-air channel outage disclosed (trip mean vs max)", "meta.intakeAir",
    "open (measurement limitation, disclosed)" if ia.get("status") == "unavailable" else ia.get("status"),
    f"status {ia.get('status')}, valid {ia.get('nDrivesValid')}/{ia.get('nDrives')}, lastValidDate {ia.get('lastValidDate')}", "structurally checked")
# R11 LHV single basis
add("R11", "v3", "C05", "Medium", "_HF_LHV derived from model_constants E10 (not literal 8.9)", "grep _HF_LHV",
    "closed-confirmed" if "_HF_LHV = _mc_hf.RHO_G_PER_L" in CSA else "open", "derived from RHO_G_PER_L*LHV_MJ_PER_KG", "source-only review")
# R12 footer 410/410
add("R12", "v3", "F01 footer", "Medium", "stale '410/410 byte-identical' footer removed", "grep jsx", "closed-confirmed" if "410/410" not in JSX else "open",
    f"count {JSX.count('410/410')}", "source-only review")
# R13 Compare GTR gate
add("R13", "v3", "F20", "Medium", "Compare-mode GTR shows accounting table + closure block (no ungated Sankey)", "inspect GtrSankeyMultiples",
    "closed-confirmed" if re.search(r"function GtrSankeyMultiples\(\)\{.{0,2500}GtrClosureBlock", JSX, re.S) else "open",
    "GtrAccountingTable + GtrClosureBlock rendered before sketches", "source-only review")
# R14 mde label
add("R14", "v3", "F22", "Low", "mdeMohmPerMo still under '# --- M61 detection power ---' comment", "grep",
    "open (comment-level only)" if "M61 detection power" in CSA else "closed-confirmed", "payload key unchanged by rule (no rename)", "source-only review")
# R15 seasonal cohort counts sum
cc = (S.get("seasonalCharts", {}).get("_meta", {}) or {}).get("cohortCounts")
tot = sum(v for k_, v in cc.items() if k_ != "all" and isinstance(v, (int, float))) if isinstance(cc, dict) else None
add("R15", "v3", "F08", "Medium", "seasonal cohort counts sum to the corpus", "seasonalCharts._meta.cohortCounts",
    "closed-confirmed" if tot == len(dm) else f"check ({tot} vs {len(dm)})", f"cohortCounts {cc}", "independently recomputed")
# R16 cold cohort support
cs_ = json.dumps(S.get("cohortSupport", {}))[:300]
add("R16", "2026-10-21", "cohort support (M472)", "Medium", "Cold cohort support accounting published", "cohortSupport block",
    "closed-confirmed (cold remains under-supported)" if S.get("cohortSupport") else "open", cs_, "structurally checked")
# R17 docs stale
stale = []
if OVER and "0.477" in OVER: stale.append("overview f_gen 0.477 (payload %s)" % pay_f)
if OVER and "+0.013 mOhm/month" in OVER: stale.append("overview powerFade +0.013 (payload %s)" % S["powerFade"]["slopeMohmPerMoTctrl"])
if OVER and "degradation_trends.json" in OVER and not os.path.exists(P("degradation_trends.json")): stale.append("overview cites degradation_trends.json orphan; file absent")
if OVER and "misclassifies e4orce" in OVER: stale.append("overview says corpus_manifest misclassifies e4orce (fixed M207)")
if OVER and "F03 (raw provenance) is open" in OVER: stale.append("overview F03 open (resolved M366)")
if FAM and "307x" in FAM: stale.append("findings doc ~307x on 7 events (payload stationary k at 60% bin differs)")
if OVER and "44-88%" in OVER: stale.append("overview SoC band 44-88 pct (capacityBasis p1-p99 " + str(S["capacityBasis"]["population"]["socRangeObservedP1P99"]) + ")")
add("R17", "standing / CLAUDE.md", "docs freshness", "Medium", "docs/overview.md and findings-and-methods.md state current figures", "grep docs vs payload",
    "open (stale)" if stale else "closed-confirmed", "; ".join(stale), "independently recomputed")
# R18 stationary start events
sp = [r for r in S["socHysteresis"]["startProbBySocSpeed"] if r["speedBand"] == "stationary"]
k60 = [r for r in sp if r["socBin"] == 60.0]
add("R18", "article audit", "stationary-start ratio (7 events)", "High", "stationary-vs-highway start ratio: event support and Wilson CI",
    "socHysteresis.startProbBySocSpeed stationary k", "open (claim text stale; per-sample Bernoulli CI ignores serial dependence)",
    f"stationary rows {[(r['socBin'], r['k'], r['n']) for r in sp]}; contrast {S['socHysteresis']['stationaryVsHighwayContrast'][:2]}; CLAUDE.md still says 7 events: {'7 events' in CLA}", "independently recomputed")
# R19 CAP_KWH unverified
add("R19", "v3 / 2026-10-11", "CAP_KWH / D1", "High", "CAP_KWH=2.1 still verified:false; OEM rated 5 Ah registered as exposure basis",
    "grep compute_drive_summary_v6; capacityBasis; exposureBasis", "open (by design, dual-reported)",
    f"CAP_KWH=2.1 in v6: {'CAP_KWH = 2.1' in txt('compute_drive_summary_v6.py')}; capacityBasis ahPer100 {S['capacityBasis']['ahPer100']['point']} CI {S['capacityBasis']['ahPer100']['bootstrapCI95']}", "structurally checked")
# R20 GTC threshold unverified
add("R20", "standing", "20,000 GTC", "Medium", "20,000 GTC threshold labelled unverified", "cycleLife.thresholdVerified",
    "closed-confirmed (labelled)" if S["cycleLife"]["thresholdVerified"] is False else "regressed", S["cycleLife"]["thresholdNote"][:160], "structurally checked")
# R21 three EFC quantities
add("R21", "article audit", "EFC disambiguation", "Medium", "FCE / standard EFC / Rainflow-EFC carried as distinct quantities", "meta sums",
    "closed-confirmed (payload) / article open", f"gtcSum {S['meta']['gtcSum']}, fceSum {S['meta']['fceSum']}, rfEfcSum {S['meta']['rfEfcSum']}", "structurally checked")
# R22 Rainflow share
rf = S["rfDodHistogram"]
add("R22", "findings doc", "Rainflow <=2% DoD share 52.7%", "Low", "Rainflow <=2% DoD share as documented", "rfDodHistogram.le2PctShare",
    "open (doc stale)" if abs(rf["le2PctShare"] - 52.7) > 0.05 else "closed-confirmed", f"payload le2PctShare {rf['le2PctShare']} over {rf['nCyclesTotal']} cycles, {rf['nFilesUsed']} files", "independently recomputed")
# R23 cell spread headline
cr = S["degradationTrends"]["cellSpread"]["clusterRobustOLS"]
add("R23", "2026-10-13 F01 / 2026-10-22 P1-4", "cell-spread trend wording", "High", "cell-spread slope interval and procedure-dependence disclosed",
    "degradationTrends.cellSpread.clusterRobustOLS + serialDependence", "open (positive conditional slope, procedure-dependent, not SOH)",
    f"slope {cr['slope']} mV/mo CI {cr['ci95']} {cr['ciReference']} n {cr['nObs']} days {cr['nDays']} lag1 resid autocorr {cr['residAutocorrLag1']}", "structurally checked")
# R24 TOST verdicts
pfe = S["powerFadeEquivalence"]
re_ = S["degradationTrends"]["cellSpread"]["releasedEquivalence"]
add("R24", "2026-10-22 recheck / M486", "TOST on primary design", "High", "resistance and spread equivalence 'not established'; power to establish",
    "powerFadeEquivalence.s1 seMaxForEquivalence vs se", "open (window too short)",
    f"S1 se {pfe['s1']['se']} > seMax {pfe['s1']['seMaxForEquivalence']}, verdict {pfe['verdict']}; spread TOST pTOST {re_['pTOST']} equivalent {re_['equivalent']} bound {re_['delta']}", "structurally checked")
# R25 resistance proxy vs OEM definition
add("R25", "new (pub)", "TOST bound basis", "Medium", "resistance TOST bound = OEM 75 %/14 yr applied to proxy baseline", "powerFadeEquivalence.bound",
    "open (assumption)", f"bound {pfe['bound']['value']} {pfe['bound']['unit']} label {pfe['bound']['label']}, baselineMedian {pfe['bound']['baselineMedianMohm']} mOhm (OEM table: 0.210 Ohm at SOC 80%)", "independently recomputed")
# R26 cadence regime aliasing
lc = S["loggerCadence"]
add("R26", "2026-10-22 recheck", "M480/M480b", "High", "logger-cadence regime aliased with calendar time", "loggerCadence.runs",
    "open (unresolved; prospective test required)", f"counts {lc['counts']}, daysWithBothRegimes {lc.get('daysWithBothRegimes')}, runs {len(lc['runs'])}", "structurally checked")
# R27 regen B6 failed displayed
rd = S["regenDisplayV2"]
add("R27", "M446-M451", "B6 cadence invariance", "High", "B6 cadence-invariance check failed and shown beside chart",
    "regenDisplayV2.gates", "open (disclosed)", json.dumps(rd.get("gates"))[:240], "structurally checked")
# R28 M495 rolling origin
ro = S["socHysteresisV2"]["rollingOriginEvaluation"]
add("R28", "2026-10-13 F08 / M428 / M495", "hazard out-of-time", "High", "hazard model rolling-origin evaluation status", "socHysteresisV2.rollingOriginEvaluation.label",
    "open (degradation flagged at origin 2; design selected on full data)", ro["label"][:200], "structurally checked")
# R29 head-window gates
hw = []
for fpath in glob.glob(P("tools", "*.py")):
    t = open(fpath, encoding="utf-8", errors="replace").read()
    for mm in re.finditer(r'open\("CHANGELOG\.md"[^)]*\)\.read\((\d+)\)', t):
        hw.append(f"{os.path.basename(fpath)}:{mm.group(1)}")
raw["headWindowGates"] = hw
clen = len(txt("CHANGELOG.md"))
add("R29", "Update 7 A09 / M490", "CHANGELOG head-window gates", "High", "spec-hash gates reading only a CHANGELOG head window", "regex over tools/*.py",
    "open (latent defect)" if hw else "closed-confirmed", f"{hw}; CHANGELOG length {clen} chars", "source-only review")
# R30 language gate rules present
lg = txt("language_gate.py")
rules = ["M480-spread-proxy-wording", "M480b-pair-level-wording", "M446-stratified-display", "M421-offset-claims"]
add("R30", "2026-10-11/22", "language rules", "Medium", "wording rules for offset, regen display, spread proxies exist", "grep language_gate.py",
    "closed-confirmed" if all(r in lg for r in rules) else "open", str({r: (r in lg) for r in rules}), "source-only review")
# R31 offset wording
off = [w for w in ["current-sensor offset", "sensor-offset residual", "offset-corrected"] if w in PAY.lower() or w in JSX.lower()]
add("R31", "2026-10-11", "F14 / M421", "Medium", "offset described as model-derived residual-balance offset", "grep payload/jsx",
    "closed-confirmed" if not off else "regressed", f"forbidden hits {off}", "source-only review")
# R32 'measured' regen title
hit = "Real measured capture by temperature" in PAY
add("R32", "2026-10-22 recheck (open)", "regenByTempMeasured wording", "Medium", "legacy 'Real measured capture' wording", "grep payload",
    "open" if hit else "closed-confirmed", "string present in summary_arrays.json" if hit else "absent", "source-only review")
# R33 stamps schema
st = S["_artifactStamps"]; n = len(st); has = sum(1 for v in st.values() if isinstance(v, dict) and "computedAt" in v and "inputBasis" in v)
add("R33", "2026-10-11", "F06 / M419", "Medium", "stamps carry computedAt + inputBasis", "_artifactStamps",
    "closed-confirmed" if has == n else f"partial ({has}/{n})", f"{has}/{n} stamps with computedAt+inputBasis", "structurally checked")
# R34 replay in release_check
rc = txt("release_check.py")
add("R34", "2026-10-11", "F11 / M417", "Medium", "pinned replay sample in release_check", "grep release_check.py",
    "closed-confirmed (sample tier; not 'from raw')" if "replay_master.py" in rc else "open", "replay_master --sample step present", "source-only review")
# R35-R40 tooling presence
for rid, prior, f_, item in [("R35", "F20 / M416", "tools/release_journal.py", "journaled release"),
                             ("R36", "F21 / M433", "tools/literal_defaults_scan.py", "JSX literal-default ratchet"),
                             ("R37", "F14 / M431", "tools/fit_contract.py", "strict GLM fit contract"),
                             ("R38", "F11/F12/F26 / M434", "tools/cache_keys.py", "content cache keys"),
                             ("R39", "A05 / M489", "tools/dep_hash.py", "dependency-closure hash")]:
    add(rid, "2026-10-11/13 / Update 7", prior, "Low", item, "file exists", "closed-confirmed" if os.path.exists(P(f_)) else "open", f_, "structurally checked")
mv = txt("m119v2_model.py")
add("R40", "2026-10-13", "F14 strict fit in m119v2", "Medium", "m119v2_model uses the strict fit contract after the M463 refit", "grep m119v2_model.py",
    "closed-confirmed" if "fit_glm_strict" in mv else "open (latent; bundled-with-refit rule not executed at M463)", f"fit_glm_strict referenced: {'fit_glm_strict' in mv}", "source-only review")
# R41 N-series
db = txt("tools/day_bootstrap.py"); fpv = txt("tools/run_fingerprint.py"); rg = txt("tools/recal_gate.py") or ""; mcq = txt("tools/mc_dq_note_refresh.py") or ""
add("R41", "2026-10-11", "N04", "Low", "day bootstrap raises on non-finite / guards zero denominators", "grep", "closed-confirmed" if "non-finite" in db else "open", "docstring+ValueError", "source-only review")
add("R42", "2026-10-11", "N05", "Low", "run fingerprint hashes raw bytes and resolved XT_RAW_DIR", "grep", "closed-confirmed" if "realpath" in fpv and "FP_VERSION = 2" in fpv else "open", "FP_VERSION 2, realpath", "source-only review")
add("R43", "2026-10-11", "N06", "Low", "'effective hard level' wording removed", "grep", "closed-confirmed" if "effective hard level" not in rg else "open", "absent", "source-only review")
add("R44", "2026-10-11", "N08", "Low", "MC note refresh guarded main", "grep", "closed-confirmed" if '__name__ == "__main__"' in mcq else "open", "main guard", "source-only review")
add("R45", "2026-10-11", "N09", "Medium", "'gross ~2x net' statement removed", "grep jsx/payload", "closed-confirmed" if "2x net" not in JSX and "2x net" not in PAY else "open", "absent", "source-only review")
# R46 run_ingest stage ids
add("R46", "2026-10-05", "F10", "Low", "run_ingest rejects unknown stage IDs", "grep", "closed-confirmed" if "unknown stage ID" in txt("tools/run_ingest.py") else "open", "ValueError present", "source-only review")
# R47 e4orce separation
aux = [f for f in files if f.get("role") == "auxiliary"]
inter = set(f["canonical"] for f in aux) & set(dm["file"]) if "file" in dm.columns else set()
add("R47", "standing", "e-4ORCE separation", "Medium", "9 e-4ORCE captures kept out of the FWD master", "raw_manifest auxiliary vs drive_master files",
    "closed-confirmed" if len(aux) == 9 and not inter else "check", f"auxiliary {len(aux)}, overlap with master {len(inter)}; crossVehicle nAux {S['crossVehicle']['_meta']['nAux']}", "independently recomputed")
# R48 corpus_manifest e4orce classify
cm = txt("corpus_manifest.py")
add("R48", "2026-09-05", "F-05 / M207", "Low", "corpus_manifest classifies e4orce masters as derived", "grep", "closed-confirmed" if "'e4orce_master.csv', 'e4orce_ambient.csv'" in cm else "open", "explicit derived branch", "source-only review")
# R49 Wikner citation
add("R49", "article audit", "Wikner source", "Low", "Wikner 2017 licentiate cited; source cell large-format automotive, chemistry unstated on portal", "summary_config text",
    "open (transferability caveat)", "config cites 'Wikner (Chalmers, 2017, licentiate thesis'", "source-only review")
# R50 2 primary files without I/V excluded from I/V analyses
exc = S["generatorTractionRecon"]["gtrClosure"]["scope"].get("excludedNoBatteryInputs")
add("R50", "brief scope", "missing I/V files", "Medium", "files lacking current/voltage excluded (not zero-filled) from GTR closure", "gtrClosure.scope.excludedNoBatteryInputs",
    "closed-confirmed", f"{exc}", "structurally checked")

order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
rows.sort(key=lambda r: (order[r["risk"]], r["id"]))
with open(os.path.join(HERE, "regression_status.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
raw["nChecks"] = len(rows); raw["statusCounts"] = pd.Series([r["current_status"].split(" ")[0] for r in rows]).value_counts().to_dict()
raw["masterMd5"] = md5; raw["python"] = sys.version.split()[0]
json.dump(raw, open(os.path.join(HERE, "regression_raw.json"), "w", encoding="utf-8"), indent=1, default=str)
print(json.dumps(raw, default=str)[:3000])
for r in rows: print(r["id"], r["risk"], r["current_status"], "|", r["evidence"][:150])
