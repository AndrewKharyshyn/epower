// M927 (analyses/M927_spec.md Rev 2): the per-signal lookup-offset table beside the cloud timestamp note, checked on the rendered tab text against the payload block S.cloudSignalLookup
// (all five cohort modes); dumps go to a temporary directory so the shared tabtext/ is never touched.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const HTML = process.env.XT_HTML || path.resolve('xtrail_dashboard.html');
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'xt_m927_')); fs.mkdirSync(path.join(d, 'tabtext'));
cp.execFileSync(process.execPath, [path.resolve('dump_tabs.js')], { cwd: d, env: Object.assign({}, process.env, { XT_HTML: HTML }), stdio: 'ignore' });
const rd = (tab, m) => fs.readFileSync(path.join(d, 'tabtext', tab + '__' + (m || 'all') + '.txt'), 'utf8');
const A = JSON.parse(fs.readFileSync(path.resolve('summary_arrays.json'), 'utf8'));
const L = A.cloudSignalLookup, S = L.signals, MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
// the cloud timestamp note sits on the tab that renders CloudCrossCheckThermal; find it by its text in the dump of every tab
const TABS = fs.readdirSync(path.join(d, 'tabtext')).filter(n => n.endsWith('__all.txt')).map(n => n.replace('__all.txt', ''));
const host = TABS.find(tb => rd(tb).includes('Estimated cloud-to-OBD lookup offset per signal'));
t('Payload: the later set is the frozen list and the registered result is not flagged', L.late.frozenListMatches === true && L.late.listSha16 === '0b8e40197f5d4f5f' && L.late.nDrives === 82);
t('Payload: the existing cloud notes are untouched (X4 still reads adoptGlobalOffset false)', A.cloudCrossChecks.x4Timestamps.adoptGlobalOffset === false);
t('Display: the table is rendered on a tab', !!host);
const txt = host ? rd(host) : '';
t('Display: the convention, the later-file wording, the flat-minimum sentence and the no-single-offset statement are shown', txt.includes('An offset of +d compares the cloud value at time t with the OBD value at t + d') && txt.includes('not an independent validation') && txt.includes('the minimum is flat') && txt.includes('one offset is never applied to every signal'));
t('Payload: no signal reads validated', ['speed', 'pedal', 'coolant', 'position'].filter(k => S[k]).every(k => !/^validated/i.test(S[k].verdict)));
t('Display: every signal row shows the chosen offset, the later-file counts and the verdict from the payload', ['speed', 'pedal', 'coolant', 'position'].filter(k => S[k]).every(k => { const b = S[k]; return txt.includes(b.verdict) && (!b.late || b.late.nObs === 0 || txt.includes(b.late.nDrives + ' / ' + b.late.nDays + ' / ' + b.late.nObs)); }));
t('Display: the odometer layer is a label only', txt.includes(L.odometer.layer));
t('Display: the speed clustering and the OBD-for-peak-speed rule are stated', txt.includes('The displayed speed is grouped at a few values') && txt.includes('Peak speed, high-speed time and short transients stay on the OBD'));
t('Display: the position statement follows the later-file pair count and names the counted reason', !S.position || txt.includes(S.position.late.nPairs === 0 ? S.position.obdPositionChannelDrives.late + ' of the ' + S.position.obdPositionChannelDrives.lateTotal + ' later drives have an OBD position channel), so there is no independent later-batch validation of the position offset' : 'later-file fixes: ' + S.position.late.nPairs));
// M981: the digest and the full labels are in the hover title (checked in the source); the text shows the label without hashes (readerBasis)
const JSX = fs.readFileSync(path.resolve('xtrail_summary.jsx'), 'utf8'), rb = new Function(JSX.match(/function readerBasis\(s\)\{[\s\S]*?\n  \.replace\([^\n]*; \}/)[0] + '; return readerBasis;')();
t('Display: the provenance line names role, span and each note basis label without hashes; digest and full labels are in the title', !txt.includes(String(L.provenance.storeDigest).slice(0, 12)) && JSX.includes('<span title={`store digest ${P.storeDigest}; `+["X1","X2","X3","X4"].map(k=>`${k} ${P.notes[k].basisLabel}`)') && txt.includes('Provenance (auxiliary)') && ['X1', 'X2', 'X3', 'X4'].every(k => txt.includes(rb(L.provenance.notes[k].basisLabel))));
t('Display: the coolant interval statistic is named', !S.coolant || txt.includes(S.coolant.diagnostics.obdIntervalStatistic));
t('Display: no clock-fault, corrected or aligned wording', !/clock fault|clock error|corrected cloud|aligned dataset|independently validated/i.test(txt.replace('not an independent validation', '')));
t('Display: the table is in every cohort mode', host && MODES.every(m => rd(host, m).includes('Estimated cloud-to-OBD lookup offset per signal')));
console.log(f ? 'M927 VIEW TEST FAILED' : 'M927 VIEW TEST PASSED');
process.exit(f ? 1 : 0);
