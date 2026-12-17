"""M918 (spec analyses/M918_spec.md): audit of every project_paths.resolve_raw caller after M917.
Per caller: keys unresolved by the lookup it uses, silent or counted, and the before/after of the outputs it writes
(old = resolve_raw only, new = resolve_raw_any), computed on the current master. Writes analyses/M918_resolver_audit.json.
Measurement-only: the M888 cadence guard (result master MD5 == current master) is bypassed in this script for the measurement;
nothing is written under the tools' own output paths. Every open() passes encoding='utf-8'."""
import os, sys, json, hashlib, io, re, tempfile, unittest.mock as um
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd
import project_paths as PP
import fuel_warmup_decimation, fuel_states_decimation, interdrive_carryover_decimation, heatsoak_delta_decimation, start_hazard_feasibility   # these chdir(ROOT) at import: import first, chdir to the basis dir later
os.chdir(ROOT)

OLD = PP.resolve_raw
NEW = PP.resolve_raw_any


def NEWS(fname, root=None):
    """standalone copy of the resolve_raw_any logic (no call through the patched module attribute)"""
    p = OLD(fname, root)
    if p:
        return p
    root = root or PP.raw_dir()
    dg = re.sub(r"\D", "", os.path.splitext(fname)[0])
    if len(dg) != 14:
        return None
    for c in os.listdir(root):
        if c.lower().endswith(".csv") and re.sub(r"\D", "", os.path.splitext(c)[0]) == dg:
            return os.path.join(root, c)
    return None


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def old_mode():
    """context: resolve_raw_any behaves as resolve_raw (emulates the pre-fix tool)"""
    return um.patch.object(PP, "resolve_raw_any", lambda f, root=None: OLD(f, root))


def with_lookup(mode, fn):
    if mode == "old":
        # the tools call PP.resolve_raw (pre-fix) or PP.resolve_raw_any (post-fix): both map to the old lookup
        with um.patch.object(PP, "resolve_raw_any", lambda f, root=None: OLD(f, root)):
            return fn()
    with um.patch.object(PP, "resolve_raw", NEWS):
        return fn()


def cadence_fuel_warmup(mode):
    import fuel_warmup_decimation as W
    t = os.path.join(tempfile.mkdtemp(dir=os.path.join(ROOT, "audit", "tmp")), "c.json")
    with_lookup(mode, lambda: W.cadence(t))
    return json.load(open(t, encoding="utf-8"))["strata"]


def cadence_fuel_states(mode, bypass=False):
    import fuel_states_decimation as S
    m886 = json.load(open("analyses/M886_fuel_warmup_bracket.json", encoding="utf-8"))
    t = os.path.join(tempfile.mkdtemp(dir=os.path.join(ROOT, "audit", "tmp")), "c.json")

    class _H:
        def hexdigest(self):
            return m886["masterMd5"]
    real = hashlib.md5
    def fake(b=b"", *a, **k):
        return _H() if (isinstance(b, bytes) and b[:5] == b"file,") else real(b, *a, **k)
    if bypass:   # current-master run only: stated deviation, the guard of the tool itself stays untouched
        with um.patch.object(hashlib, "md5", fake):
            with_lookup(mode, lambda: S.cadence(t))
    else:
        with_lookup(mode, lambda: S.cadence(t))
    return json.load(open(t, encoding="utf-8"))["strata"]


def interdrive_check(mode):
    import interdrive_carryover_decimation as I
    return with_lookup(mode, I.frame_vs_raw_rpm)


