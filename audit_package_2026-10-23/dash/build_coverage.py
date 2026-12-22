"""DB audit 2026-10-23: assemble coverage_matrix.csv from
  - inventory.json (jsdom walk by inventory.js: tab x cohort mode x section, local controls, compare subsets)
  - kpi_recompute.json (independent pandas recomputation of headline KPIs)
  - manual_trace.json (auditor-traced elements: browser visual checks and payload spot checks)
  - xtrail_summary.jsx (section title -> component -> S.* keys / seasonal ids, by static source scan)
  - summary_arrays.json (_provenance of the bound block -> generating script)
Run with cwd = isolated work copy: python -I build_coverage.py <inventory.json> <kpi.json> <manual_trace.json> <out.csv>
"""
import json, re, sys, csv, collections
INV, KPI, MAN, OUT = sys.argv[1:5]
R = json.load(open(INV, encoding='utf-8'))
K = json.load(open(KPI, encoding='utf-8'))
M = json.load(open(MAN, encoding='utf-8'))
src = open('xtrail_summary.jsx', encoding='utf-8').read()
lines = src.split('\n')
A = json.load(open('summary_arrays.json', encoding='utf-8'))
csa = open('compute_summary_arrays.py', encoding='utf-8').read()

# component bodies
fn_pos = [(m.start(), m.group(1)) for m in re.finditer(r'^function (\w+)\s*\(', src, re.M)]
bodies = {}
for i, (p, n) in enumerate(fn_pos):
    bodies[n] = src[p: fn_pos[i + 1][0] if i + 1 < len(fn_pos) else len(src)]
def keys_of(comp, depth=0, seen=None):
    seen = seen or set()
    if comp in seen or comp not in bodies or depth > 2:
        return set(), set()
    seen.add(comp)
    b = bodies[comp]
    ks = set(re.findall(r'\bS\??\.(\w+)', b))
    ids = set(re.findall(r'cohortOr\("(\w+)"', b)) | set(re.findall(r'CompareBlock id="(\w+)"', b)) | set(re.findall(r'seasonalData\("(\w+)"', b))
    for sub in set(re.findall(r'<([A-Z]\w+)', b)):
        if sub in bodies and sub not in ('Section', 'Callout', 'Kpi', 'Collapsible', 'MetricHighlight', 'EvidenceBadge', 'Caveat', 'ColdNoData', 'CompareBlock'):
            k2, i2 = keys_of(sub, depth + 1, seen)
            ks |= k2; ids |= i2
    return ks, ids
# section title -> component(s), from <Section ... title="..."> ... </Section> in App
sec_map = {}
for m in re.finditer(r'<Section\b([^>]*?)title=(?:"([^"]+)"|\{`([^`]+)`\})([^>]*)>(.*?)</Section>', src, re.S):
    title = (m.group(2) or m.group(3) or '').strip()
    inner = m.group(5)
    comps = [c for c in re.findall(r'<([A-Z]\w+)', inner) if c in bodies and c not in ('Callout', 'Kpi', 'Collapsible', 'MetricHighlight', 'EvidenceBadge', 'Caveat', 'Section')]
    ks = set(re.findall(r'\bS\??\.(\w+)', inner)); ids = set()
    for c in comps:
        k2, i2 = keys_of(c); ks |= k2; ids |= i2
    line = src[:m.start()].count('\n') + 1
    sec_map[re.sub(r'\$\{[^}]*\}', '*', title)[:60]] = dict(comps=comps[:4], keys=sorted(ks), ids=sorted(ids), line=line)
def match_sec(title):
    t = title.strip()
    best = None
    for k, v in sec_map.items():
        pre = k.split('*')[0].strip()
        if pre and t.upper().startswith(pre.upper()[:min(len(pre), 25)]):
            if best is None or len(pre) > len(best[0]):
                best = (pre, v)
    return best[1] if best else None
def gen_of(keys, ids):
    out = []
    for k in keys:
        blk = A.get(k)
        prov = blk.get('_provenance') if isinstance(blk, dict) else None
        if isinstance(prov, str):
            mm = re.search(r'(tools/\w+\.py|\w+\.py)', prov)
            out.append(f'{k}<-{mm.group(1) if mm else prov[:40]}')
        elif k in A:
            fm = re.search(r"\n(?:def (\w+)[^\n]*\n(?:(?!\ndef ).)*?)['\"]" + re.escape(k) + r"['\"]\s*[:\]]", csa, re.S)
            out.append(f'{k}<-compute_summary_arrays.py' + (f':{fm.group(1)}' if fm else ''))
        elif k in ('totalDrives', 'totalKm', 'totalHours', 'odometer', 'dateRange', 'gtcSum', 'fceSum', 'rfEfcSum'):
            out.append(f'{k}<-meta (compute_summary_arrays.py:build_summary_arrays)')
    for i in ids:
        out.append(f'seasonalCharts.charts.{i}<-compute_seasonal.py/cohort pipeline')
    return '; '.join(out[:8])

