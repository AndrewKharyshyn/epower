#!/usr/bin/env python3
"""Ingestion core (protocol steps 1-5, spec: analyses/M300_ingest_core_spec.md).

Additive, idempotent ingestion of NEW raw drive CSVs. Never calls run_pipeline() (no full reprocess, no ML refit drift).

Usage: python tools/ingest_core.py [--dry-run] [--recompute-m119v2] [--ack-estimator-change REASON] [--ack-recalibration REASON]      (run from anywhere; works in the repo root)
Exit codes: 0 ok / no-op, 1 gate failed (nothing written, backups restored), 2 usage/setup error.
Writes (only on success): drive_master.csv, raw_manifest.json (append-only), summary_config.json (determinism block),
summary_arrays.json, tools/ingest_core_report.json. Backups of every file it touches: runs/ingest_core_<ts>/backup/.

Order (differs from the docstring of the stub on purpose; each step depends only on earlier ones):
 1. new-file detection; analyze_bytes per NEW file; append+sort; postprocess_master; restore the 16 ML/domain columns for
    pre-existing rows; GATE: ML16 0/16 diffs AND every pre-existing row unchanged in every column.
 2. raw_manifest.json: APPEND records for the new files (existing records/hashes untouched - owner decision 2026-09-29,
    raw/ treated as original; a full corpus_manifest.build() would overwrite them with this checkout's hashes).
 3. determinism_check.build(new master) -> summary_config.json auditMetadata.determinism AND summary_arrays.json determinism.
 4. build_summary_arrays(dm, loader, with_raw=True, raw_dir=<raw_only staging>, prev_arrays=<current>,
    recompute_energy_mc=True, recompute_m119v2=<flag, default False>, config forwarded exactly as run_pipeline does).
 5. crosscheck_vehicles.inject() + crosscheck_events.inject() (both MD5-assert drive_master.csv unchanged).
Downstream stages (post_steps, seasonal, cohort_arrays, build_html, jsdom, release_check) are separate stages in
tools/ingest_stages.json.

Raw staging: the code base loads raw files by the drive_master 'file' key, but this checkout stores 'YYYY-MM-DD HH-MM-SS.csv'
(space). A git-ignored raw_only/ directory of symlinks named by the master keys bridges the two."""
import argparse, datetime as dt, glob, hashlib, json, os, re, shutil, sys, traceback

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

ML16 = ['drive_cluster_k3', 'iso_outlier', 'iso_score', 'lof_score', 'f_iso', 'f_lof', 'f_mad', 'f_domain', 'ens_outlier',
        'f_domain_2p', 'f_iso_i', 'f_lof_i', 'f_mad_i', 'ens_invalid', 'ens_extreme', 'ens_outlier_v2']
OUT_FILES = ["drive_master.csv", "raw_manifest.json", "summary_config.json", "summary_arrays.json", "battery_temp_extremes.csv", "ah_throughput.csv", "ah_throughput_summary.json", "throughput_c1.csv", "throughput_c1_summary.json", "drive_mass.csv", "drive_mass_meta.json", "signal_representation.json"]   # M422: the Ah sidecar is written inside this step
STAGING = os.path.join(ROOT, "raw_only")


RESOLUTION = {}         # M707 (B3): raw_resolver summary (aliases, digests) of this run, copied into the report
GATED_SHA = {}          # path -> sha256 of the bytes the plausibility gate saw (TOCTOU guard: ingest must read the same bytes)
CARRIED = []
INHERITED_NOTES = []
EST_CHANGES = []
EST_VALIDITY_NOTES = []          # M614 (R1): changes of the mixed-model validity flags are reported here, never a stop
RECAL = {}
RUN = {"dir": None, "raw_dir": None}
SUB_INFO = {}           # M835 (R8): outcome of the sub-checkpoint of the arrays build (hit / key / notes), copied into the report
PHASES, _T = [], {"t0": None}


def mark(name):
    """M610a (spec C1): wall-clock of the phase that just ended (instrumentation only: no behaviour change). Written to the report and to runs/ingest_core_<ts>/phases.json."""
    import time
    now = time.time()
    if _T["t0"] is not None:
        PHASES.append({"phase": name, "seconds": round(now - _T["t0"], 1)})
    _T["t0"] = now


class Gate(Exception):
    pass


def _atomic(path, writer):
    """Write to a temp file in the same directory, then os.replace (no truncated target on a crash)."""
    tmp = path + ".tmp"
    writer(tmp)
    os.replace(tmp, path)


def write_json(path, obj, **kw):
    def w(t):
        with open(t, "w", encoding="utf-8") as f:
            json.dump(obj, f, **kw)
    _atomic(path, w)


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def digits(name):
    return re.sub(r"\D", "", os.path.basename(name).rsplit(".", 1)[0])