def main(out):
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    files = list(dm["file"])
    import start_hazard_feasibility as SH
    unres = {
        "resolve_raw": sum(1 for f in files if OLD(f) is None),
        "resolve_raw_any": sum(1 for f in files if NEW(f) is None),
        "start_hazard_feasibility._resolve": sum(1 for f in files if SH._resolve(f, os.environ["XT_RAW_DIR"]) is None),
        "heatsoak_delta_decimation._raw_paths (digits index, used by the thinned runs)": None,
    }
    import heatsoak_delta_decimation as HDD
    unres["heatsoak_delta_decimation._raw_paths (digits index, used by the thinned runs)"] = len(files) - len(HDD._raw_paths(files))
    callers = {}
    # basis 1: the M886/M888 basis master (read from git 2ff7f4a9, MD5 verified); guard of fuel_states untouched
    cur = os.getcwd(); basis = os.path.join(ROOT, "audit", "tmp", "m918_basis_m886")
    assert md5(os.path.join(basis, "drive_master.csv")) == "ce842f32d43aa213a46a3d45bb0b0248"
    os.chdir(basis)
    callers["M886basis.fuel_warmup_decimation.cadence"] = {"old": cadence_fuel_warmup("old"), "new": cadence_fuel_warmup("new")}
    callers["M886basis.fuel_states_decimation.cadence"] = {"old": cadence_fuel_states("old"), "new": cadence_fuel_states("new")}
    callers["M886basis.interdrive_carryover_decimation.frame_vs_raw_rpm"] = {"old": interdrive_check("old"), "new": interdrive_check("new")}
    os.chdir(cur)
    # basis 2: current master (fuel_states guard bypassed here, stated deviation)
    callers["current.fuel_warmup_decimation.cadence"] = {"old": cadence_fuel_warmup("old"), "new": cadence_fuel_warmup("new")}
    callers["current.fuel_states_decimation.cadence"] = {"old": cadence_fuel_states("old", True), "new": cadence_fuel_states("new", True)}
    callers["current.interdrive_carryover_decimation.frame_vs_raw_rpm"] = {"old": interdrive_check("old"), "new": interdrive_check("new")}
    # consumers: does any payload block or stored result carry the cadence outputs?
    keys = ["shareSpeedAttachedWithin1p5s", "shareOver5s", "frameVsRawRpm", "nFlowSamples"]
    cons = {}
    for pth in ["summary_arrays.json", "cohort_arrays.json", "summary_config.json"]:
        if os.path.exists(pth):
            s = open(pth, encoding="utf-8").read()
            cons[pth] = {k: s.count(k) for k in keys}
    stored = {}
    for n in sorted(os.listdir("analyses")):
        if n.endswith(".json"):
            s = open(os.path.join("analyses", n), encoding="utf-8", errors="replace").read()
            h = {k: s.count(k) for k in keys if k in s}
            if h:
                stored[n] = h
    # ambiguity and canonical checks of the corrected lookup (Director R2)
    man = json.load(open("raw_manifest.json", encoding="utf-8"))
    ents = man["files"]
    canon = {re.sub(r"\D", "", os.path.splitext(e["raw_name"])[0]) for e in ents if isinstance(e, dict) and e.get("role") == "canonical"}
    rawd = os.environ["XT_RAW_DIR"]; dig = {}
    for n in os.listdir(rawd):
        if n.lower().endswith(".csv"):
            dig.setdefault(re.sub(r"\D", "", os.path.splitext(n)[0]), []).append(n)
    amb = sum(1 for f in files if len(dig.get(re.sub(r"\D", "", os.path.splitext(f)[0]), [])) > 1)
    noncanon = sum(1 for f in files if NEW(f) and canon and re.sub(r"\D", "", os.path.splitext(os.path.basename(NEW(f)))[0]) not in canon)
    unres["nAmbiguousDigitMatches"] = amb; unres["nResolvedNotCanonical"] = noncanon; unres["nCanonicalInManifest"] = len(canon)
    res = {"milestone": "M918", "masterMd5": md5("drive_master.csv"), "nMasterKeys": len(files),
           "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
           "unresolvedByLookup": unres, "callers": callers, "payloadKeyConsumers": cons, "storedResultsCarryingKeys": stored,
           "premechanismSha256": {n: hashlib.sha256(open(os.path.join("analyses", n), "rb").read()).hexdigest() for n in ("M886_premechanism.json", "M888_premechanism.json")}, "note": "old = resolve_raw only; new = resolve_raw_any; M886basis = master of git 2ff7f4a9 (MD5 ce842f...), tool guards untouched; current = current master with the fuel_states master guard bypassed for this measurement only (stated deviation)"}
    json.dump(res, open(out, "w", encoding="utf-8", newline="\n"), indent=1)
    print(json.dumps({"unresolved": unres, "interdrive": {k: v for k, v in callers.items() if "interdrive" in k}}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "analyses/M918_resolver_audit.json"))
