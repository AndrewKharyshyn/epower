#!/usr/bin/env python3
"""Lost-leaf guard (M377a, analyses/M377_spec.md Rev 2 P6). An ingestion rebuild must not silently drop keys that the previous (committed)
summary_arrays.json carried: the M376 run lost 371 leaves (additive keys written by one-off splices, a frozen audit record, restamp notes).
A leaf of the previous arrays that is absent as ANY node (leaf or container) in the current arrays is "lost". A loss is EXPECTED only when it
matches a rule in analyses/leaf_guard_rules.json (id, rationale, milestone, pathTemplate, condition) AND the rule's data condition holds; every
other loss is UNEXPECTED and the tool exits 1. The Director owns the rule list; a rule change needs a spec.
pathTemplate: segments separated by "/", each an exact key, or a single-segment placeholder: {i} = a list index, {key} = one dict key (the
condition then checks that key). No other wildcard exists. A rule with "matchPrefix": true matches every lost leaf UNDER the template (the template
names a block, e.g. a block that is null in the current arrays).
Conditions (registered below): stamp_hash_changed | parent_null_in_current | sibling_present(sibling) | field_changed(entryDepth, field) |
cohort_min_support_crossed | placeholder_row_observed | moved_to_complement_list | field_changed_and_empty (M426, analyses/M426_spec.md).
Usage: python tools/leaf_guard.py [--previous git:HEAD | PATH] [--current summary_arrays.json] [--rules PATH] [--out PATH]"""
import argparse, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def nodes(o, p=(), out=None):
    out = set() if out is None else out
    out.add(p)
    if isinstance(o, dict):
        for k, v in o.items():
            nodes(v, p + (k,), out)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            nodes(v, p + (i,), out)
    return out


def leaves(o, p=()):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from leaves(v, p + (k,))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from leaves(v, p + (i,))
    else:
        yield p


def get(o, p):
    for k in p:
        o = o[k]
    return o


def match(template, path, prefix=False):
    """Return the bound placeholders (dict) or None."""
    seg = template.split("/")
    if prefix:
        if len(path) <= len(seg):
            return None
        path = path[:len(seg)]
    elif len(seg) != len(path):
        return None
    bound = {}
    for s, k in zip(seg, path):
        if s == "{i}":
            if not isinstance(k, int):
                return None
        elif s == "{key}":
            if not isinstance(k, str):
                return None
            bound["key"] = k
        elif s != str(k):
            return None
    return bound


def cond_stamp_hash_changed(prev, cur, path, bound, rule):
    k = bound.get("key")
    try:
        a, b = prev["_artifactStamps"][k]["corpusHash"], cur["_artifactStamps"][k]["corpusHash"]
    except (KeyError, TypeError):
        return False
    return a != b


def cond_parent_null_in_current(prev, cur, path, bound, rule):
    n = len(rule["pathTemplate"].split("/")) if rule.get("matchPrefix") else 1
    n = len(path) - n if rule.get("matchPrefix") else 1
    try:
        return get(cur, path[:len(path) - n]) is None
    except (KeyError, IndexError, TypeError):
        return False


def cond_sibling_present(prev, cur, path, bound, rule):
    try:
        par = get(cur, path[:-1])
    except (KeyError, IndexError, TypeError):
        return False
    return isinstance(par, dict) and bool(par.get(rule["sibling"]))


def cond_field_changed(prev, cur, path, bound, rule):
    """The entry n levels up from the lost leaf (entryDepth = its length as a path prefix) has a field whose value differs between the previous and the current arrays.
    M725 (independent audit of the M721 rules): `field` may be a list (a nested path below the entry), and optional pins make the transition specific: prevValue / curValue (equality), curValueNot (the current value differs from it),
    prevIsNull / curIsNull / curNotNull (None tests) and prevNonEmpty (the previous value is a non-empty list). Without pins the behaviour is unchanged."""
    ent = path[:rule["entryDepth"]]
    f = tuple(rule["field"]) if isinstance(rule["field"], (list, tuple)) else (rule["field"],)
    try:
        pv, cv = get(prev, ent + f), get(cur, ent + f)
    except (KeyError, IndexError, TypeError):
        return False
    if pv == cv:
        return False
    if "prevValue" in rule and not (pv == rule["prevValue"] and type(pv) is type(rule["prevValue"])):
        return False
    if "curValue" in rule and not (cv == rule["curValue"] and type(cv) is type(rule["curValue"])):
        return False
    if "curValueNot" in rule and cv == rule["curValueNot"]:
        return False
    if rule.get("prevIsNull") and pv is not None:
        return False
    if rule.get("curIsNull") and cv is not None:
        return False
    if rule.get("curNotNull") and cv is None:
        return False
    if rule.get("prevNonEmpty") and not (isinstance(pv, list) and len(pv) > 0):
        return False
    return True


