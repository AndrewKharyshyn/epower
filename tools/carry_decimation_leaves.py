#!/usr/bin/env python3
"""M908 (Director ruling analyses/M908_carry_director_ruling.json, Class A): late carry of the stored decimation-bracket leaves.

Six producer stages (exposureVector M873, fuelWarmup M886, fuelStates M888, powerDuration M864, engineStateMachineRule M869,
powerPeakTemperature M868) replace their WHOLE block after ingest_core's generic carry (M651) ran, so the payload-only
`decimationBracket` leaf of the committed payload vanishes. This stage copies exactly those six leaves, byte-identical, from
the committed payload (git:HEAD summary_arrays.json) into the block, ONLY when the block exists and the leaf is absent. A value
the builder wrote always wins (never overwritten). The table is closed: any other lost leaf is not handled here.

The carried leaf is a sensitivity on data already seen, recomputed only by its own tools/*_decimation.py (new-analysis path), not at
ingestion. Basis marker (never inside the leaf): the sibling key `decimationBracketStaleness` of the block and
analyses/M908_carried_leaves.json. The basis nDrives is read from the leaf's own provenance; where the leaf has none, 'basis unknown'
is written (no number is typed). Estimates are unchanged; the leaf is not a gate or verdict.
"""
import copy, hashlib, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAF = "decimationBracket"
STALE_KEY = "decimationBracketStaleness"
PAIRS = (("exposureVector", LEAF), ("fuelWarmup", LEAF), ("fuelStates", LEAF), ("powerDuration", LEAF),
         ("engineStateMachineRule", LEAF), ("powerPeakTemperature", LEAF))
BASIS_KEYS = ("nMasterDrives", "nCorpusDrives", "basisNDrives")      # looked up under the leaf's own provenance only
OUT = os.path.join("analyses", "M908_carried_leaves.json")


def canon(o):
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha(o):
    return hashlib.sha256(canon(o).encode("utf-8")).hexdigest()


def find_key(o, names):
    """first value of any key in `names` anywhere under o (depth-first), else None"""
    if isinstance(o, dict):
        for k, v in o.items():
            if k in names and isinstance(v, (int, float, str)) and not isinstance(v, bool):
                return v
        for v in o.values():
            r = find_key(v, names)
            if r is not None:
                return r
    elif isinstance(o, list):
        for v in o:
            r = find_key(v, names)
            if r is not None:
                return r
    return None


def basis_of(leaf):
    prov = leaf.get("provenance") if isinstance(leaf, dict) else None
    n = find_key(prov, BASIS_KEYS) if prov is not None else None
    return {"basisNDrives": n if n is not None else "basis unknown",
            "basisMasterMd5": find_key(leaf, ("masterMd5", "corpusMd5"))}


def preserve_leaf(old_block, new_block, leaf=LEAF):
    """M913: called by a producer that REPLACES its whole block, with the block it is about to replace. Keeps the payload-only `decimationBracket` leaf
    (and the carry marker `decimationBracketStaleness`, byte-identical, or a freshly derived one when the old block had the leaf without a marker) so the late
    carry stage has nothing left to do. A value the builder wrote always wins. Never recomputes a bracket. Returns True when it kept the leaf."""
    if not (isinstance(old_block, dict) and isinstance(new_block, dict)) or leaf in new_block or leaf not in old_block:
        return False
    new_block[leaf] = copy.deepcopy(old_block[leaf])
    if STALE_KEY in old_block:
        new_block[STALE_KEY] = copy.deepcopy(old_block[STALE_KEY])
    else:
        new_block[STALE_KEY] = {"carried": True, "carriedAt": os.environ.get("XT_INGEST_LABEL") or "unlabelled",
                                "note": "decimation bracket kept by its producer from the previous payload, not recomputed at this ingestion (sensitivity on data already seen; not a gate or verdict)",
                                **basis_of(old_block[leaf]), "leafSha256": sha(old_block[leaf])}
    return True


def carry(prev, cur, pairs=PAIRS):
    """-> (records). Mutates cur in place. A builder value (leaf present in cur) always beats the carry."""
    rec = []
    for blk, leaf in pairs:
        pb, cb = (prev or {}).get(blk), (cur or {}).get(blk)
        r = {"block": blk, "leaf": leaf}
        if not isinstance(cb, dict):
            r["action"] = "block absent: nothing carried"
        elif leaf in cb:
            r["action"] = "builder value present: not carried (builder wins)"
        elif not isinstance(pb, dict) or leaf not in pb:
            r["action"] = "no committed leaf to carry"
        else:
            cb[leaf] = copy.deepcopy(pb[leaf])
            b = basis_of(pb[leaf])
            cb[STALE_KEY] = {"carried": True, "carriedAt": os.environ.get("XT_INGEST_LABEL") or "unlabelled",
                             "note": "decimation bracket on the pre-M908 basis, carried unchanged and not recomputed at this ingestion (sensitivity on data already seen; not a gate or verdict)",
                             **b, "leafSha256": sha(pb[leaf])}
            r.update(action="carried", leafSha256=sha(pb[leaf]), **b)
        rec.append(r)
    return rec


def head_payload():
    raw = subprocess.check_output(["git", "show", "HEAD:summary_arrays.json"], cwd=ROOT)
    return json.loads(raw.decode("utf-8-sig"))


def main():
    os.chdir(ROOT)
    cur = json.load(open("summary_arrays.json", encoding="utf-8"))
    prev = head_payload()
    before = copy.deepcopy(cur)
    rec = carry(prev, cur)
    changed = [r for r in rec if r["action"] == "carried"]
    # only the carried leaves and their staleness siblings may change
    allowed = {b for b, _ in PAIRS}
    for k in set(cur) | set(before):
        if cur.get(k) != before.get(k) and k not in allowed:
            raise SystemExit("STOP: unexpected change outside the closed table: " + k)
    for r in changed:
        b = before[r["block"]]
        c = cur[r["block"]]
        assert {k: v for k, v in c.items() if k not in (r["leaf"], STALE_KEY)} == b, "a builder value changed: " + r["block"]
    if changed:
        with open("summary_arrays.json", "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(cur, ensure_ascii=False, indent=1))
    rep = {"milestone": "M908", "ruling": "analyses/M908_carry_director_ruling.json", "table": [list(p) for p in PAIRS],
           "records": rec, "nCarried": len(changed),
           "note": "carried byte-identical from git:HEAD summary_arrays.json; sensitivity on data already seen; recompute is a separate new-analysis path (decimation tools); estimates unchanged"}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rep, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({"nCarried": len(changed), "records": [(r["block"], r["action"]) for r in rec]}))


if __name__ == "__main__":
    main()
