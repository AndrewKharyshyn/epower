#!/usr/bin/env python3
"""M913: bootstrap a FRESH git worktree of this repository so a long run (ingestion, ci_local, release_check) does not stop on a missing input.

A new worktree has only the tracked files. What it lacks (found the hard way in M907-M912):
  1. raw drive CSVs that are staged in the main checkout but not yet committed (untracked files under raw/): copied, never overwritten (a name that exists with different bytes is REPORTED, not touched);
     raw_manifest.json and every tracked raw file stay as the checkout has them;
  2. node_modules (the jsdom validation of release_check / js-tests needs it): `npm ci` (default) or, with --link-node-modules, a junction / symlink to the main checkout's node_modules;
  3. git-ignored per-drive caches (regen_cache/, ...): content-keyed, so a copy is safe; opt in with --copy-caches (can be large; the default is to let them rebuild on demand);
  4. scratch folders audit/tmp and runs/;
  5. a report of the environment the standing rules need (PYTHONUTF8, XT_RAW_DIR, bash PATH for release_check) and of the git pre-push hook.
Dry run by default; --apply does the work. Run from the new worktree:  python tools/bootstrap_worktree.py [--main PATH] [--apply] [--link-node-modules] [--copy-caches]
Never modifies a tracked file, a raw file or raw_manifest.json."""
import argparse, hashlib, json, os, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CACHE_DIRS = ("regen_cache", "pair_cache", "raw_cache", "capacity_cache", "probe_cache", "powerpeak_cache", "packet_cache", "duration_cache", "window_cache", "bridge_cache", "cell_cache",
              "validity_cache", "ecf_cache", "csr_cache", "m588_cache", "cnc_cache", "tp_cache", "bms_map_cache", "bms_regen_cache", "seasonal_fits_cache", "exposure_vector_cache", "rpm_window_cache")


def _git(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout


def main_checkout(root):
    """The working tree of the main checkout: the parent of the common git dir."""
    rc, out = _git(root, "rev-parse", "--git-common-dir")
    if rc != 0:
        raise SystemExit("bootstrap_worktree: not a git repository")
    common = out.strip()
    common = common if os.path.isabs(common) else os.path.join(root, common)
    return os.path.dirname(os.path.abspath(common))


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def plan_raw(main_root, wt_root):
    """-> {"copy": [rel], "same": [rel], "conflict": [rel]} for the untracked, non-ignored files under raw/ of the main checkout."""
    if os.path.realpath(main_root) == os.path.realpath(wt_root):
        return {"copy": [], "same": [], "conflict": []}
    rc, out = _git(main_root, "ls-files", "--others", "--exclude-standard", "-z", "--", "raw")
    res = {"copy": [], "same": [], "conflict": []}
    for rel in sorted(x for x in out.split("\0") if x):
        src, dst = os.path.join(main_root, rel), os.path.join(wt_root, rel)
        if not os.path.exists(dst):
            res["copy"].append(rel)
        elif _sha(src) == _sha(dst):
            res["same"].append(rel)
        else:
            res["conflict"].append(rel)
    return res


def apply_raw(main_root, wt_root, plan):
    for rel in plan["copy"]:
        dst = os.path.join(wt_root, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(main_root, rel), dst)
        if _sha(os.path.join(main_root, rel)) != _sha(dst):
            raise SystemExit("bootstrap_worktree: copy of %s does not match its source" % rel)


def link_dir(src, dst):
    if os.name == "nt":
        r = subprocess.run(["cmd", "/c", "mklink", "/J", dst, src], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit("bootstrap_worktree: junction failed: " + (r.stdout + r.stderr).strip())
    else:
        os.symlink(src, dst, target_is_directory=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", help="main checkout (default: derived from the common git dir)")
    ap.add_argument("--apply", action="store_true", help="do the work (default: report what would be done)")
    ap.add_argument("--link-node-modules", action="store_true", help="junction / symlink the main checkout's node_modules instead of running npm ci")
    ap.add_argument("--copy-caches", action="store_true", help="copy the git-ignored per-drive caches that exist in the main checkout and not here")
    a = ap.parse_args(argv)
    main_root = os.path.abspath(a.main) if a.main else main_checkout(ROOT)
    same_tree = os.path.realpath(main_root) == os.path.realpath(ROOT)
    rep = {"worktree": ROOT, "mainCheckout": main_root, "applied": bool(a.apply), "sameAsMain": same_tree}
    plan = plan_raw(main_root, ROOT)
    rep["raw"] = {k: len(v) for k, v in plan.items()}
    if plan["conflict"]:
        rep["rawConflicts"] = plan["conflict"][:10]
    nm_src, nm_dst = os.path.join(main_root, "node_modules"), os.path.join(ROOT, "node_modules")
    rep["nodeModules"] = "present" if os.path.exists(nm_dst) else ("will link" if a.link_node_modules and os.path.isdir(nm_src) else "will run npm ci")
    caches = [c for c in CACHE_DIRS if os.path.isdir(os.path.join(main_root, c)) and not os.path.exists(os.path.join(ROOT, c))]
    rep["cachesMissingHere"] = caches
    rep["cachesAction"] = "copy" if a.copy_caches else "rebuilt on demand (use --copy-caches to copy)"
    if a.apply:
        apply_raw(main_root, ROOT, plan)
        for d in (os.path.join("audit", "tmp"), "runs"):
            os.makedirs(os.path.join(ROOT, d), exist_ok=True)
        if not os.path.exists(nm_dst):
            if a.link_node_modules and os.path.isdir(nm_src):
                link_dir(nm_src, nm_dst)
            else:
                r = subprocess.run(["npm", "ci"], cwd=ROOT, shell=(os.name == "nt"))
                if r.returncode != 0:
                    raise SystemExit("bootstrap_worktree: npm ci failed (rc %d)" % r.returncode)
        if a.copy_caches:
            for c in caches:
                shutil.copytree(os.path.join(main_root, c), os.path.join(ROOT, c))
    rc, hooks = _git(ROOT, "rev-parse", "--git-path", "hooks/pre-push")
    hp = hooks.strip()
    hp = hp if os.path.isabs(hp) else os.path.join(ROOT, hp)
    rep["env"] = {"PYTHONUTF8": os.environ.get("PYTHONUTF8"), "XT_RAW_DIR": os.environ.get("XT_RAW_DIR"),
                  "setBefore": "$env:PYTHONUTF8 = '1'; $env:XT_RAW_DIR = '%s'" % os.path.join(ROOT, "raw").replace("\\", "/"),
                  "releaseCheckPath": "PATH needs C:\\Program Files\\Git\\bin first (bash) for python release_check.py",
                  "prePushHook": "installed" if os.path.isfile(hp) else "missing: python tools/install_git_hooks.py"}
    print(json.dumps(rep, indent=1))
    return 1 if plan["conflict"] else 0


if __name__ == "__main__":
    sys.exit(main())