def cond_entry_state_pinned(prev, cur, path, bound, rule):
    """M725: the entry (the first entryDepth path elements of the lost leaf) was in one stated state before and is in another stated state now: prev[entry + prevPath] == prevValue and cur[entry + curPath] == curValue.
    A lost leaf under an entry whose container merely differs does not qualify (the audit of M721 found the plain field_changed vacuous when the field is the container of the lost leaf)."""
    ent = path[:rule["entryDepth"]]
    try:
        return (get(prev, ent + tuple(rule["prevPath"])) == rule["prevValue"] and get(cur, ent + tuple(rule["curPath"])) == rule["curValue"])
    except (KeyError, IndexError, TypeError):
        return False


def _unrender(fmt, key):
    """Inverse of fmt.replace('{c}', c): the cohort name inside a key such as 'cohort cold_insufficient' (None when the key does not fit)."""
    pre, _, suf = fmt.partition("{c}")
    if key.startswith(pre) and key.endswith(suf) and len(key) > len(pre) + len(suf):
        return key[len(pre):len(key) - len(suf)]
    return None


def _min_support(prev, cur):
    """(min drives, min days) of the cohort support rule when it is IDENTICAL in the previous and the current arrays, else None (a changed rule is not a data effect)."""
    try:
        pm = prev["seasonalCharts"]["_meta"]["cohortSuppressedBelowMinSupport"]["minDrivesForStatistics"]
        cm = cur["seasonalCharts"]["_meta"]["cohortSuppressedBelowMinSupport"]["minDrivesForStatistics"]
        pd_, cd = prev["comparisonCube"]["_meta"]["minSupport"], cur["comparisonCube"]["_meta"]["minSupport"]
    except (KeyError, TypeError):
        return None
    if pm != cm or pd_ != cd or pd_.get("drives") != pm:
        return None
    return pm, pd_["days"]


def cond_field_changed_and_empty(prev, cur, path, bound, rule):
    """M426 (Director ruling, re-binning of the regen-by-temperature chart). Like field_changed (the entry entryDepth levels up has a `field` that differs between the
    previous and the current arrays) AND the current entry is EMPTY: n == 0 and eff is None. A leaf may vanish only from a row whose bin was renamed and now holds no samples
    (a layout artefact of the new bin scheme, never a populated bin losing its range)."""
    if not cond_field_changed(prev, cur, path, bound, rule):
        return False
    try:
        row = get(cur, path[:rule["entryDepth"]])
        return row.get("n") == 0 and row.get("eff") is None
    except (KeyError, IndexError, TypeError, AttributeError):
        return False


def cond_cohort_min_support_crossed(prev, cur, path, bound, rule):
    """M426 (Director ruling). A cohort-suppression leaf may vanish only because the cohort CROSSED the pre-registered support rule: the rule (min drives, min days)
    is unchanged; the cohort was not inference-available before and is now (eligibleForCohortView >= min drives, nDaysObserved >= min days) and is no longer listed
    in cohortSuppressedBelowMinSupport.nObserved. Optional rule keys: keyFormat (the bound key is e.g. 'cohort {c}_insufficient'), currentKeyFormat (the renamed key
    must exist in the same container of the current arrays), prevValue (the lost leaf's previous value), curCountField (the sibling block in the current arrays has
    this count >= min drives)."""
    key = bound.get("key")
    c = _unrender(rule["keyFormat"], key) if rule.get("keyFormat") else key
    ms = _min_support(prev, cur)
    if c is None or ms is None:
        return False
    m, dmin = ms
    try:
        pc, cc = prev["cohortMeta"][c], cur["cohortMeta"][c]
        if pc.get("inferenceAvailable") is True:
            return False
        if cc.get("inferenceAvailable") is not True or cc["eligibleForCohortView"] < m or cc["nDaysObserved"] < dmin:
            return False
        if c in cur["seasonalCharts"]["_meta"]["cohortSuppressedBelowMinSupport"]["nObserved"]:
            return False
        if rule.get("currentKeyFormat"):
            tpl = rule["pathTemplate"].split("/")
            new_blk = get(cur, tuple(tpl[:-1]))[rule["currentKeyFormat"].replace("{c}", c)]
            if rule.get("matchPrefix"):
                get(new_blk, path[len(tpl):])         # the lost leaf must have its counterpart at the same relative path in the renamed block
        if "prevValue" in rule and get(prev, path) != rule["prevValue"]:
            return False
        if rule.get("curCountField"):
            blk = get(cur, path[:-1])
            if not isinstance(blk, dict) or not isinstance(blk.get(rule["curCountField"]), (int, float)) or blk[rule["curCountField"]] < m:
                return False
    except (KeyError, IndexError, TypeError):
        return False
    return True


