// DB audit 2026-10-23: jsdom coverage inventory of xtrail_dashboard.html.
// Run from the ISOLATED copy (cwd = work/, node_modules present):  node <path>/inventory.js <out.json>
// Enumerates, for every tab x cohort mode (+ compare-series subsets), every Section (h2), its KPI cards,
// tables, SVG charts (mark counts, NaN/negative geometry, marks outside the viewBox), callouts, empty-state
// markers, local controls; then clicks every local control (buttons not nav/cohort/cmp/collapsible, and every
// <select> option) and fingerprints the section before/after (dead control, anomaly text, console errors).
const fs=require('fs');const path=require('path');const {JSDOM}=require(path.join(process.cwd(),'node_modules','jsdom'));
if(typeof globalThis.MessageChannel==='undefined'){globalThis.MessageChannel=class{constructor(){this.port1={onmessage:null,postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))};this.port2={postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))};}};}
const OUT=process.argv[2]||'inventory.json';
const html=fs.readFileSync(process.env.XT_HTML||'xtrail_dashboard.html','utf8');const errs=[];
const dom=new JSDOM(html,{runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){w.MessageChannel=globalThis.MessageChannel;w.console.error=(...a)=>errs.push(a.map(String).join(' ').slice(0,300));w.console.warn=()=>{};w.addEventListener('error',e=>errs.push('window error: '+(e.error?e.error.stack:e.message)));}});
const W=dom.window,d=W.document,sleep=ms=>new Promise(r=>setTimeout(r,ms));
const click=el=>el.dispatchEvent(new W.MouseEvent('click',{bubbles:true}));
const TABS=['overview','charts','fuel','distribution','highway vs city','thermal','records','health','cross-vehicle','conclusions'];
const MODES=['all','warm','shoulder','cold','compare'];
const root=()=>d.getElementById('root');
const navBtn=t=>[...d.querySelectorAll('button')].find(b=>b.textContent.trim().toLowerCase()===t);
const ANOM=/\bNaN\b|\bundefined\b|\bInfinity\b|\[object Object\]|(?<![\w-])null(?![\w-])/;
function hash(s){let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)>>>0;}return h.toString(16);}
function num(v){if(v==null||v==='')return null;const x=parseFloat(v);return x;}
function svgCheck(svg){
  const vb=(svg.getAttribute('viewBox')||'').trim().split(/[\s,]+/).map(Number);
  let W0=0,H0=0,X0=0,Y0=0;if(vb.length===4&&vb.every(isFinite)){[X0,Y0,W0,H0]=vb;}else{W0=num(svg.getAttribute('width'))||0;H0=num(svg.getAttribute('height'))||0;}
  const r={marks:0,rect:0,path:0,circle:0,line:0,poly:0,text:0,nanGeom:0,negSize:0,outside:0,outsideEx:[],ticks:[]};
  for(const el of svg.querySelectorAll('rect,path,circle,line,polyline,polygon,text,ellipse')){
    const t=el.tagName.toLowerCase();
    if(t==='rect')r.rect++;else if(t==='path')r.path++;else if(t==='circle'||t==='ellipse')r.circle++;else if(t==='line')r.line++;else if(t==='text')r.text++;else r.poly++;
    if(t!=='text')r.marks++;
    const attrs=['x','y','width','height','cx','cy','r','x1','x2','y1','y2','d','points'];
    let bad=false;for(const a of attrs){const v=el.getAttribute(a);if(v!=null&&/NaN|undefined|Infinity/.test(v))bad=true;}
    if(bad){r.nanGeom++;continue;}
    if(t==='rect'){const w=num(el.getAttribute('width')),h=num(el.getAttribute('height'));if((w!=null&&w<0)||(h!=null&&h<0))r.negSize++;}
    if(W0>0&&H0>0&&!el.closest('defs,clipPath,pattern,marker')&&!el.getAttribute('transform')&&!(el.parentNode&&el.parentNode.getAttribute&&el.parentNode.getAttribute('transform'))){
      let xs=[],ys=[];
      if(t==='rect'){const x=num(el.getAttribute('x'))||0,y=num(el.getAttribute('y'))||0,w=num(el.getAttribute('width'))||0,h=num(el.getAttribute('height'))||0;xs=[x,x+w];ys=[y,y+h];}
      else if(t==='circle'){const cx=num(el.getAttribute('cx')),cy=num(el.getAttribute('cy'));if(cx!=null)xs=[cx];if(cy!=null)ys=[cy];}
      else if(t==='line'){xs=[num(el.getAttribute('x1')),num(el.getAttribute('x2'))].filter(v=>v!=null);ys=[num(el.getAttribute('y1')),num(el.getAttribute('y2'))].filter(v=>v!=null);}
      else if(t==='text'){const x=num(el.getAttribute('x')),y=num(el.getAttribute('y'));if(x!=null)xs=[x];if(y!=null)ys=[y];}
      const tol=2;const out=xs.some(v=>v<X0-tol||v>X0+W0+tol)||ys.some(v=>v<Y0-tol||v>Y0+H0+tol);
      if(out){r.outside++;if(r.outsideEx.length<3)r.outsideEx.push(t+':'+(el.textContent||'').slice(0,20)+'@'+xs.map(v=>v.toFixed(0)).join('/')+','+ys.map(v=>v.toFixed(0)).join('/')+' vb '+[X0,Y0,W0,H0].join(' '));}
    }
  }
  const tt=[...svg.querySelectorAll('text')].map(x=>x.textContent.trim()).filter(Boolean);r.ticks=tt.length?[tt[0],tt[tt.length-1]]:[];r.nTextLabels=tt.length;
  return r;
}
function sectionsOf(){return [...root().querySelectorAll('h2')].map(h=>({title:h.textContent.trim(),el:h.parentElement}));}
function isLocalCtrl(b){const t=b.textContent.trim().toLowerCase();if(TABS.includes(t))return false;if(b.hasAttribute('data-cohort-btn')||b.hasAttribute('data-cmp-btn'))return false;if(b.hasAttribute('aria-expanded'))return false;if(/methods & glossary/i.test(b.textContent))return false;return true;}
function describe(sec){
  const el=sec.el;const txt=el.textContent;
  const kpis=[...el.querySelectorAll('div')].filter(x=>{const s=x.getAttribute('style')||'';return /font-size: 20px/.test(s)&&/font-weight: 800/.test(s);}).map(x=>{const lab=x.nextElementSibling?x.nextElementSibling.textContent.trim():'';return {label:lab.slice(0,80),value:x.textContent.trim().slice(0,40)};});
  const tables=[...el.querySelectorAll('table')].map(t=>({head:[...t.querySelectorAll('th')].slice(0,6).map(x=>x.textContent.trim().slice(0,25)).join('|'),rows:t.querySelectorAll('tbody tr').length||t.querySelectorAll('tr').length,emptyCells:[...t.querySelectorAll('td')].filter(c=>c.textContent.trim()==='').length,anomCells:[...t.querySelectorAll('td')].filter(c=>ANOM.test(c.textContent)).length}));
  const svgs=[...el.querySelectorAll('svg')].filter(s=>!s.parentElement.closest('svg')).map(svgCheck).filter(s=>s.marks+s.nTextLabels>2);
  const markers={};for(const x of el.querySelectorAll('*')){for(const a of x.getAttributeNames()){if(a.startsWith('data-')){markers[a]=(markers[a]||0)+1;}}}
  const callouts=(txt.match(/Key finding|How it's calculated|Interpretation|Limitation|Data gap/g)||[]).length;
  const ctrls=[...el.querySelectorAll('button')].filter(isLocalCtrl).map(b=>b.textContent.trim().slice(0,40));
  const selects=el.querySelectorAll('select').length,inputs=el.querySelectorAll('input').length;
  const anom=[];const walker=d.createTreeWalker(el,4);let n;while((n=walker.nextNode())){if(ANOM.test(n.nodeValue)){anom.push(n.nodeValue.trim().slice(0,120));if(anom.length>5)break;}}
  const empty=(txt.match(/not observed|no data|No [a-z-]+ ?-?cohort payload|cohort view requires|insufficient|not available|unavailable|below the (minimum|support)|too few/gi)||[]).length;
  return {title:sec.title,textLen:txt.length,textHash:hash(txt),kpis,tables,svgs,markers,callouts,ctrls,selects,inputs,anom,emptyHits:empty,allrefBadge:!!el.querySelector('[data-allref-badge]')};
}
async function expandAll(){for(let k=0;k<5;k++){const bs=[...root().querySelectorAll('button[aria-expanded="false"]')];if(!bs.length)break;for(const b of bs)click(b);await sleep(80);}}
function fp(el){const svgN=el.querySelectorAll('svg *').length;return hash(el.textContent)+':'+svgN+':'+hash([...el.querySelectorAll('svg [d],svg rect,svg circle')].slice(0,4000).map(x=>(x.getAttribute('d')||'')+(x.getAttribute('x')||'')+(x.getAttribute('y')||'')+(x.getAttribute('width')||'')+(x.getAttribute('height')||'')+(x.getAttribute('cy')||'')).join(';'));}
(async()=>{
  await sleep(900);
  const res={states:[],controls:[],cmpSubsets:[],errorsAtStart:errs.length};
  const setMode=async m=>{const b=d.querySelector(`button[data-cohort-btn="${m}"]`);if(!b)return 'missing';if(b.disabled)return 'disabled';click(b);await sleep(250);return 'ok';};
  for(const t of TABS){
    click(navBtn(t));await sleep(320);await expandAll();await sleep(150);
    for(const m of MODES){
      const st=await setMode(m);if(st!=='ok'){res.states.push({tab:t,mode:m,status:st});continue;}
      await expandAll();await sleep(150);
      const e0=errs.length;
      res.states.push({tab:t,mode:m,status:'ok',sections:sectionsOf().map(describe),errs:errs.length-e0});
    }
    // controls: in 'all' and 'warm' mode, click every local control and every select option
    for(const m of ['all','warm','compare']){
      await setMode(m);await expandAll();await sleep(120);
      const secs=sectionsOf();
      for(let si=0;si<secs.length;si++){
        const sec=sectionsOf()[si];if(!sec)continue;
        const ctrls=[...sec.el.querySelectorAll('button')].filter(isLocalCtrl);
        for(let ci=0;ci<ctrls.length;ci++){
          const s2=sectionsOf()[si];if(!s2)break;const b=[...s2.el.querySelectorAll('button')].filter(isLocalCtrl)[ci];if(!b)continue;
          const before=fp(s2.el),e0=errs.length,label=b.textContent.trim().slice(0,50),wasPressed=b.getAttribute('aria-pressed');
          if(b.disabled){res.controls.push({tab:t,mode:m,section:s2.title,control:label,result:'disabled'});continue;}
          click(b);await sleep(120);await expandAll();await sleep(60);
          const s3=sectionsOf()[si];const after=s3?fp(s3.el):'gone';
          const anom=[];if(s3){const wk=d.createTreeWalker(s3.el,4);let n;while((n=wk.nextNode())){if(ANOM.test(n.nodeValue)){anom.push(n.nodeValue.trim().slice(0,100));if(anom.length>3)break;}}}
          const svgIss=s3?[...s3.el.querySelectorAll('svg')].map(svgCheck).reduce((a,x)=>({nan:a.nan+x.nanGeom,neg:a.neg+x.negSize,out:a.out+x.outside,ex:a.ex.concat(x.outsideEx).slice(0,3)}),{nan:0,neg:0,out:0,ex:[]}):null;
          res.controls.push({tab:t,mode:m,section:s2.title,control:label,changed:before!==after,wasPressed,errs:errs.slice(e0),anom,svgIss,sectionEmptyHits:s3?((s3.el.textContent.match(/not observed|no data|insufficient|unavailable|below the (minimum|support)/gi)||[]).length):null});
        }
        const sels=[...sec.el.querySelectorAll('select')];
        for(let k=0;k<sels.length;k++){const sl=sels[k];for(const o of [...sl.options]){const s2=sectionsOf()[si];const before=fp(s2.el),e0=errs.length;sl.value=o.value;sl.dispatchEvent(new W.Event('change',{bubbles:true}));await sleep(120);const s3=sectionsOf()[si];res.controls.push({tab:t,mode:m,section:s2.title,control:'select:'+o.textContent.trim().slice(0,40),changed:before!==(s3?fp(s3.el):'gone'),errs:errs.slice(e0)});}}
      }
    }
    await setMode('all');
  }
  // compare-series subsets on charts/distribution/fuel/thermal
  for(const t of ['charts','fuel','distribution','thermal','highway vs city']){
    click(navBtn(t));await sleep(300);await setMode('compare');await expandAll();
    const keys=[...d.querySelectorAll('button[data-cmp-btn]')].map(b=>b.getAttribute('data-cmp-btn'));
    // walk: toggle each key off, record, toggle back on; then toggle 'all'
    for(const k of keys){
      const b=d.querySelector(`button[data-cmp-btn="${k}"]`);if(!b||b.disabled){res.cmpSubsets.push({tab:t,key:k,status:'disabled'});continue;}
      const e0=errs.length;click(b);await sleep(250);await expandAll();
      const sel=[...d.querySelectorAll('button[data-cmp-btn]')].filter(x=>x.getAttribute('aria-pressed')==='true').map(x=>x.getAttribute('data-cmp-btn'));
      const secs=sectionsOf().map(describe);
      res.cmpSubsets.push({tab:t,toggled:k,selected:sel,nSections:secs.length,anomSections:secs.filter(s=>s.anom.length).map(s=>({t:s.title,a:s.anom})),svgNan:secs.reduce((a,s)=>a+s.svgs.reduce((b,x)=>b+x.nanGeom,0),0),svgOutside:secs.reduce((a,s)=>a+s.svgs.reduce((b,x)=>b+x.outside,0),0),errs:errs.slice(e0)});
      click(d.querySelector(`button[data-cmp-btn="${k}"]`));await sleep(200);
    }
    await setMode('all');
  }
  // glossary
  const g=[...d.querySelectorAll('button')].find(b=>/Methods & Glossary/.test(b.textContent));if(g){click(g);await sleep(300);res.glossaryTextLen=root().textContent.length;}
  res.totalErrors=errs.length;res.errorSample=errs.slice(0,20);
  fs.writeFileSync(OUT,JSON.stringify(res));console.log('wrote',OUT,'states',res.states.length,'controls',res.controls.length,'errors',errs.length);process.exit(0);
})();
