#!/usr/bin/env python3
"""Run-level fingerprint for dependency-aware skipping (M385, audit 'dependency-driven rebuilding').

A no-change ingestion (no new raw file, no source change) re-runs ~25 stages that rewrite the same outputs. The fingerprint hashes everything those
stages can read: every source file (root and tools/: .py .js .jsx .sh), the stage list, the dependency lock, analyses/ (specs, pins and records
that stages read), the declared stage outputs (the exact state the previous run left), drive_master.csv, raw_manifest.json, the raw files
(name, size and sha256 of the bytes; the resolved raw directory, XT_RAW_DIR included) and the interpreter / package versions / XT_* environment. If it equals the fingerprint recorded after the last fully green run, the
analysis stages would run on identical inputs. Components are kept separately so a mismatch names what changed. Outputs of the always-run stages
(the rendered dashboard) are excluded: they are rebuilt on every run.
This is opt-in (run_ingest --skip-unchanged); it is never a reason to skip the integrity/rendering/gate stages (ALWAYS_RUN)."""
import hashlib, json, os, platform, sys

FP_VERSION = 4          # M405 (audit N05): raw content hashed, raw directory resolved; M998 audit: cloud export contents and the default store
ALWAYS_RUN = ("static_preflight", "preflight", "build_html", "dump_tabs", "semantic_gate", "jsdom", "release_identity", "release_check", "state")      # M929 (D2): the rendering and identity checks always follow a rebuilt HTML
EXCLUDED_OUTPUTS = ("xtrail_dashboard.html",)
SRC_EXT = (".py", ".js", ".jsx", ".sh")
PKGS = ("numpy", "pandas", "scipy", "scikit-learn", "statsmodels", "rainflow")


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def _tree(root, sub, exts=None):
    base = os.path.join(root, sub) if sub else root
    out = {}
    if not os.path.isdir(base):
        return out
    if sub:
        walk = os.walk(base)
    else:
        walk = [(base, [], [f for f in os.listdir(base) if os.path.isfile(os.path.join(base, f))])]
    for dp, dn, fn in walk:
        dn[:] = [d for d in dn if d not in ("__pycache__", "node_modules", "eol_shim")] if sub else dn
        for f in fn:
            if exts is None or f.endswith(exts):
                p = os.path.join(dp, f)
                out[os.path.relpath(p, root).replace(os.sep, "/")] = _sha(p)
    return out


def _versions():
    from importlib import metadata
    v = {}
    for p in PKGS:
        try:
            v[p] = metadata.version(p)
        except Exception:
            v[p] = None
    return v


def raw_dir(root):
    """The raw directory the run reads: XT_RAW_DIR when set, else root/raw, resolved (symlinks, '..') BEFORE hashing."""
    return os.path.realpath(os.environ.get("XT_RAW_DIR") or os.path.join(root, "raw"))


def raw_dir_identity(root, rd):
    """Path identity of the raw directory: relative to the repository root when inside it (so a clone elsewhere keeps its ledger), else the resolved absolute path."""
    r = os.path.realpath(root)
    try:
        rel = os.path.relpath(rd, r)
    except ValueError:                                  # another drive on Windows
        return rd
    return rel.replace(os.sep, "/") if not rel.startswith("..") else rd.replace(os.sep, "/")


def cloud_store_identity(root=None):
    """M929 (D2): sha256 of the cloud store manifest (its store_digest and per-export hashes) and conflicts.csv; None without a store. A changed store changes the fingerprint (before, only the path of XT_CLOUD_STORE was in it). With `root` given and XT_CLOUD_STORE unset, the default store root/cloud_store is read, as the cloud tools do."""
    d = os.environ.get("XT_CLOUD_STORE") or (os.path.join(root, "cloud_store") if root else None)
    if not d or not os.path.isdir(d):
        return None
    h = hashlib.sha256()
    for f in ("manifest.json", "conflicts.csv"):
        p = os.path.join(d, f)
        h.update(f.encode() + b"\0" + (_sha(p).encode() if os.path.isfile(p) else b"-") + b"\0")
    return h.hexdigest()


def cloud_export_identity():
    """M998 audit (issue 03): the export archives themselves, by name, size and content, so a zip added to, changed in or removed from XT_CLOUD_EXPORTS is seen BEFORE it is imported; None without the variable."""
    d = os.environ.get("XT_CLOUD_EXPORTS")
    if not d or not os.path.isdir(d):
        return None
    zips = sorted(f for f in os.listdir(d) if f.lower().endswith(".zip") and os.path.isfile(os.path.join(d, f)))
    return hashlib.sha256(json.dumps([(f, os.path.getsize(os.path.join(d, f)), _sha(os.path.join(d, f))) for f in zips]).encode()).hexdigest()