rows = []
# 1. per tab x section, aggregated over modes
agg = collections.OrderedDict()
for s in R['states']:
    if s['status'] != 'ok':
        rows.append(dict(element_state=f"cohort mode {s['mode']}", tab=s['tab'], source_key='cohortMeta / seasonalCharts._meta.cohortCounts', generating_field='', verification_method='jsdom click', result=s['status'], verification_level='structurally checked', remaining_gap=''))
        continue
    for x in s['sections']:
        k = (s['tab'], x['title'][:90])
        a = agg.setdefault(k, dict(modes=[], kpis=0, tables=0, tableRows=0, svgs=0, marks=0, nan=0, neg=0, out=0, outEx=[], anom=set(), nodata=[], ctrls=set(), allref=set(), hashes=set(), callouts=0))
        a['modes'].append(s['mode']); a['kpis'] = max(a['kpis'], len(x['kpis'])); a['tables'] = max(a['tables'], len(x['tables']))
        a['tableRows'] = max(a['tableRows'], sum(t['rows'] for t in x['tables'])); a['svgs'] = max(a['svgs'], len(x['svgs']))
        a['marks'] = max(a['marks'], sum(v['marks'] for v in x['svgs'])); a['nan'] += sum(v['nanGeom'] for v in x['svgs'])
        a['neg'] += sum(v['negSize'] for v in x['svgs']); o = sum(v['outside'] for v in x['svgs'])
        if o:
            a['out'] += o; a['outEx'].append(s['mode'] + ':' + ','.join(sum([v['outsideEx'] for v in x['svgs']], []))[:80])
        for t in x['anom']:
            # value-position nulls only (prose such as 'null result', 'NaN-offset row', 'vreg_R_pack NaN' is legitimate)
            if re.search(r'(\babout|=|\bof|\bat|\bis)\s+null\b|\bnull\s?(°|%|kWh|km|kW|mV|A\b|s\b|h\b)|(?<!is )\bundefined\b|\btime to c C\b|\bInfinity\b|\[object', t):
                a['anom'].add(s['mode'] + ':' + t[:70])
        if x['markers'].get('data-cold-nodata') or x['markers'].get('data-not-observed'):
            a['nodata'].append(s['mode'])
        if x['allrefBadge']:
            a['allref'].add(s['mode'])
        a['hashes'].add((s['mode'], x['textHash'])); a['callouts'] = max(a['callouts'], x['callouts'])
        for c in x['ctrls']:
            a['ctrls'].add(c)
for (tab, title), a in agg.items():
    ms = match_sec(title)
    keys = ms['keys'] if ms else []; ids = ms['ids'] if ms else []
    distinct = len(set(h for _, h in a['hashes']))
    cohort_resp = 'responds to cohort (text differs across modes: %d distinct of %d)' % (distinct, len(a['hashes'])) if distinct > 1 else 'identical text in all modes'
    exp = 'All-data reference badge in non-All modes' if a['allref'] else ('season-aware (no badge)')
    issues = []
    if a['nan']: issues.append(f"{a['nan']} SVG marks with NaN geometry")
    if a['neg']: issues.append(f"{a['neg']} negative rect sizes")
    if a['out']: issues.append(f"{a['out']} marks outside viewBox ({'; '.join(a['outEx'])[:160]})")
    if a['anom']: issues.append('literal null/NaN rendered: ' + ' | '.join(sorted(a['anom']))[:200])
    if distinct == 1 and not a['allref'] and len(a['modes']) == 5:
        issues.append('no All-data badge but identical text in all cohort modes (check intended corpus-wide)')
    res = 'PASS (structural)' if not issues else 'ISSUE: ' + '; '.join(issues)
    rows.append(dict(element_state=f"section '{title}' [{a['kpis']} KPI cards, {a['tables']} tables/{a['tableRows']} rows, {a['svgs']} charts/{a['marks']} marks, {a['callouts']} callouts; controls: {', '.join(sorted(a['ctrls']))[:120]}]",
                     tab=tab, source_key=', '.join(keys[:12]) + (' | seasonal: ' + ','.join(ids) if ids else ''),
                     generating_field=gen_of(keys[:6], ids[:3]) if (keys or ids) else ('component not resolved by static scan' if not ms else ''),
                     verification_method=f"jsdom render in modes {','.join(a['modes'])}; SVG geometry/viewBox check; null/NaN text scan; {cohort_resp}; {exp}; empty-state markers in modes: {','.join(a['nodata']) or 'none'}",
                     result=res, verification_level='structurally checked',
                     remaining_gap='values not recomputed (structure only)' + ('' if keys or ids else '; S.* binding not resolved statically')))
