#!/usr/bin/env python3
"""M829 (R2): raw pre-flight scan. Reads the NEW raw drive CSVs (those not in raw_manifest.json) BEFORE a real ingestion run and reports everything that would make `ingest_core` or a gate stop on them.
Read-only: raw files, raw_manifest.json, drive_master.csv and summary_config.json are never written. The only files this tool writes are its own output (--json) and, with --build-history, the header
registry analyses/raw_header_registry.json (columns of the already-ingested files, from their file headers).

The channel-binding registry is GENERATED from the pipeline's own alias tables by static parsing (no module import, so the scan cannot drift from the code and needs no heavy dependencies):
  compute_drive_summary_v6.COL_MAP (+ _REJECTED_CHANNELS), recon_engine.CH / FLOW_ALIAS / OIL_ALIAS, raw_temp_pass.ALIASES, compute_summary_arrays._VGT_RENAMED, tools/regime_reader (threshold, guard zone).
An unknown column is NEVER mapped here; it is reported, and it is an ERROR when a tracked channel is then missing from the file (a rename) or when it looks like an oil-temperature column.

Checks (ids are used by analyses/ingest_failure_classes.json):
  P1 file integrity: utf-8 (BOM allowed), NUL bytes, empty or header-only, ragged rows, mixed line endings (warning), same-timestamp-key conflict (tools/raw_resolver)
  P2 columns: unknown / renamed / dropped against the registry; oil temperature must stay present (never dropped); two names of one channel in one file (warning)
  P3 units and scale: per channel physical domain (the bounds the pipeline itself uses) on the raw values
  P4 timestamps: parseable `time`, backward steps (midnight rollover unwrapped like the pipeline), duplicate timestamps, duplicate rows
  P5 polling cadence of the HV-current PID: fast / slow by tools/regime_reader (threshold unchanged); a period inside the guard zone or a missing period is an error (no 'unclassified')
  P6 ambient coverage: every new drive has a canonical ambientByDrive entry in summary_config.json (per day: files vs entries)
  P7 ODO: with --odo KM, the as-of date is the date of the newest new drive (standing rule 2026-11-03) and the value must not be below the configured one
Usage: python tools/raw_prescan.py [--raw-dir DIR] [--manifest FILE] [--config FILE] [--odo KM] [--json OUT] [--history FILE] [--files a.csv,b.csv] [--quiet]
       python tools/raw_prescan.py --build-history [--raw-dir DIR] [--history FILE]      (writes analyses/raw_header_registry.json from the manifest files present in the raw dir)
Exit: 0 no error (warnings allowed), 1 at least one error, 2 usage."""
import ast, csv, io, json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
HISTORY = os.path.join(ROOT, "analyses", "raw_header_registry.json")
DRIVE_FILE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}[ _]\d{2}-\d{2}-\d{2}|\d{8}_\d{6})\.csv$")
OIL_LIKE = re.compile(r"олі|олив|\boil\b", re.I)
FUEL_LIKE = re.compile(r"палив|\bfuel\b", re.I)
# physical domains of the raw values (the bounds the pipeline itself applies: compute_drive_summary_v6._series calls, raw_temp_pass.DOMAIN); (lo, hi, unit)
DOMAIN = {"I": (-900, 900, "A"), "V": (200, 450, "V"), "soc": (0, 100, "%"), "speed_obd": (0, 260, "km/h"), "Vcell_max": (2.0, 5.0, "V"), "Vcell_min": (2.0, 5.0, "V"),
          "T1": (-40, 80, "C"), "T2": (-40, 80, "C"), "T3": (-40, 80, "C"), "T4": (-40, 80, "C"), "T_coolant": (-40, 150, "C"), "T_eng_coolant": (-40, 130, "C"),
          "T_oil": (-40, 160, "C"), "T_motor": (-40, 180, "C"), "eng_rpm": (0, 7000, "rpm")}
TRACKED = ("I", "V", "soc", "speed_obd", "T_oil")               # a file without one of these (after alias resolution) cannot be ingested as a normal drive
OUT_FRAC = 0.02                                             # more than 2 % of the samples outside the domain (or the median outside) is an error; any sample outside is a warning


# ---------------------------------------------------------------------------------------------- registry (generated from the pipeline's own tables)
def _eval(node, env):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Dict):
        return {_eval(k, env): _eval(v, env) for k, v in zip(node.keys, node.values)}
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return [_eval(e, env) for e in node.elts]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _eval(node.left, env) + _eval(node.right, env)
    raise ValueError("unsupported node")


