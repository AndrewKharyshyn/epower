#!/usr/bin/env python3
"""M610a (spec analyses/M610_spec.md Rev 1, R3): cheap, read-only checks that can be decided BEFORE the first ingestion stage, so a missing input or a wording violation costs seconds
instead of the hours after which the late gates (release_check, leaf_guard, build_html) would have found it. Writes nothing. Exit 0 only if every check passes.
Checks:
  stage_list         every stage script exists, ids are unique, `needs` entries exist and come first (tools/stage_order.py, needs rules only; the file-level ratchet runs in CI)
  ambients           every raw CSV not yet in raw_manifest.json has a canonical `ambientByDrive` entry in summary_config.json (len >= 2, numeric), and `vehicle.odometerAsOf` equals the date of
                     the newest new drive (standing ODO rule, owner 2026-11-03)
  language_sources   summary_config.json string values and xtrail_summary.jsx strings do not hit a language_gate rule whose scope covers config / jsx (the same A2 rule scopes as semantic_gate.py)
  ack_inputs         every XT_ACK_* variable that names a .json file points to a file that exists and parses, and the ruling it cites (`ruling`) exists
  leaf_guard_rules   analyses/leaf_guard_rules.json parses
  staging_imports    (M939) every repo-local module imported by the post-step chain of release_check.py (apply_m284_post.sh, cohort_arrays.py) is staged by it (tools/staging_imports_check.py);
                     a missing one would crash the release gate about 75 minutes into the run
NOT decidable before the run (listed in the report with the reason, they stay late gates): STAMP_POLICY coverage (depends on which stamps the new corpus makes stale), REQUIRED_BLOCKS and
leaf_guard diffs (depend on the recomputed arrays), build_html compile and semantic_gate B-D (need the rebuilt payload and dashboard).
Usage: python tools/ingest_static_preflight.py [--root DIR] [--json]"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DEFAULT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
NOT_PRERUNNABLE = {"stamp_policy_coverage": "depends on which _artifactStamps the new corpus makes stale",
                   "required_blocks_and_leaf_guard_diff": "depend on the recomputed summary_arrays.json",
                   "build_html_compile_and_semantic_gate_B_D": "need the rebuilt payload and dashboard"}


def jload(p):
    return json.load(open(p, encoding="utf-8"))


def check_staging_imports(root):
    import staging_imports_check as SIC
    return ["%s is imported by %s but is not staged by release_check.py (add it to REQUIRED / TOOLS_REQUIRED)" % (k, ", ".join(v[:3])) for k, v in SIC.check().items()]


def check_stage_list(root):
    import stage_order as SO
    stages = SO.load_stages(os.path.join(root, "tools", "ingest_stages.json"))
    problems = []
    for s in stages:
        for a in s["cmd"][1:2]:
            if re.match(r"^[\w./\\-]+\.(py|js|sh)$", a) and not os.path.isfile(os.path.join(root, a.replace("\\", "/"))):
                problems.append("stage %s: script %s not found" % (s["id"], a))
    res = SO.lint(stages, root, file_level=False)
    problems += ["%s %s" % (v["kind"], {k: x for k, x in v.items() if k != "kind"}) for v in res["violations"]]
    return problems


def newest_date(files):
    ds = []
    for f in files:
        m = re.match(r"^(\d{4})-?(\d{2})-?(\d{2})", f)
        if m:
            ds.append("%s-%s-%s" % m.groups())
    return max(ds) if ds else None


def check_ambients(root):
    import new_raw_files as NR
    raw = os.environ.get("XT_RAW_DIR") or os.path.join(root, "raw")
    new = NR.new_files(raw, os.path.join(root, "raw_manifest.json")) if os.path.isdir(raw) else []
    if not new:
        return [], 0
    cfg = jload(os.path.join(root, "summary_config.json"))
    amb = cfg.get("ambientByDrive") or {}
    problems = []
    for f in new:
        k = f.replace(" ", "_")
        v = amb.get(k)
        if v is None:
            problems.append("no ambientByDrive entry for %s" % k)
        elif not (isinstance(v, list) and len(v) >= 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)):
            problems.append("ambientByDrive[%s] is not canonical (list of >= 2 numbers): %r" % (k, v))
    nd = newest_date(new)
    asof = (cfg.get("vehicle") or {}).get("odometerAsOf")
    if nd and asof != nd:
        problems.append("vehicle.odometerAsOf is %r but the newest new drive date is %s (the ODO given with an ingestion is as of the newest drive; set odometerKm and odometerAsOf before the run)" % (asof, nd))
    return problems, len(new)


def check_language(root):
    sys.path.insert(0, root)
    import language_gate as LG
    cfgh = LG.scan_payload(jload(os.path.join(root, "summary_config.json")))
    code, _comm = LG.scan_jsx(open(os.path.join(root, "xtrail_summary.jsx"), encoding="utf-8").read())
    problems = []
    for r in LG.RULES:
        if "config" in r.scope and r.rid in cfgh:
            problems.append("config: rule %s hit: %s" % (r.rid, cfgh[r.rid][0]))
        if "jsx" in r.scope and r.rid in code:
            problems.append("jsx: rule %s hit" % r.rid)
    return problems


def check_acks(root):
    problems = []
    for k, v in sorted(os.environ.items()):
        if k.startswith("XT_ACK_") and v.lower().endswith(".json"):
            if not os.path.isfile(v):
                problems.append("%s: file %s not found" % (k, v))
                continue
            try:
                a = jload(v)
            except ValueError as ex:
                problems.append("%s: %s does not parse (%s)" % (k, os.path.basename(v), ex))
                continue
            r = a.get("ruling") if isinstance(a, dict) else None
            if isinstance(a, dict) and not r:
                problems.append("%s: no ruling cited" % k)
            elif r and not os.path.isfile(os.path.join(root, r)):
                problems.append("%s: cited ruling %s not found" % (k, r))
    return problems


def check_leaf_rules(root):
    p = os.path.join(root, "analyses", "leaf_guard_rules.json")
    if not os.path.isfile(p):
        return []
    try:
        jload(p)
        return []
    except ValueError as ex:
        return ["leaf_guard_rules.json does not parse: %s" % ex]


def check_label(n_new, env=None):
    """M611: a run that ingests new drives needs XT_INGEST_LABEL=M### (restamp_ingest and gtr_carry_label stop on it; a missing label cost a 124-minute run in the Nov 2026 ingestion)."""
    if not n_new:
        return []
    v = (env if env is not None else os.environ).get("XT_INGEST_LABEL", "")
    if not re.fullmatch(r"M\d+[a-z]?", v or ""):
        return ["%d new raw file(s) but XT_INGEST_LABEL is %s (expected the milestone id of this ingestion, e.g. M608)" % (n_new, repr(v) if v else "not set")]
    return []


