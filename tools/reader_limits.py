#!/usr/bin/env python3
"""reader_limits.py (M943, spec analyses/M943_spec.md): a registry of the plausibility limits that raw readers apply on their own instead of the shared table (sample_bounds.py), and the guards around it.
The M943 scan found that on the 878 drives of the M939 master every out-of-range sample lies outside ALL of these limits and outside the table (the bands between a reader limit and the table are empty,
analyses/M943_inventory.json), so no reader differs from the table on any real sample. The registry keeps that true: (1) `registry_problems()` checks that each registered limit is still in the reader's
source near the recorded line (a changed limit means the registry must be re-read); (2) `band_counts()` counts, for one channel's values, the samples on which a reader limit and the table disagree;
(3) tools/ingest_static_preflight.py reports those counts for NEW raw files before an ingestion (flag only, never a stop). Routing the readers through the table was decided against (owner delegated, 2026-12-22):
zero effect today and a change to about a dozen pipeline files; revisit if a flag appears."""
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
import sample_bounds as SB

REGISTRY = os.path.join(HERE, "reader_limits.json")


def load(path=REGISTRY):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _num_tokens(line):
    return {float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", line)}


def registry_problems(root=ROOT, reg=None):
    """Registered limits that are no longer in the reader's source: the file is missing or none of the lines within 12 of the recorded line holds both numbers."""
    reg = reg or load()
    problems = []
    cache = {}
    for e in reg["limits"]:
        p = os.path.join(root, e["file"])
        if not os.path.exists(p):
            problems.append("%s: file missing" % e["file"])
            continue
        if p not in cache:
            with open(p, encoding="utf-8", errors="replace") as f:
                cache[p] = f.read().splitlines()
        lines = cache[p]
        lo, hi = float(e["lo"]), float(e["hi"])
        near = lines[max(0, e["line"] - 13): e["line"] + 12]
        toks = set()
        for ln in near:
            toks |= _num_tokens(ln)
        need = {abs(lo), abs(hi)} - {0.0}
        have = {abs(t) for t in toks}
        if not need <= have:
            problems.append("%s line %s (%s %s..%s): limit not found near the recorded line" % (e["file"], e["line"], e["channel"], e["lo"], e["hi"]))
    return problems


def limits_for(channel, reg=None):
    reg = reg or load()
    return [(e["file"], float(e["lo"]), float(e["hi"])) for e in reg["limits"] if e["channel"] == channel]


def band_counts(channel, values, reg=None):
    """{reader file: samples on which the reader limit and the shared table disagree} for one channel (values: array, NaN ignored). 0 everywhere = routing would change nothing for these values."""
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    out = {}
    if not len(v) or channel not in SB.BOUNDS:
        return out
    table_drop = SB.quarantine_mask(channel, v)
    if channel == "T_intake":                      # the not-available code is its own reason code, not a range question
        keep = v != -100.0
        v, table_drop = v[keep], table_drop[keep]
    for f, lo, hi in limits_for(channel, reg):
        reader_drop = (v < lo) | (v > hi)
        n = int((reader_drop != table_drop).sum())
        if n:
            out[f] = out.get(f, 0) + n
    return out