def module_consts(path, names):
    """Module-level constants of a source file by static parsing: {name: value} for the requested names whose right-hand side is made of literals and earlier constants."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    env, out = {}, {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                env[n.targets[0].id] = _eval(n.value, env)
            except (ValueError, KeyError, TypeError):
                continue
            if n.targets[0].id in names:
                out[n.targets[0].id] = env[n.targets[0].id]
    missing = [x for x in names if x not in out]
    if missing:
        raise RuntimeError("raw_prescan: %s: constant(s) %s not found or not literal: the alias table moved, update tools/raw_prescan.py" % (os.path.basename(path), ", ".join(missing)))
    return out


def channel_registry(root=ROOT):
    """-> {"channels": {raw column: channel}, "aliasOf": {renamed column: channel}, "rejected": [...], "oilNames": [...], "regime": {...}}: every raw column the pipeline binds to a channel."""
    v6 = module_consts(os.path.join(root, "compute_drive_summary_v6.py"), ["COL_MAP", "_REJECTED_CHANNELS"])
    rec = module_consts(os.path.join(root, "recon_engine.py"), ["CH", "FLOW_ALIAS", "OIL_ALIAS"])
    rtp = module_consts(os.path.join(root, "raw_temp_pass.py"), ["ALIASES"])
    vgt = module_consts(os.path.join(root, "compute_summary_arrays.py"), ["_VGT_RENAMED"])
    rr = module_consts(os.path.join(root, "tools", "regime_reader.py"), ["THRESHOLD_S", "GUARD_ZONE"])
    ch = dict(v6["COL_MAP"])
    alias_of = {}
    by_ch = {}
    for c, n in v6["COL_MAP"].items():                  # two COL_MAP names for one channel are aliases of each other (the later ones)
        by_ch.setdefault(n, []).append(c)
    for n, cols in by_ch.items():
        for c in cols[1:]:
            alias_of[c] = n
    for key, name in rec["CH"].items():                 # recon_engine channel names (flow, used, dist, ... are not all in COL_MAP)
        ch.setdefault(name, "recon:" + key)
    ch[rec["FLOW_ALIAS"]] = "recon:flow"
    alias_of[rec["FLOW_ALIAS"]] = "recon:flow"
    ch[rec["OIL_ALIAS"]] = "T_oil"
    alias_of[rec["OIL_ALIAS"]] = "T_oil"
    ch.setdefault(rec["CH"]["oil"], "T_oil")
    for key, names in rtp["ALIASES"].items():
        for nm in names:
            ch.setdefault(nm, "rtp:" + key)
    for new, old in vgt["_VGT_RENAMED"].items():
        ch.setdefault(old, "vgt:" + old)
        ch[new] = "vgt:" + old
        alias_of[new] = "vgt:" + old
    rej = v6["_REJECTED_CHANNELS"]
    return {"channels": ch, "aliasOf": alias_of, "rejected": sorted(rej) if isinstance(rej, (dict, list)) else [],
            "oilNames": sorted(c for c, n in ch.items() if n == "T_oil"), "regime": {"threshold": rr["THRESHOLD_S"], "guardZone": list(rr["GUARD_ZONE"])}}


# ---------------------------------------------------------------------------------------------- history of ingested headers
def read_header(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return next(csv.reader(fh), [])


def build_history(raw_dir, manifest_path, out):
    """Header registry of every already-ingested drive file in the raw dir (a drive file whose digit key is in the manifest), read from the file headers only."""
    import new_raw_files as NR
    man = json.load(open(manifest_path, encoding="utf-8"))
    known = set()
    for r in man.get("files", []):
        for k in ("canonical", "raw_name", "record_id"):
            if r.get(k):
                known.add(NR.digits(r[k]))
    names = sorted(f for f in os.listdir(raw_dir) if DRIVE_FILE_RE.match(f) and NR.digits(f) in known)
    cols, n, last_cols, last = {}, 0, [], None
    for f in names:
        n += 1
        hdr = read_header(os.path.join(raw_dir, f))
        for c in hdr:
            e = cols.setdefault(c, {"files": 0, "first": f, "last": f})
            e["files"] += 1
            e["last"] = f
        if last is None or NR.digits(f) >= NR.digits(last):
            last, last_cols = f, hdr
    blob = {"schema": 1, "source": "headers of the ingested drive files present in the raw dir (tools/raw_prescan.py --build-history; read-only)", "nFiles": n, "lastFile": last,
            "lastFileColumns": sorted(last_cols), "columns": dict(sorted(cols.items()))}
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(blob, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return blob


# ---------------------------------------------------------------------------------------------- per-file checks
class Report:
    def __init__(self, name):
        self.name, self.errors, self.warnings, self.info = name, [], [], {}

    def err(self, cid, msg):
        self.errors.append({"check": cid, "msg": msg})

    def warn(self, cid, msg):
        self.warnings.append({"check": cid, "msg": msg})


def _time(series):
    import pandas as pd
    from clock_unwrap import unwrap_clock
    try:
        t = pd.to_datetime(series, format="%H:%M:%S.%f", errors="raise")
        return unwrap_clock(t + (pd.Timestamp.now().normalize() - pd.Timestamp("1900-01-01")))
    except (ValueError, TypeError):
        return unwrap_clock(pd.to_datetime(series, format="mixed", errors="coerce"))


def scan_file(path, reg, hist):
    import numpy as np
    import pandas as pd
    import regime_reader as RR
    r = Report(os.path.basename(path))
    raw = open(path, "rb").read()
    r.info["bytes"] = len(raw)
    if not raw.strip():
        r.err("P1", "empty file")
        return r
    if b"\x00" in raw:
        r.err("P1", "NUL bytes in the file")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as ex:
        r.err("P1", "not valid utf-8: %s" % ex)
        return r
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n") - crlf
    r.info["lineEndings"] = {"crlf": crlf, "lf": lf}
    if crlf and lf:
        r.warn("P1", "mixed line endings (%d CRLF, %d LF)" % (crlf, lf))
    rows = [x for x in csv.reader(io.StringIO(text, newline="")) if x]
    if len(rows) < 2:
        r.err("P1", "header only, no data rows")
        return r
    hdr = rows[0]
    ragged = sum(1 for x in rows[1:] if len(x) != len(hdr))
    if ragged:
        r.err("P1", "%d row(s) with a field count different from the header (%d)" % (ragged, len(hdr)))
    r.info["rows"] = len(rows) - 1
    if len(set(hdr)) != len(hdr):
        r.err("P2", "duplicate column names in the header")
    # ---- P2 columns
    known = set(reg["channels"]) | set(reg["rejected"]) | set(hist.get("columns", {}))
    unknown = [c for c in hdr if c not in known and c != "time"]
    r.info["unknownColumns"] = unknown
    if "time" not in hdr:
        r.err("P2", "no 'time' column")
        return r
    present = {}
    for c in hdr:
        ch = reg["channels"].get(c)
        if ch:
            present.setdefault(ch, []).append(c)
    missing = [t for t in TRACKED if t not in present]
    if missing:
        r.err("P2", "tracked channel(s) %s missing after alias resolution; unmapped candidate column(s) (never auto-mapped): %s" % (", ".join(missing), "; ".join(unknown) or "none"))
    for c in unknown:
        if OIL_LIKE.search(c):
            if "T_oil" not in present:
                r.err("P2", "unknown oil-like column %r and no mapped oil-temperature column: the oil temperature must never be dropped (add the alias to the pipeline tables first)" % c)
            else:
                r.warn("P2", "unknown oil-like column %r next to a mapped oil column" % c)
        elif FUEL_LIKE.search(c) and "recon:flow" not in present:
            r.err("P2", "unknown fuel-like column %r and no mapped fuel-rate column" % c)
    if unknown:
        r.warn("P2", "%d column(s) in neither the pipeline tables nor the ingested history (reported, not mapped): %s" % (len(unknown), "; ".join(unknown[:8]) + (" ..." if len(unknown) > 8 else "")))
    for ch, cols in present.items():
        if len(cols) > 1 and ch in TRACKED:
            r.warn("P2", "channel %s carried under %d names in one file: %s" % (ch, len(cols), "; ".join(cols)))
    dropped = sorted(c for c in hist.get("lastFileColumns", []) if c not in hdr and reg["channels"].get(c) not in present)
    if dropped:
        r.warn("P2", "%d column(s) of the last ingested file are absent here and no alias is present: %s" % (len(dropped), "; ".join(dropped[:6])))
    # ---- time
    df = pd.DataFrame(rows[1:], columns=hdr)
    t = _time(df["time"])
    if t.notna().sum() < 2:
        r.err("P4", "'time' not parseable (fewer than 2 valid timestamps)")
        return r
    if int(t.isna().sum()):
        r.warn("P4", "%d unparseable time value(s)" % int(t.isna().sum()))
    tv = t.to_numpy(dtype="datetime64[ns]").astype("int64")[t.notna().to_numpy()]
    back = int((np.diff(tv) < 0).sum())
    if back:
        r.warn("P4", "%d backward timestamp step(s) after the midnight unwrap (the pipeline sorts each series by time)" % back)
    dup_t = int(pd.Series(tv).duplicated().sum())
    if dup_t > 0.5 * len(tv):
        r.err("P4", "more than half of the timestamps repeat (%d of %d)" % (dup_t, len(tv)))
    dup_rows = int(df.duplicated().sum())
    if dup_rows:
        r.warn("P4", "%d fully duplicated row(s)" % dup_rows)
    # ---- P3 units and scale
    scale = {}
    for chn, (lo, hi, unit) in DOMAIN.items():
        cols = present.get(chn)
        if not cols:
            continue
        v = pd.to_numeric(df[cols[0]], errors="coerce").dropna()
        if not len(v):
            r.warn("P3", "channel %s (%s) has no numeric value" % (chn, cols[0]))
            continue
        out = float(((v < lo) | (v > hi)).mean())
        med = float(v.median())
        scale[chn] = {"median": round(med, 3), "min": round(float(v.min()), 3), "max": round(float(v.max()), 3), "outsideShare": round(out, 4)}
        if chn == "I":
            continue                                        # |I| >= 900 are artefact samples the pipeline drops itself
        if not (lo <= med <= hi) or out > OUT_FRAC:
            r.err("P3", "channel %s (%s): median %.3g, %.1f %% of the samples outside [%g, %g] %s: a unit or scale change?" % (chn, cols[0], med, 100 * out, lo, hi, unit))
        elif out > 0:
            r.warn("P3", "channel %s: %.2f %% of the samples outside [%g, %g] %s" % (chn, 100 * out, lo, hi, unit))
    if "soc" in scale and scale["soc"]["max"] <= 1.0:
        r.err("P3", "soc max %.3g <= 1: a fraction instead of percent?" % scale["soc"]["max"])
    r.info["scale"] = scale
    # ---- P5 cadence (as compute_drive_summary_v6: I series with |I| < 900, sorted by t, median update interval)
    if "I" in present:
        ii = pd.to_numeric(df[present["I"][0]], errors="coerce")
        m = (ii.notna() & (ii.abs() < 900) & t.notna()).to_numpy()
        s = pd.Series(t.to_numpy()[m]).sort_values()
        if len(s) > 2:
            per = round(float(s.diff().dt.total_seconds().median()), 3)
            r.info["periodS"] = per
            r.info["regime"] = RR.regime_of(per)
            if RR.in_boundary_band(per):          # M908: flag only (the cap STOP lives in tools/cadence_regime.py)
                r.info["boundaryBand"] = True
                r.warn("P5", "period %.3f s lies inside the boundary band [%.3f, %.3f): assigned %s by the strict %.2f s rule, reported as a boundary-band drive" % (per, RR.BOUNDARY_BAND[0], RR.BOUNDARY_BAND[1], r.info["regime"], RR.THRESHOLD_S))
            if r.info.get("regime") is None:
                r.err("P5", "no regime (period missing): 'unclassified' is not allowed")
        else:
            r.err("P5", "fewer than 3 valid HV-current samples: no polling period, no regime")
    return r


# ---------------------------------------------------------------------------------------------- run
def new_files(raw_dir, manifest):
    import new_raw_files as NR
    return NR.new_files(raw_dir, manifest)


def _final(out):
    n_err = len(out["global"]["errors"]) + sum(len(f["errors"]) for f in out["files"])
    n_warn = len(out["global"]["warnings"]) + sum(len(f["warnings"]) for f in out["files"])
    out["summary"] = {"nErrors": n_err, "nWarnings": n_warn, "verdict": "NO-GO" if n_err else "GO"}
    return out


def prescan(raw_dir, manifest, config, odo=None, history_path=HISTORY, files=None, root=ROOT):
    reg = channel_registry(root)
    hist = json.load(open(history_path, encoding="utf-8")) if os.path.isfile(history_path) else {"columns": {}}
    out = {"registry": {"nChannelColumns": len(reg["channels"]), "aliases": reg["aliasOf"], "oilNames": reg["oilNames"], "regime": reg["regime"], "historyFiles": hist.get("nFiles")},
           "files": [], "global": {"errors": [], "warnings": []}}
    G = out["global"]
    if not hist.get("columns"):
        G["warnings"].append({"check": "P2", "msg": "no header history (%s): unknown-column detection uses the code tables only" % os.path.basename(history_path)})
    try:
        names = files if files else new_files(raw_dir, manifest)
    except Exception as ex:                                  # RawConflict or a manifest problem
        G["errors"].append({"check": "P1", "msg": "raw resolution failed: %s" % str(ex)[:300]})
        return _final(out)
    out["nNewFiles"] = len(names)
    if not names:
        G["warnings"].append({"check": "P1", "msg": "no new raw files"})
        return _final(out)
    cfg = json.load(open(config, encoding="utf-8"))
    amb = cfg.get("ambientByDrive", {})
    import ambient_protocol as AP
    per_day = {}
    for f in names:
        rep = scan_file(os.path.join(raw_dir, f), reg, hist)
        k = AP.config_key(f)
        if k not in amb:
            rep.err("P6", "no ambientByDrive entry %s in %s" % (k, os.path.basename(config)))
        elif not AP.is_canonical(amb[k]):
            rep.err("P6", "ambientByDrive entry %s is not canonical: %r" % (k, amb[k]))
        d = per_day.setdefault(f[:10], {"files": 0, "entries": 0})
        d["files"] += 1
        d["entries"] += int(k in amb)
        out["files"].append({"file": f, "errors": rep.errors, "warnings": rep.warnings, **rep.info})
    out["ambientCoverage"] = per_day
    dates = sorted(f[:10] for f in names)
    out["newestDriveDate"], out["oldestDriveDate"] = dates[-1], dates[0]
    veh = cfg.get("vehicle", {})
    if odo is not None:
        out["odo"] = {"km": odo, "asOf": dates[-1], "configuredKm": veh.get("odometerKm"), "configuredAsOf": veh.get("odometerAsOf")}
        if veh.get("odometerKm") is not None and odo < veh["odometerKm"]:
            G["errors"].append({"check": "P7", "msg": "ODO %s km is below the configured %s km" % (odo, veh["odometerKm"])})
    else:
        G["warnings"].append({"check": "P7", "msg": "no --odo given: the as-of date would be %s (newest new drive); the value is not checked" % dates[-1]})
    if hist.get("lastFile") and dates[0] < hist["lastFile"][:10].replace("_", "-"):
        G["warnings"].append({"check": "P1", "msg": "oldest new drive %s is older than the newest ingested file %s" % (dates[0], hist["lastFile"])})
    regimes = {}
    for f in out["files"]:
        k = str(f.get("regime") or "none")
        regimes[k] = regimes.get(k, 0) + 1
    out["regimes"] = regimes
    return _final(out)


def table(out):
    lines = ["raw_prescan: %d new file(s); regimes %s; verdict %s (%d error(s), %d warning(s))" % (out.get("nNewFiles", 0), out.get("regimes", {}), out["summary"]["verdict"], out["summary"]["nErrors"], out["summary"]["nWarnings"])]
    for e in out["global"]["errors"] + out["global"]["warnings"]:
        lines.append("  [%s] %s" % (e["check"], e["msg"]))
    for f in out["files"]:
        if f["errors"]:
            lines.append("  %s  period=%s regime=%s" % (f["file"], f.get("periodS"), f.get("regime")))
            for e in f["errors"]:
                lines.append("    ERROR [%s] %s" % (e["check"], e["msg"]))
    grouped = {}                                        # identical warnings of many files are listed once with their count
    for f in out["files"]:
        for e in f["warnings"]:
            grouped.setdefault((e["check"], re.sub(r"^\d+ ", "N ", e["msg"])), []).append(f["file"])
    for (cid, msg), fl in sorted(grouped.items()):
        lines.append("  warn [%s] %d file(s) (%s .. %s): %s" % (cid, len(fl), fl[0], fl[-1], msg))
    return "\n".join(lines)


def main(argv):
    with_val = {"--raw-dir", "--manifest", "--config", "--odo", "--json", "--history", "--files"}
    flags = {"--quiet", "--build-history"}
    opts, i = {}, 0
    while i < len(argv):
        a = argv[i]
        if a in with_val and i + 1 < len(argv):
            opts[a] = argv[i + 1]
            i += 2
        elif a in flags:
            opts[a] = True
            i += 1
        else:
            print(__doc__)
            return 2
    raw_dir = opts.get("--raw-dir") or os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    manifest = opts.get("--manifest") or os.path.join(ROOT, "raw_manifest.json")
    hist = opts.get("--history") or HISTORY
    if opts.get("--build-history"):
        b = build_history(raw_dir, manifest, hist)
        print("history: %d files, %d columns" % (b["nFiles"], len(b["columns"])))
        return 0
    files = [x for x in opts.get("--files", "").split(",") if x] or None
    out = prescan(raw_dir, manifest, opts.get("--config") or os.path.join(ROOT, "summary_config.json"), float(opts["--odo"]) if "--odo" in opts else None, hist, files)
    if "--json" in opts:
        with open(opts["--json"], "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    if "--quiet" not in opts:
        print(table(out))
    return 1 if out["summary"]["nErrors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
