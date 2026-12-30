#!/usr/bin/env python3
"""M835 (R8): sub-checkpoint of the pure arrays build inside tools/ingest_core.py (spec analyses/M835_spec.md).

`run_cached(root, parts, build_fn)` returns the build result through one canonical JSON round trip and stores it under runs/.checkpoints/core_sub/<key>/ together with the delta of data files
the build wrote. The key covers the whole data state (every non-code-like file), the code hash of the stage closure, the environment identity and the build arguments, so any change to an input or
to code in the closure is a miss by construction. Fail closed: a cache that cannot be saved or verified is ignored (the build runs as it always did); a verified-corrupt entry is a miss, never an error.
Everything that gates or mutates after the build stays outside this module and runs on every execution."""
import hashlib, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SUBDIR = os.path.join("runs", ".checkpoints", "core_sub")
VERSION = "core_sub_v1"
MAX_ENTRIES = 2
DUMP = dict(ensure_ascii=False)


def _sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def _sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def canonical(obj):
    """The one normal form both paths (computed, restored) hand to the downstream code."""
    return json.loads(json.dumps(obj, **DUMP))


VOLATILE = {"raw_manifest.json": ("generatedUtc",), "summary_config.json": ("auditMetadata", "determinism", "generatedAt")}      # run-time stamp leaves written by steps 2-3 before the build; the build does not read them (generatedUtc), or the leaf is overwritten after the build (determinism block: arrays["determinism"] = block)


def _drop(obj, path):
    if not path or not isinstance(obj, dict):
        return
    if len(path) == 1:
        obj.pop(path[0], None)
    else:
        _drop(obj.get(path[0]), path[1:])