def cond_placeholder_row_observed(prev, cur, path, bound, rule):
    """M426. A 'not_observed' placeholder class row may lose its placeholder leaves (allowedLeaves only) when the SAME class row (classKey in the previous row ==
    classKey or key in the current row) is now an observed row: no 'status' leaf and at least one of observedFields non-null (a count field 'n' / 'drives' must be >= 1)."""
    ent = path[:rule["entryDepth"]]
    if len(path) != len(ent) + 1 or path[-1] not in rule["allowedLeaves"]:
        return False
    try:
        pr, cr = get(prev, ent), get(cur, ent)
        if pr.get("status") != "not_observed" or "status" in cr or pr.get("classKey") is None:
            return False
        if cr.get("classKey", cr.get("key")) != pr["classKey"]:
            return False
        vals = [cr.get(f) for f in rule["observedFields"]]
        if not any(v is not None for v in vals):
            return False
        return all(cr[f] >= 1 for f in ("n", "drives") if cr.get(f) is not None)          # any count the row carries must be >= 1
    except (KeyError, IndexError, TypeError, AttributeError):
        return False


def cond_moved_to_complement_list(prev, cur, path, bound, rule):
    """M426. A list entry may vanish from rowsIncludingZero (lostListField) only because the row names moved to the complement list: the current list is shorter, every
    dropped name is now in the complement list, the union of row names is unchanged and the classification is unchanged (a flip fails and goes to the Director)."""
    try:
        rr_p, rr_c = get(prev, path[:-2]), get(cur, path[:-2])
        a, b = rule["listField"], rule["complementField"]
        if path[-2] != a:
            return False
        dropped = set(rr_p[a]) - set(rr_c[a])
        return (len(rr_c[a]) < len(rr_p[a]) and dropped <= set(rr_c[b]) and set(rr_p[a]) | set(rr_p[b]) == set(rr_c[a]) | set(rr_c[b])
                and rr_p.get("classification") == rr_c.get("classification"))
    except (KeyError, IndexError, TypeError, AttributeError):
        return False


def cond_trendslope_flip_ack(prev, cur, path, bound, rule):
    """M575 (Director ruling, analyses/M575_leaf_guard_director_ruling.json). Like moved_to_complement_list, but the classification MAY change, only when an acknowledgement file
    pins the exact transition: block key, previous and current classification, unchanged union of row names, the live master MD5, and a recorded ruling."""
    try:
        import hashlib
        rr_p, rr_c = get(prev, path[:-2]), get(cur, path[:-2])
        a, b = rule["listField"], rule["complementField"]
        if path[-2] != a:
            return False
        ack = json.load(open(os.path.join(ROOT, rule["ackFile"]), encoding="utf-8"))
        md5 = hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest()
        dropped = set(rr_p[a]) - set(rr_c[a])
        return bool(ack.get("ruling") and ack.get("block") == path[2] and ack.get("masterMd5") == md5
                    and ack.get("prevClassification") == rr_p.get("classification") and ack.get("curClassification") == rr_c.get("classification")
                    and rr_p.get("classification") != rr_c.get("classification")
                    and len(rr_c[a]) < len(rr_p[a]) and dropped <= set(rr_c[b]) and set(rr_p[a]) | set(rr_p[b]) == set(rr_c[a]) | set(rr_c[b])
                    and ack.get("nRows") == len(set(rr_c[a]) | set(rr_c[b])))
    except (KeyError, IndexError, TypeError, AttributeError, OSError, ValueError):
        return False


def _declared_producer_block(k):
    """M913: True when tools/stamp_dependencies.json declares block k with at least one producer stage."""
    try:
        dep = json.load(open(os.path.join(ROOT, "tools", "stamp_dependencies.json"), encoding="utf-8"))["blocks"].get(k)
        return bool(dep and dep.get("producerStages"))
    except (OSError, ValueError, KeyError, AttributeError):
        return False


