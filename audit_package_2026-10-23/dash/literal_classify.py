"""DB audit 2026-10-23: heuristic classification of rendered literals extracted by literal_scan.js.
Run with cwd = isolated work copy:  python -I <path>/literal_classify.py <literals.json> <out.csv> <manual.json>
Classes: legitimate constant/config; external reference needing provenance; dated historical snapshot;
duplicated computed value; stale/unsupported narrative; suspected error; no quantitative content.
The heuristic only proposes a class; rows listed in manual.json (by line + substring) override it with an
auditor-verified class, note and recommendation (verification column says which).
"""
import json, re, sys, csv
L = json.load(open(sys.argv[1], encoding='utf-8'))
OUT = sys.argv[2]
MAN = json.load(open(sys.argv[3], encoding='utf-8')) if len(sys.argv) > 3 else []
A = json.load(open('summary_arrays.json', encoding='utf-8'))
C = json.load(open('summary_config.json', encoding='utf-8'))

vals = set()
def walk(o):
    if isinstance(o, bool):
        return
    if isinstance(o, (int, float)):
        for d in (0, 1, 2, 3):
            vals.add(f'{round(o, d):.{d}f}')
        return
    if isinstance(o, dict):
        for v in o.values():
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)
walk(A)

counts = {str(A['meta']['totalDrives']), str(A['meta']['loggedDates'])}
UNIT = r'(drives?|days?|calendar days|km|kWh|GTC|FCE|EFC|h\b|hours|%|A\b|kW|mV|mΩ|mOhm|°C|C\b|L/100|L\b|samples|trips|events|files|runs)'
NUM = re.compile(r'(?<![\w.\-])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(?:–|-|to)?\s*(\d+(?:\.\d+)?)?\s*' + UNIT)
EXT = re.compile(r'Article|Regulation|Reg\.|Wikner|Chalmers|WLTP|Nissan|datasheet|et al|IEC|ISO\b|SAE|Arrhenius|Woehler|Wöhler|NMC|LFP|manufacturer|OEM|brochure|published|Toyota|Honda|Kia|Hyundai|literature|\[\d+\]', re.I)
HIST = re.compile(r'\bM\d{2,3}\b.*\(20\d\d-\d\d-\d\d\)|v[345]-era|historical|originally|previously|was quoted|superseded|at n=\d|earlier build|pre-M\d|former|retired|legacy', re.I)
DEF = re.compile(r'[≥≤<>]\s*\d|\bbins?\b|threshold|gate|floor|cut-?off|window|edges?|seed|draws|B=\d|bootstrap|tolerance|debounce|\d+\s*-\s*\d+\s*km/h|km/h|rpm|Hz|\bs\b grid|minimum|at least|per 100 ?km|/100 ?km|per 10,000', re.I)
rows = []
for x in L:
    t = x['text']
    toks = [m.group(0).strip() for m in NUM.finditer(t)]
    nums = [m.group(1).replace(',', '') for m in NUM.finditer(t)]
    cls, why = None, ''
    if not toks:
        cls = 'no quantitative content'
        if EXT.search(t):
            cls, why = 'external reference needing provenance', 'external source named, no number+unit token'
    elif EXT.search(t):
        cls, why = 'external reference needing provenance', 'names an external source'
    elif HIST.search(t):
        cls, why = 'dated historical snapshot', 'milestone-dated / era wording'
    else:
        dup = [n for n in nums if n in vals and len(n.replace('.', '')) >= 3]
        cnt = [m for m in NUM.finditer(t) if m.group(3) and m.group(3).startswith('drive')]
        stale_cnt = [m.group(1) for m in cnt if m.group(1).replace(',', '') not in vals and int(float(m.group(1).replace(',', ''))) > 20]
        if stale_cnt:
            cls, why = 'stale/unsupported narrative', 'drive count not found among current payload values: ' + ','.join(stale_cnt)
        elif dup:
            cls, why = 'duplicated computed value', 'token(s) equal a current payload value: ' + ','.join(dup[:4])
        elif DEF.search(t):
            cls, why = 'legitimate constant/config', 'definition/threshold/unit wording'
        else:
            cls, why = 'legitimate constant/config', 'small/definitional number (heuristic default; not individually verified)'
    rows.append(dict(line=x['line'], function=x.get('fn', ''), kind=x['kind'], attr=x.get('attr') or '', tokens=' ; '.join(toks[:6]),
                     text=t[:300], heuristic_class=cls, heuristic_reason=why, final_class=cls, verification='heuristic only',
                     note='', recommendation=''))
# recommendations by class
REC = {'legitimate constant/config': 'keep as literal (definition); optionally bind to the constant that drives the computation',
       'external reference needing provenance': 'keep; ensure the source is in constantProvenance / assumptions registry with verified flag',
       'dated historical snapshot': 'keep as a labelled dated snapshot; do not present as current',
       'duplicated computed value': 'bind to the S.* key that already holds the value (currently equal; drifts on next ingestion)',
       'stale/unsupported narrative': 'review: bind to S.* or delete; if historical, label with milestone and corpus size',
       'suspected error': 'fix',
       'no quantitative content': 'none'}
for r in rows:
    r['recommendation'] = REC[r['final_class']]
for mrow in MAN:
    hit = [r for r in rows if r['line'] == mrow['line'] and mrow['match'] in r['text']]
    if not hit:
        rows.append(dict(line=mrow['line'], function=mrow.get('function', ''), kind='manual', attr='', tokens=mrow['match'], text=mrow.get('text', mrow['match']),
                         heuristic_class='(not extracted)', heuristic_reason='', final_class=mrow['class'], verification=mrow['verification'], note=mrow['note'], recommendation=mrow['recommendation']))
    for r in hit:
        r.update(final_class=mrow['class'], verification=mrow['verification'], note=mrow['note'], recommendation=mrow['recommendation'])
rows = [r for r in rows if r['final_class'] != 'no quantitative content' or r['verification'] != 'heuristic only']
rows.sort(key=lambda r: r['line'])
with open(OUT, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)
from collections import Counter
print(len(rows), Counter(r['final_class'] for r in rows), Counter(r['verification'] for r in rows))