def master_key(basename):
    """'file' key for a NEW drive, following the latest master rows: names use '_' as the date/time separator."""
    return basename.replace(" ", "_")


def raw_index(raw_dir):
    """M707 (B3): through the one typed resolver (byte-identical aliases accepted and recorded, differing bytes under one timestamp key raise RawConflict)."""
    import raw_resolver as RR
    return RR.resolve(raw_dir, os.path.join(ROOT, "raw_manifest.json")).index


def _link(src, dst):
    """Symlink raw_only/<key> -> raw file; on Windows without the symlink privilege (WinError 1314) fall back to a hardlink
    (same volume, read-only share of the same bytes), then to a copy. raw_only/ is git-ignored and rebuilt each run."""
    try:
        os.symlink(src, dst)
    except OSError:
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)


def stage_raw(dm_files, new_map, raw_dir, e4_files):
    """Symlink raw_only/<master key> -> real raw file. Returns the staging dir."""
    raw_dir = os.path.abspath(raw_dir)
    if os.path.isdir(STAGING):
        shutil.rmtree(STAGING)
    os.makedirs(STAGING)
    idx = raw_index(raw_dir)
    for f in dm_files:
        real = idx.get(digits(f))
        if real is None:
            raise Gate(f"raw file for master row {f} not found in {raw_dir}")
        _link(real, os.path.join(STAGING, f))
    for key, real in new_map.items():
        _link(real, os.path.join(STAGING, key))
    for f in e4_files:                                  # e-4ORCE / comparison files keep their raw names
        if os.path.exists(os.path.join(raw_dir, f)):
            _link(os.path.join(raw_dir, f), os.path.join(STAGING, f))
    for f in os.listdir(raw_dir):
        if "_comparison" in f.lower() and not os.path.exists(os.path.join(STAGING, f)):
            _link(os.path.join(raw_dir, f), os.path.join(STAGING, f))
    shutil.copy(os.path.join(ROOT, "raw_manifest.json"), os.path.join(STAGING, "raw_manifest.json"))
    return STAGING


def detect_new(dm, raw_dir):
    import raw_resolver as RR
    try:
        RESOLUTION["summary"] = RR.resolve(raw_dir, os.path.join(ROOT, "raw_manifest.json")).summary()    # M707 (B3): a timestamp key with different bytes is a STOP, never a silent pick
    except RR.RawConflict as ex:
        raise Gate(str(ex))
    import compute_drive_summary_v6 as v6
    import corpus_manifest as cm
    files = sorted(glob.glob(os.path.join(raw_dir, cm.RAW_GLOB)))
    kept = v6._select_canonical_cohort(files, raw_dir, manifest_path=os.path.join(ROOT, "raw_manifest.json"),
                                       strict=False, verbose=False)
    have = {cm._canonical(f) for f in dm["file"].astype(str)}
    return [f for f in kept if cm._canonical(os.path.basename(f)) not in have]


def read_gated(path):
    """Read a NEW raw file and verify it is byte-identical to what the plausibility gate checked."""
    b = open(path, "rb").read()
    want = GATED_SHA.get(path)
    if want is not None and hashlib.sha256(b).hexdigest() != want:
        raise Gate(f"{os.path.basename(path)} changed after the plausibility gate checked it (TOCTOU)")
    return b


