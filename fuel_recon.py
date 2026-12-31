#!/usr/bin/env python3
"""
fuel_recon.py — ADDITIVE generator/traction electrical-energy reconstruction
for the Nissan X-Trail T33 e-POWER OBD-II study (fuel/BSFC Path B).

Contract:
  * NEVER writes drive_master.csv (owned by compute_drive_summary_v6.py under a
    byte-exact regression harness). Reads it only for battery-energy anchors and
    the calibrated current offset; joins on the canonical `file` key.
  * Emits per-drive fuel_* rows into a COMPANION master: fuel_recon_master.csv.
  * Fuel = E10: density -> fuel MASS -> BSFC->engine->generator->traction chain;
    LHV -> chemical energy & thermal efficiency ONLY.
  * Cold gate = engine OIL temperature (<55 C), coolant fallback, no restart term.
  * All generator/traction figures are MODEL-DERIVED (generator is not a measured channel).

Usage:
  python3 fuel_recon.py DRIVE.csv [...]     process specific drives
  python3 fuel_recon.py --all               (re)build from every fuel-instrumented drive
  python3 fuel_recon.py --mc 1 DRIVE.csv    also attach optimistic/conservative scenario band
"""
import sys, os, argparse, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
import model_constants as MC
import recon_engine as RE
import fuel_support

BASE = RE.BASE
MASTER = 'fuel_recon_master.csv'
FUEL_FLOW_COL = 'Витрати палива (L/h)'

