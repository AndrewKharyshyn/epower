// DB audit 2026-10-23: extract rendered literals (JSXText, string literals and template quasis rendered as
// children or in user-facing props such as label/sub/title/note/chart) from xtrail_summary.jsx that carry a
// digit, with line numbers and context. Run from the isolated copy (cwd=work):  node <path>/literal_scan.js <out.json>
const fs=require('fs'),path=require('path');
const babel=require(path.join(process.cwd(),'node_modules','@babel','core'));
const src=fs.readFileSync('xtrail_summary.jsx','utf8');
const ast=babel.parseSync(src,{presets:[path.join(process.cwd(),'node_modules','@babel','preset-react')],sourceType:'module',filename:'x.jsx'});
const SKIP_ATTR=new Set(['style','x','y','x1','x2','y1','y2','cx','cy','r','rx','ry','width','height','viewBox','d','points','transform','fill','stroke','strokeWidth','strokeDasharray','fontSize','fontWeight','opacity','key','textAnchor','dy','dx','offset','stopColor','gridTemplateColumns','colSpan','rowSpan','href','id','className','data-ymax','data-xmax','data-nbins','markerWidth','markerHeight','refX','refY','preserveAspectRatio','patternUnits','fillOpacity','strokeOpacity','strokeLinecap','strokeLinejoin','step','min','max','value','type','target','rel','download','role','aria-label','tabIndex']);
const out=[];
function ctx(p){ // classify where the literal sits
  let n=p.parentPath,attr=null;
  while(n){ if(n.isJSXAttribute()){attr=n.node.name.name;break;} if(n.isJSXElement()||n.isFunction()||n.isProgram())break; n=n.parentPath; }
  return attr;
}
function fnName(p){let n=p;while(n){if(n.isFunctionDeclaration()&&n.node.id)return n.node.id.name;if(n.isVariableDeclarator()&&n.node.id&&n.node.id.name)return n.node.id.name;n=n.parentPath;}return '';}
function inCommentOnly(){return false;}
babel.traverse(ast,{
  JSXText(p){const t=p.node.value.replace(/\s+/g,' ').trim(); if(/\d/.test(t)) out.push({kind:'JSXText',line:p.node.loc.start.line,fn:fnName(p),text:t});},
  StringLiteral(p){const t=p.node.value; if(!/\d/.test(t)||t.length<4)return; if(p.parentPath.isImportDeclaration())return;
    const a=ctx(p); if(a&&SKIP_ATTR.has(a))return; if(p.parentPath.isObjectProperty()&&p.parentPath.node.key===p.node)return;
    if(p.parentPath.isMemberExpression())return; if(/^[#\d.\s%,()a-fpxrgbemvhw:-]*$/i.test(t)&&!/[a-z]{3,}/i.test(t))return; // colours/coords/css
    if(p.findParent(x=>x.isCallExpression()&&x.node.callee&&(x.node.callee.name==='Error'||(x.node.callee.property&&/^(includes|startsWith|endsWith|indexOf|test|match|replace|split|find)$/.test(x.node.callee.property.name)))))return;
    out.push({kind:'String',line:p.node.loc.start.line,fn:fnName(p),attr:a,text:t.replace(/\s+/g,' ')});},
  TemplateLiteral(p){const a=ctx(p); if(a&&SKIP_ATTR.has(a))return; for(const q of p.node.quasis){const t=q.value.cooked||''; if(/\d/.test(t)&&/[a-z]{3,}/i.test(t))out.push({kind:'Template',line:q.loc.start.line,fn:fnName(p),attr:a,text:t.replace(/\s+/g,' ')});}}
});
fs.writeFileSync(process.argv[2]||'literals.json',JSON.stringify(out));
console.log('literals',out.length);
