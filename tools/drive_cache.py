#!/usr/bin/env python3
"""Per-drive result cache for stages that re-read every raw file (audit 2026-12-31, Opt 5).

One JSON file per (kind, drive content, code, parameters). The key holds the sha256 of the raw bytes, the sha256 of every code file that decides the result, the parameters
and the pandas/numpy versions, so a changed raw file, rule or library gives a new key; nothing is invalidated by hand. A compute that raises is never cached.
Results must be JSON values. Location: drive_result_cache/ at the repo root (gitignored; XT_DRIVE_CACHE overrides it, XT_DRIVE_CACHE=off disables it)."""
import hashlib
import json
import os
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_code = {}


def _code_sha(path):
    if path not in _code:
        with open(path, "rb") as fh:
            _code[path] = hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()
    return _code[path]


def cached(kind, raw_path, code_files, compute, params=None):
    """compute() for this drive, or the stored result of an earlier identical call. code_files are repo-relative paths."""
    where = os.environ.get("XT_DRIVE_CACHE") or os.path.join(ROOT, "drive_result_cache")
    if where == "off":
        return compute()
    with open(raw_path, "rb") as fh:
        raw = hashlib.sha256(fh.read()).hexdigest()
    key = json.dumps([raw, [_code_sha(os.path.join(ROOT, c)) for c in code_files], params, pd.__version__, np.__version__], sort_keys=True)
    path = os.path.join(where, kind, hashlib.sha256(key.encode("utf-8")).hexdigest() + ".json")
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        except ValueError:
            pass                                            # a truncated entry is recomputed
    out = compute()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    os.replace(tmp, path)
    return out