def cond_stamp_computed_at_set(prev, cur, path, bound, rule):
    """M575 (Director ruling): a stamp's computedAtNote ('no calculation time ... M513 backfill') may vanish only where the previous computedAt was null and the current computedAt is the ingest run start
    (env XT_RUN_STARTED_AT, set by run_ingest for every stage), and only for the listed block keys."""
    k = bound.get("key")
    try:
        if k not in (rule.get("keys") or ()) and not (rule.get("keysFromDependencies") and _declared_producer_block(k)):      # M913: any block with a declared producer stage (tools/stamp_dependencies.json), so a refresh needs no per-key rule
            return False
        p_at, c_at = prev["_artifactStamps"][k].get("computedAt"), cur["_artifactStamps"][k].get("computedAt")
        if p_at is not None or not c_at:
            return False
        # the stamp time must be the start of a recorded ingest run (run_ingest names runs/<UTC ts>/ after its start and passes the same instant as XT_RUN_STARTED_AT): the current run,
        # or the earlier run of the same ingestion whose checkpoints a --resume restored
        run_at = os.environ.get("XT_RUN_STARTED_AT")
        if run_at and c_at == run_at:
            return True
        ts = str(c_at)[:19].replace("-", "").replace(":", "") + "Z"
        return len(ts) == 16 and os.path.isdir(os.path.join(ROOT, "runs", ts))
    except (KeyError, TypeError, AttributeError):
        return False


def _refit_transition_ok(prev, cur, rule):
    """M463 (Director ruling, analyses/M463_leaf_guard_addendum.md): the exact one-shot M119-v2 refit transition. Previous block carriedForward at prevCorpus drives, current block
    fresh at curCorpus drives with frozenBasis false. The exact previous/current values make it unable to fire on any later ingestion."""
    try:
        p, c = prev["socHysteresisV2"], cur["socHysteresisV2"]
        return (p.get("recomputeMode") == rule["prevMode"] and p.get("corpusSizeAtRecompute") == rule["prevCorpus"] and c.get("recomputeMode") == rule["curMode"]
                and c.get("corpusSizeAtRecompute") == rule["curCorpus"] and c.get("frozenBasis") is False)
    except (KeyError, TypeError, AttributeError):
        return False


def cond_refit_recompute_transition(prev, cur, path, bound, rule):
    """M463. A leaf of the M119-v2 block (or of its artifact stamp) may vanish only inside the declared refit transition AND only as a shrink: the block named by the rule
    template (for a prefix rule) or the parent container (for an exact rule) must still exist, non-null, in the current arrays (a deleted block fails)."""
    if not _refit_transition_ok(prev, cur, rule):
        return False
    n = rule.get("anchorDepth") or len(rule["pathTemplate"].split("/"))        # anchorDepth: the container that must still exist (default: the template block)
    anchor = path[:n] if (rule.get("matchPrefix") or rule.get("anchorDepth")) else path[:-1]
    try:
        return get(cur, anchor) is not None
    except (KeyError, IndexError, TypeError):
        return False


