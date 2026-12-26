#!/usr/bin/env python3
"""Delta report -> delta_report.json. Compares KPIs in summary_arrays.json with the previous snapshot in
snapshots/kpis.jsonl (append-only history). Flags: (1) value outside previous CI; (2) |delta| > 0.5 x previous CI
half-width (standardised effect vs baseline); (3) cumulative drift from the FIRST snapshot > CI half-width;
(4) CI half-width change > 50%. Any single flag routes the milestone to audit + Director.
KPI specs: tools/kpi_paths.json ({name, path:[...], ci:[lo_path, hi_path]}). Usage: python tools/delta_report.py [--commit]
--commit appends the current KPIs as the new snapshot (do this after the milestone is accepted)."""
import argparse, datetime as dt, json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(ROOT, *a)


def dig(d, path):
    for k in path:
        if isinstance(d, dict) and k in d:
            d = d[k]
        else:
            return None
    return d


def readings_of(arr):
    """M723 (analyses/M723_spec.md C3): the three-state readings (includesZero / excludesZero / withinSeedNoiseOfZero) of the published power-fade specification E0 and of A0-A5 by name, and the outcome of
    powerFadeTemperatureSpecs.decision. Read-only: never changes a published number."""
    out = {}
    sens = dig(arr, ["powerFade", "cadenceCovariates", "specificationSensitivity", "specs"]) or {}
    for sid, r in sens.items():
        if isinstance(r, dict) and r.get("reading"):
            out["powerFade." + sid] = r["reading"]
    oc = dig(arr, ["powerFadeTemperatureSpecs", "decision", "outcome"])
    if oc:
        out["powerFadeTemperatureSpecs.decision"] = oc
    for fl in ("floor20", "floor50"):                                     # M924: the floored per-drive p95 winner (a changed winner is a flag, not a failure)
        rec = dig(arr, ["cellSpreadSupport", "records", fl])
        if isinstance(rec, dict) and rec.get("drive"):
            out["cellSpreadSupport." + fl + ".winner"] = rec["drive"]
    sr = dig(arr, ["bufferPowerBand", "strictRecord", "2.5", "canonicalCleanLegacyPopulation", "record"])      # M925: the strict 130+ record and the display state of the zone cells
    if isinstance(sr, dict) and sr.get("drive"):
        out["bufferPowerBand.strict.winner"] = sr["drive"]
        out["bufferPowerBand.strict.value"] = "%.1f" % sr["value"]
    for d in dig(arr, ["recordsSupport", "rows"]) or []:                    # M976: the holder of every Records row (a changed holder is a flag)
        out["recordsSupport." + d["metric"] + ".holder"] = str(d["drive"])
    for zn, zb in (dig(arr, ["bufferPowerBand", "regions"]) or {}).items():
        if isinstance(zb, dict) and zn != "80-120":
            out["bufferPowerBand.zone." + zn + ".display"] = "hidden" if zb.get("belowDisplayFloor") else "shown"
    fte = dig(arr, ["fuelTripEligibility"])                               # M926: the full-resolution fuel rate, its difference to the legacy set and the side-change count
    if isinstance(fte, dict):
        for arm in ("L", "P"):
            e = dig(fte, ["arms", arm, "est"])
            if e is not None:
                out["fuelTripEligibility.arm" + arm] = "%.3f" % e
        n = dig(fte, ["inventory", "sideChangeAt2km", "n"])
        if n is not None:
            out["fuelTripEligibility.sideChange"] = str(n)
        out["fuelTripEligibility.R1exact"] = str(dig(fte, ["R1", "exact"]))
    fst = dig(arr, ["fuelShortTrips"])                                    # M931: the pooled rate of the 0.5 km-and-up set with and without the zero-fuel trips, and the short bands
    if isinstance(fst, dict):
        for nm, path in (("U05", ["rows", "0.5+", "U", "est"]), ("UZ0_05", ["rows", "0.5+", "UplusZ0", "est"]), ("UZ0_0.5-1", ["rows", "0.5-1", "UplusZ0", "est"]), ("UZ0_1-2", ["rows", "1-2", "UplusZ0", "est"])):
            e = dig(fst, path)
            if e is not None:
                out["fuelShortTrips." + nm] = "%.3f" % e
        out["fuelShortTrips.R1R2exact"] = str(bool(dig(fst, ["R1", "exact"]) and dig(fst, ["R2", "exact"])))
    csl = dig(arr, ["cloudSignalLookup"])                                 # M927: per signal, the selected lookup offset and the verdict word (auxiliary, never a KPI)
    if isinstance(csl, dict):
        for sg, b in (csl.get("signals") or {}).items():
            if isinstance(b, dict):
                out["cloudSignalLookup." + sg + ".offset"] = str(b.get("selectedOffsetS"))
                out["cloudSignalLookup." + sg + ".verdict"] = str(b.get("verdict"))
    tdb = dig(arr, ["tripDistanceBins", "byCohort", "all"])                 # M932: the all-drive counts of the trip-distance bins
    if isinstance(tdb, dict):
        out["tripDistanceBins.nDrives"] = str(tdb.get("nDrives"))
        out["tripDistanceBins.under2kmDrives"] = str(dig(tdb, ["under2km", "nDrives"]))
        out["tripDistanceBins.under1kmDrives"] = str(dig(tdb, ["under1km", "nDrives"]))
    gf = dig(arr, ["generatorFeasibility"])                               # M928: the headline share outside the feasible allocation interval and the later-set share
    if isinstance(gf, dict):
        out["generatorFeasibility.PE.nOutside"] = str(dig(gf, ["rows", "PE", "outside", "nOutside"]))
        for nm, path in (("PE.share", ["rows", "PE", "outside", "share"]), ("LATE.share", ["periods", "byPeriod", "LATE", "outside", "share"])):
            e = dig(gf, path)
            if e is not None:
                out["generatorFeasibility." + nm] = "%.3f" % e
        out["generatorFeasibility.R2equalSets"] = str(dig(gf, ["R2", "equalSets"]))
    for k in ("W", "L"):                                                  # M833 spec section 6(b): the computed ladder id of the window sensitivities
        lid = dig(arr, ["powerFadeWindowSensitivity", "computed", k, "id"])
        if lid:
            out["powerFadeWindowSensitivity." + k] = lid
    return out