def check_ci_anchor(root, n_new):
    """P-08 (M670): `.github/workflows/ci.yml` pins `verify_import.py --expect-master-md5 <MD5>`. With no new drives it must equal the MD5 of drive_master.csv (a stale anchor turns release-gate red on its first step);
    with new drives it is expected to differ now and must be updated to the post-ingestion MD5 in the ingestion PR (reminder, not a failure)."""
    import hashlib
    ci = open(os.path.join(root, ".github", "workflows", "ci.yml"), encoding="utf-8").read()
    m = re.search(r"--expect-master-md5\s+([0-9a-f]{32})", ci)
    if not m:
        return ["ci.yml has no --expect-master-md5 anchor"]
    if n_new:
        return []
    if "ingest_core" in os.environ.get("XT_RESUME_RESTORED", "").split(","):      # M722: a resumed run restored the staged master from the chain, but ci.yml is not part of the chain; the stage ci_anchor (rerun_on_resume) rewrites the anchor later in this same run and release_check re-verifies it
        return []
    h = hashlib.md5(open(os.path.join(root, "drive_master.csv"), "rb").read()).hexdigest()
    return [] if h == m.group(1) else ["ci.yml anchor %s differs from drive_master.csv MD5 %s" % (m.group(1), h)]


PIP_TO_IMPORT = {"scikit-learn": "sklearn", "pyyaml": "yaml", "pillow": "PIL"}
MIN_FREE_GB = 5.0