# 2. controls
for c in R['controls']:
    if c.get('result') == 'disabled':
        res = 'disabled control'
    else:
        bad = (c.get('errs') or []) + [a for a in (c.get('anom') or []) if re.search(r'NaN|undefined|Infinity', a)]
        res = ('changed section render' if c.get('changed') else 'no render change (control already in this state at click time, or state not visible)') + ('; ERR ' + ' | '.join(bad)[:120] if bad else '')
        si = c.get('svgIss') or {}
        if si.get('nan') or si.get('neg'):
            res += f"; svg nan={si.get('nan')} neg={si.get('neg')}"
    rows.append(dict(element_state=f"control '{c['control']}' in section '{c['section'][:60]}' (mode {c['mode']})", tab=c['tab'], source_key='(local component state)',
                     generating_field='', verification_method='jsdom click (sequential), section fingerprint before/after, console errors, null/NaN scan',
                     result=res, verification_level='structurally checked', remaining_gap='numbers shown after toggling not recomputed'))
for c in R['cmpSubsets']:
    rows.append(dict(element_state=f"compare-series toggle '{c.get('toggled', c.get('key'))}' -> selected {c.get('selected')}", tab=c['tab'], source_key='CompareCtx; seasonalCharts.charts.*.data.<cohort>',
                     generating_field='compute_seasonal.py / cohort_arrays.py', verification_method='jsdom click, all sections re-described', result=f"{c.get('nSections')} sections; svg NaN={c.get('svgNan')} outside={c.get('svgOutside')}; console errors={len(c.get('errs', []))}",
                     verification_level='structurally checked', remaining_gap='only single-toggle subsets from the default selection; not every 2^4 combination'))
# 3. KPIs recomputed independently
for k in K:
    if k.get('payloadAgrees') is None and k.get('nRenderedFiles') is None:
        res = f"independent {k['independent']} vs payload/threshold {k['payload']} ({k.get('note', '')})"
    else:
        res = ('MATCH' if k.get('payloadAgrees') else 'DIFFERS') + f": independent {k['independent']} vs payload {k['payload']}; display string '{k.get('displayString')}' found in {k.get('nRenderedFiles')} tab dumps"
    rows.append(dict(element_state=f"headline value: {k['kpi']}", tab='overview/charts/health (see dumps)', source_key='meta.* / cohortMeta.*',
                     generating_field='compute_summary_arrays.py (meta, cohortMeta) from drive_master.csv / seasonal_drive_master.csv',
                     verification_method='independent pandas recomputation from drive_master.csv (kpi_recompute.py) + rendered-string search in tabtext dumps',
                     result=res, verification_level='independently recomputed', remaining_gap=k.get('note', '') or 'master taken as given (raw -> master not re-run)'))
# 4. manual traces
for m in M:
    rows.append(m)
# 5. not covered
for g in [
    ('Glossary / Methods overlay', 'all', 'opened once in All mode; text length only'),
    ('Hover tooltips (BatteryOperatingMap, SocBySpeed, RTFlow, etc.: 8 components with hover state)', 'charts/distribution/fuel', 'not exercised (jsdom has no pointer geometry; not hovered in browser)'),
    ('Sliders / index controls in VgtAirPath (ti/di/ui state) and CrawlStopGo axis/pop/curve', 'distribution', 'exercised only through the generic button walk; values not recomputed'),
    ('Every 2^n combination of compare-series toggles', 'compare', 'only one-off toggles from the default'),
    ('Layout at phone width / print', 'all', 'not checked'),
    ('Download CSV button output content (ambient table)', 'thermal', 'click did not change DOM; file content not inspected'),
    ('Pixel-level text overlap / legibility', 'all', 'only 3 views screenshotted (Overview header, High-SoC regen Shoulder, P history All)'),
    ('Raw -> drive_master derivation', 'all', 'out of stream scope; master MD5 verified only')]:
    rows.append(dict(element_state=g[0], tab=g[1], source_key='', generating_field='', verification_method='NOT COVERED', result='not verified', verification_level='not verified', remaining_gap=g[2]))
with open(OUT, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['element_state', 'tab', 'source_key', 'generating_field', 'verification_method', 'result', 'verification_level', 'remaining_gap'])
    w.writeheader(); w.writerows(rows)
c = collections.Counter(r['verification_level'] for r in rows)
iss = sum(1 for r in rows if str(r['result']).startswith('ISSUE') or 'DIFFERS' in str(r['result']))
unres = sum(1 for r in rows if 'not resolved' in r.get('generating_field', '') or 'not resolved' in r.get('remaining_gap', ''))
print('rows', len(rows), dict(c), 'issue rows', iss, 'sections unresolved binding', unres, 'sections', len(agg))