def reading_flags(prev, cur):
    """A flag per name whose reading differs from the previous published block; a name absent in either is not a change. A move inside the seed-noise band is the reading 'withinSeedNoiseOfZero' on both sides, hence not a change."""
    return [("cellSpreadSupport: winner changed (%s: %s -> %s)" if k.startswith("cellSpreadSupport.") else "recordsSupport: holder changed (%s: %s -> %s)" if k.startswith("recordsSupport.") else "bufferPowerBand: changed (%s: %s -> %s)" if k.startswith("bufferPowerBand.") else "fuelTripEligibility: changed (%s: %s -> %s)" if k.startswith("fuelTripEligibility.") else "fuelShortTrips: changed (%s: %s -> %s)" if k.startswith("fuelShortTrips.") else "cloudSignalLookup: changed (%s: %s -> %s)" if k.startswith("cloudSignalLookup.") else "tripDistanceBins: changed (%s: %s -> %s)" if k.startswith("tripDistanceBins.") else "generatorFeasibility: changed (%s: %s -> %s)" if k.startswith("generatorFeasibility.") else "powerFade: reading changed (%s: %s -> %s)") % (k, prev[k], cur[k])
            for k in sorted(cur) if k in (prev or {}) and prev[k] != cur[k]]


def buffer_power_flags(arr, shift_limit_pp=3.0):
    """M925 (Director): the strict run must not exceed the capped run of the same drive, and a one-sample alignment shift must not move the pooled joint share by more than `shift_limit_pp` points."""
    out = []
    b = dig(arr, ["bufferPowerBand"])
    if not isinstance(b, dict):
        return out
    if b.get("strictNotAboveCapped") is False:
        out.append("bufferPowerBand: a strict 130+ run exceeds the capped run of the same drive")
    for k, v in ((b.get("alignmentShift") or {}).get("changeVsZero") or {}).items():
        x = v.get("joint_tau0_pooled")
        if isinstance(x, (int, float)) and abs(100.0 * x) > shift_limit_pp:
            out.append("bufferPowerBand: alignment shift %s moves the pooled joint share by %.1f pp (limit %.1f)" % (k, 100.0 * x, shift_limit_pp))
    return out


def cell_spread_margin_flags(arr, limit_mv=1.0):
    """M924 (Director): a floored per-drive p95 winner within `limit_mv` of its runner-up on another day is a near-tie, flagged for review (the displayed ranking is then not resolved)."""
    out = []
    for fl in ("floor20", "floor50"):
        rec = dig(arr, ["cellSpreadSupport", "records", fl])
        ru = rec.get("runnerUpOtherDay") if isinstance(rec, dict) else None
        if ru and isinstance(ru.get("marginMv"), (int, float)) and ru["marginMv"] < limit_mv:
            out.append("cellSpreadSupport: %s winner within %s mV of the runner-up on another day (near-tie)" % (fl, ru["marginMv"]))
    return out