def _sha256_file(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def cond_f03_list_cleared_by_refit(prev, cur, path, bound, rule):
    """M463. The F03 changed-raw-hash list of the M119-v2 monitor may be emptied only inside the declared refit transition, only when the current list is EMPTY, and only for a file
    whose archived raw copy now has the sha256 recorded in raw_manifest.json (so the entry cannot be dropped while the file still mismatches)."""
    if not _refit_transition_ok(prev, cur, rule) or not isinstance(path[-1], int):
        return False
    try:
        if get(cur, path[:-1]) != []:
            return False
        name = get(prev, path)
        rec = [r for r in json.load(open(os.path.join(ROOT, "raw_manifest.json"), encoding="utf-8"))["files"] if r.get("raw_name") == name]
        d = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
        import re
        m_ = re.fullmatch(r"(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})\.csv", name)
        cands = (name, name.replace("_", " ", 1)) + (("%s-%s-%s %s-%s-%s.csv" % m_.groups(),) if m_ else ())     # config keys use '_' or the compact form, the raw directory 'YYYY-MM-DD HH-MM-SS.csv'
        f = next((os.path.join(d, c) for c in cands if os.path.exists(os.path.join(d, c))), None)
        return len(rec) == 1 and f is not None and _sha256_file(f) == rec[0]["sha256"]
    except (KeyError, IndexError, TypeError, OSError, ValueError):
        return False


def cond_fit_attempts_shortened_converged(prev, cur, path, bound, rule):
    """M463. An entry of a fit-attempts list (a fallback attempt that failed or was tried first) may vanish only because the current list is SHORTER (the lost index is past its end) and
    its final attempt converged without error, so the estimate comes from a converged fit (a worse outcome, or a failed final attempt, fails)."""
    try:
        lst = get(cur, path[:-2])
        i = path[-2]
        last = lst[-1]
        return isinstance(lst, list) and isinstance(i, int) and i >= len(lst) and len(lst) >= 1 and last.get("converged") is True and last.get("error") is None
    except (KeyError, IndexError, TypeError, AttributeError):
        return False


def cond_list_shortened_nonempty(prev, cur, path, bound, rule):
    """M463. An element of a list may vanish only because the current list is shorter (the lost index is past its end) and still non-empty (a modal sequence that changed length;
    an emptied or deleted list fails)."""
    try:
        lst = get(cur, path[:-1])
        return isinstance(lst, list) and isinstance(path[-1], int) and len(lst) >= 1 and path[-1] >= len(lst)
    except (KeyError, IndexError, TypeError):
        return False


def cond_ancestor_list_shortened_nonempty(prev, cur, path, bound, rule):
    """M721. A leaf under an element of a list may vanish only because the current list (the ancestor listDepth levels up, as a path prefix) is shorter, the element's index is past its end,
    and the list is still non-empty (a segment or comparison list that changed length with the added drives); an emptied or deleted list fails."""
    try:
        d = rule["listDepth"]
        lst = get(cur, path[:d])
        idx = path[d]
        return isinstance(lst, list) and isinstance(idx, int) and len(lst) >= 1 and idx >= len(lst) and isinstance(get(prev, path[:d]), list)
    except (KeyError, IndexError, TypeError):
        return False


def cond_two_part_switch(prev, cur, path, bound, rule):
    """M463 (diagnosis of the CrawlStopGo cold losses). The phase-energy estimator reports a two-part block when zeroShare >= threshold (0.25) and a plain day-bootstrap median otherwise
    (compute_summary_arrays.py, pre-registered). A leaf under `twoPart` may vanish only when the zeroShare fell below the threshold and the current block has `bootMedian`;
    a leaf under `bootMedian` only when the zeroShare rose to the threshold or above and the current block has `twoPart`. The metric block is the prefix named by the rule template."""
    n = len(rule["pathTemplate"].split("/"))
    try:
        pb, cb = get(prev, path[:n]), get(cur, path[:n])
        t = rule["threshold"]
        sub = path[n]
        if sub == "twoPart":
            return pb["zeroShare"] >= t and cb["zeroShare"] < t and "bootMedian" in cb and "twoPart" not in cb
        if sub == "bootMedian":
            return pb["zeroShare"] < t and cb["zeroShare"] >= t and "twoPart" in cb and "bootMedian" not in cb
    except (KeyError, IndexError, TypeError):
        return False
    return False


def cond_lodo_matches_k10(prev, cur, path, bound, rule):
    """M578 (Director): the leave-one-day-out list differsFromK10 loses the statement key K when the displayed k=10 statement for K changed between the previous and the current arrays AND the current
    leave-one-day-out statement for K now equals the current k=10 statement (path: .../fitQuality/leaveOneDayOut/cells/<cell>/differsFromK10/<i>; the lost leaf value is K)."""
    try:
        key = get(prev, path)
        fq = path[:path.index("leaveOneDayOut")]
        cell = path[path.index("cells") + 1]
        kp = get(prev, fq + ("cells", cell, "statements", key, "statement"))
        kc = get(cur, fq + ("cells", cell, "statements", key, "statement"))
        lodo = get(cur, fq + ("leaveOneDayOut", "cells", cell, "statements", key))
    except (KeyError, IndexError, TypeError, ValueError):
        return False
    return kp != kc and kc == lodo


def cond_lost_leaf_ack(prev, cur, path, bound, rule):
    """M608 (Director ruling analyses/M608_leaf_guard_director_ruling.json, G6; spec analyses/M608_lost_leaf_ack_spec.md). A leaf of a list that new data EMPTIED has no sibling in the
    current payload to bind a rule to. It may vanish only when an acknowledgement file pins it: a recorded ruling, the live drive_master.csv MD5, and the exact leaf path together with the
    value it had in the previous payload (the value the Director reviewed). Any other lost leaf, any other master or a different previous value is refused."""
    try:
        import hashlib
        ack = json.load(open(os.path.join(ROOT, rule["ackFile"]), encoding="utf-8"))
        md5 = hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest()
        if not (ack.get("ruling") and ack.get("masterMd5") == md5):
            return False
        ent = (ack.get("leaves") or {}).get("/".join(str(x) for x in path))
        return ent is not None and ent.get("previous") == get(prev, path)
    except (KeyError, IndexError, TypeError, AttributeError, OSError, ValueError):
        return False


def _live_master():
    """(md5, data-row count) of the live drive_master.csv."""
    import hashlib
    fp = os.path.join(ROOT, "drive_master.csv")
    raw = open(fp, "rb").read()
    return hashlib.md5(raw).hexdigest(), max(0, len(raw.splitlines()) - 1)


def _parse_ts(x):
    import datetime
    try:
        return datetime.datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def cond_stamp_carried_to_computed(prev, cur, path, bound, rule):
    """M834 (Director ruling, analyses/M834_spec.md section 2): a stamp carry leaf (_artifactStamps/<k>/carriedForward | basisNDrives) may vanish when block <k> moved from carried to COMPUTED under a declared producer:
    previous stamp carriedForward is exactly True; current stamp computationStatus 'computed', no carry flag, corpusHash == live drive_master.csv MD5, computedAt parses and is later than the previous computedAt/generatedAt;
    the block is declared in tools/stamp_dependencies.json with a producer stage; the current block body exists, does not declare itself carried and carries basis evidence (corpusDrives/nDrives equal to the live row count
    and greater than the previous basisNDrives, and/or registeredMasterMd5 equal to the live MD5; at least one, every present one must match). Nothing else is licensed."""
    k = bound.get("key")
    try:
        if path[-1] not in rule["fields"] or len(path) != 3:
            return False
        ps, cs = prev["_artifactStamps"][k], cur["_artifactStamps"][k]
        md5, nrows = _live_master()
        if ps.get("carriedForward") is not True or cs.get("computationStatus") != "computed" or "carriedForward" in cs or cs.get("corpusHash") != md5:
            return False
        c_at, p_at = _parse_ts(cs.get("computedAt")), _parse_ts(ps.get("computedAt") or ps.get("generatedAt"))
        if c_at is None or (p_at is not None and c_at <= p_at):
            return False
        dep = json.load(open(os.path.join(ROOT, "tools", "stamp_dependencies.json"), encoding="utf-8"))["blocks"].get(k)
        if not dep or not dep.get("producerStages"):
            return False
        body = cur.get(k)
        if not isinstance(body, dict) or body.get("carriedForward") is True or (body.get("staleness") or {}).get("carried") is True:
            return False
        ev_n, ev_m = [], []
        for f in ("corpusDrives", "nDrives"):
            if f in body:
                pb = ps.get("basisNDrives")
                ev_n.append(body[f] == nrows and isinstance(pb, int) and body[f] > pb)
        if "registeredMasterMd5" in body:
            ev_m.append(body["registeredMasterMd5"] == md5)
        if rule.get("evidenceMode") == "count_or_md5":          # M913: a registered result may keep the md5 of the master it was registered on (M909 grade-class shares); the drive COUNT then carries the evidence and must all hold
            return bool(ev_n or ev_m) and all(ev_n) and (not ev_m or all(ev_m) or bool(ev_n))
        return bool(ev_n + ev_m) and all(ev_n + ev_m)
    except (KeyError, IndexError, TypeError, AttributeError, OSError, ValueError):
        return False


def cond_stamp_input_path_renamed(prev, cur, path, bound, rule):
    """M913: a stamp input-identity key (_artifactStamps/<k>/<section>/inputFileMd5/<repo path>) may vanish when the DECLARED input file moved: the current stamp is computed on the live master,
    the old path is no longer in tools/stamp_dependencies.json inputFiles for block <k>, and the current section holds a key with the same file name that IS declared. Only the key is lost (the md5 is
    the old file's); nothing else is licensed."""
    k = bound.get("key")
    try:
        if len(path) != 5 or path[2] not in rule["sections"] or path[3] != "inputFileMd5":
            return False
        old = path[4]
        cs = cur["_artifactStamps"][k]
        md5, _ = _live_master()
        if cs.get("computationStatus") != "computed" or cs.get("corpusHash") != md5:
            return False
        dep = json.load(open(os.path.join(ROOT, "tools", "stamp_dependencies.json"), encoding="utf-8"))["blocks"].get(k)
        if not dep or not dep.get("producerStages"):
            return False
        declared = set(dep.get("inputFiles") or ())
        if old in declared:
            return False
        sec = (cs.get(path[2]) or {}).get("inputFileMd5") or {}
        base = old.replace("\\", "/").rsplit("/", 1)[-1]
        return any(n != old and n in declared and n.replace("\\", "/").rsplit("/", 1)[-1] == base for n in sec)
    except (KeyError, IndexError, TypeError, AttributeError, OSError, ValueError):
        return False


_STEPKEY = re.compile(r"^(pre_mask_set|no_glo_flag_set|primary_set)_(\d+)_steps$")
_STABLE = ("pre_mask_set", "no_glo_flag_set", "primary_set")


def cond_key_step_count_normalised(prev, cur, path, bound, rule):
    """M834 (Director ruling, section 3): ONE-SHOT migration of gradeClassShares/fabdemSensitivityStepSharePct keys that embed the step count. Expected only when the previous payload has no stable key and the current has no
    _<n>_steps key; each stable key has exactly one old key; the count is recorded in fabdemSensitivityStepCounts[stable] (positive int equal to the old key's number); the new list has 5 finite values summing to 100 +- 0.5."""
    import math
    try:
        pd_, cd = prev["gradeClassShares"]["fabdemSensitivityStepSharePct"], cur["gradeClassShares"]["fabdemSensitivityStepSharePct"]
        counts = cur["gradeClassShares"]["fabdemSensitivityStepCounts"]
        if any(x in pd_ for x in _STABLE) or any(_STEPKEY.match(x) for x in cd):
            return False
        m = _STEPKEY.match(path[-2])
        if not m or len(path) != 4:
            return False
        stable = m.group(1)
        olds = [x for x in pd_ if (_STEPKEY.match(x) or [None])[0] and _STEPKEY.match(x).group(1) == stable]
        if olds != [path[-2]]:
            return False
        n = counts.get(stable)
        if not (isinstance(n, int) and not isinstance(n, bool) and n > 0 and n == int(m.group(2))):
            return False
        lst = cd.get(stable)
        return (isinstance(lst, list) and len(lst) == len(pd_[path[-2]]) == 5 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in lst) and abs(sum(lst) - 100) <= 0.5)
    except (KeyError, IndexError, TypeError, AttributeError, ValueError):
        return False


