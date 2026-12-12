"""Build an offline, read-only viewer for a BootWave Guard replay report."""

import base64
import hashlib
import json


def render(report: dict) -> str:
    """Return a standalone document. Report strings never become HTML or CSS."""
    data = json.dumps(report, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    data = data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    script = _SCRIPT.replace("@@REPORT@@", data)
    digest = base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode("ascii")
    return _PAGE.replace("@@HASH@@", digest).replace("@@SCRIPT@@", script)


_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-@@HASH@@'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>BootWave Guard | Startup comparison</title>
<style>
:root{--ink:#101b30;--blue:#204ee9;--soft:#e9efff;--rule:#d5d9dc;--gray:#4d596b;--warm:#b73d14;--paper:#f5f5ef;--mono:Consolas,'Liberation Mono',monospace}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:Arial,Helvetica,sans-serif;font-size:16px}
button,select{font:inherit;color:inherit;cursor:pointer}button{background:transparent;border:0;padding:0}button:focus-visible,summary:focus-visible,a:focus-visible{outline:3px solid #f79531;outline-offset:-3px}
code,.mono,.meta,.mini,.flag,.count{font-family:var(--mono);font-variant-numeric:tabular-nums}
.wrap{max-width:1540px;width:94%;margin:auto}
header,.brand,.actions,.controls,.bar,.row,.meta,.hline,.tabset,.foot,.checks,.headline,.tag{display:flex;align-items:center}
header,.bar,.row,.hline,.foot,.headline{justify-content:space-between}
header{height:66px;border-bottom:1px solid #b5bdc5;gap:14px}.brand{gap:10px;font-weight:750;font-size:24px;letter-spacing:-1px}.brand em{font-style:normal;color:var(--blue)}
.meta,.mini,.flag{font-weight:bold;font-size:13px;letter-spacing:.045em;line-height:1.25}
.meta{gap:13px;color:var(--gray);font-weight:normal;letter-spacing:.018em}.brand .meta{margin-left:13px;padding-left:19px;border-left:1px solid #afb6c0}
.actions{gap:18px}.flag{display:inline-flex;align-items:center;gap:9px;padding:8px 12px;background:var(--soft);color:#113cbb;border-radius:5px}.flag:before{content:'';width:8px;height:8px;border-radius:50%;background:currentColor}
.flag.bad{color:var(--warm);background:#ffe4d7}.headline{gap:22px;min-height:116px;padding:17px 0}.headline>div{min-width:0}
h1,h2,h3,p{margin:0}h1{letter-spacing:-.044em;font-size:clamp(30px,3vw,45px);line-height:1.13;overflow-wrap:anywhere}
p{line-height:1.43;color:var(--gray)}.headline p{font-size:17px;margin-top:6px}
.count{display:flex;align-items:baseline;gap:5px;font-size:17px;color:var(--gray);white-space:nowrap}.count b{color:var(--ink);font-size:31px;letter-spacing:-1px}
.tally{text-align:right;flex-shrink:0}.tally .mini{color:var(--gray);display:block;margin-top:4px}
main{display:grid;grid-template-columns:minmax(294px,25%) minmax(0,1fr);gap:19px}
.panel{border:1px solid #d0d6dc;border-radius:14px;background:white;overflow:hidden}
aside{display:flex;flex-direction:column;min-height:0;padding:21px 17px 13px}
h2{font-size:21px;letter-spacing:-.035em}aside .hline{padding:0 5px 14px}
.mini{color:var(--gray)}.noselect{cursor:default}
.choice{display:flex;width:100%;align-items:center;gap:12px;min-height:61px;position:relative;padding:8px 12px;border:1px solid transparent;border-radius:8px;text-align:left}
.choice .radio{width:16px;height:16px;border-radius:50%;border:1.5px solid #a5b0bd;flex-shrink:0;background:white}
.choice[aria-pressed=true]{background:var(--soft);color:#153fb9;border-color:#a8bbff}
.choice[aria-pressed=true] .radio{border:5px solid var(--blue)}
.choice:hover,.tabset button:hover{background:#f0f4ff}
.choice .name{min-width:0;flex:1;display:grid;gap:4px;overflow-wrap:anywhere}
.name strong{font-size:16px;line-height:1.14}.name code{font-size:14px;color:var(--gray);line-height:1.14}
.choice .marker{font-family:var(--mono);font-size:12px;color:var(--gray);font-weight:700;flex-shrink:0}
.marker.regression{color:var(--warm)}.marker.recovery{color:#167156}
#normal{border-color:#c8d0dc;min-height:56px}#normal[aria-pressed=true]{border-color:#a8bbff}
.tabset{gap:4px;background:#edf0f4;border-radius:7px;padding:4px}
.tabset button{font-size:14px;white-space:nowrap;font-weight:600;border-radius:5px;flex:1;padding:8px 14px;color:var(--gray)}
.tabset button[aria-pressed=true]{background:white;box-shadow:0 1px 4px #23364c20;color:var(--blue)}
aside .tabset{margin:14px 0 9px}.options{overflow:auto;min-height:0;flex:1;overscroll-behavior:contain;scrollbar-width:thin}
.options .choice+.choice{margin-top:2px}
#caseNote{padding:10px 5px 0;margin-top:5px;border-top:1px solid var(--rule);font-size:13px;color:var(--gray);line-height:1.3}
.workspace{display:grid;min-width:0;gap:15px;grid-template-rows:auto minmax(205px,auto)}
.dark{background:#0c172b;color:white;border-color:#0c172b;position:relative;padding:20px 26px 21px}
.dark .mini{color:#b0c4e3}.dark .bar{gap:10px}.target{font-size:19px;color:#92d6ff;overflow-wrap:anywhere;font-weight:600}
.tag{gap:13px;font-size:13px;color:#bccce4;letter-spacing:.018em}.tag i{width:7px;height:7px;border-radius:50%;background:#59c4fc}
.split{position:relative;display:grid;grid-template-columns:1fr 1fr;gap:58px;margin:18px 0 16px}
.split>div{min-width:0;position:relative}.split>div+div:before{content:'';position:absolute;left:-30px;top:0;bottom:2px;border-left:1px solid #334765}
.stat{font:700 clamp(36px,3.7vw,58px)/1.04 var(--mono);letter-spacing:-.055em;color:white;margin-top:6px;overflow-wrap:anywhere}
.stat.late{color:#ff9568}.stat.ok{color:#72ccff}.stat small{font-size:.52em;margin-left:7px;font-weight:500}
.dark .row{align-items:baseline}.state{letter-spacing:.06em;font:700 13px var(--mono);color:#82d3ff}
.state.late{color:#ff9969}.rail{height:5px;background:#263952;border-radius:2px;margin-top:14px;overflow:hidden}
.rail i{display:block;background:#56baff;height:100%}.rail.late{background:repeating-linear-gradient(120deg,#f08755 0 4px,transparent 4px 8px)}
.routeHead{border-top:1px solid #344561;padding-top:13px;display:flex;gap:14px;align-items:center;justify-content:space-between}
.routeHead .mini{font-size:12px}.routeHead code{font-size:14px;color:#b7c9e6;overflow-wrap:anywhere}
.trace{display:flex;align-items:stretch;margin-top:11px;min-width:0;overflow:auto;scrollbar-width:thin;padding-bottom:2px}
.step{flex:1;min-width:128px;max-width:420px;display:flex;flex-direction:column;justify-content:center;gap:4px;padding:10px 14px;border-radius:7px;background:#172943;border:1px solid #365274;overflow-wrap:anywhere}
.step b{font:600 17px var(--mono)}.step small{font:13px var(--mono);color:#b9cae3}
.step.err{background:#382832;border-color:#ae5e42}.step.err b{color:#ffa77f}.step.err small{color:#ffc1a7}
.step.end{background:#1d3f88;border-color:#466bbb}.step.end small{color:#c6deff}
.arrow{display:flex;align-items:center;justify-content:center;flex:0 0 8%;min-width:30px;max-width:98px;color:#77bbf8}
.arrow.hot{color:#ff9568}.arrow svg{width:100%;height:20px}
.detail{padding:14px 22px 18px}.detail .bar{gap:12px;flex-wrap:wrap;margin-bottom:13px}.detail .bar .tabset{flex-wrap:wrap}
.detail .tabset button{font-size:14px;padding:8px 15px}.detail h2{font-size:20px}
.chip{font:14px var(--mono);padding:7px 11px;border-radius:5px;background:#f1f4f9;color:#283b56}
.file{color:#1745c5;font:600 15px var(--mono);overflow-wrap:anywhere}
.diff{font:clamp(14px,1.11vw,17px)/1.4 var(--mono);background:#fff0e9;border-left:4px solid #cc491b;color:#922e11;padding:10px 13px;margin-top:9px;overflow-wrap:anywhere;white-space:pre-wrap}
.diff.removed{background:#e9f4ff;border-color:var(--blue);color:#173d92}
.detail p{font-size:15px;margin-top:10px}.line{text-align:left;width:100%;font:14px/1.4 var(--mono);display:grid;grid-template-columns:78px 1fr;gap:10px;padding:6px 10px;border-top:1px solid var(--rule);overflow-wrap:anywhere}
.line b{color:var(--blue)}.line.active{background:#fff0e9;color:var(--warm)}.line.active b{color:inherit}
.repair{display:grid;grid-template-columns:1.4fr repeat(2,1fr);gap:16px;align-items:start}
.repair>div{min-width:0;border-left:1px solid var(--rule);padding-left:16px}.repair>div:first-child{border:0;padding-left:0}
.repair strong{font:700 26px var(--mono);letter-spacing:-.05em;display:block;margin-top:6px;color:#153eb6;overflow-wrap:anywhere}
.repair strong.fixed{color:#107054}.repair .bad{color:var(--warm)}
.foot{font-size:13px;color:var(--gray);margin:15px 2px 20px;gap:20px}.foot a{color:#173fb9;font-weight:700;text-decoration:none}.foot a:hover{text-decoration:underline}
#details{margin:25px 0 50px;padding:25px;scroll-margin-top:12px}#details>p{font-size:15px;margin:8px 0;overflow-wrap:anywhere}
#details h3{font-size:18px;margin:24px 0 12px}.detailsList{overflow:auto;max-height:400px}
table{border-collapse:collapse;width:100%;font-size:15px;border:0;text-align:left}
th,td{padding:10px 12px;border-bottom:1px solid #dfe3e8}th{font-size:13px;position:sticky;top:0;background:#f4f6fa;color:var(--gray)}
td{font-family:var(--mono);overflow-wrap:anywhere}td button{color:var(--blue);text-align:left;font-weight:bold}td button:hover{text-decoration:underline}
tr.now{background:#f1f5ff}td.hot{color:var(--warm);font-weight:bold}
[hidden]{display:none!important}
@media(min-width:1001px){aside{height:552px}.dark{min-height:332px}.workspace{min-height:552px}}
@media(min-width:1001px) and (max-height:760px){.headline{min-height:96px;padding:13px 0}header{height:58px}.dark{min-height:305px;padding:15px 20px}.split{margin:14px 0}.workspace,aside{min-height:505px;height:auto}.options{max-height:304px}.detail{min-height:194px}.choice{min-height:55px}}
@media(max-width:1120px){.brand .meta{display:none}.detail .tabset button{padding:7px 10px}.name code{font-size:13px}.choice{padding:7px}.split{gap:35px}.split>div+div:before{left:-18px}}
@media(max-width:1000px){main{grid-template-columns:1fr}aside{padding:14px}.options{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));max-height:180px}.choice{min-height:56px}.actions>.meta{display:none}.headline{gap:15px}.headline p{font-size:15px}.tally .mini{font-size:11px}.count{font-size:15px}}
@media(max-width:680px){.wrap{width:94%}.brand{font-size:20px;gap:6px}.brand svg{width:29px}.flag{font-size:11px}.headline{align-items:flex-start;flex-direction:column;gap:9px}.count b{font-size:20px}.tally{display:flex;gap:9px;align-items:center}.dark,.detail{padding:15px}.stat{font-size:clamp(23px,6.5vw,40px)}.state,.tag{font-size:11px}.dark .row{align-items:start;flex-direction:column;gap:4px}.dark .mini{font-size:11px}.step{min-width:112px;padding:9px}.step b{font-size:14px}.step small{font-size:12px}.split{gap:22px}.split>div+div:before{left:-11px}.trace{display:grid;grid-template-columns:1fr}.step{max-width:none}.arrow{height:24px;justify-self:center;width:32px;transform:rotate(90deg)}.routeHead{flex-wrap:wrap;gap:7px}.detail .bar{align-items:flex-start}.detail .tabset{width:100%}.detail .tabset button{font-size:13px;padding:8px 5px}.repair{grid-template-columns:1fr}.repair>div{padding:0;border:0}.foot{flex-wrap:wrap;gap:8px}.chip{font-size:12px}.file{font-size:13px}.options{max-height:135px}#details{padding:12px}th,td{padding:8px}}
</style>
</head>
<body>
<div class="wrap">
<header>
  <div class="brand">
    <svg width="38" height="32" viewBox="0 0 38 32" aria-hidden="true" fill="none" stroke="#204ee9" stroke-width="3" stroke-linecap="round"><path d="M2 15v2m5-7v12M12 4v24M17 1.7v28.6M22 7v18M27 10v12M32 6v20M37 14v4"/></svg>
    <span>BootWave <em>Guard</em></span><span class="meta">QNX 8.0 / HOST REPLAY</span>
  </div>
  <div class="actions"><span class="meta" id="suite"></span><span id="ci" class="flag"></span></div>
</header>
<noscript>This offline report needs JavaScript. View the accompanying JSON for the raw results.</noscript>
<div class="headline" aria-live="polite">
  <div><h1 id="headline"></h1><p id="intro"></p></div>
  <div class="tally"><div class="count"><b id="reg"></b><span id="total"></span></div><span class="mini">FAULT CASES WITH REGRESSIONS</span></div>
</div>
<main>
  <aside class="panel" aria-label="Replay controls">
    <div class="hline"><h2>Fault injection</h2><span class="mini">PATHS</span></div>
    <button id="normal" class="choice" type="button"><span class="radio"></span><span class="name"><strong>Normal boot</strong><code>All paths present</code></span></button>
    <div class="tabset"><button id="singles" type="button"></button><button id="pairs" type="button"></button></div>
    <div class="options" id="cases"></div>
    <p id="caseNote">Select a recorded case. The files on disk stay unchanged.</p>
  </aside>
  <div class="workspace">
    <section class="panel dark" aria-label="Target readiness">
      <div class="bar"><div class="tag"><span class="mini">TARGET</span><strong class="target" id="target"></strong></div><div class="tag"><i></i>Simulated time</div></div>
      <div class="split" aria-live="polite">
        <div id="before"></div><div id="after"></div>
      </div>
      <div class="routeHead"><span class="mini" id="routeTitle"></span><code id="routePath"></code></div>
      <div id="route" class="trace"></div>
    </section>
    <section class="panel detail" aria-label="Evidence">
      <div class="bar"><h2 id="proofTitle">Evidence</h2>
        <div class="tabset" id="views"><button type="button" id="diff">Change</button><button type="button" id="trace">XML trace</button><button type="button" id="recheck">Recheck</button></div>
      </div>
      <div id="proof" aria-live="polite"></div>
    </section>
  </div>
</main>
<div class="foot"><span>Host simulation only. No QNX binaries ran and no target timings were measured.</span><a href="#details">All checks and scope ↓</a></div>
<section class="panel" id="details">
  <h2>All checks and scope</h2><p id="scope"></p><p id="diagnosis"></p><p id="coverage"></p>
  <h3>Dependency changes</h3><div id="allchanges"></div>
  <h3>Fault cases</h3><div class="detailsList"><table><thead><tr><th>Missing service paths</th><th>Before</th><th>After</th><th>Result</th><th>Minimal</th></tr></thead><tbody id="runs"></tbody></table></div>
</section>
</div>
<script>@@SCRIPT@@</script>
</body>
</html>"""

_SCRIPT = r"""'use strict';
const report = @@REPORT@@;
const {normal,target,coverage,scenarios,changes,evidence,paths} = report;
const $ = id => document.getElementById(id);
const set = (id,text) => { $(id).textContent = text; };
const el = (tag,cls='',value) => {
  const node=document.createElement(tag);
  if(cls) node.className=cls;
  if(value!==undefined) node.textContent=value;
  return node;
};
const press = (node,value) => node.setAttribute('aria-pressed',String(value));
const time = value => value==null?'Unavailable':value.toFixed(2)+' s';
const pathFor = name => Object.hasOwn(paths,name)?paths[name]:name;
const label = {regression:'Regression',recovery:'Recovery',both_ready:'Both ready',both_unavailable:'Both unavailable'};
const normalBoot = {...normal,missing:[],kind:'normal',outcome:normal.after_s==null?'both_unavailable':'both_ready'};
const first = scenarios.find(s=>s.minimal && s.outcome==='regression') ||
              scenarios.find(s=>s.outcome==='regression') || normalBoot;
let selected=first, active=null, route=null, mode='diff', group=first.missing.length||1;
const listRows=new Map(), controls=new Map();

function identity(s) {
  const ev = evidence.find(e=>e.missing.length===s.missing.length &&
      e.missing.every(x=>s.missing.includes(x)));
  const links=ev?.paths||[];
  const match=changes.find(c=>c.kind==='added' && links.some(p=>p.edges.some(e=>e.line===c.xml_line)));
  active=match||null;
  route=(match && links.find(p=>p.edges.some(e=>e.line===match.xml_line)))||links[0]||null;
}
function metric(id,title,value,missing) {
  const group=$(id), row=el('div','row'), stat=el('div','stat');
  const unavailable=value==null;
  row.append(el('div','mini',title),el('div',unavailable?'state late':'state',
      unavailable?(missing?'MISSING':'NOT READY'):'READY'));
  if(unavailable){
    stat.classList.add('late');
    stat.textContent=missing?'Missing':'Blocked';
  }else{
    if(id==='after') stat.classList.add('ok');
    stat.append(document.createTextNode(value.toFixed(2)),el('small','','s'));
  }
  const rail=el('div',unavailable?'rail late':'rail');
  if(!unavailable){
    const mark=el('i'),max=Math.max(normal.before_total_s||0,normal.after_total_s||0,
                                    selected.before_s||0,selected.after_s||0);
    mark.style.width=(max?100*value/max:100)+'%';
    rail.append(mark);
  }
  group.replaceChildren(row,stat,rail);
}
function arrow(hot) {
  const wrapper=el('div',hot?'arrow hot':'arrow');
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
  svg.setAttribute('viewBox','0 0 90 20');
  svg.setAttribute('aria-hidden','true');
  svg.setAttribute('preserveAspectRatio','none');
  const line=document.createElementNS(ns,'path');
  line.setAttribute('d','M0 10H86 M77 4L86 10L77 16');
  line.setAttribute('fill','none');line.setAttribute('stroke','currentColor');
  line.setAttribute('stroke-width','2');
  if(hot) line.setAttribute('stroke-dasharray','6 3');
  svg.append(line);wrapper.append(svg);return wrapper;
}
function showRoute() {
  const holder=$('route');holder.replaceChildren();
  function step(name,detail,cls='') {
    const node=el('div','step '+cls);
    node.append(el('b','',name),el('small','',detail));
    holder.append(node);
  }
  if(route && route.components.length){
    set('routeTitle','AFTER / SLM DEPENDENCY CHAIN');
    set('routePath',pathFor(route.source)+' missing');
    route.components.forEach((name,i)=>{
      const edge=route.edges[i-1];
      const added=edge && changes.some(c=>c.kind==='added' && c.xml_line===edge.line);
      if(i) holder.append(arrow(added));
      const note=i===0?'Path missing':(added?'New dependency':'Waits for '+edge?.from);
      step(name,edge?note+' · L'+edge.line:note,i===0?'err':added?'end':'');
    });
  }else{
    const normalCase=!selected.missing.length;
    set('routeTitle',normalCase?'NORMAL BOOT / ALL SERVICES':'PATHS REMOVED IN BOTH RUNS');
    set('routePath',normalCase?'Total simulated readiness':selected.kind==='self'?'Target path removed':'Dependency fault');
    if(normalCase){
      step('Before',time(normal.before_total_s));holder.append(arrow(false));
      step('After',time(normal.after_total_s),'end');
    }else{
      for(const service of selected.missing) step(service,pathFor(service),'err');
    }
  }
}

function explainChange(c) {
  const out=el('div'),head=el('div','row');
  head.append(el('span','file',c.xml_file+':'+c.xml_line),
              el('span','chip',c.side+' / '+c.kind));
  const text=el('div',c.kind==='removed'?'diff removed':'diff',
      (c.kind==='added'?'+ ':'− ')+c.xml_text);
  out.append(head,text);
  return out;
}
function showProof(next) {
  const box=$('proof');
  const change=active||changes[0];
  const test=active?.recheck;
  $('trace').hidden=!route?.edges?.length;
  $('recheck').hidden=!test;
  $('views').hidden=$('trace').hidden && $('recheck').hidden;
  mode=$(next).hidden?'diff':next;
  for(const id of ['diff','trace','recheck']) press($(id),id===mode);
  box.replaceChildren();
  if(mode==='trace'){
    set('proofTitle','After / XML trace');
    const lines=el('div');
    lines.style.maxHeight='116px';lines.style.overflow='auto';
    for(const edge of route.edges){
      const item=el('div',active?.xml_line===edge.line?'line active':'line');
      item.append(el('b','','L'+edge.line),el('code','',edge.text));
      lines.append(item);
    }
    box.append(lines,el('p','','Read from '+route.source+' to '+target+' in bootwave.slm.xml.'));
  }else if(mode==='recheck'){
    set('proofTitle','Remove the edge in memory');
    const result=el('div','repair');
    for(const [caption,val,cls] of [
      ['NORMAL BOOT',time(test.normal_s),''],
      ['TARGET RESTORED',test.target_restored?'Yes':'No',test.target_restored?'fixed':'bad'],
      ['REGRESSIONS',report.regressions+' → '+test.regressions,test.regressions?'bad':'fixed']
    ]){
      const d=el('div');d.append(el('span','mini',caption),el('strong',cls,val));result.append(d);
    }
    box.append(result,el('p','','The replay removed '+active.requires+' from the prerequisites of '+
      active.service+'. Check whether the board actually needs it before editing the configuration.'));
  }else if(change){
    set('proofTitle',active?'Changed dependency':'Configuration change'+(changes.length>1?' 1 of '+changes.length:''));
    box.append(explainChange(change));
    const note=change.kind==='added'?change.service+' now waits for '+change.requires+'.':
      change.service+' no longer waits for '+change.requires+'.';
    const reason=active?' The new edge is on the blocking path.':
      !selected.missing.length?' Compare the missing paths to see which services are affected.':'';
    box.append(el('p','',note+reason));
  }else{
    set('proofTitle','Dependency comparison');
    box.append(el('p','','No dependencies were added or removed.'));
  }
}
function choose(s){
  selected=s;
  identity(s);
  press($('normal'),s===normalBoot);
  for(const [item,b] of controls)press(b,item===s);
  for(const [item,row] of listRows)row.classList.toggle('now',item===s);
  const absent=s.missing.map(pathFor).join(' + ');
  const storage=s.missing[0],friendly=storage?storage[0].toUpperCase()+storage.slice(1):'';
  const same=s.before_s===s.after_s;
  let title,detail;
  if(!s.missing.length){
    title=same?'Normal boot looks unchanged':'Compare normal startup';
    detail='All readiness paths are present. The target is '+target+'.';
  }else if(s.outcome==='regression'){
    title=s.missing.length===1 && route?friendly+' now blocks '+target:target+' loses readiness';
    detail='Missing '+absent+'. '+(s.minimal?'This is a minimal failure case.':'The target was ready before the change.');
  }else if(s.outcome==='recovery'){
    title=target+' regains readiness';detail='Missing '+absent+'. Only the new configuration reaches readiness.';
  }else if(s.after_s==null){
    title=target+' is unavailable in both runs';
    detail=s.kind==='self'?'The fault removes the target’s own readiness path. Missing '+absent+'.':'Neither configuration tolerates the loss of '+absent+'.';
  }else{
    title=target+' is ready in both runs';detail='Missing '+absent+'. Both configurations tolerate this fault.';
  }
  set('headline',title);set('intro',detail);
  metric('before','BEFORE',s.before_s,s.kind==='self');
  metric('after','AFTER',s.after_s,s.kind==='self');
  showRoute();showProof('diff');
}
function changeGroup(n){
  group=n;
  for(const [i,key] of [[1,'singles'],[2,'pairs']]) press($(key),n===i);
  const list=$('cases');list.replaceChildren();controls.clear();
  const cases=scenarios.filter(x=>x.missing.length===n);
  cases.sort((a,b)=>Number(b.minimal)-Number(a.minimal)||
      Number(b.outcome==='regression')-Number(a.outcome==='regression'));
  for(const s of cases){
    const b=el('button','choice');b.type='button';
    if(n===1 && s.missing[0]==='storage') b.id='case-storage';
    const name=el('span','name');
    name.append(el('strong','',s.missing.join(' + ')),el('code','',s.missing.map(pathFor).join(' + ')));
    const status=s.outcome==='regression'?'LOSS':s.outcome==='recovery'?'GAIN':s.after_s==null?'BOTH OUT':'BOTH OK';
    const marker=el('span','marker',status);
    if(s.outcome==='regression'||s.outcome==='recovery')marker.classList.add(s.outcome);
    b.append(el('span','radio'),name,marker);
    b.onclick=()=>choose(s);controls.set(s,b);list.append(b);press(b,s===selected);
  }
  list.scrollTop=0;
  return cases[0];
}
function populate() {
  const c=coverage;
  set('ci','CI / '+report.status);
  $('ci').classList.toggle('bad',report.status==='REGRESSION');
  set('reg',report.regressions);set('total','/ '+c.total);
  set('suite',c.singles+' single faults  +  '+c.pairs+' pairs');
  set('target',target);set('singles','Single  ('+c.singles+')');set('pairs','Pairs  ('+c.pairs+')');
  $('pairs').hidden=!c.pairs;$('singles').hidden=!c.singles;
  set('scope',report.scope);set('diagnosis',report.diagnosis);
  set('coverage',c.self+' cases remove the target’s own readiness path. '+c.propagated+' involve other paths only.');
  if(!changes.length) $('allchanges').append(el('p','','No dependency changes.'));
  for(const c of changes){
    const item=explainChange(c);
    if(c.recheck)item.append(el('p','','After removing the added edge in memory: '+
      c.recheck.regressions+' regressions, normal target time '+time(c.recheck.normal_s)+'.'));
    item.style.marginBottom='16px';$('allchanges').append(item);
  }
  for(const s of scenarios){
    const row=el('tr'),cell=el('td'),b=el('button','',s.missing.join(' + '));
    b.type='button';b.onclick=()=>{
      changeGroup(s.missing.length);choose(s);
      controls.get(s).focus({preventScroll:true});
      controls.get(s).scrollIntoView({block:'nearest'});
      window.scrollTo(0,0);
    };
    cell.append(b);
    row.append(cell,el('td','',time(s.before_s)),el('td','',time(s.after_s)),
               el('td',s.outcome==='regression'?'hot':'',label[s.outcome]),el('td','',s.minimal?'Yes':'—'));
    $('runs').append(row);listRows.set(s,row);
  }
  for(const key of ['trace','diff','recheck']) $(key).onclick=()=>showProof(key);
  $('normal').onclick=()=>choose(normalBoot);
  $('singles').onclick=()=>choose(changeGroup(1)||normalBoot);
  $('pairs').onclick=()=>choose(changeGroup(2)||normalBoot);
  changeGroup(group);choose(first);
  // Only the initial selection varies. The evidence and CI status stay fixed.
  const view = new URLSearchParams(window.location.search).get('view');
  if(view==='normal') choose(normalBoot);
  if(view==='trace' || view==='recheck') showProof(view);
}
populate();
"""