def check_environment(root, which=None, run=None, disk_usage=None, platform_name=None, packages=None):
    """M929 (D3): import-first environment check, every problem listed together (a long run must not fail at hour one on a missing module, tool or permission).
    Packages come from requirements.pinned.txt (pip name mapped to the import name) and are imported in ONE subprocess; node and jsdom, bash (on Windows the WSL launcher in System32 is rejected: the
    Git bash is required), free space on the drive of runs/, a write test in runs/ and a readable raw directory."""
    import shutil, subprocess, tempfile
    which = which or shutil.which
    run = run or subprocess.run
    disk_usage = disk_usage or shutil.disk_usage
    plat = platform_name or sys.platform
    problems = []
    if packages is None:
        packages = []
        try:
            for ln in open(os.path.join(root, "requirements.pinned.txt"), encoding="utf-8"):
                s = ln.strip()
                if s and not s.startswith("#"):
                    packages.append(re.split(r"[=<>!~ ]", s, 1)[0])
        except OSError:
            problems.append("requirements.pinned.txt not readable")
    mods = [PIP_TO_IMPORT.get(p.lower(), p.replace("-", "_")) for p in packages]
    if mods:
        code = "import importlib, json\nbad = []\nfor m in %r:\n    try:\n        importlib.import_module(m)\n    except Exception as e:\n        bad.append(m + ': ' + type(e).__name__)\nprint(json.dumps(bad))" % (mods,)
        try:
            r = run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
            bad = json.loads((r.stdout or "[]").strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else ["the import probe failed: " + (r.stderr or "")[-200:]]
            problems += ["python module not importable: " + b for b in bad]
        except (OSError, ValueError, subprocess.SubprocessError) as ex:
            problems.append("the python import probe could not run: %r" % (ex,))
    node = which("node")
    if not node:
        problems.append("node is not on PATH (build_html, jsdom and the text pins need it)")
    else:
        try:
            r = run([node, "-e", "require('jsdom')"], cwd=root, capture_output=True, text=True, timeout=120)
            if r.returncode != 0:
                problems.append("node cannot require('jsdom') in the repository (run npm ci)")
        except (OSError, subprocess.SubprocessError) as ex:
            problems.append("node probe could not run: %r" % (ex,))
    bash = which("bash")
    if not bash:
        problems.append("bash is not on PATH (release_check and test_post_step_idempotent run apply_m284_post.sh through it; on Windows put Git for Windows usr/bin on PATH)")
    elif plat.startswith("win") and bash.replace("/", "\\").lower().endswith("\\windows\\system32\\bash.exe"):
        problems.append("bash resolves to the WSL launcher (%s), not Git bash" % bash)
    try:
        free = disk_usage(os.path.join(root, "runs") if os.path.isdir(os.path.join(root, "runs")) else root).free / 1e9
        if free < MIN_FREE_GB:
            problems.append("only %.1f GB free next to runs/ (need at least %.0f GB for the journal snapshot and the checkpoints)" % (free, MIN_FREE_GB))
    except OSError as ex:
        problems.append("free disk space could not be read: %r" % (ex,))
    try:
        os.makedirs(os.path.join(root, "runs"), exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=os.path.join(root, "runs"), prefix=".m929_", delete=True):
            pass
    except OSError as ex:
        problems.append("runs/ is not writable: %r" % (ex,))
    raw = os.environ.get("XT_RAW_DIR") or os.path.join(root, "raw")
    if not os.path.isdir(raw):
        problems.append("the raw directory %s does not exist" % raw)
    elif not os.access(raw, os.R_OK):
        problems.append("the raw directory %s is not readable" % raw)
    return problems


def reminders(n_new, env=None):
    """P-08 (M670): traps that cannot be decided before the run; printed with every preflight so none is rediscovered by a failed run (informational, never a failure)."""
    e = env if env is not None else os.environ
    r = []
    if n_new:
        r.append("the stage ci_anchor (M707) sets the --expect-master-md5 anchor in .github/workflows/ci.yml to the new drive_master.csv MD5 inside the run; verify the ci.yml diff in the ingestion PR")
        r.append("tests/synthetic/test_m527_display.py and test_m531_display.py carry corpus-dependent expected counts: rerun them and update the counts after the ingestion")
        r.append("after any stamp or payload splice run tests/synthetic/test_stamp_basis.py and the CI python test list before pushing (release_check does not run that list); a stamp re-issue sets generatedAt, includedInReleaseAt and computedAt together")
        r.append("restore tracked files that a local test run rewrites (cohort_arrays.json etc.) before committing; stage explicit paths")
        if not e.get("XT_RAW_DIR"):
            r.append("XT_RAW_DIR is not set (export XT_RAW_DIR=$PWD/raw)")
        if e.get("XT_ALLOW_STALE_CARRY") != "1":
            r.append("XT_ALLOW_STALE_CARRY is not 1: a frozen carried block (M119-v2) stops build_html unless the owner waiver is passed")
    return r


def scan_new_raw_soc(root, files=None, read_soc=None):
    """M929b (spec analyses/M929bc_spec.md Rev 2, b3, Director-restricted): FLAG-ONLY scan of the SoC PID of the raw files not yet in raw_manifest.json for samples outside the
    physical range [0, 100] % (the only approved range, M919: soc_spike.soc_range_mask). Informational: the result is reported under "flags", never ANDed into "ok", never repairs,
    never writes and never drops a drive (owner rule 2026-12-18: an out-of-range sample is isolated at the source by the shared entry point, not by this scan). Other PIDs wait
    for the owner-approved per-PID bounds table (roadmap 5c). files / read_soc are injectable for tests; a scan that cannot run is reported as a flag, not a failure."""
    out = []
    try:
        sys.path.insert(0, root)
        import numpy as np
        import soc_spike as SS
        if files is None:
            sys.path.insert(0, os.path.join(root, "tools"))
            import new_raw_files as NRF
            raw = os.environ.get("XT_RAW_DIR") or os.path.join(root, "raw")
            files = [os.path.join(raw, f) for f in NRF.new_files(raw, os.path.join(root, "raw_manifest.json"))]
        if read_soc is None:
            import pandas as pd

            def read_soc(path):
                head = pd.read_csv(path, nrows=0, encoding="utf-8", encoding_errors="replace").columns
                if SS.SOC_RAW_COL not in head:
                    return None
                return pd.to_numeric(pd.read_csv(path, usecols=[SS.SOC_RAW_COL], encoding="utf-8", encoding_errors="replace")[SS.SOC_RAW_COL], errors="coerce").to_numpy()
        for f in files:
            v = read_soc(f)
            if v is None:
                continue
            v = np.asarray(v, dtype=float)
            m = SS.soc_range_mask(v)
            if m.any():
                out.append({"file": os.path.basename(f), "nSamples": int(np.isfinite(v).sum()), "nOutOfRange": int(m.sum()),
                            "min": float(np.nanmin(v)), "max": float(np.nanmax(v)), "rule": "SoC outside [0, 100] % (flag only; isolated at the source by soc_quarantine_mask)"})
    except Exception as ex:
        out.append({"file": None, "scanError": repr(ex)})
    return out


def scan_new_raw_limit_bands(root, files=None, read_cols=None):
    """M943 (spec analyses/M943_spec.md): FLAG-ONLY scan of the raw files not yet in raw_manifest.json for samples on which a raw reader's OWN plausibility limit (tools/reader_limits.json) and the shared
    table (sample_bounds.py) disagree. On the 878 drives of the M939 master the bands are empty (analyses/M943_inventory.json); a flag means a reader would now keep or drop a sample the table does
    the opposite with, so the reader limit must be read (and the registry or the reader changed) before the ingestion's sidecars are trusted. Informational: never part of "ok", never repairs, never writes.
    files / read_cols are injectable for tests; a scan that cannot run is reported as a flag, not a failure."""
    out = []
    try:
        sys.path.insert(0, root)
        sys.path.insert(0, os.path.join(root, "tools"))
        import numpy as np
        import reader_limits as RL
        import sample_bounds as SB
        chans = sorted({e["channel"] for e in RL.load(os.path.join(root, "tools", "reader_limits.json"))["limits"]})
        if files is None:
            import new_raw_files as NRF
            raw = os.environ.get("XT_RAW_DIR") or os.path.join(root, "raw")
            files = [os.path.join(raw, f) for f in NRF.new_files(raw, os.path.join(root, "raw_manifest.json"))]
        if read_cols is None:
            import pandas as pd
            import compute_drive_summary_v6 as v6

            def read_cols(path):
                df = pd.read_csv(path, low_memory=False, encoding="utf-8", encoding_errors="replace")
                df = df.rename(columns={k: v for k, v in v6.COL_MAP.items() if k in df.columns})
                return {c: pd.to_numeric(df[c], errors="coerce").to_numpy(float) for c in chans if c in df.columns}
        reg = RL.load(os.path.join(root, "tools", "reader_limits.json"))
        for f in files:
            cols = read_cols(f)
            for c, v in cols.items():
                if c not in SB.BOUNDS:
                    continue
                bad = RL.band_counts(c, np.asarray(v, dtype=float), reg)
                if bad:
                    out.append({"file": os.path.basename(f), "channel": c, "readersDisagreeingWithTheTable": bad,
                                "rule": "a reader's own plausibility limit and sample_bounds.py disagree on these samples (flag only; see tools/reader_limits.py)"})
    except Exception as ex:
        out.append({"file": None, "scanError": repr(ex)})
    return out


def run(root):
    out = {"checks": [], "notPrerunnable": NOT_PRERUNNABLE}
    n_new = 0
    for name, fn in (("stage_list", check_stage_list), ("ambients", check_ambients), ("language_sources", check_language), ("ack_inputs", check_acks), ("leaf_guard_rules", check_leaf_rules), ("staging_imports", check_staging_imports)):
        try:
            r = fn(root)
            if name == "ambients":
                r, n_new = r
            out["checks"].append({"name": name, "ok": not r, "problems": r})
        except Exception as ex:                                 # a check that cannot run is a failed check, never a silent pass
            out["checks"].append({"name": name, "ok": False, "problems": ["check could not run: %r" % (ex,)]})
    out["checks"].append({"name": "ingest_label", "ok": not check_label(n_new), "problems": check_label(n_new)})
    try:
        _e = check_environment(root)
    except Exception as ex:
        _e = ["check could not run: %r" % (ex,)]
    out["checks"].append({"name": "environment", "ok": not _e, "problems": _e})
    try:
        _a = check_ci_anchor(root, n_new)
    except Exception as ex:
        _a = ["check could not run: %r" % (ex,)]
    out["checks"].append({"name": "ci_anchor", "ok": not _a, "problems": _a})
    out["reminders"] = reminders(n_new)
    out["flags"] = {"socRange": scan_new_raw_soc(root) if n_new else [], "readerLimitBands": scan_new_raw_limit_bands(root) if n_new else []}   # informational only, never part of "ok" (M929b, M943)
    out["nNewRawFiles"] = n_new
    out["ok"] = all(c["ok"] for c in out["checks"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=ROOT_DEFAULT)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    res = run(os.path.abspath(a.root))
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        for c in res["checks"]:
            print("%-18s %s" % (c["name"], "ok" if c["ok"] else "FAIL"))
            for p in c["problems"][:10]:
                print("    - " + p)
        for r in res.get("reminders", []):
            print("  note: " + r)
        for fl in res.get("flags", {}).get("socRange", []):
            print("  flag: " + json.dumps(fl, ensure_ascii=False))
        for fl in res.get("flags", {}).get("readerLimitBands", []):
            print("  flag: " + json.dumps(fl, ensure_ascii=False))
        print("new raw files: %d; not decidable before the run: %s" % (res["nNewRawFiles"], ", ".join(res["notPrerunnable"])))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