def cloud_inputs_identity(root):
    """The identity of what the cloud steps will read, stable across a run: with exports given, the archives (the import changes the store during the run); without, the store itself."""
    return cloud_export_identity() or cloud_store_identity(root)


def components(root, stages):
    outs = sorted({o for s in stages for o in s.get("outputs", []) if o not in EXCLUDED_OUTPUTS})
    comp = {
        "version": FP_VERSION,
        "sources": hashlib.sha256(json.dumps({**_tree(root, "", SRC_EXT), **_tree(root, "tools", SRC_EXT)}, sort_keys=True).encode()).hexdigest(),
        "stageList": hashlib.sha256(json.dumps(stages, sort_keys=True).encode()).hexdigest(),
        "lock": hashlib.sha256(b"".join(_sha(os.path.join(root, f)).encode() for f in ("requirements.pinned.txt", "package-lock.json")
                                        if os.path.isfile(os.path.join(root, f)))).hexdigest(),
        "analyses": hashlib.sha256(json.dumps(_tree(root, "analyses"), sort_keys=True).encode()).hexdigest(),
        "outputs": hashlib.sha256(json.dumps({o: (_sha(os.path.join(root, o)) if os.path.isfile(os.path.join(root, o)) else None) for o in outs},
                                             sort_keys=True).encode()).hexdigest(),
        "master": _sha(os.path.join(root, "drive_master.csv")) if os.path.isfile(os.path.join(root, "drive_master.csv")) else None,
        "rawManifest": _sha(os.path.join(root, "raw_manifest.json")) if os.path.isfile(os.path.join(root, "raw_manifest.json")) else None,
        "cloudStore": cloud_store_identity(root),
        "cloudExports": cloud_export_identity(),
        "rawListing": None,
        "rawDir": None,
        "env": hashlib.sha256(json.dumps({"python": platform.python_version(), "pkgs": _versions(),
                                          "xt": {k: v for k, v in sorted(os.environ.items()) if k.startswith("XT_") and k != "XT_RAW_DIR"}},
                                         sort_keys=True).encode()).hexdigest(),
    }
    rd = raw_dir(root)
    comp["rawDir"] = hashlib.sha256(raw_dir_identity(root, rd).encode()).hexdigest()
    if os.path.isdir(rd):
        comp["rawListing"] = hashlib.sha256(json.dumps(sorted((f, os.path.getsize(os.path.join(rd, f)), _sha(os.path.join(rd, f)))
                                                              for f in os.listdir(rd) if os.path.isfile(os.path.join(rd, f))), sort_keys=True).encode()).hexdigest()
    return comp


def fingerprint(comp):
    return hashlib.sha256(json.dumps(comp, sort_keys=True).encode()).hexdigest()


def ledger_path(root):
    return os.path.join(root, "runs", "last_green_fingerprint.json")


def load_ledger(root):
    p = ledger_path(root)
    if not os.path.isfile(p):
        return None
    try:
        d = json.load(open(p, encoding="utf-8"))
        return d if d.get("components", {}).get("version") == FP_VERSION else None
    except Exception:
        return None


def save_ledger(root, comp, run):
    os.makedirs(os.path.join(root, "runs"), exist_ok=True)
    json.dump({"run": run, "fingerprint": fingerprint(comp), "components": comp}, open(ledger_path(root), "w", encoding="utf-8", newline="\n"), indent=1)


def plan(root, stages, skip_unchanged):
    """-> (skip_ids, reason, comp). Skips every non-ALWAYS_RUN stage only when the fingerprint equals the last green one."""
    comp = components(root, stages)
    if not skip_unchanged:
        return set(), "skip-unchanged not requested", comp
    led = load_ledger(root)
    if led is None:
        return set(), "no valid ledger from a previous fully green run: running everything", comp
    if led["fingerprint"] == fingerprint(comp):
        return {s["id"] for s in stages if s["id"] not in ALWAYS_RUN}, "fingerprint equal to the last fully green run (run %s)" % led.get("run"), comp
    changed = sorted(k for k in comp if comp[k] != led["components"].get(k))
    return set(), "changed since the last green run: %s" % ", ".join(changed), comp
