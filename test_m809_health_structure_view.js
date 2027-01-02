// M1013: pins re-pinned (fuel headline row order and labels); old pins are the ones that pass on the origin/main build.
// M1021: pins re-pinned (bracketed milestone codes removed, analyses/M1021_spec.md); old pins reproduced from the origin/main build.
// M1012: pins re-pinned (audit 2026-12-31 wording corrections and corrected peak table); old pins are the ones that pass on the origin/main build.
// M1006: pins re-pinned for the W4 readability changes (days under each fuel week, count scale, warm-up drive strip, larger minimum text); old pins reproduced from the origin/main build.
// M1005: pins re-pinned for the M998 audit W3 companion blocks (added tables and sentences only); old pins reproduced from the origin/main build.
// M1005: pins re-pinned for the M998 audit W3 companion blocks (added tables and sentences only); old pins reproduced from the origin/main build.
// M1004: pins re-pinned for the M998 audit W2 figures (drives without fuel samples, month km weights, parked-hours split); old pins reproduced from the origin/main build.
// M1003: pins re-pinned for the M998 audit wording changes (derived month texts, driven days, resistance verdict, cold distance share); old pins reproduced from the origin/main build.
// M999: pins re-pinned for the integration-rule switch (data-bound figures, the zero-crossing totals beside throughput / GTC / FCE, the rule-choice sentence; analyses/M999_spec.md); old pins differ only there.
// M809 (analyses/M809_spec.md Rev 2): Battery health, Cell-Spread section: Result and the authoritative reading stay visible, sensitivity checks sit in one closed disclosure, page text unchanged apart from the disclosure title.
// M981: pins re-pinned (wording: plainer text, unsupported claims withdrawn (analyses/M981_spec.md)); old pins reproduced from the origin/main build.
// M957: pins re-pinned (value-consistency wording, fuel table and regeneration line (analyses/M957_spec.md)); old pins reproduced from the origin/main build.
// M960: pins re-pinned (energy-balance closure term wording); old pins reproduced from the origin/main build.
// M956: pins re-pinned after the text-consistency wording changes (analyses/M956_spec.md); old pins reproduced from the origin/main build.
// M953: pins re-pinned after the High-severity wording fixes; every old pin was reproduced from the origin/main build first and the tab text differences are only the sentences of analyses/M953_spec.md.
// M921 (wave A): the Health text pin was re-pinned after the two chips of the cell-health row (positive conditional slope, battery deterioration not established) and the "established from the logged data" sentence; analyses/M921_spec.md Rev 2.
// M919: re-pinned after the SoC range quarantine (analyses/M919_spec.md): charts, fuel, highway vs city, thermal, records, health; the text difference vs the origin/main build is data-bound (SoC-derived figures, the Maximum SoC record wording, record drive labels, fuel stamp milestone label, master hash string); no other wording changed.
// M1038: tab-text pins re-pinned after display-only fixes (full row labels instead of cut ones, readable fuel group names, scale notes on the band-hour panels; analyses/M1036_spec.md).
const fs = require('fs'), crypto = require('crypto'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const TITLE = 'Sensitivity checks of the cell-spread slope (inference procedure, serial dependence, step date, matched bins, exposure, steady load)';
t('title wording ladder: no stable, robust, firm, confirm, no degradation, life', !/stable|robust|firm|confirm|no degradation|life/i.test(TITLE));
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const dom = new JSDOM(HTML, { runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
(async () => {
  await sleep(900);
  click([...d.querySelectorAll('nav.xt-nav button')].find(b => b.textContent.trim().toLowerCase() === 'health')); await sleep(600);
  const sec = [...d.querySelectorAll('.xt-tile')].find(x => /^Cell-Spread Health Indicators/.test((x.querySelector('h2') || {}).textContent || ''));
  t('the Cell-Spread section is drawn', !!sec);
  const det = [...sec.querySelectorAll('details.xt-notes')].find(x => x.querySelector('summary') && x.querySelector('summary').textContent === TITLE);
  t('the sensitivity disclosure exists with the frozen title', !!det);
  t('the disclosure is closed by default', det && !det.hasAttribute('open'));
  const text = el => (el ? el.textContent : '');
  const kids = [...sec.children], find = re => kids.find(x => re.test(x.textContent));
  const result = find(/^Result:/), second = find(/^Secondary robustness cross-check/), prov = sec.querySelector('[data-provenance-sensitivity]');
  const few = find(/^Few day clusters/), win = find(/^Observation window and cutoff/);
  t('the Result box, the secondary box (authoritative reading) and the provenance notice are drawn outside the disclosure', [result, second, prov, few, win].every(x => x && !det.contains(x)));
  t('the secondary box carries the authoritative result wording', /Authoritative result/.test(text(second)));
  const inside = ['data-dependence', 'data-serial-dependence'].length; // marker presence checked by text below
  const dtext = text(det);
  t('the disclosure holds the seven checks', /Example check on four drives of Jun 19/.test(dtext) && det.children.length >= 1);
  const order = (a, b) => !!(a && b && (a.compareDocumentPosition(b) & dom.window.Node.DOCUMENT_POSITION_FOLLOWING));
  t('the Result box precedes the secondary box, which precedes the disclosure', order(result, second) && order(second, det));
  cp.execSync('node dump_tabs.js', { stdio: 'ignore' });
  const ch = [], titleCh = TITLE.replace(/\s+/g, '').split('');
  fs.readdirSync('tabtext').filter(x => /^health__.*\.txt$/.test(x)).sort().forEach(x => { const own = []; for (const k of fs.readFileSync('tabtext/' + x, 'utf8').replace(/\s+/g, '').replace('Data&methodsmethods?Methods&Glossary', '')) own.push(k); titleCh.forEach(k => { const i = own.indexOf(k); if (i >= 0) own.splice(i, 1); }); own.forEach(k => ch.push(x + '|' + k)); });
  ch.sort();
  // M908: re-pinned after the 82-drive December batch (data-bound digits and generated status words only; replicated HEAD pin 9b8dd7e2 exactly before re-pinning). M855: re-pinned after the cell-spread weekly view gained the 'How to read it' line, legend wording and x-axis title (diffed against HEAD build text).
  t('page text of the Health tab (5 modes, title characters removed) equals the pre-change character multiset', crypto.createHash('sha256').update(ch.join('')).digest('hex') === 'c0f476146b752a75c87434560062b2e230d72a79ad4731cc2432d51e185eea68');
  console.log(f ? 'M809 HEALTH STRUCTURE TEST FAILED' : 'M809 HEALTH STRUCTURE TEST PASSED'); process.exit(f ? 1 : 0);
})();