def step1_master(dm_old, new_paths):
    import pandas as pd
    import compute_drive_summary_v6 as v6
    rows = []
    for p in new_paths:
        r = v6.analyze_bytes(read_gated(p), master_key(os.path.basename(p)))
        d, tm = v6._date_from_name(p)
        r.setdefault("date", d)
        r.setdefault("time_start", r.get("time_start") or tm)
        rows.append(r)
    new_df = pd.DataFrame(rows)
    merged = pd.concat([dm_old, new_df], ignore_index=True, sort=False)
    merged = merged.sort_values(["date", "time_start"], kind="stable").reset_index(drop=True)
    out = v6.postprocess_master(merged, verbose=False)
    dm_new = out[0] if isinstance(out, tuple) else out
    # ---- restore ML16 for pre-existing rows (archived values preferred), keyed by file
    old = dm_old.set_index("file")
    is_old = dm_new["file"].isin(old.index)
    for c in ML16:
        if c in dm_new.columns and c in old.columns:
            dm_new.loc[is_old, c] = old[c].reindex(dm_new.loc[is_old, "file"]).values
    # ---- M312: the Huber spread adjustment must be a function of the PUBLISHED (restored) ens_outlier_v2, not of the refit one used inside postprocess_master
    dm_new, _m19b = v6.m19b_huber_adjust(dm_new)
    # ---- M930c (audit item 7): NEW rows get the distance provenance label from their own odometer endpoints (tools/distance_source.py); pre-existing rows are never touched here (they stay under the 0-diff gate below)
    import distance_source as _ds
    if "distance_source" not in dm_new.columns:
        dm_new["distance_source"] = None
    _ds_unres = []
    for _i in dm_new.index[~is_old.values if hasattr(is_old, "values") else ~is_old]:
        if dm_new.at[_i, "distance_source"] is None or str(dm_new.at[_i, "distance_source"]) in ("", "nan", "None"):
            dm_new.at[_i, "distance_source"] = _ds.derive({"odo_start": dm_new.at[_i, "odo_start"], "odo_end": dm_new.at[_i, "odo_end"], "distance_km": dm_new.at[_i, "distance_km"]})
            if dm_new.at[_i, "distance_source"] is None:   # M930c R3: an unresolved new row stays in the corpus (M919); it is flagged in the ingest report, not a gate failure
                _ds_unres.append(str(dm_new.at[_i, "file"]))
    # ---- GATES (compare through CSV text, exactly what lands on disk)
    tmp = os.path.join(ROOT, "runs", "_ingest_core_tmp_master.csv")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    dm_new.to_csv(tmp, index=False)
    chk = pd.read_csv(tmp, low_memory=False, dtype=str, keep_default_na=False)
    ref = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False, dtype=str, keep_default_na=False)
    chk_old = chk[chk["file"].isin(ref["file"])].reset_index(drop=True)
    ref = ref.set_index("file").loc[chk_old["file"]].reset_index()
    cols = [c for c in ref.columns if c in chk_old.columns]
    diffs = {c: int((ref[c] != chk_old[c]).sum()) for c in cols if (ref[c] != chk_old[c]).any()}
    ml_diffs = {c: n for c, n in diffs.items() if c in ML16}
    missing_cols = [c for c in ref.columns if c not in chk.columns]
    if len(chk_old) != len(ref) or missing_cols:
        raise Gate(f"pre-existing rows lost or columns dropped: rows {len(chk_old)}/{len(ref)}, missing {missing_cols}")
    if ml_diffs:
        raise Gate(f"ML16 restore not byte-exact: {ml_diffs}")
    if diffs:
        import recal_gate as rg
        unlisted = {c: n for c, n in diffs.items() if c not in rg.RECAL_COLS}
        if unlisted:                                   # incl. implied_offset_A_drive (per-drive, must be invariant): hard fail, no ack
            raise Gate(f"pre-existing rows changed outside the recalibration allow-list (non-ML columns): {unlisted}")
        if RUN["dir"]:                                 # candidate (NOT canonical) master kept for audit of the new rows
            dm_new.to_csv(os.path.join(RUN["dir"], "candidate_master.csv"), index=False)
        rec, hard = rg.evaluate(dm_old, dm_new, diffs)
        rec["pre_ingest_master_md5"] = md5(os.path.join(ROOT, "drive_master.csv"))
        rec["pre_ingest_archive"] = os.path.relpath(os.path.join(RUN["dir"], "backup", "drive_master.csv"), ROOT) if RUN["dir"] else None
        RECAL.update(rec)
        if RUN["dir"]:
            write_json(os.path.join(RUN["dir"], "recalibration.json"), rec, indent=1)
        if hard and not ACK["recal"]:
            raise Gate(f"corpus-refit recalibration HARD FLAG {hard} (blind audit + Director; rerun with --ack-recalibration REASON); see recalibration.json")
    os.remove(tmp)
    return dm_new, {"ml16_diffs": f"{len(ml_diffs)}/16", "preexisting_row_diffs": 0, "distance_source_unresolved": _ds_unres}