def _ok_entry(e):
    """A snapshot entry usable as a reference: numeric value and a complete numeric CI."""
    return bool(e) and isinstance(e.get("value"), (int, float)) and bool(e.get("ci")) and None not in e["ci"] and all(isinstance(x, (int, float)) for x in e["ci"])


def baseline_ref(hist, name):
    """M743: reference snapshot of the cumulative-drift check for one KPI. The LAST snapshot whose optional `rebaseline` list names the KPI
    (and that holds the KPI with a numeric value and a complete CI), else the first snapshot (unchanged behaviour). Returns (entry, utc, rebased)."""
    for rec in reversed(hist):
        if name in (rec.get("rebaseline") or []) and _ok_entry((rec.get("kpis") or {}).get(name)):
            return rec["kpis"][name], rec.get("utc"), True
    if hist and name in hist[0]["kpis"]:
        return hist[0]["kpis"][name], hist[0].get("utc"), False
    return None, None, False


def baseline_staleness(hist, cur):
    """M913 (report-only, never a flag): how far the 'previous snapshot' of this report lags the current corpus. The snapshot is appended by `--commit` / `--snapshot-only` after an
    accepted ingestion (docs/open_items.md section 2 item 4a); when that step is skipped the next report compares against an older corpus (M908: previous 717 drives against 796)."""
    now = (cur.get("meta.totalDrives") or {}).get("value")
    if not hist:
        return {"previousSnapshotUtc": None, "previousSnapshotDrives": None, "currentDrives": now, "drivesSinceSnapshot": None, "stale": None}
    pv = ((hist[-1].get("kpis") or {}).get("meta.totalDrives") or {}).get("value")
    ok = isinstance(now, (int, float)) and isinstance(pv, (int, float))
    return {"previousSnapshotUtc": hist[-1].get("utc"), "previousSnapshotDrives": pv, "currentDrives": now, "drivesSinceSnapshot": (now - pv) if ok else None, "stale": (now != pv) if ok else None}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--commit", action="store_true")
    ap.add_argument("--rebaseline", nargs="+", metavar="KPI", help="M743 (Director-ruled, one named KPI per decision; never run by an ingestion stage or data-worker): with --commit, append a record that moves the cumulative-drift reference of the named KPIs; this also resets 'prev' for ALL KPIs, so run it only on an accepted state")
    ap.add_argument("--milestone", help="milestone id recorded in the rebaseline record (required with --rebaseline)")
    ap.add_argument("--snapshot-only", action="store_true", help="M913: append the current KPIs as the new snapshot (implies --commit) WITHOUT rewriting delta_report.json, so an accepted ingestion's report stays as it was recorded; the way to move a stale 'previous snapshot' forward as its own step. Not combinable with --rebaseline")
    a = ap.parse_args()
    if a.snapshot_only and a.rebaseline:
        raise SystemExit("delta_report: --snapshot-only cannot be combined with --rebaseline (the per-KPI re-baseline needs its Director decision and the flags of the run)")
    if a.snapshot_only:
        a.commit = True
    if a.rebaseline and (not a.commit or not a.milestone):
        raise SystemExit("delta_report: --rebaseline needs --commit and --milestone")
    arr = json.load(open(P("summary_arrays.json"), encoding="utf-8"))
    specs = json.load(open(P("tools", "kpi_paths.json")))["kpis"]
    cur = {}
    for s in specs:
        v = dig(arr, s["path"])
        ci = [dig(arr, p) for p in s["ci"]] if s.get("ci") else None
        cur[s["name"]] = {"value": v, "ci": ci}
    hist_p = P("snapshots", "kpis.jsonl")
    hist = [json.loads(l) for l in open(hist_p)] if os.path.exists(hist_p) else []
    prev = hist[-1]["kpis"] if hist else None
    rep, flags = {}, []
    cur_readings = readings_of(arr)
    flags += reading_flags((hist[-1].get("readings") if hist else None) or {}, cur_readings)      # M723 C3
    flags += cell_spread_margin_flags(arr)                                                         # M924
    flags += buffer_power_flags(arr)                                                               # M925
    if dig(arr, ["cloudSignalLookup", "late", "frozenListMatches"]) is False:                                                       # M927: the frozen LATE list
        flags.append("cloudSignalLookup: the frozen later-file set no longer matches its recorded list hash")
    if dig(arr, ["generatorFeasibility", "R2", "equalSets"]) is False:                                                          # M928: the feasibility test must equal the closure baseline infeasible set
        flags.append("generatorFeasibility: the strict feasibility test no longer equals the closure baseline infeasible set (R2)")
    if dig(arr, ["fuelShortTrips", "R1", "exact"]) is False or dig(arr, ["fuelShortTrips", "R2", "exact"]) is False:                 # M931: the reproduction layers must stay exact
        flags.append("fuelShortTrips: a reproduction layer (R1 or R2) no longer matches the published fuel blocks")
    if dig(arr, ["fuelTripEligibility", "R1", "exact"]) is False:                                  # M926: the legacy arm must reproduce fuelAnalytics exactly
        flags.append("fuelTripEligibility: the legacy arm no longer reproduces fuelAnalytics (R1)")
    for name, c in cur.items():
        r = {"value": c["value"], "ci": c["ci"]}
        if prev and name in prev and isinstance(c["value"], (int, float)) and isinstance(prev[name]["value"], (int, float)):
            pv, pci = prev[name]["value"], prev[name]["ci"]
            r["prev"] = pv; r["delta"] = c["value"] - pv
            if pci and None not in pci:
                hw = (pci[1] - pci[0]) / 2
                r["outside_prev_ci"] = not (pci[0] <= c["value"] <= pci[1])
                r["delta_over_halfwidth"] = (r["delta"] / hw) if hw else None
                if r["outside_prev_ci"]: flags.append(f"{name}: outside previous CI")
                if hw and abs(r["delta"]) > 0.5 * hw: flags.append(f"{name}: |delta| > 0.5 x prev CI half-width")
                if c["ci"] and None not in c["ci"]:
                    nhw = (c["ci"][1] - c["ci"][0]) / 2
                    if hw and abs(nhw - hw) / hw > 0.5: flags.append(f"{name}: CI half-width changed >50%")
                ref, ref_utc, rebased = baseline_ref(hist, name)
                if ref and ref["ci"] and None not in ref["ci"]:
                    fhw = (ref["ci"][1] - ref["ci"][0]) / 2
                    r["cumulative_drift"] = c["value"] - ref["value"]
                    r["baselineUtc"] = ref_utc; r["baselineValue"] = ref["value"]; r["baselineHalfWidth"] = fhw
                    if rebased:      # M743: monitor reference moved; the original first-snapshot reference and the last five values stay visible
                        f0 = hist[0]["kpis"].get(name)
                        r["firstSnapshotValue"] = f0 and f0.get("value"); r["firstSnapshotUtc"] = hist[0].get("utc")
                        r["history"] = [{"utc": h_.get("utc"), "value": h_["kpis"][name].get("value"), "ci": h_["kpis"][name].get("ci")} for h_ in hist[-5:] if name in h_["kpis"]]
                    if fhw and abs(r["cumulative_drift"]) > fhw: flags.append(f"{name}: cumulative drift > baseline CI half-width")
        rep[name] = r
    gf = P("analyses/gtr_family_delta.json")     # M377b: GTR-family refresh delta (per-block n drives / n days, moves, band and STOP outcomes)
    gtr = json.load(open(gf, encoding="utf-8")) if os.path.exists(gf) else None
    if gtr:
        flags += [f"gtrFamily: {x}" for x in gtr.get("stops", [])]
    gc = P("analyses/gtr_closure_delta.json")     # M377c: closure refresh delta (set, new IDs, CI checks, flags, band outcomes)
    gclo = json.load(open(gc, encoding="utf-8")) if os.path.exists(gc) else None
    if gclo:
        flags += [f"gtrClosure: {x['rule']} @ {x['path']}" for x in gclo.get("stops", [])] + [f"gtrClosure: {x['rule']} @ {x['path']}" for x in gclo.get("escalations", [])]
    dmon = P("analyses/dissipation_monitor.json")     # M394: report-only monitor of the unfuelled dissipation mode; INFORMATIONAL, never in flags / route_to_audit
    dis = None
    if os.path.exists(dmon):
        dd = json.load(open(dmon, encoding="utf-8")); lu = dd.get("last_update", {})
        dis = {"informational": "report-only (M394): never routes to audit; list the flags in the CHANGELOG acknowledgement", "n_new_drives": lu.get("n_new_drives"),
               "n_flags": lu.get("n_flags"), "flags": [x for x in lu.get("flags", []) if not x.get("info")],
               "validation_gap_bands": (dd.get("summary") or {}).get("validation_gap_bands_without_sustained_event")}
    wlog = P("analyses/M717_winter_exposure_log.json")     # M726 (G3): report-only winter-freeze exposure monitor; E1 (first sub-zero pack reading) is a flag that routes to the Director, E2 is informational
    winter = None
    if os.path.exists(wlog):
        try:
            recs = json.load(open(wlog, encoding="utf-8")).get("records") or []
            if recs:
                ev = recs[-1].get("events", {})
                winter = {"informational": "report-only (M726): exposure and support counts of the winter freeze; E1 routes to the Director and is reported to Andrii (refit as a new version)", "events": ev,
                          "scoringSetDrives": recs[-1].get("scoringSet", {}).get("nDrives"), "coldestProbeMinCInScoringSet": (recs[-1].get("scoringSet", {}).get("coldest") or {}).get("probeMinC")}
                _sup = recs[-1].get("support", {})
                if any(isinstance(v, dict) and v.get("meetsSupportRule") for v in _sup.values()) and not os.path.exists(P("analyses", "M726_extractor_registry.json")):
                    flags.append("winterFreeze: a prediction cell reached the support rule while the extractors are not frozen: route to the Director")      # Director M726 decision
                if ev.get("E1_firstSubZero"):
                    flags.append("winterFreeze: first sub-zero pack reading (E1): refit as a NEW VERSION, route to the Director")
        except ValueError:
            winter = None
    cmon = P("analyses/cadence_monitor.json")     # M396: report-only PID polling-cadence flag; INFORMATIONAL, never in flags / route_to_audit; report any FLAG to the owner first
    cad = None
    if os.path.exists(cmon):
        cd_ = json.load(open(cmon, encoding="utf-8")); cl = cd_.get("last_update", {})
        cad = {"informational": "report-only (M396): never routes to audit; report any flag to the owner first", "expected_regime": cd_.get("expected_regime"), "n_new_drives": cl.get("n_new_drives"),
               "n_flags": cl.get("n_flags"), "flags": cl.get("flags", []), "last_regime": cd_.get("last_regime")}
    icr = P("tools", "ingest_core_report.json")     # M614 (R1): changes of the mixed-effects sensitivity validity fields are reported here, never a stop and never routed to audit
    est_notes = []
    if os.path.exists(icr):
        try:
            est_notes = json.load(open(icr, encoding="utf-8")).get("estimator_validity_notes") or []
        except ValueError:
            est_notes = []
    est = {"informational": "report-only (M614): a change of the mixed-effects sensitivity validity fields does not stop an ingestion and does not route to audit; the headline is the cluster-robust OLS", "notes": est_notes}
    out = {"generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "has_baseline": bool(prev), "baselineStaleness": baseline_staleness(hist, cur),
           "flags": flags, "route_to_audit": bool(flags), "kpis": rep, "gtrFamily": gtr, "gtrClosure": gclo, "dissipationMonitor": dis, "cadenceMonitor": cad, "winterFreezeMonitor": winter, "estimatorValidity": est}
    if not a.snapshot_only:
        json.dump(out, open(P("delta_report.json"), "w"), indent=1)
    print(json.dumps({"has_baseline": out["has_baseline"], "baselineStaleness": out["baselineStaleness"], "route_to_audit": out["route_to_audit"], "flags": flags}, indent=1))
    if a.commit:
        rec = {"utc": out["generated_utc"], "kpis": cur, "readings": cur_readings}
        if a.rebaseline:      # M743 conditions C1-C3
            bad = [n for n in a.rebaseline if n not in cur or not _ok_entry(cur[n])]
            if bad:
                raise SystemExit("delta_report: --rebaseline names unknown KPIs or KPIs without a numeric value and a complete CI: %s" % bad)
            step = [f for n in a.rebaseline for f in flags if f.startswith(n + ": ") and "cumulative drift" not in f]
            if step:
                raise SystemExit("delta_report: --rebaseline refused, the KPI has a per-step flag in this run (a re-baseline must not absorb a fresh shift): %s" % step)
            rec["rebaseline"] = list(a.rebaseline); rec["rebaselineMilestone"] = a.milestone
        os.makedirs(P("snapshots"), exist_ok=True)
        with open(hist_p, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