def _rule_frame(dm):
    """M999 (M951 S2): gross energy on the active throughput integration rule (tools/exposure_frame.py, loaded by path); under r0 the same object."""
    import importlib.util, os
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(here, "exposure_frame.py") if os.path.basename(here) == "tools" else os.path.join(here, "tools", "exposure_frame.py")
    spec = importlib.util.spec_from_file_location("exposure_frame", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.TF.throughput_frame(dm)


def _has_fuel(fp):
    try:
        cols = pd.read_csv(fp, nrows=0, low_memory=False).columns
    except Exception:
        return False
    if not any(FUEL_FLOW_COL.lower() in c.lower() or c == RE.FLOW_ALIAS for c in cols):   # M827: alias column from 2026-11-21
        return False
    return fuel_support.eligible(fp)      # M1004 (A8): the column can exist while no fuel sample accompanies the engine; generation is then not reconstructable

# Charge-sustaining band (P0-4, audit F-05). The documented convention is a
# drive whose net SoC change is within +/-2 percentage points ("charge
# sustaining" in the series-hybrid sense: the buffer returns to ~its starting
# state, so measured fuel maps cleanly to traction demand without a large
# battery credit/debit). The SoC change IS directly measured in the master as
# soc_end - soc_start (both in %), so the band needs NO capacity assumption.
#
# The previous implementation requested a `soc_delta_pp` column that the master
# never carried, then fell through to |soc_delta_kwh| <= 0.25 kWh. At the
# CAP_KWH=2.1 anchor that threshold is ~11.9 pp -- about six times looser than
# the stated +/-2 pp -- and it disagreed with the documented rule on 88 of 138
# fuel-cohort rows (121 vs 33 flagged charge-sustaining). The band is now
# computed from the measured SoC endpoints directly; the kWh path is retained
# only as a last-resort fallback for any drive missing soc_start/soc_end, and
# converted to the SAME +/-2 pp band via the capacity anchor so both paths carry
# one convention. See CHANGELOG P0-4.
CS_BAND_PP = 2.0                      # charge-sustaining tolerance, SoC points
import importlib.util as _ilu_cr, os as _os_cr      # M978: the capacity references come from tools/capacity_ref.py (path-based: tools/ is not on sys.path for every importer)
_sp_cr = _ilu_cr.spec_from_file_location("capacity_ref", _os_cr.path.join(_os_cr.path.dirname(_os_cr.path.abspath(__file__)), "tools", "capacity_ref.py"))
_CR = _ilu_cr.module_from_spec(_sp_cr)
_sp_cr.loader.exec_module(_CR)
_CS_CAP_KWH = _CR.CAP_KWH_LEGACY      # fallback-only pp<->kWh anchor (CAP_KWH,
                                      # verified:false); used only when SoC
                                      # endpoints are unavailable.


def _soc_delta_pp(mrow):
    """Net SoC change in percentage points, measured (soc_end - soc_start).
    Returns None if either endpoint is unavailable."""
    s0 = mrow.get('soc_start', None)
    s1 = mrow.get('soc_end', None)
    try:
        if s0 is not None and s0 == s0 and s1 is not None and s1 == s1:
            return float(s1) - float(s0)
    except (TypeError, ValueError):
        pass
    return None


def _cs(mrow):
    # Primary: an explicit soc_delta_pp column if a future master provides one.
    dp = mrow.get('soc_delta_pp', None)
    if dp is not None and dp == dp:
        return bool(abs(float(dp)) <= CS_BAND_PP)
    # Measured: net SoC endpoints (no capacity assumption).
    pp = _soc_delta_pp(mrow)
    if pp is not None:
        return bool(abs(pp) <= CS_BAND_PP)
    # Fallback only: convert the +/-2 pp band to kWh via the capacity anchor.
    thr_kwh = CS_BAND_PP / 100.0 * _CS_CAP_KWH        # 0.042 kWh at 2.1 kWh
    dk = mrow.get('soc_delta_kwh', None)
    if dk is None or dk != dk:
        return None            # M427 (audit F13): every input absent -> unavailable, never charge-sustaining by default (a missing value used to read as 0 kWh)
    return bool(abs(float(dk)) <= thr_kwh)

def corpus_offset(dm):
    """M349: the master stamps ONE global current offset on every calibrated drive (compute_drive_summary_v6._v5_postprocess_master).
    Returns (constant, n_calibrated, n_distinct). Fail-closed: raises if the calibrated offsets are not single-valued
    (equal after round(x, 4), the stamping precision), so an imputed value can never silently mix offsets."""
    v = pd.to_numeric(dm['I_offset_A_applied'], errors='coerce').dropna().round(4)
    if v.empty:
        raise ValueError('M349: no calibrated I_offset_A_applied in the master; cannot resolve a corpus offset')
    d = int(v.nunique())
    if d != 1:
        raise ValueError(f'M349: calibrated offsets are not single-valued ({d} distinct values); refusing to impute')
    return float(v.iloc[0]), int(len(v)), d


def resolve_offset(mrow, const, exclude_nan=False):
    """M349: per-drive offset in A. A calibrated drive keeps its stamped value. A NaN/missing offset (drive not stamped because
    the SoC-anchored residual is unavailable) takes the corpus-applied constant `const`; with exclude_nan=True it returns None
    (the caller excludes and counts the drive). Never returns NaN: float(nan or 0.0) kept NaN and made f_gen = 1 by construction."""
    v = mrow.get('I_offset_A_applied', np.nan)
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = np.nan
    if v == v:
        return v, False
    return (None if exclude_nan else float(const)), True


def reconstruct(fname, mrow, offset, band=False):
    g = RE.load_drive(fname, offset)
    if g is None:
        return None
    pc = RE.precompute(g)
    ce = RE.central_estimate_v2(pc, mrow, 'central')
    if ce is None:
        return None
    dist = float(mrow['distance_km'])
    if not (dist > 0):
        return None
    def p100(x):
        return round(x / dist * 100, 3) if dist > 0 else np.nan
    fuel_L = float(pc['vol_total'])
    trac_net = ce['E_trac_gross'] - ce.get('E_trac_regen', 0.0)
    row = dict(
        file=fname, drive_type=mrow['drive_type'], date=mrow['date'], distance_km=round(dist, 3),
        fuel_L_per_100km=round(fuel_L / dist * 100, 3) if dist > 0 else np.nan,
        fuel_chem_kWh_100=p100(ce['E_fuel']),
        generator_kWh_100=p100(ce['E_gen']),
        traction_gross_kWh_100=p100(ce['E_trac_gross']),
        traction_net_kWh_100=p100(trac_net),
        gen_to_traction_kWh_100=p100(ce['E_gen_to_trac']),
        batt_to_traction_kWh_100=p100(ce['E_batt_to_trac']),
        regen_to_batt_kWh_100=p100(ce.get('regen_to_batt', np.nan)),
        gen_to_batt_kWh_100=p100(ce.get('gen_to_batt', np.nan)),
        f_gen=round(ce['f_gen'], 4),
        eta_eng=round(ce['eta_eng'], 4), eta_fuel_bus=round(ce['eta_fuel_bus'], 4),
        cold_fuel_frac=round(ce['cold_fuel_frac'], 4),
        soc_delta_kwh=round(float(mrow.get('soc_delta_kwh', np.nan)), 4),
        charge_sustaining=_cs(mrow),
        fuel_basis='E10', density_g_per_L=MC.RHO_G_PER_L[0], LHV_MJ_per_kg=MC.LHV_MJ_PER_KG[0],
        cold_gate='oil<55C', method='PathB_fuel_BSFC_v1',
    )
    if band:
        acc = {}
        for sc in ('optimistic', 'conservative'):
            e = RE.central_estimate_v2(pc, mrow, sc)
            if e:
                acc.setdefault('generator_kWh_100_band', []).append(round(e['E_gen'] / dist * 100, 3))
                acc.setdefault('traction_gross_kWh_100_band', []).append(round(e['E_trac_gross'] / dist * 100, 3))
                acc.setdefault('f_gen_band', []).append(round(e['f_gen'], 4))
        row.update({k: json.dumps(sorted(v)) for k, v in acc.items()})
    return row

def write_master(out):
    """M961: atomic write (a failed write leaves the file as it was)."""
    tmp = MASTER + '.tmp'
    out.to_csv(tmp, index=False)
    os.replace(tmp, MASTER)


def replace_master(rows):
    """M961 (audit A7), --all only: the file holds exactly the computed set. Refuses an empty set."""
    rows = [r for r in rows if r]
    if not rows:
        raise SystemExit('fuel_recon --all: empty result, %s not written' % MASTER)
    write_master(pd.DataFrame(rows).sort_values(['drive_type', 'date', 'file']).reset_index(drop=True))
    print(f'{MASTER}: {len(rows)} rows total (exact set of this run)')


def all_targets(files, unreconstructable=None):
    """M961: the fuel-instrumented drives of the master. Fails closed on a missing or unreadable raw file; a drive without the fuel-flow PID is listed as excluded."""
    missing = [f for f in files if not os.path.exists(BASE + f)]
    if missing:
        raise SystemExit('fuel_recon --all: %d raw file(s) missing (%s), %s not written' % (len(missing), ', '.join(missing[:5]), MASTER))
    out = []
    for f in files:
        try:
            pd.read_csv(BASE + f, nrows=0, low_memory=False)
        except Exception as e:
            raise SystemExit('fuel_recon --all: %s cannot be read (%s), %s not written' % (f, e, MASTER))
        if _has_fuel(BASE + f):
            out.append(f)
        else:
            print(f'  excluded {f}: generation not reconstructable (no fuel-flow PID, or no fuel samples while the engine ran)')
            if unreconstructable is not None and fuel_support.drive_coverage(BASE + f)[2] is not None:
                c = pd.read_csv(BASE + f, nrows=0, low_memory=False).columns
                if any(FUEL_FLOW_COL.lower() in x.lower() or x == RE.FLOW_ALIAS for x in c):      # M1004: the column exists, the samples do not
                    unreconstructable.append(f)
    return out


def upsert_master(rows):
    rows = [r for r in rows if r]
    if not rows:
        print('no rows to write'); return
    new = pd.DataFrame(rows)
    if os.path.exists(MASTER):
        old = pd.read_csv(MASTER)
        old = old[~old['file'].isin(new['file'])]
        out = pd.concat([old, new], ignore_index=True)
    else:
        out = new
    out = out.sort_values(['drive_type', 'date', 'file']).reset_index(drop=True)
    write_master(out)
    print(f'{MASTER}: {len(out)} rows total ({len(new)} added/updated)')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--exclude-nan-offset', action='store_true', help='M349: exclude (and count) drives whose master offset is NaN instead of using the corpus constant')
    ap.add_argument('--mc', type=int, default=0, help='if >0, attach optimistic/conservative scenario band')
    a = ap.parse_args()
    dm = pd.read_csv(BASE + 'drive_master.csv')
    dm = _rule_frame(dm)
    master = {r['file']: r for _, r in dm.iterrows()}
    unrec = []
    targets = all_targets(list(dm['file']), unrec) if a.all else [os.path.basename(f) for f in a.files]
    print(f'processing {len(targets)} fuel drive(s); band={bool(a.mc)}')
    const, n_cal, n_dist = corpus_offset(dm)     # M349: fail-closed if the calibrated offsets are not single-valued
    print(f'corpus offset {const} A (n={n_cal} calibrated, {n_dist} distinct)')
    rows, imputed_files, excluded = [], [], []
    for f in targets:
        if f not in master:
            print(f'  skip {f}: not in drive_master'); continue
        if not _has_fuel(BASE + f):
            print(f'  skip {f}: generation not reconstructable'); continue
        off, imputed = resolve_offset(master[f], const, exclude_nan=a.exclude_nan_offset)   # M349: never NaN
        if off is None:
            excluded.append(f); print(f'  skip {f}: NaN offset, excluded by --exclude-nan-offset'); continue
        if imputed:
            imputed_files.append(f)
        r = reconstruct(f, master[f], off, band=bool(a.mc))
        if r:
            rows.append(r); print(f'  ok  {f}: gen={r["generator_kWh_100"]} f_gen={r["f_gen"]} eta_eng={r["eta_eng"]}')
        else:
            print(f'  --  {f}: reconstruction returned None')
    (replace_master if a.all else upsert_master)(rows)
    rep = {'corpusOffsetA': const, 'nCalibrated': n_cal, 'nDistinctOffsets': n_dist, 'imputedWithCorpusConstant': imputed_files,
           'excludedNanOffset': excluded, 'nRows': len(rows)}
    if a.all:
        rep['notReconstructable'] = unrec
    print('M349 offset report:', json.dumps(rep))
    json.dump(rep, open('fuel_recon_offset_report.json', 'w'), indent=1)

if __name__ == '__main__':
    main()
