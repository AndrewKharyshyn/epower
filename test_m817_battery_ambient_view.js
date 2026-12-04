// M817 (analyses/M817_spec.md Rev 2): the Thermal-tab section "Battery vs Driver-Recorded Ambient" says what the pack mean and the deltas are, binds its figures to the payload (belowAmbient and
// batteryVsAmbientPeakConvention), carries the peak-convention disclosure with no preferred convention, and no longer prints the hand-typed range or its glosses. The carried block's registered census equals the live list.
const fs = require('fs');
let f = 0; const t = (n, c, x) => { if (!c) { f++; console.log('FAIL', n, x || ''); } else console.log('  ok:', n); };
const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8')), PC = A.batteryVsAmbientPeakConvention, BA = A.belowAmbient, L = A.batteryVsAmbient;
t('the carried block exists in summary_arrays.json (tools/battery_ambient_peak_sensitivity.py --splice)', !!PC);
const dp = L.map(r => r.deltaPeak).filter(v => v != null);
const ST = (A._artifactStamps || {}).batteryVsAmbientPeakConvention || {}, CARRIED = ST.carriedForward === true && ST.computationStatus === 'carriedForward' && Number(ST.basisNDrives) < A.meta.totalDrives;
// M827: the block is a one-off milestone result pinned to the 717-drive master and the M815 count (tools/battery_ambient_peak_sensitivity.py stops on any other master); it stays carried and labelled at that basis until a new analysis milestone refreshes it.
// A live block must equal the live list (a stale live block fails); a carried block must say so in its stamp and not exceed the live list.
t('the block registered census equals the live list, or the block is stamped carriedForward at an earlier basis (M827)', CARRIED ? (PC.listRows.nRows <= L.length && /CARRIED FORWARD/.test(ST.computationStatusNote || '')) : (PC.listRows.nRows === L.length && PC.listRows.deltaPeakRegistered.largest === Math.max(...dp) && PC.listRows.deltaPeakRegistered.atOrAbove15 === dp.filter(v => v >= 15).length && PC.listRows.deltaPeakRegistered.atOrAbove20 === dp.filter(v => v >= 20).length && PC.listRows.deltaPeakRegistered.atOrAbove26 === dp.filter(v => v >= 26).length));
t('the block states both definitions and that neither convention is preferred', /maximum of the 1 s pack-mean series that includes seconds with fewer than four sensors/.test(PC.definition.registered) && /all four sensors/.test(PC.definition.allFourSeconds) && /neither convention is preferred/.test(PC.scope));
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const mk = (html, hash) => new JSDOM(html, { url: 'http://localhost/xtrail_dashboard.html' + (hash || ''), runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
const fmt = v => Number(v).toLocaleString('en-US');
(async () => {
  const dom = mk(HTML, '#thermal'); await sleep(900);
  const d = dom.window.document;
  const sec = [...d.querySelectorAll('.xt-tile')].find(x => /Battery vs Driver-Recorded Ambient/.test((x.querySelector('h2') || {}).textContent || ''));
  t('the section is drawn on the Thermal tab', !!sec);
  if (!sec) { console.log('M817 BATTERY AMBIENT TEST FAILED'); process.exit(1); }
  const x = sec.textContent.replace(/\s+/g, ' ');
  t('the intro says what the pack mean is (sensors logged in each second, up to four, fewer than four included)', /Mean of the pack temperature sensors logged in each second \(up to four; seconds with fewer than four sensors are included\)/.test(x));
  t('the deltas are defined: start against the START ambient reading, peak against the END ambient reading', /Start delta = the first pack mean minus the START ambient reading; peak delta = the peak pack mean minus the END ambient reading\./.test(x));
  t('the closing sentence binds belowAmbient (n, largest gap, drive)', x.includes('Below-ambient starts: ' + fmt(BA.n) + ' drives start colder than the recorded ambient; the largest gap is ' + BA.maxDeltaC + '°C (' + BA.maxDeltaDrive + ').'), x.slice(x.indexOf('Below-ambient') - 20, x.indexOf('Below-ambient') + 200));
  const R = PC.listRows;
  t('the closing sentence binds the largest peak delta and the rows at +15 C or more under both conventions', x.includes('Peak deltas reach +' + R.deltaPeakRegistered.largest + '°C with the registered peak (' + fmt(R.deltaPeakRegistered.atOrAbove15) + ' rows at +15°C or more) and +' + R.deltaPeakAllFour.largest + '°C if only seconds with all four sensors are used (' + fmt(R.deltaPeakAllFour.atOrAbove15) + ' rows).'));
  const disc = (sec.querySelector('[data-peak-convention]') || {}).textContent || '';
  const M = PC.m799StartEndCounts;
  t('the disclosure binds the peak, M799 start and end counts and says neither convention is preferred', disc.includes('the peak is lower in ' + fmt(R.nBatPeakLower) + ' of ' + fmt(PC.basis.nDrivesWithAllFourSensors) + ' drives (' + fmt(R.nBatPeak2COrMore) + ' by 2°C or more)') && disc.includes('start values change in ' + fmt(M.pmStartChangedDrives) + ' and end values in ' + fmt(M.pmEndChangedDrives) + ' of ' + fmt(M.nDrivesWithAlternative) + ' drives (M799); neither convention is preferred.'), disc);
  t('the hand-typed range, "long fast legs", "Both are expected" and the old intro are gone', !/\+16 to \+26|long fast legs|Both are expected given the conditions|Pack-mean \(4-sensor\)|at start and at peak\./.test(x));
  t('no forbidden wording (corrected, more accurate, error, true, measured, typical) in the section', !/corrected|more accurate|\berror\b|\btrue\b|measured|typical/i.test(x));
  const dr = mk(HTML, '#records'); await sleep(900);
  const rt = dr.window.document.querySelector('.xt-root').textContent.replace(/\s+/g, ' ');
  t('the Records note uses the same pack-mean definition', /pack mean \(the mean of the pack temperature sensors available in each second, up to four\)/.test(rt));
  const html2 = HTML.replace(/"batteryVsAmbientPeakConvention"\s*:\s*\{/g, '"batteryVsAmbientPeakConventionX":{'); const dm2 = mk(html2, '#thermal'); await sleep(900);
  const x2 = [...dm2.window.document.querySelectorAll('.xt-tile')].find(s => /Battery vs Driver-Recorded Ambient/.test((s.querySelector('h2') || {}).textContent || ''));
  t('without the block the disclosure and the convention figures are not drawn, and the below-ambient sentence stays', html2 !== HTML && !!x2 && !x2.querySelector('[data-peak-convention]') && !/Peak deltas reach/.test(x2.textContent) && /Below-ambient starts:/.test(x2.textContent));
  console.log(f ? 'M817 BATTERY AMBIENT TEST FAILED' : 'M817 BATTERY AMBIENT TEST PASSED'); process.exit(f ? 1 : 0);
})();
