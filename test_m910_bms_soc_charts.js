// test_m910_bms_soc_charts.js (M910, spec analyses/M910_spec.md): renders xtrail_dashboard.html in jsdom and checks, with known answers from the payload, that
// (1) the BMS "All logs (composite, kW)" selection draws the four chart forms per direction from S.bmsPowerMapComposite ladder cells, a held bin is not drawn and reads
//     "held back" (M988), the composite is not the default and carries no horsepower wording;
// (2) the SoC-ceiling section draws charts of S.socCeilingView cells and the SoC-episodes section draws charts of S.socEpisodes values (plotted values equal the payload).
const fs=require('fs');const {JSDOM}=require('jsdom');
if(typeof globalThis.MessageChannel==='undefined'){globalThis.MessageChannel=class{constructor(){this.port1={onmessage:null,postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))};this.port2={postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))}}}}
const html=fs.readFileSync(process.env.XT_HTML||'xtrail_dashboard.html','utf8');
const A=JSON.parse(fs.readFileSync('summary_arrays.json','utf8'));
let fails=0;const ok=(label,c)=>{console.log((c?'PASS ':'FAIL ')+label);if(!c)fails++;};
const dom=new JSDOM(html,{runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){w.MessageChannel=globalThis.MessageChannel;w.console.error=()=>{};w.console.warn=()=>{}}});
const d=dom.window.document,sleep=ms=>new Promise(r=>setTimeout(r,ms)),click=el=>el.dispatchEvent(new dom.window.MouseEvent('click',{bubbles:true}));
const btns=()=>[...d.querySelectorAll('button')], goTab=async t=>{const b=btns().find(x=>x.textContent.trim().toLowerCase()===t);if(b){click(b);await sleep(300);}return !!b;};
const TABS=['overview','charts','distribution','highway vs city','health','fuel','methods','compare','evidence','regeneration','battery','bms','energy'];
const C=A.bmsPowerMapComposite, SC=A.socCeilingView, SE=A.socEpisodes;
const num=(t)=>{const m=String(t).match(/-?\d+\.?\d*/);return m?Number(m[0]):NaN;};
(async()=>{
  await sleep(1000);
  const allTabs=btns().map(b=>b.textContent.trim().toLowerCase()).filter(Boolean);
  let bm=null; for(const t of [...new Set([...TABS,...allTabs])]){ if(await goTab(t)&&d.querySelector('[data-bms-mode]')){bm=t;break;} }
  ok('BMS mode switch found',!!bm); if(!bm) process.exit(1);
  ok('default is the per-period view, no composite charts',!!d.querySelector('[data-bms-map]')&&!d.querySelector('[data-bms-composite-charts]'));
  click(d.querySelector('[data-bms-mode="composite"]'));await sleep(300);
  const heldKeys=(C.heldCells||[]).filter(h=>h.shown===false).map(h=>h.key);
  const kinds=['median','share','belowmax','belowmax-p5'];
  for(const dir of ['input','output']){
    const host=d.querySelector(`[data-bms-composite-charts="${dir}"]`); ok(dir+': composite chart block present',!!host); if(!host) continue;
    const L=C[dir].ladderSoc55to66, bins=Object.keys(L).filter(b=>L[b]&&L[b].status!=='not shown').sort((a,b)=>Number(a)-Number(b));   // M1039: unobserved bins have no chart row
    const isHeld=b=>!!L[b].held||heldKeys.includes(`bms/${dir}/ladder|${b}`);
    ok(dir+': four chart forms',kinds.every(k=>host.querySelectorAll(`[data-bms-composite-chart="${k}"] [data-interval-forest]`).length===1));
    for(const k of kinds){
      const rows=[...host.querySelectorAll(`[data-bms-composite-chart="${k}"] [data-forest-row]`)];
      ok(`${dir}/${k}: one row per bin (${bins.length})`,rows.length===bins.length);
      const key=({median:'median',share:'maxShare',belowmax:'belowMaxMedian','belowmax-p5':'belowMaxP5'})[k], sc=k==='share'?100:1, dp=k==='share'?1:(k==='median'?1:2);
      bins.forEach((b,i)=>{ const c=L[b], r=rows[i]; if(!r) return; const t=r.textContent;
        if(!c||c.status==='not shown') ok(`${dir}/${k}/${b}: not shown bin has no dot`,r.getAttribute('data-forest-row')==='none'&&!r.querySelector('circle'));
        else if(isHeld(b)) ok(`${dir}/${k}/${b}: held bin not drawn, reads held back`,r.getAttribute('data-forest-row')==='none'&&!r.querySelector('circle')&&/held back: enough data only when both logging periods are combined/.test(t));
        else if(c[key]==null) ok(`${dir}/${k}/${b}: not estimable bin has no dot`,r.getAttribute('data-forest-row')==='none');
        else ok(`${dir}/${k}/${b}: plotted value equals the payload`,r.querySelector('circle')&&t.includes((c[key]*sc).toFixed(dp==='x'?1:(k==='belowmax'||k==='belowmax-p5'?2:1))));
      });
    }
  }
  const comp=d.querySelector('[data-bms-composite]');
  ok('composite has no horsepower wording',!/horse ?power|\bhp\b/i.test(comp.textContent));
  ok('composite keeps the mixture label and says no difference is drawn',/mixture of two logging periods/.test(comp.textContent)&&/no difference between periods/.test(comp.textContent));
  ok('at least one held bin exists and is excluded (known answer from heldCells / held)',(C.heldCells||[]).some(h=>h.shown===false)||Object.values(C.output.ladderSoc55to66).some(c=>c.held));
  // SoC ceiling
  let sc=null; for(const t of allTabs){ if(await goTab(t)&&d.querySelector('[data-soc-ceiling]')){sc=t;break;} }
  ok('SoC ceiling section found',!!sc);
  if(sc){
    const host=d.querySelector('[data-soc-ceiling]');
    const specs=[['share-hp',c=>SC.cellsByEra.hp&&SC.cellsByEra.hp[c],'ppAtMaxShare',100],['share-kW',c=>SC.cellsByEra.kW&&SC.cellsByEra.kW[c],'ppAtMaxShare',100],['motored-primary',c=>SC.cells[c],'motPrimaryPerEngineS',100],['motored-sidecar',c=>SC.cells[c],'motSidecarPerEngineS',100]];
    for(const [key,get,mk,scale] of specs){
      const ch=host.querySelector(`[data-soc-ceiling-chart="${key}"]`); if(!SC.cellsByEra||(key.startsWith('share')&&!SC.cellsByEra[key.slice(6)])){continue;}
      ok(key+': chart present',!!ch); if(!ch) continue;
      const rows=[...ch.querySelectorAll('[data-forest-row]')]; const exp=[]; 
      SC.bands.forEach(b=>{ const cs=['warm','shoulder','cold'].map(cl=>get(cl)&&get(cl)[b]).filter(c=>c&&c.status!=='not shown'&&c[mk]&&c[mk].est!=null); if(!cs.length) exp.push(null); else cs.forEach(c=>exp.push(c)); });
      ok(key+': row count equals the supported cells (+ empty bands)',rows.length===exp.length);
      exp.forEach((c,i)=>{ const r=rows[i]; if(!r) return; if(c===null) ok(key+' row '+i+': empty band has no dot',r.getAttribute('data-forest-row')==='none'); else ok(key+' '+c.band+' '+c.class+': plotted estimate equals the payload',r.textContent.includes((c[mk].est*scale).toFixed(1))); });
    }
    ok('ceiling charts say no difference between classes is drawn',/no difference between classes is drawn/.test(host.textContent));
  }
  let se=null; for(const t of allTabs){ if(await goTab(t)&&d.querySelector('[data-soc-episodes]')){se=t;break;} }
  ok('SoC episodes section found',!!se);
  if(se){
    const host=d.querySelector('[data-soc-episodes]'), P=SE.configs['outOfDay_L2.0'];
    const pass=host.querySelector('[data-soc-episodes-chart="pass"]'); ok('pass-share chart present',!!pass);
    if(pass){ const rows=[...pass.querySelectorAll('[data-forest-row]')]; const strat=[...SE.gapStrata,'all gaps'].filter(g=>P.nullTable[g]);
      ok('pass chart has two rows per gap stratum',rows.length===2*strat.length);
      strat.forEach((g,i)=>{ const r=P.nullTable[g]; ok('pass '+g+': adjacent and random shares equal the payload',!!rows[2*i]&&rows[2*i].textContent.includes((r.observedShare*100).toFixed(1))&&rows[2*i+1].textContent.includes((r.nullShare*100).toFixed(1))); }); }
    for(const [key,blk] of [['informative',P.episodesInformativeStrataOnly],['all',P.episodesAllStrata]]){
      const ch=host.querySelector(`[data-soc-episodes-chart="${key}"]`); ok(key+': episode charts present',!!ch); if(!ch) continue;
      const fs_=[...ch.querySelectorAll('[data-interval-forest]')]; ok(key+': two forests (swings, E)',fs_.length===2);
      const ks=['2','3','4+','all linked (2+)'].filter(k=>blk[k]);
      const r1=[...fs_[0].querySelectorAll('[data-forest-row]')], r2=[...fs_[1].querySelectorAll('[data-forest-row]')];
      ok(key+': swing forest has three rows per episode length',r1.length===3*ks.length); ok(key+': E forest has one row per episode length',r2.length===ks.length);
      ks.forEach((k,i)=>{ const e=blk[k]; ok(key+' '+k+': swing, per-drive and largest swings equal the payload',[e.swing,e.perDriveSiblingMeanSwing,e.maxConstituentSwing].every((o,j)=>!o||o.mean==null||(r1[3*i+j]&&r1[3*i+j].textContent.includes(o.mean.toFixed(1))))); ok(key+' '+k+': E equals the payload',!e.E||e.E.mean==null||(r2[i]&&r2[i].textContent.includes(e.E.mean.toFixed(2)))); });
    }
    ok('episode charts say descriptive and plot payload values',/charts plot the table values/.test(host.textContent));
  }
  console.log(fails?'FAILED '+fails:'ALL PASS'); process.exit(fails?1:0);
})();