def step2_manifest(new_paths, dm_files_all):
    import corpus_manifest as cm
    man = json.load(open(os.path.join(ROOT, "raw_manifest.json"), encoding="utf-8"))
    have = {r["record_id"] for r in man["files"]}
    added = []
    for p in new_paths:
        base = os.path.basename(p)
        role, mode, reason = cm._classify(base)
        canon = cm._canonical(base)
        if role != "canonical" or canon in have:
            continue
        sha, nbytes, rows = cm._sha256_and_rows(p)
        added.append({"record_id": canon, "raw_name": master_key(base), "canonical": canon, "sha256": sha,
                      "normHash": cm._norm_hash(p), "bytes": nbytes, "rows": rows, "role": "canonical", "mode": mode,
                      "exclusion_reason": ""})
    man["files"].extend(added)
    man["files"].sort(key=lambda r: r["raw_name"] or "~")   # published order = sorted by raw_name
    recs = man["files"]
    canon = [r for r in recs if r["role"] == "canonical"]
    roles = {}
    for r in recs:
        roles[r["role"]] = roles.get(r["role"], 0) + 1
    man["corpusHash"] = hashlib.sha256("".join(sorted(r["sha256"] for r in canon)).encode()).hexdigest()
    man["contentHash"] = hashlib.sha256("".join(sorted(r["normHash"] for r in canon)).encode()).hexdigest()
    man["roles"] = roles
    integ = man["integrity"]
    integ.update({"nCanonical": roles.get("canonical", 0), "nMasterRows": len(dm_files_all),
                  "nFilesOnDisk": max(integ.get("nFilesOnDisk", 0), 0) + len(added)})
    integ["oneToOneCanonical"] = integ["clean"] = (integ["nCanonical"] == integ["nMasterRows"]
                                                   and not roles.get("orphan") and not roles.get("missing"))
    snap = dt.datetime.now(dt.timezone.utc)
    man["parentSnapshot"] = man.get("snapshotId")
    man["snapshotId"] = f"{snap.strftime('%Y-%m-%d')}_{man['corpusHash'][:16]}"
    man["generatedUtc"] = snap.isoformat()
    man["appendOnlyNote"] = ("M301 ingest_core: records appended for new files only; existing records and hashes untouched "
                             "(raw/ treated as original by owner decision 2026-09-29).")
    if not integ["clean"]:
        raise Gate(f"manifest not 1:1 with master after append: {integ}")
    return man, [r["record_id"] for r in added]


def step3_determinism(master_path):
    import determinism_check as dc
    block, full = dc.build(master_path)
    return block, full


# Additive leaves that on-demand studies splice INTO a block the arrays build recomputes (the top-level rule below cannot see them).
# They are carried when the fresh block lacks them. M460: evTraction.detectorSensitivity (M432) and evTraction.zeroFuelVariant (M460) are written by
# tools/m432_splice.py / tools/m460_splice.py and refreshed only on demand.
# M463: socHysteresisV2.outOfTimeEvaluation (M428 study record, own basis), .deferredBacklog and .bootstrap are additive/record leaves of the M119-v2 block that an
# explicit refit (recompute_m119v2=True) rebuilds without; carried when the fresh block lacks them (the leaf guard caught their loss at the first refit since M428).
NESTED_CARRIED = (("evTraction", "detectorSensitivity"), ("evTraction", "zeroFuelVariant"),
                  ("socHysteresisV2", "outOfTimeEvaluation"), ("socHysteresisV2", "deferredBacklog"), ("socHysteresisV2", "bootstrap"),
                  ("socHysteresisV2", "rollingOriginEvaluation"), ("socHysteresisV2", "prospectiveProtocol"))      # M495: on-demand rolling-origin record and the frozen-fit protocol


def carry_forward(arrays, prev):
    """Top-level keys the arrays build does not produce (GTR, seasonalCharts, cohort*, records*, registry, crossVehicle,
    masterRefitAudit...) are owned by downstream stages/scripts. Carry the previous block forward so those stages
    (apply_m284_post.sh, fuel_recon/refresh_gtr_headline, seasonal chain) can refresh them instead of crashing.
    Returns the carried key names (recorded in the report: these blocks are STALE until their stage has run)."""
    carried = sorted(k for k in prev if k not in arrays)
    for k in carried:
        arrays[k] = prev[k]
    for parent, key in NESTED_CARRIED:                      # M460: nested additive leaves of recomputed blocks
        pb, ab = prev.get(parent), arrays.get(parent)
        if isinstance(pb, dict) and isinstance(ab, dict) and key in pb and key not in ab:
            ab[key] = pb[key]
            carried.append(parent + "." + key)
    stamps = arrays.setdefault("_artifactStamps", {})
    pst = prev.get("_artifactStamps") or {}
    for k in carried:                                   # provenance stamps travel with their blocks
        if k not in stamps and k in pst:
            stamps[k] = pst[k]
    # Blocks the build DID recompute keep their history note when the fresh stamp has none (post-step scripts such as
    # records_resistance.py append to / rewrite that note and expect it to exist). Values/hash/time stay fresh.
    inherited = []
    for k, s in stamps.items():
        if isinstance(s, dict) and "computationStatusNote" not in s and "computationStatusNote" in (pst.get(k) or {}):
            s["computationStatusNote"] = pst[k]["computationStatusNote"]
            inherited.append(k)
    INHERITED_NOTES[:] = sorted(inherited)
    return carried