def stable_sha(root, rel, path):
    """sha256 of a JSON file with exactly one stamp leaf removed (review R8-1: as a whole these files differ on every run, so the key would never hit)."""
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        d = json.load(f)
    _drop(d, list(path))
    return _sha_bytes(json.dumps(d, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def make_key(root, stage_id, args, stages=None, builder=None):
    """-> (key, scan triple). Data state + effective code hash (without STAGE_INPUTS) + environment identity + build arguments."""
    ICP = __import__("ingest_" + "checkpoint")      # built name: the closure walk of the stage must not pull the checkpoint tooling into its own code hash (and no dynamic import in the stage script itself)
    if stages is None:
        with open(os.path.join(root, "tools", "ingest_stages.json"), encoding="utf-8") as f:
            stages = json.load(f)["stages"]
    cp = ICP.Checkpoints(root, stages)
    stage = next(s for s in stages if s["id"] == stage_id)
    data, aux, sizes = cp.scan()
    masked = dict(data)                      # the key sees the masked sha; `data` stays the real state (the delta must not treat the volatile files as written by the build)
    for rel, path in VOLATILE.items():
        if rel in masked:
            masked[rel] = stable_sha(root, rel, path)
    env = cp.env_components()
    with open(os.path.abspath(__file__), "rb") as f:
        own = _sha_bytes(f.read())           # the cache's own code is part of the key (it is outside the stage code hash): a fix to the key logic invalidates old entries
    if builder:      # M991: only the code that builds counts (the caller passes its calling function in args); an edit elsewhere in the stage keeps the entry
        stage = {"id": stage_id, "cmd": list(builder)}
    key = ICP._h(VERSION, own, json.dumps(sorted(masked.items())), cp.code_hash(stage, inputs=False), ICP._h(*env.values()), json.dumps(args, sort_keys=True, default=str))
    return key, (cp, data, aux, sizes)


def _entry_dir(root, key):
    return os.path.join(root, SUBDIR, key[:24])


def _load(root, key):
    """-> (arrays text, entry) or None. Every file is verified against the recorded sha256; anything off is a miss."""
    ed = _entry_dir(root, key)
    try:
        with open(os.path.join(ed, "entry.json"), encoding="utf-8") as f:
            e = json.load(f)
        if e.get("key") != key or e.get("version") != VERSION:
            return None
        with open(os.path.join(ed, "arrays.json"), "rb") as f:
            raw = f.read()
        if _sha_bytes(raw) != e["arraysSha"]:
            return None
        for rel, s in e["written"].items():
            p = os.path.join(ed, "files", rel)
            if not os.path.isfile(p) or _sha_file(p) != s:
                return None
        return raw.decode("utf-8"), e
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _restore_files(root, ed, e):
    for rel in e["deleted"]:
        p = os.path.join(root, rel)
        if os.path.exists(p):
            os.remove(p)
    for rel in e["written"]:
        dst = os.path.join(root, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".tmp"
        shutil.copyfile(os.path.join(ed, "files", rel), tmp)
        os.replace(tmp, dst)


def _prune(root, keep):
    base = os.path.join(root, SUBDIR)
    try:
        ents = sorted((os.path.getmtime(os.path.join(base, d)), d) for d in os.listdir(base) if d != keep[:24])
    except OSError:
        return
    for _m, d in ents[:max(0, len(ents) - (MAX_ENTRIES - 1))]:
        shutil.rmtree(os.path.join(base, d), ignore_errors=True)


def run_cached(root, stage_id, args, build_fn, max_bytes=30_000_000, stages=None, watch=None, enabled=True, builder=None):
    """-> (result, info). info = {"hit": bool, "key": key16, "notes": [...], "builtAt": ...}. build_fn() -> JSON-serialisable object.
    The computed path returns the build's own object (no behaviour change); a hit returns the stored JSON. `watch`: an input object that must not be mutated by the build (a mutated input means no entry is saved). enabled=False bypasses the cache (--fresh)."""
    notes = []
    if not enabled:
        return build_fn(), {"hit": False, "key": None, "notes": ["sub-checkpoint bypassed (--fresh / --no-checkpoints)"]}
    try:
        key, (cp, data0, aux0, _s0) = make_key(root, stage_id, args, stages, builder)
    except Exception as ex:                                                  # an optimisation: never fail the ingestion because of it
        return build_fn(), {"hit": False, "key": None, "notes": ["sub-checkpoint key failed: %r" % (ex,)]}
    got = _load(root, key)
    if got is not None:
        text, e = got
        _restore_files(root, _entry_dir(root, key), e)
        os.utime(_entry_dir(root, key), None)
        return json.loads(text), {"hit": True, "key": key[:16], "notes": notes, "builtAt": e.get("createdUtc")}
    w0 = _sha_bytes(json.dumps(watch, sort_keys=True, default=str).encode("utf-8")) if watch is not None else None
    result = build_fn()
    try:
        if watch is not None and _sha_bytes(json.dumps(watch, sort_keys=True, default=str).encode("utf-8")) != w0:
            raise RuntimeError("the build mutated its previous-arrays input")
        text = json.dumps(result, **DUMP)
        if json.dumps(json.loads(text), **DUMP) != text:
            raise RuntimeError("the result is not stable under the JSON round trip")
        data1, aux1, sizes1 = cp.scan()
        written = {r: s for r, s in data1.items() if data0.get(r) != s and r not in VOLATILE}      # review: the volatile stamp files are the current run's, never part of the delta
        deleted = sorted(r for r in data0 if r not in data1 and r not in VOLATILE)
        if aux1 != aux0:
            raise RuntimeError("a code-like file changed during the build")
        if any(sizes1[r] > max_bytes for r in written):
            raise RuntimeError("a written file is above %d bytes" % max_bytes)
        ed = _entry_dir(root, key)
        shutil.rmtree(ed, ignore_errors=True)
        os.makedirs(ed)
        for r in written:
            dst = os.path.join(ed, "files", r)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(os.path.join(root, r), dst)
        raw = text.encode("utf-8")
        with open(os.path.join(ed, "arrays.json"), "wb") as f:
            f.write(raw)
        tmp = os.path.join(ed, "entry.json.tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"version": VERSION, "key": key, "createdUtc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(), "arraysSha": _sha_bytes(raw), "written": written, "deleted": deleted}, f)
        os.replace(tmp, os.path.join(ed, "entry.json"))                         # the entry is valid only once this file exists
        _prune(root, key)
    except Exception as ex:
        shutil.rmtree(_entry_dir(root, key), ignore_errors=True)
        notes.append("sub-checkpoint not saved: %r" % (ex,))
    return result, {"hit": False, "key": key[:16], "notes": notes}


def discard(root, key16=None):
    """A green stage removes its entries (a finished chain needs none)."""
    base = os.path.join(root, SUBDIR)
    if os.path.isdir(base):
        for d in os.listdir(base):
            if key16 is None or d.startswith(key16):
                shutil.rmtree(os.path.join(base, d), ignore_errors=True)
