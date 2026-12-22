"""RC stream: run the independent per-drive recomputation (rc_lib) over EVERY canonical drive of drive_master.csv (full corpus; the
stratified-sample requirement is a subset of this). Reads the isolated work copy only. Writes rc_perdrive.csv and rc_run_env.json here.
Usage: python rc_run.py <work_dir> [n_workers]"""
import sys, os, json, re, platform, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rc_lib


def _one(args):
    key, path = args
    try:
        r = rc_lib.drive_quantities(path)
    except Exception as e:  # recorded, never silently dropped
        r = {'error': repr(e)}
    r['file'] = key
    r['raw_path'] = os.path.basename(path)
    return r


def main():
    work = sys.argv[1]
    nw = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    dm = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False, usecols=['file'])
    man = json.load(open(os.path.join(work, 'raw_manifest.json'), encoding='utf-8'))['files']
    msha = {m['canonical']: m['sha256'] for m in man if m.get('role') == 'canonical'}
    idx = {}
    for n in os.listdir(os.path.join(work, 'raw')):
        if n.lower().startswith('e4orce') or 'comparison' in n.lower():
            continue
        k = rc_lib.digits_key(n)
        if k:
            idx.setdefault(k, []).append(os.path.join(work, 'raw', n))
    jobs, missing, ambiguous = [], [], []
    for f in dm['file']:
        c = idx.get(rc_lib.digits_key(f), [])
        if not c:
            missing.append(f); continue
        if len(c) > 1:
            ambiguous.append(f)
        jobs.append((f, c[0]))
    t0 = time.time()
    with ProcessPoolExecutor(nw) as ex:
        rows = list(ex.map(_one, jobs, chunksize=4))
    out = pd.DataFrame(rows)
    out['sha_matches_manifest'] = [msha.get(rc_lib.digits_key(f)) == s for f, s in zip(out['file'], out.get('sha256'))]
    out['master_key_form'] = np.where(out['file'].str.match(r'^\d{8}_\d{6}\.csv$'), 'canonical', 'raw_name_form')
    out.to_csv(os.path.join(HERE, 'rc_perdrive.csv'), index=False)
    env = {'python': platform.python_version(), 'numpy': np.__version__, 'pandas': pd.__version__, 'platform': platform.platform(),
           'work_dir': work, 'n_master': int(len(dm)), 'n_processed': int(len(out)), 'missing_raw': missing, 'ambiguous_raw': ambiguous,
           'n_sha_mismatch': int((~out['sha_matches_manifest']).sum()), 'n_errors': int(out['error'].notna().sum()) if 'error' in out else 0,
           'seconds': round(time.time() - t0, 1), 'production_code_imported': 'none (rc_lib is self-contained)'}
    json.dump(env, open(os.path.join(HERE, 'rc_run_env.json'), 'w', encoding="utf-8"), indent=1)
    print(json.dumps(env)[:1500])


if __name__ == '__main__':
    main()