def estimator_gate(prev, arrays, ack=None):
    """M307/F5, relaxed by M614 (spec analyses/M614_spec.md Rev 1, R1): a degradation metric whose HEADLINE estimator (`primaryEstimator`) or headline rule (`headlineEstimatorRule`)
    changed vs the previous arrays aborts the ingestion unless acknowledged (--ack-estimator-change "<reason>"). Since M614 the headline is the cluster-robust OLS for every
    metric, so a change of the mixed-effects validity flags (`mixedEffects.degenerate`, `valid`) no longer stops an ingestion: it only describes the sensitivity fit and is
    appended to EST_VALIDITY_NOTES for the report (RELAXATION of the M307 gate, which also stopped on a `degenerate` change). Returns the list of blocking changes."""
    changes = []
    EST_VALIDITY_NOTES[:] = []
    pd_, ad = (prev.get("degradationTrends") or {}), (arrays.get("degradationTrends") or {})
    for m, a in ad.items():
        p = pd_.get(m)
        if not isinstance(a, dict) or not isinstance(p, dict) or "primaryEstimator" not in a:
            continue
        pe, ae = p.get("primaryEstimator"), a.get("primaryEstimator")
        pr, ar = p.get("headlineEstimatorRule"), a.get("headlineEstimatorRule")
        pdg = bool((p.get("mixedEffects") or {}).get("degenerate", False))
        adg = bool((a.get("mixedEffects") or {}).get("degenerate", False))
        if pe != ae or pr != ar:
            changes.append({"metric": m, "primaryEstimator": [pe, ae], "headlineEstimatorRule": [pr, ar], "mixedEffectsDegenerate": [pdg, adg]})
        else:
            pm, am = (p.get("mixedEffects") or {}), (a.get("mixedEffects") or {})
            fields = {"degenerate": [pdg, adg], "valid": [pm.get("valid"), am.get("valid")], "validity": [pm.get("validity"), am.get("validity")], "reCovarianceSingular": [pm.get("reCovarianceSingular"), am.get("reCovarianceSingular")]}
            if any(v[0] != v[1] for v in fields.values()):
                EST_VALIDITY_NOTES.append({"metric": m, "mixedEffectsDegenerate": [pdg, adg], "mixedEffectsValid": fields["valid"], "changed": sorted(k for k, v in fields.items() if v[0] != v[1]), "fields": fields})
    if changes and not ack:
        raise Gate(f"estimator fallback/change vs previous arrays (needs --ack-estimator-change \"<reason>\"): {changes}")
    return changes


ACK = {"reason": None, "recal": None}

# M651 (P-07): generic carry of previous leaves the builder does not produce (deny-list instead of the NESTED_CARRIED allow-list alone).
# Denied: `_artifactStamps` (the stamp stages own hash / time / basis; a carried stamp would be stale) and any path containing a list index (an element of a list cannot be matched by position
# after a rebuild; those leaves keep being restored by their own stages and stay visible in the early leaf_guard report). Leaves covered by a declared leaf_guard rule are expected losses and are not carried.
CARRY_DENY_TOP = ("_artifactStamps",)
CARRIED_LEAVES = []


def carry_lost_leaves(arrays, prev, rules):
    """Copy, from the previous payload into the fresh one, every subtree whose leaves the builder did not produce and that no declared rule expects to vanish. The copy is taken at the
    highest missing dict node (its parent exists in the fresh payload), so a missing branch is carried whole. Returns the sorted list of carried node paths (reported, NOT stored in the arrays).
    Carried values are the previous values (stale until the owning stage has run), like the top-level carry."""
    import copy
    import leaf_guard as LG
    cur_nodes = LG.nodes(arrays)
    carried = set()
    for p in LG.leaves(prev):
        if p in cur_nodes or not p or p[0] in CARRY_DENY_TOP or any(isinstance(x, int) for x in p):
            continue
        if any((r := LG.match(rl["pathTemplate"], p, bool(rl.get("matchPrefix")))) is not None and LG.CONDITIONS[rl["condition"]](prev, arrays, p, r, rl) for rl in rules):
            continue
        k = next(i for i in range(1, len(p) + 1) if p[:i] not in cur_nodes)      # shortest missing prefix
        parent = LG.get(arrays, p[:k - 1])
        if isinstance(parent, dict):
            carried.add(p[:k])
    out = []
    for node in sorted(carried, key=len):
        if any(node[:len(c)] == c for c in out):
            continue
        LG.get(arrays, node[:-1])[node[-1]] = copy.deepcopy(LG.get(prev, node))
        out.append(node)
    return sorted("/".join(map(str, c)) for c in out)


def estimator_gate_keep(prev, arrays, ack=None, run_dir=None):
    """M649 (P-03): estimator_gate, but when it stops the freshly computed arrays are written to <run_dir>/candidate_summary_arrays.json first (NOT canonical;
    summary_arrays.json is restored from the backup by main), so a stop on an unacknowledged estimator change no longer discards ~10 minutes of computation
    and the change can be reviewed on the candidate. The Gate is re-raised unchanged."""
    try:
        return estimator_gate(prev, arrays, ack)
    except Gate:
        if run_dir and os.path.isdir(run_dir):
            write_json(os.path.join(run_dir, "candidate_summary_arrays.json"), arrays)
        raise