CONDITIONS = {"entry_state_pinned": cond_entry_state_pinned, "field_changed": cond_field_changed, "stamp_hash_changed": cond_stamp_hash_changed, "parent_null_in_current": cond_parent_null_in_current, "sibling_present": cond_sibling_present,
              "field_changed_and_empty": cond_field_changed_and_empty, "cohort_min_support_crossed": cond_cohort_min_support_crossed, "placeholder_row_observed": cond_placeholder_row_observed, "moved_to_complement_list": cond_moved_to_complement_list,
              "refit_recompute_transition": cond_refit_recompute_transition, "f03_list_cleared_by_refit": cond_f03_list_cleared_by_refit, "fit_attempts_shortened_converged": cond_fit_attempts_shortened_converged,
              "list_shortened_nonempty": cond_list_shortened_nonempty, "ancestor_list_shortened_nonempty": cond_ancestor_list_shortened_nonempty, "two_part_switch": cond_two_part_switch, "trendslope_flip_ack": cond_trendslope_flip_ack, "stamp_computed_at_set": cond_stamp_computed_at_set, "lodo_matches_k10": cond_lodo_matches_k10,
              "lost_leaf_ack": cond_lost_leaf_ack, "stamp_carried_to_computed": cond_stamp_carried_to_computed, "stamp_input_path_renamed": cond_stamp_input_path_renamed, "key_step_count_normalised": cond_key_step_count_normalised}


