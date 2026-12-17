// M856 (analyses/M856_spec.md Rev 3, section 12 test 5): jsdom display tests of the compiled views. 300 ms per tab before targeting content.
const fs=require('fs');const {JSDOM}=require('jsdom');
if(typeof globalThis.MessageChannel==='undefined'){globalThis.MessageChannel=class{constructor(){this.port1={onmessage:null,postMessage:d=>setImmediate(()=>this.port2.onmessage&&this.port2.onmessage({data:d}))};this.port2={onmessage:null,postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))};}};}
const HTML=fs.readFileSync(process.env.XT_HTML||'xtrail_dashboard.html','utf8');
const A=JSON.parse(fs.readFileSync('summary_arrays.json','utf8'));
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let fails=0;const ok=(label,c,extra)=>{console.log((c?'PASS ':'FAIL ')+label+((!c&&extra)?' - '+extra:''));if(!c)fails++;};
const errs=[];
const dom=new JSDOM(HTML,{runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){w.MessageChannel=globalThis.MessageChannel;w.console.error=(...a)=>errs.push(a.join(' '));}});
const d=dom.window.document;const click=el=>el.dispatchEvent(new dom.window.MouseEvent('click',{bubbles:true}));
const btns=()=>[...d.querySelectorAll('button')];
const TABS=['overview','charts','fuel','distribution','highway vs city','thermal','records','health','conclusions','methods'];
const goTab=async t=>{click(btns().find(b=>b.textContent.trim().toLowerCase()===t));await sleep(300);};
const cohort=async m=>{const b=d.querySelector(`button[data-cohort-btn="${m}"]`);if(b&&!b.disabled){click(b);await sleep(300);}return !!b&&!b.disabled;};
const BAD=/\bpooled\b|\bcorrected\b|more accurate|\btrue (level|value)\b|\brepresentative\b|\btypical\b/i;
(async()=>{
  await sleep(900);
  const R=A.regenDisplayV2Compiled, P=A.energyPacketsCompiled, W=A.windowUseCompiled, C=A.bmsPowerMapComposite;
  ok('payload: four compiled blocks present with the spec hash',!!R&&!!P&&!!W&&!!C&&[R,P,W,C].every(x=>x.specSha256===R.specSha256));
  ok('payload: window verdict present in the payload block and marked payload-only',W.block.throughputOverExcursion['verdictAtCap2.1']!=null&&W.verdict.payloadOnly===true);
  ok('payload: held F2 cells carry no value in their rows',R.heldCells.filter(h=>!h.shown).every(h=>{const r=R.cohorts[h.cohort].views[h.view].bySoc[h.soc].rows[h.label];return r.held&&r.eff==null&&r.ci95==null&&r.status==='held';}));
  // --- regen
  let regenTab=null;
  for(const t of ['charts','thermal','distribution','records','health']){await goTab(t);if(d.querySelector('[data-regen-stratum]')){regenTab=t;break;}}
  ok('regen section found',!!regenTab);
  if(regenTab){
    const cb=d.querySelector('button[data-regen-stratum="compiled"]');
    ok('Both (compiled) button exists',!!cb&&/Both \(compiled\)/.test(cb.textContent));
    ok('slow-polled is the default (compiled never default)',d.querySelector('[data-regen-v2="panel"]').getAttribute('data-stratum')==='slow'&&!d.querySelector('[data-regen-compiled]'));
    if(cb){
      click(cb);await sleep(300);
      const n=d.querySelector('[data-regen-compiled]');
      ok('compiled node shows the label sentence, mix, brackets and the B6 sentence',!!n&&/Both \(compiled\): fast-polled and slow-polled drives/.test(n.textContent)&&/not a correction and not comparable with a single-cadence bar/.test(n.textContent)&&/cadence-invariance check B6 FAILED/.test(n.textContent)&&/Resolution brackets of the contributing strata/.test(n.textContent)&&/resolution not evaluable/.test(n.textContent));
      ok('compiled node: no forbidden wording',!!n&&!BAD.test(n.textContent),n&&n.textContent.match(BAD)+'');
      const held=R.cohorts.all.views[({temp:'temperature',efficiency:'speed',zone:'zones10'})[d.querySelector('[data-regen-v2="panel"]').getAttribute('data-regen-view')]].bySoc.allSoc.rows;
      const nh=Object.values(held).filter(r=>r.held&&!r.payloadOnly).length;
      ok('held F2 cells render "not displayed pending review"',nh===0?!/pending review/.test(n.textContent):/not displayed pending review/.test(n.textContent),'held='+nh);
      const bs=d.querySelector('button[data-regen-basis="standardized"]');
      if(bs){click(bs);await sleep(300);
        const vk=d.querySelector('[data-regen-v2="panel"]').getAttribute('data-regen-view');const vn=({temp:'temperature',efficiency:'speed'})[vk]||null;
        const st=vn&&R.cohorts.all.standardized[vn];
        if(st&&st.standardizedDisplayed===false){ok('a view with F1 > 0 (or not evaluable) offers Observed only',!!d.querySelector('[data-regen-note="basis"]')&&/Observed only/.test(d.querySelector('[data-regen-note="basis"]').textContent)&&d.querySelector('[data-regen-v2="panel"]').getAttribute('data-basis')==='observed');}
        else console.log('NOTE standardized displayed for this view or not defined: Observed-only check not applicable here');
        click(d.querySelector('button[data-regen-basis="observed"]'));await sleep(150);}
      const f7=Object.values(R.cohorts.all.views).some(v=>v.bySoc.allSoc.flags.F7);
      ok('F7 sentence is shown when flagged (payload flag matches the DOM)',(!!d.querySelector('[data-regen-compiled-f7]'))===!!(R.cohorts.all.views[({temp:'temperature',efficiency:'speed',zone:'zones10'})[d.querySelector('[data-regen-v2="panel"]').getAttribute('data-regen-view')]||'temperature'].bySoc.allSoc.flags.F7),'any view F7='+f7);
    }
    const hadCmp=await cohort('compare');
    ok('Compare mode has no compiled button',!d.querySelector('button[data-regen-stratum="compiled"]')&&!d.querySelector('[data-regen-compiled]'));
    await cohort('all');
  }
  // --- packets and window
  let pk=null;
  for(const t of TABS){await goTab(t);if(d.querySelector('[data-packets-stratum]')){pk=t;break;}}
  ok('packets section found',!!pk);
  if(pk){
    ok('packets: first stratum (not compiled) is the default',!d.querySelector('[data-packets-compiled]'));
    const b=d.querySelector('[data-packets-stratum="compiled"]');ok('packets: compiled button exists',!!b);
    if(b){click(b);await sleep(300);const n=d.querySelector('[data-packets-compiled]');
      ok('packets: label, run share and drive share printed',!!n&&/Both cadences \(compiled\)/.test(n.textContent)&&/% of runs/.test(n.textContent)&&/% of drives/.test(n.textContent)&&/not a correction and not comparable with a single-cadence value/.test(n.textContent));
      ok('packets: no forbidden wording',!!n&&!BAD.test(n.textContent));}
    const wb=d.querySelector('[data-window-stratum="compiled"]');ok('window: compiled button exists',!!wb);
    ok('window: no compiled node before the click',!d.querySelector('[data-window-compiled]'));
    if(wb){click(wb);await sleep(300);const n=d.querySelector('[data-window-compiled]');
      ok('window: verdict given per cadence stratum only, no verdict text',!!n&&/Window-use verdict given per cadence stratum only/.test(n.textContent)&&!/consistent with buffer use|not supported/.test(n.textContent));
      const fn=d.querySelector('[data-window-footnote]');ok('window: the per-stratum verdict footnote is not shown in the compiled view',!fn);
      ok('window: no forbidden wording',!!n&&!BAD.test(n.textContent));}
  }
  // --- BMS composite
  let bm=null;
  for(const t of TABS){await goTab(t);if(d.querySelector('[data-bms-mode]')){bm=t;break;}}
  ok('BMS composite toggle found',!!bm);
  if(bm){
    ok('BMS: the per-period view is the default',!!d.querySelector('[data-bms-map]')&&!d.querySelector('[data-bms-composite]'));
    click(d.querySelector('[data-bms-mode="composite"]'));await sleep(300);
    const n=d.querySelector('[data-bms-composite]');
    ok('BMS composite node renders with the label and the quantisation caveat and both maxima',!!n&&/All logs \(composite, kW\)/.test(n.textContent)&&/Quantisation/.test(n.textContent)&&/Logged maxima: earlier logs/.test(n.textContent)&&/each period's own maximum/.test(n.textContent));
    ok('BMS composite contains no horsepower wording',!!n&&!/horse ?power|\bhp\b/i.test(n.textContent));
    ok('BMS composite: no forbidden wording',!!n&&!BAD.test(n.textContent));
    const bh=C.heldCells.filter(h=>!h.shown).length;
    ok('BMS composite: shown F2 bins carry the fixed label; a held bin (if any) reads "not displayed pending review"',/supported only after combining the two cadences; neither cadence alone meets the support floor/.test(n.textContent)===(C.heldCells.some(h=>h.shown))&&(bh===0||/not displayed pending review/.test(n.textContent)));
    const dj=Object.values(C.input.ladderSoc55to66).some(c=>c.flags&&(c.flags.F4||[]).indexOf('maxShareIntervalsDisjoint')>=0&&!c.held);
    ok('BMS composite: bins with disjoint maximum-share intervals say the share depends on the maximum definition',!dj||/depends on the maximum definition/.test(n.textContent));
    click(d.querySelector('[data-bms-mode="period"]'));await sleep(200);
    ok('BMS: switching back shows the unchanged per-period view',!!d.querySelector('[data-bms-map]')&&!d.querySelector('[data-bms-composite]'));
  }
  // --- held F2 cell and F1 view states, driven through the controls
  const VLAB={temperature:'By Battery Temperature',speed:'Apparent KE Recovery vs Speed',zones10:'By Speed Zone'};
  const setSel=v=>{const sel=d.querySelector('[data-regen-soc="sel"]');if(!sel)return false;Object.getOwnPropertyDescriptor(dom.window.HTMLSelectElement.prototype,'value').set.call(sel,v);sel.dispatchEvent(new dom.window.Event('change',{bubbles:true}));return true;};
  const tried=new Set();let heldChecked=0;
  for(const h of R.heldCells.filter(x=>!x.shown)){
    const k=[h.cohort,h.view,h.soc].join('/');if(tried.has(k)||heldChecked>=3)continue;tried.add(k);
    await goTab(regenTab);if(!await cohort(h.cohort))continue;
    click(btns().find(b=>b.textContent.trim()===VLAB[h.view]));await sleep(250);
    click(d.querySelector('button[data-regen-stratum="compiled"]'));await sleep(250);
    if(!setSel(h.soc)){continue;}await sleep(300);
    const n=d.querySelector('[data-regen-compiled]');
    ok('held cell '+h.key+': "not displayed pending review" rendered, value absent from the payload row',!!n&&/not displayed pending review/.test(n.textContent)&&!!d.querySelector('[data-regen-compiled-held]'),n&&n.textContent.slice(0,120));heldChecked++;
  }
  ok('at least one held cell state was exercised (or the payload holds none)',heldChecked>0||R.heldCells.filter(x=>!x.shown).length===0);
  const f1v=Object.entries(R.cohorts.all.standardized).find(([v,x])=>x.standardizedDisplayed===false);
  if(f1v){await goTab(regenTab);await cohort('all');click(btns().find(b=>b.textContent.trim()===VLAB[f1v[0]]));await sleep(250);
    click(d.querySelector('button[data-regen-stratum="compiled"]'));await sleep(250);setSel('allSoc');await sleep(200);
    click(d.querySelector('button[data-regen-basis="standardized"]'));await sleep(300);
    const nb=d.querySelector('[data-regen-note="basis"]');
    ok('a compiled view with F1 > 0 or not evaluable offers Observed only',!!nb&&/Observed only/.test(nb.textContent)&&d.querySelector('[data-regen-v2="panel"]').getAttribute('data-basis')==='observed');}
  const sh1=R.heldCells.find(x=>x.shown);
  ok('payload: 26 cells shown by the Director ruling (21 regen, 5 BMS), 6 held (M914: the regen F7 cell all/temperature/band 40-50/20-30 C is shown under the narrow M914 ack with the F7 label; 6 BMS composite output bins whose F4 signature gained maxShareIntervalsDisjoint, set by one implausible logged sample, stay held and escalated until a method milestone re-rules them)',R.heldCells.filter(x=>x.shown).length===21&&C.heldCells.filter(x=>x.shown).length===5&&R.heldCells.filter(x=>!x.shown).length+C.heldCells.filter(x=>!x.shown).length===6&&C.heldCells.filter(x=>!x.shown&&x.escalated===true).length===6);
  ok('payload: a shown cell keeps its value and carries the fixed F2 label',!!sh1&&R.cohorts[sh1.cohort].views[sh1.view].bySoc[sh1.soc].rows[sh1.label].eff!=null&&R.cohorts[sh1.cohort].views[sh1.view].bySoc[sh1.soc].rows[sh1.label].f2Label==='supported only after combining the two cadences; neither cadence alone meets the support floor');
  if(sh1){await goTab(regenTab);if(await cohort(sh1.cohort)){click(btns().find(b=>b.textContent.trim()===VLAB[sh1.view]));await sleep(250);click(d.querySelector('button[data-regen-stratum="compiled"]'));await sleep(250);setSel(sh1.soc);await sleep(300);
    const n=d.querySelector('[data-regen-compiled]');ok('a shown F2 cell renders the fixed F2 label, the compiled label and the mix share',!!n&&/supported only after combining the two cadences; neither cadence alone meets the support floor/.test(n.textContent)&&/Both \(compiled\)/.test(n.textContent)&&/Fast-polled share of the kinetic energy by bar/.test(n.textContent));}}
  ok('no console errors',errs.length===0,errs.slice(0,2).join(' | '));
  console.log(fails?`test_m856_compiled_display: ${fails} FAIL`:'test_m856_compiled_display: OK');process.exit(fails?1:0);
})();
