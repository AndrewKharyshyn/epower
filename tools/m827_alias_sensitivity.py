#!/usr/bin/env python3
"""M827 (Director ruling, analyses/M827_closure_director_ruling.json): closure sensitivity to the logger-app channel renames.
From 2026-11-21 the logger writes the fuel rate and the engine oil temperature under new column names. The fuel rate is identical sample for sample to the old column
(blind audit); the oil temperature mapping is assumed equivalent (indirect evidence only: the two names never share a file). The oil temperature drives the cold gate
of the generator model (oil < 55 C, coolant < 60 C fallback), so the central closure depends on that mapping for the drives that carry only the new name.
This stage recomputes the closure statistics twice from the raw files with the producer code of tools/gtr_interval_sens.py (central: aliases mapped; oilAliasOff:
the oil rename not mapped for the drives that carry only the new name) and writes the sibling key generatorTractionRecon.gtrClosure.aliasSensitivity of summary_arrays.json.
STOP (exit 3, nothing written) if the central row does not reproduce the published gtrClosure alpha*, f_gen and infeasible count.
Usage: python tools/m827_alias_sensitivity.py [--dry-run]"""
import copy, json, os, sys
import numpy as np, pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import gtr_interval_sens as G
RE = G.RE


def _rule_frame(dm):
    """M999 (M951 S2): gross energy on the active throughput integration rule (tools/exposure_frame.py, loaded by path); under r0 the same object."""
    import importlib.util, os
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(here, "exposure_frame.py") if os.path.basename(here) == "tools" else os.path.join(here, "tools", "exposure_frame.py")
    spec = importlib.util.spec_from_file_location("exposure_frame", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.TF.throughput_frame(dm)


def _cols(raw):
    return set(pd.read_csv(RE.BASE + raw, nrows=0).columns)


def eligible(dm, names):
    out = []
    for _, m in dm.iterrows():
        raw = names.get(G._norm(m["file"]))
        if raw is None or str(m.get("ens_outlier_v2")) == "True" or not (float(m["distance_km"]) > 0):
            continue
        if not G.FR._has_fuel(G.RE.BASE + raw):
            continue
        if pd.isna(m.get("I_offset_A_applied")) or pd.isna(m.get("charge_eng_only_kwh")) or pd.isna(m.get("charge_dual_kwh")):
            continue
        out.append((m, raw))
    return out


def rows_for(elig, oil_alias_on):
    RE.OIL_ALIAS_ON = oil_alias_on
    try:
        rows = []
        for m, raw in elig:
            g = G.load(raw, float(m.get("I_offset_A_applied", 0.0) or 0.0))
            if g is None:
                continue
            g.attrs["off"] = float(m.get("I_offset_A_applied", 0.0) or 0.0)
            g["on_raw"] = (g["rpm"].fillna(0) > 400).values
            r = G.run(g, m)
            r["file"] = m["file"]
            rows.append(r)
        return rows
    finally:
        RE.OIL_ALIAS_ON = True


def summarise(D):
    s = G.stats(D)
    return {"nDrives": int(len(D)), "nDays": int(D.date.nunique()), "alphaStar": {"est": round(s["alpha_star"]["est"], 4), "ci95": [round(x, 4) for x in s["alpha_star"]["ci95"]]},
            "fGen": {"est": round(s["f_gen"]["est"], 4), "ci95": [round(x, 4) for x in s["f_gen"]["ci95"]]}, "nInfeasible": int(s["n_infeasible_alpha_drives"])}


def build(dm, names):
    elig = eligible(dm, names)
    user_oil, user_flow = set(), set()
    for m, raw in elig:
        c = _cols(raw)
        if RE.CH["oil"] not in c and RE.OIL_ALIAS in c:
            user_oil.add(m["file"])
        if RE.CH["flow"] not in c and RE.FLOW_ALIAS in c:
            user_flow.add(m["file"])
    central = G.pool(rows_for(elig, True))
    loaded = set(central["file"])                      # drives that load (the eligible set can hold a file the reader drops)
    user_oil, user_flow = user_oil & loaded, user_flow & loaded
    users = user_oil | user_flow
    off_elig = [(m, r) for m, r in elig if m["file"] in user_oil]
    off_rows = {r["file"]: r for r in rows_for(off_elig, False)}
    base_rows = {r["file"]: r for r in central.to_dict("records")}
    off = G.pool([off_rows.get(f, base_rows[f]) for f in central["file"]])
    isu = central["file"].isin(users)
    isu_off = off["file"].isin(users)
    return {
        "label": "closure diagnostics under two input mappings of the logger-app channel renames (estimated / reconstructed, not measured); the oil-temperature mapping is assumed equivalent (indirect evidence), see the M827 CHANGELOG entry",
        "definition": "central: renamed fuel-rate and oil-temperature columns mapped to the old channels; oilAliasOff: the oil rename not mapped for drives that carry only the new name (their cold gate then uses the coolant fallback); aliasUsers: drives carrying a renamed fuel-rate or oil-temperature column without the old one",
        "nAliasUserDrives": int(len(users)), "nOilAliasDrives": int(len(user_oil)), "nFuelAliasDrives": int(len(user_flow)),
        "central": {"all": summarise(central), "aliasUsers": summarise(central[isu]), "others": summarise(central[~isu])},
        "oilAliasOff": {"all": summarise(off), "aliasUsers": summarise(off[isu_off]), "others": summarise(off[~isu_off])},
        "producer": "tools/m827_alias_sensitivity.py (tools/gtr_interval_sens.py producers, day-clustered percentile bootstrap, seed 42, 4000 draws)",
    }


def main(argv):
    dry = "--dry-run" in argv
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    dm = _rule_frame(dm)
    p = os.path.join(ROOT, "summary_arrays.json")
    raw = open(p, encoding="utf-8", newline="").read()
    A = json.loads(raw)
    gc = A["generatorTractionRecon"]["gtrClosure"]
    blk = build(dm, G._raw_names())
    c = blk["central"]["all"]
    if (abs(c["alphaStar"]["est"] - gc["alphaStar"]["est"]) > 5e-4 or abs(c["fGen"]["est"] - gc["fGen"]["est"]) > 5e-4
            or c["nInfeasible"] != gc["alphaStar"]["nInfeasibleDrivesBaseline"]):
        print("STOP: central row (alpha* %s, f_gen %s, infeasible %s) does not reproduce the published gtrClosure (%s, %s, %s); nothing written"
              % (c["alphaStar"]["est"], c["fGen"]["est"], c["nInfeasible"], gc["alphaStar"]["est"], gc["fGen"]["est"], gc["alphaStar"]["nInfeasibleDrivesBaseline"]))
        return 3
    print(json.dumps(blk, ensure_ascii=False, indent=1)[:3000])
    if dry:
        return 0
    B = copy.deepcopy(A)
    B["generatorTractionRecon"]["gtrClosure"]["aliasSensitivity"] = blk
    open(p, "w", encoding="utf-8", newline="").write(json.dumps(B, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
    print("written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