REQUIRED_PARAMS = {"entry_state_pinned": ("entryDepth", "prevPath", "prevValue", "curPath", "curValue"), "sibling_present": ("sibling",), "field_changed": ("entryDepth", "field"), "field_changed_and_empty": ("entryDepth", "field"), "placeholder_row_observed": ("entryDepth", "allowedLeaves", "observedFields"),
                   "moved_to_complement_list": ("listField", "complementField"), "trendslope_flip_ack": ("listField", "complementField", "ackFile"), "stamp_input_path_renamed": ("sections",),
                   "refit_recompute_transition": ("prevMode", "curMode", "prevCorpus", "curCorpus"), "f03_list_cleared_by_refit": ("prevMode", "curMode", "prevCorpus", "curCorpus"),
                   "two_part_switch": ("threshold",), "ancestor_list_shortened_nonempty": ("listDepth",), "lost_leaf_ack": ("ackFile",), "stamp_carried_to_computed": ("fields",)}


def check_rules(rules):
    for r in rules:
        for k in ("id", "rationale", "milestone", "pathTemplate", "condition"):
            if not r.get(k):
                raise SystemExit(f"leaf_guard rule {r.get('id')!r}: missing {k}")
        if r["condition"] not in CONDITIONS:
            raise SystemExit(f"leaf_guard rule {r['id']!r}: unknown condition {r['condition']!r}")
        if r["condition"] == "stamp_computed_at_set" and not (r.get("keys") or r.get("keysFromDependencies")):       # M913: explicit keys or the dependency-declared set
            raise SystemExit(f"leaf_guard rule {r['id']!r}: condition 'stamp_computed_at_set' needs 'keys' or 'keysFromDependencies'")
        for k in REQUIRED_PARAMS.get(r["condition"], ()):
            if r.get(k) in (None, "", []):
                raise SystemExit(f"leaf_guard rule {r['id']!r}: condition {r['condition']!r} needs parameter {k!r}")
        if any(("*" in s or s not in ("{i}", "{key}") and s.startswith("{")) for s in r["pathTemplate"].split("/")):
            raise SystemExit(f"leaf_guard rule {r['id']!r}: only exact keys, {{i}} and {{key}} are allowed in pathTemplate")


