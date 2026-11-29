// M808 (analyses/M808_spec.md Rev 2): start-sample convention disclosure beside the heat-soak held-out fit-quality block. Every figure equals the carried payload leaf; no verdict wording; absent when the key is absent.
const fs = require('fs');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8'));
const V = A.heatSoakCarryover.startConventionSensitivity;
t('the carried block exists in summary_arrays.json (re-splice with tools/m808_splice.py after any heatSoakCarryover refresh)', !!V);
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const dom = new JSDOM(HTML, { runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
(async () => {
  await sleep(900);
  click([...d.querySelectorAll('nav.xt-nav button')].find(b => b.textContent.trim().toLowerCase() === 'thermal')); await sleep(600);
  const fq = d.querySelector('[data-soak-fitq]'), line = d.querySelector('[data-soak-convention]');
  t('the fit-quality block and the disclosure line are drawn', !!fq && !!line && fq.contains(line));
  const x = (line ? line.textContent : '').replace(/\s+/g, ' ');
  const bits = [V.pmStartChangedDrives + ' start and ' + V.pmEndChangedDrives + ' end values change', V.pairsWithChangedDelta + ' of ' + V.basis.nPairs + ' pairs', 'from ' + V.fitSet.registered + ' to ' + V.fitSet.alternative + ' pairs', V.tau.registered + ' h [' + V.tau.registeredCI.join(', ') + ']', V.tau.alternative + ' h [' + V.tau.alternativeCI.join(', ') + ']', V.f2Flags + ' sign, interval or statement flags', V.affectedCellLabels.join(', ') + ' cells', 'the corpus now has ' + V.basis.nDrivesMaster];
  t('every figure equals the payload leaf: ' + bits.filter(b => !x.includes(b)).join(' | '), bits.every(b => x.includes(b)));
  t('the overlap clause follows the script boolean', V.tau.mutualOverlap === x.includes("each point inside the other's interval"));
  t('scope and sensitivity-record wording present', /This applies to the pack cells; coolant and oil are not affected\./.test(x) && /This is a sensitivity record; neither convention is preferred\./.test(x));
  t('wording ladder: no corrected, true, more accurate, error, typical, measured, degradation, battery life', !/corrected|\btrue\b|more accurate|error|typical|measured|degrad|battery life/i.test(x));
  const strs = []; (function w(o) { if (typeof o === 'string') strs.push(o); else if (o && typeof o === 'object') Object.values(o).forEach(w); })(V);
  t('the payload strings carry no forbidden wording', !/corrected|more accurate|\btrue\b|error/i.test(strs.join(' | ')));
  console.log(f ? 'M808 START CONVENTION TEST FAILED' : 'M808 START CONVENTION TEST PASSED'); process.exit(f ? 1 : 0);
})();