def _raw_listing(d):
    """(name, size, sha256) of the effective raw directory (XT_RAW_DIR may point outside the checkout; the environment part of the key lists only ROOT/raw). M929 (D1): by content, not by mtime."""
    import raw_identity as RI
    return RI.raw_listing_identity(d)


def _function_source(name):
    """M991: the source of one function of this file (part of the cached build's key: how the builder is called)."""
    import ast
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        text = f.read()
    node = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.get_source_segment(text, node)


def step4_arrays(dm, raw_stage, recompute_m119v2):
    import compute_summary_arrays as csa
    import drive_raw_cache as drc
    cfg = json.load(open(os.path.join(ROOT, "summary_config.json"), encoding="utf-8"))
    prev = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))

    def loader(fn):
        with open(os.path.join(raw_stage, fn), "rb") as f:
            return f.read()
    drc.add_missing(list(dm["file"].astype(str)), raw_stage, verbose=False)
    # M990: every master drive needs its estimated-mass row before the build (append-only; import a supplied cloud export first, a row once written is frozen)
    import drive_mass
    if drive_mass.main([]):
        raise SystemExit("STOP drive_mass: the estimated-mass table could not be extended")
    def build():
        return csa.build_summary_arrays(
            dm, loader, with_raw=True, odometer_km=cfg.get("vehicle", {}).get("odometerKm"),
            seasonal_cfg=cfg.get("seasonalAssumptions"), ambient_by_drive=cfg.get("ambientByDrive"),
            frame_loader=drc.make_frame_loader(raw_dir=raw_stage), session_cfg=cfg, raw_dir=raw_stage,
            recompute_m119v2=recompute_m119v2, prev_arrays=prev, recompute_energy_mc=True)
    # M835 (R8): the pure build (about 45 of the 50 minutes of this stage) is cached by a key over the whole data state, the closure code hash, the environment and these arguments; the gates and carries below always run.
    # The cache machinery is output-transparent (a hit reproduces the computed tree and result byte for byte; tests/synthetic/test_core_subcheckpoint.py); it is a plain import so that this script keeps no dynamic import (that would widen the narrowed leaf_guard view, M829).
    import core_subcheckpoint as CSC
    arrays, _info = CSC.run_cached(ROOT, "ingest_core", {"recompute_m119v2": bool(recompute_m119v2), "recompute_energy_mc": True, "newFileSha256": sorted(GATED_SHA.values()), "rawListing": _raw_listing(RUN.get("raw_dir")), "stagingEntries": sorted(os.listdir(raw_stage)) if os.path.isdir(raw_stage) else [],
                                                  "caller": _function_source("step4_arrays"), "massMode": os.environ.get("XT_MASS_MODE")}, build, builder=("compute_summary_arrays.py", "tools/drive_raw_cache.py"),
                                    watch=prev, enabled=not os.environ.get("XT_INGEST_NO_SUBCHECKPOINT"))
    SUB_INFO.update(_info)
    arrays = CSC.canonical(arrays)      # M983: a fresh build keeps int dict keys; carry_lost_leaves would then add the previous string-key values beside them, and on load the stale ones win
    if (arrays.get("energyUncertaintyMC") or {}).get("recomputeMode") != "fresh":
        raise Gate("energyUncertaintyMC.recomputeMode != 'fresh' (recompute_energy_mc must run on every ingestion)")
    if (cfg.get("sessions") or cfg.get("sessionGroups")) and not arrays.get("sessionLedgerAudit"):
        raise Gate("sessionLedgerAudit is null although config declares sessions (P0-14)")
    mark("step4_compute_arrays")
    EST_CHANGES[:] = estimator_gate_keep(prev, arrays, ACK["reason"], RUN["dir"])
    mark("estimator_gate")
    CARRIED[:] = carry_forward(arrays, prev)   # reported by main(); NOT stored in the arrays file
    CARRIED_LEAVES[:] = carry_lost_leaves(arrays, prev, [])      # M651 (P-07); M991: the declared loss rules are applied late (stage prune_carried), so a rule edit does not restart this stage
    return arrays


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--raw-dir", default=os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw"))
    ap.add_argument("--recompute-m119v2", action="store_true")
    ap.add_argument("--ack-recalibration", metavar="REASON", default=os.environ.get("XT_ACK_RECALIBRATION") or None, help="acknowledge a recalibration HARD flag after blind audit + Director review (recorded)")
    ap.add_argument("--ack-estimator-change", metavar="REASON", default=os.environ.get("XT_ACK_ESTIMATOR_CHANGE") or None, help="acknowledge a changed degradation primary estimator (recorded in the report)")
    a = ap.parse_args()
    ACK["reason"] = a.ack_estimator_change
    mark("start")
    ACK["recal"] = a.ack_recalibration
    RUN["raw_dir"] = a.raw_dir
    import pandas as pd
    report = {"tool": "ingest_core", "started": dt.datetime.now(dt.timezone.utc).isoformat(), "raw_dir": a.raw_dir}
    dm_old = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    report["rows_before"], report["md5_before"] = len(dm_old), md5(os.path.join(ROOT, "drive_master.csv"))
    new_paths = detect_new(dm_old, a.raw_dir)
    report["rawResolution"] = RESOLUTION.get("summary")
    report["new_files"] = [os.path.basename(p) for p in new_paths]
    mark("load_master_detect_new")
    rpath = os.path.join(ROOT, "tools", "ingest_core_report.json")
    if not new_paths:
        report.update(status="noop", rows_after=len(dm_old), md5_after=report["md5_before"])
        json.dump(report, open(rpath, "w", encoding="utf-8"), indent=1)
        print(json.dumps(report, indent=1)); return 0
    # M308 input-plausibility gate (fail closed): a flagged NEW file is quarantined = the whole ingestion stops, nothing is written,
    # nothing is repaired. Andrii decides (Director review before any flagged file is ingested).
    import plausibility_gate as pg
    gate = [pg.check_path(p) for p in new_paths]
    report["plausibility_checked"] = sum(1 for r in gate if r["checked"])
    # M907: an owner-signed ack (XT_ACK_PLAUSIBILITY, sha256 + rule + count + exact values; R1 only) lifts the quarantine of exactly those flags;
    # the flags stay in the report (plausibility_acked), raw bytes are untouched, any unmatched flag still quarantines.
    quarantined, acked = pg.apply_ack(gate, pg.load_ack(os.environ.get("XT_ACK_PLAUSIBILITY")))
    report["quarantined"] = quarantined
    report["plausibility_acked"] = acked
    report["plausibility_unchecked"] = [r["file"] for r in gate if not r["checked"]]   # no usable Max/Min cell-voltage data: NOT gated (schema-drift visibility)
    report["plausibility_partial"] = [{"file": r["file"], "untestedChannels": r["untestedChannels"]} for r in gate if r.get("partial")]   # GateA2: a channel without a usable R2 test (visibility, not a quarantine)
    for p, r in zip(new_paths, gate):
        GATED_SHA[p] = r["sha256"]
    mark("plausibility_gate")
    if quarantined:
        report["status"] = "quarantined"
        report["note"] = "input-plausibility gate (M308) flagged new file(s); nothing ingested and no corpus file written (only this report); Andrii/Director decide"
        json.dump(report, open(rpath, "w", encoding="utf-8"), indent=1)
        print(json.dumps(report, indent=1)); return 1
    if a.dry_run:
        report["status"] = "dry_run"
        print(json.dumps(report, indent=1)); return 0

    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bdir = os.path.join(ROOT, "runs", f"ingest_core_{ts}", "backup")
    os.makedirs(bdir)
    RUN["dir"] = os.path.dirname(bdir)
    for f in OUT_FILES:
        shutil.copy2(os.path.join(ROOT, f), bdir)
    try:
        dm_new, g1 = step1_master(dm_old, new_paths)
        report.update(g1)
        mark("step1_master_ml16")
        new_map = {master_key(os.path.basename(p)): p for p in new_paths}
        e4 = [f for f in os.listdir(a.raw_dir) if f.lower().startswith("e4orce_") and f.lower() not in ("e4orce_master.csv", "e4orce_ambient.csv")]
        stage = stage_raw(list(dm_old["file"].astype(str)), new_map, a.raw_dir, e4)
        mark("stage_raw")
        man, added = step2_manifest(new_paths, dm_new["file"])
        report["manifest_records_added"] = added
        mark("step2_manifest")
        # master written first (determinism + arrays + crosschecks read it from disk)
        _atomic(os.path.join(ROOT, "drive_master.csv"), lambda t: dm_new.to_csv(t, index=False))
        write_json(os.path.join(ROOT, "raw_manifest.json"), man, indent=1, ensure_ascii=False)
        block, _ = step3_determinism(os.path.join(ROOT, "drive_master.csv"))
        cfg = json.load(open(os.path.join(ROOT, "summary_config.json"), encoding="utf-8"))
        cfg.setdefault("auditMetadata", {})["determinism"] = block
        write_json(os.path.join(ROOT, "summary_config.json"), cfg, ensure_ascii=False, indent=1)
        mark("step3_determinism")
        dm_disk = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
        # battery_temp_extremes.csv must cover the CURRENT corpus before the arrays build (else compute_summary_arrays._records()
        # silently omits the two battery-temperature-minimum rows: row count != len(dm)).
        import battery_temp_extremes as bte
        _atomic(os.path.join(ROOT, "battery_temp_extremes.csv"), lambda t: bte.raw_pass(dm_disk, stage).to_csv(t, index=False))
        mark("battery_temp_extremes")
        # M422 (rehearsal finding): the arrays build normalises exposure on the rated 5 Ah reference (M415) and its coverage gate needs a sidecar Ah value for EVERY master drive; the
        # sidecar used to be built by the later ah_throughput stage, so a first ingestion of new drives failed here (ExposureCoverageError: 20 drives with a finite gtc and no Ah). The
        # sidecar is incremental by raw sha256, reads the staged raw_only/ view written above and the manifest written above, and the ah_throughput stage stays in the list as an idempotent re-check.
        import ah_throughput as AH
        if AH.main([]) != 0:
            raise Gate("Ah-throughput sidecar did not reach status ok for the new corpus (M422)")
        mark("ah_throughput")
        import throughput_c1 as TC1     # M999 (M951): the second integration rule's sidecar, needed by every rule-aware reader in the arrays build
        if TC1.main([]) != 0:
            raise Gate("throughput sidecar (throughput_c1.csv) did not reproduce the master under the released rule (M999)")
        mark("throughput_c1")
        arrays = step4_arrays(dm_disk, stage, a.recompute_m119v2)
        mark("step4_post")
        arrays["determinism"] = block
        write_json(os.path.join(ROOT, "summary_arrays.json"), arrays, ensure_ascii=False, indent=1)
        mark("write_arrays")
        import crosscheck_vehicles as cv, crosscheck_events as ce
        m0 = md5(os.path.join(ROOT, "drive_master.csv"))
        cv.inject(arrays_path=os.path.join(ROOT, "summary_arrays.json"), master_csv=os.path.join(ROOT, "drive_master.csv"),
                  e4_master=os.path.join(ROOT, "e4orce_master.csv"), verbose=False)
        ce.inject(arrays_path=os.path.join(ROOT, "summary_arrays.json"), master_csv=os.path.join(ROOT, "drive_master.csv"),
                  e4_master=os.path.join(ROOT, "e4orce_master.csv"), raw_dir=stage, verbose=False)
        if md5(os.path.join(ROOT, "drive_master.csv")) != m0:
            raise Gate("crosscheck inject changed drive_master.csv")
        mark("crosscheck_inject")
        report["coreSubCheckpoint"] = dict(SUB_INFO)
        report.update(carried_forward_keys_stale_until_stage_runs=list(CARRIED), carried_leaf_nodes_stale_until_stage_runs=list(CARRIED_LEAVES), stamp_notes_inherited=list(INHERITED_NOTES), estimator_validity_notes=list(EST_VALIDITY_NOTES), estimator_changes_acknowledged={"changes": list(EST_CHANGES), "reason": ACK["reason"]}, recalibration=({"soft_flags": RECAL.get("soft_flags"), "hard_flags": RECAL.get("hard_flags"), "acknowledged": ACK["recal"]} if RECAL else None), status="ok", rows_after=len(dm_disk), md5_after=m0, backup=os.path.relpath(bdir, ROOT))
        # M324 GateA2: per-file signal-representation record (additive, atomic; written last so a failed earlier step leaves no orphan entry)
        import signal_representation as sr
        sr_added, sr_same, _ = sr.write_entries(
            os.path.join(ROOT, "signal_representation.json"),
            {master_key(os.path.basename(p)): sr.build_record(read_gated(p), g) for p, g in zip(new_paths, gate)})
        report["signal_representation"] = {"added": sr_added, "unchanged": sr_same}
        mark("signal_representation")
        rc = 0
    except BaseException as ex:   # incl. KeyboardInterrupt/SystemExit: never leave a partial write
        for f in OUT_FILES:
            shutil.copy2(os.path.join(bdir, f), os.path.join(ROOT, f))
        report.update(status="gate_failed" if isinstance(ex, Gate) else "error", error=repr(ex),
                      trace=None if isinstance(ex, Gate) else traceback.format_exc()[-1500:], restored_from=os.path.relpath(bdir, ROOT))
        rc = 1
    finally:
        shutil.rmtree(STAGING, ignore_errors=True)
        mark("end_or_failure")
        report["phases"] = list(PHASES)
        if RUN["dir"] and os.path.isdir(RUN["dir"]):
            json.dump({"phases": PHASES, "totalSeconds": round(sum(x["seconds"] for x in PHASES), 1)}, open(os.path.join(RUN["dir"], "phases.json"), "w", encoding="utf-8"), indent=1)
    json.dump(report, open(rpath, "w", encoding="utf-8"), indent=1)
    print(json.dumps({k: v for k, v in report.items() if k != "trace"}, indent=1))
    return rc


if __name__ == "__main__":
    sys.exit(main())
