// M933 (analyses/M933_spec.md Rev 2): the Methods & Glossary panel no longer carries the "Revision tags (M-numbers)" list or its footer; the panel is OPENED in jsdom (the tab dumps are taken with it closed).
// The other glossary groups stay, and no tab text moved (the M810 / M811 pins pass without a re-pin).
const fs = require('fs');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML_PATH = process.env.XT_HTML || 'xtrail_dashboard.html';
const HTML = fs.readFileSync(HTML_PATH, 'utf8'), JSX = fs.readFileSync('xtrail_summary.jsx', 'utf8');
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  t('the source and the built page carry neither removed phrase nor the constant name', ['Revision tags (M-numbers)', 'internal revision identifiers', 'GLOSSARY_MTAGS'].every(s => !JSX.includes(s) && !HTML.includes(s)));
  t('the other glossary constants are still in the source', JSX.includes('const GLOSSARY_ABBR = [') && JSX.includes('const GLOSSARY_METHODS = [') && JSX.includes('Discrete-time hazard model (M119-v2)'));
  const dom = new JSDOM(HTML, { url: 'http://localhost/xtrail_dashboard.html#methods', runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
  await sleep(900);
  const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
  const nav = d.querySelector('nav.xt-nav');
  const gl = [...nav.querySelectorAll('button')].find(b => /Methods & Glossary/.test(b.textContent));
  click(gl); await sleep(300);
  t('the glossary opens', gl.getAttribute('aria-pressed') === 'true');
  const titles = [...d.querySelectorAll('div')].filter(e => e.children.length === 0 && e.style && e.style.textTransform === 'uppercase' && /^(Abbreviations|Methods & statistics|Revision tags \(M-numbers\))$/.test(e.textContent.trim())).map(e => e.textContent.trim());
  t('exactly two group headings remain: Abbreviations and Methods & statistics', titles.length === 2 && titles.includes('Abbreviations') && titles.includes('Methods & statistics'));
  const text = d.body.textContent;
  t('the open panel holds neither removed phrase nor a row of the removed list', !text.includes('Revision tags') && !text.includes('internal revision identifiers') && !text.includes('Target-torque-based charge-mode split') && !text.includes('Rainflow depth-of-discharge histogram'));
  t('the Methods tab and its Sessions ledger are still rendered', text.includes('Sessions (grouped by phase)'));
  console.log(f ? 'M933 GLOSSARY TEST FAILED' : 'M933 GLOSSARY TEST PASSED'); process.exit(f ? 1 : 0);
})();