def guard(prev, cur, rules):
    check_rules(rules)
    cur_nodes = nodes(cur)
    lost = [p for p in leaves(prev) if p not in cur_nodes]
    expected, unexpected = {}, []
    for p in lost:
        ok = False
        for r in rules:
            b = match(r["pathTemplate"], p, bool(r.get("matchPrefix")))
            if b is not None and CONDITIONS[r["condition"]](prev, cur, p, b, r):
                if "maxCount" in r and expected.get(r["id"], 0) >= r["maxCount"]:       # M827 (Director): a rule may carry a count bound; leaves beyond it are unexpected
                    continue
                expected[r["id"]] = expected.get(r["id"], 0) + 1
                ok = True
                break
        if not ok:
            unexpected.append("/".join(map(str, p)))
    return {"nPreviousLeaves": sum(1 for _ in leaves(prev)), "nLost": len(lost), "expectedByRule": expected, "nUnexpected": len(unexpected), "unexpected": unexpected}


def load_previous(spec):
    if spec.startswith("git:"):
        ref = spec[4:]
        out = subprocess.run(["git", "show", f"{ref}:summary_arrays.json"], cwd=ROOT, capture_output=True)
        if out.returncode != 0:
            raise SystemExit("git show failed: " + out.stderr.decode("utf-8", "replace")[-300:])
        return json.loads(out.stdout.decode("utf-8"))
    return json.load(open(spec, encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--previous", default="git:HEAD")
    ap.add_argument("--current", default=os.path.join(ROOT, "summary_arrays.json"))
    ap.add_argument("--rules", default=os.path.join(ROOT, "analyses", "leaf_guard_rules.json"))
    ap.add_argument("--out")
    ap.add_argument("--report-only", action="store_true", help="M649 (P-03): early run right after ingest_core; lists the losses but never fails (later splice stages restore known leaves; the final run stays the gate)")
    a = ap.parse_args()
    prev = load_previous(a.previous)
    cur = json.load(open(a.current, encoding="utf-8"))
    rules = json.load(open(a.rules, encoding="utf-8"))
    rep = guard(prev, cur, rules)
    rep["previous"] = a.previous
    rep["rules"] = [r["id"] for r in rules]
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: rep[k] for k in ("nPreviousLeaves", "nLost", "expectedByRule", "nUnexpected")}, ensure_ascii=False))
    if rep["nUnexpected"] and a.report_only:
        print("EARLY REPORT (non-blocking, M649): %d unexpected losses before the splice stages; the final leaf_guard decides" % rep["nUnexpected"])
        return
    if rep["nUnexpected"]:
        print("UNEXPECTED LOSSES (first 30):", file=sys.stderr)
        for u in rep["unexpected"][:30]:
            print("  " + u, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
