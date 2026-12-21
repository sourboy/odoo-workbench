"""Private, self-contained local Odoo graph explorer."""
import json


def render_dashboard(graph, report):
    payload = json.dumps({"graph": graph, "report": report}, ensure_ascii=True).replace("<", "\\u003c")
    return _HTML.replace("__PAYLOAD__", payload)


_HTML = """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="classification" content="odoo-dev-private-map">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Arquitectura y riesgos · Odoo Dev</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#23243c;background:#f6f5f9;font:15px/1.45 system-ui,sans-serif}
header{background:#442f48;color:white;padding:16px 4vw;display:flex;justify-content:space-between}
header b{letter-spacing:.04em}main{max-width:1440px;margin:auto;padding:20px 4vw}
h1,h2,h3,p{margin:0 0 10px}h1{font-size:27px}h2{font-size:18px}small,.hint{color:#65647a}
.stats,.grid,.bar{display:grid;gap:14px}.stats{grid-template-columns:repeat(4,1fr);margin:18px 0}
.grid{grid-template-columns:minmax(0,2fr) minmax(294px,1fr);align-items:start}
section,.card{border:1px solid #e3dfea;border-radius:14px;background:white;padding:18px}
.metric{font-size:22px;font-weight:650;margin-top:5px}.bar{grid-template-columns:1fr 140px;margin:10px 0}
button,select,input{font:inherit;color:inherit;background:white;border:1px solid #ddd8e4;border-radius:8px;padding:8px;min-width:0}
button{cursor:pointer;text-align:left;overflow-wrap:anywhere}button:hover,button.active{background:#f1eaf4;border-color:#7e5684}
#matches{display:flex;gap:6px;flex-wrap:wrap;max-height:145px;overflow:auto;margin:7px 0}
#matches button{font-size:13px}svg{width:100%;display:block}
.link{stroke:#8e86a2;stroke-width:1.5;fill:none}.node{cursor:pointer}.node:hover rect,.node:focus rect{stroke:#00665e;stroke-width:2}
#title,#detail{overflow-wrap:anywhere}#title{margin-top:18px}#links{max-height:250px;overflow:auto}
#links button{display:block;width:100%;border-width:0 0 1px;border-radius:0;font-size:13px}
article{border-top:1px solid #eeeaf0;padding:13px 0;font-size:14px}article p{margin:6px 0;color:#535368}
em{display:inline-block;font:600 12px system-ui;color:#00675c;background:#e2f3ed;padding:3px 7px;border-radius:6px;margin-right:7px}
.P0{background:#ffede8;color:#933714}.P1{background:#fdf2d9;color:#7b5315}
@media(max-width:900px){.grid{grid-template-columns:1fr}.stats{grid-template-columns:repeat(2,1fr)}}
@media(max-width:560px){.bar{grid-template-columns:1fr}.metric{font-size:16px}section,.card{padding:12px}}
</style></head><body><header><b>Odoo Dev</b><span id="series"></span></header>
<main><h1>Arquitectura y riesgos</h1>
<p class="hint">Revisión local · Las pruebas detectadas requieren ejecución. La entrega sigue pendiente.</p>
<div id="metrics" class="stats"></div><div class="grid">
<section><h2>Mapa de dependencias</h2>
<div class="bar"><input id="search" aria-label="Buscar" placeholder="Buscar módulo, campo o método…">
<select id="kind" aria-label="Tipo"><option value="">Todos los tipos</option></select></div>
<small id="count"></small><div id="matches"></div>
<svg id="map" role="group" aria-label="Consumidores a la izquierda y dependencias a la derecha"></svg>
<small>Consumidores a la izquierda · Dependencias a la derecha · Trazo discontinuo para relaciones inferidas</small>
<h2 id="title"></h2><p id="detail" class="hint"></p><div id="links"></div></section>
<section><h2>Plan de mejora</h2><p class="hint" id="security"></p><div id="actions"></div></section>
</div></main>
<script type="application/json" id="data">__PAYLOAD__</script>
<script>
'use strict';
const $=id=>document.getElementById(id), {graph:g,report:r}=JSON.parse($('data').textContent);
const nodes=g.nodes||[],links=g.links||[],index=new Map(nodes.map(n=>[n.id,n])),adj=new Map();
function add(parent,tag,text,cls){
 const el=document.createElement(tag); el.textContent=text; if(cls) el.className=cls; parent.append(el); return el;
}
for(const edge of links)for(const id of new Set([edge.source,edge.target])){
 if(!adj.has(id))adj.set(id,[]);adj.get(id).push(edge);
}
const cov=r.coverage||{},sec=r.security||{},risk={low:'Bajo',medium:'Medio',high:'Alto',critical:'Crítico'};
$('series').textContent='Odoo '+(r.series||'')+' · '+nodes.length+' elementos · '+links.length+' relaciones';
$('security').textContent=(sec.errors||0)+' errores y '+(sec.warnings||0)+' avisos de seguridad';
for(const [label,value] of [['Riesgo',risk[r.risk]||'Sin evaluar'],['Módulos con pruebas',(cov.with_tests||0)+' / '+(cov.addons||0)],
 ['Ejecución','No ejecutada'],['Controles pendientes',(r.actions||[]).length]]){
 const card=add($('metrics'),'div','','card');add(card,'small',label);add(card,'div',value,'metric');
}
for(const a of r.actions||[]){
 const row=add($('actions'),'article','');add(row,'em',a.priority,a.priority);add(row,'b',a.title);
 add(row,'p',a.detail);add(row,'small',a.skill||'');
}
const kinds={addon:'Módulo',field:'Campo',model:'Modelo',method:'Método',xml:'XML',table:'Tabla',callback:'Llamada'};
for(const k of new Set(nodes.map(n=>n.kind)))add($('kind'),'option',kinds[k]||k).value=k;
function svg(parent,tag,attrs,text){
 const el=document.createElementNS('http://www.w3.org/2000/svg',tag);
 for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
 if(text)el.textContent=text;parent.append(el);return el;
}
let current;
function focusNode(n){
 if(!n)return;current=n;
 const map=$('map'),related=adj.get(n.id)||[];map.replaceChildren();$('links').replaceChildren();
 $('title').textContent=n.id;
 $('detail').textContent=[n.source_file,n.source_location, n.community!=null?'Grupo '+n.community:'',
    related.length+' relaciones'].filter(Boolean).join(' · ');
 const sides=[[],[]];
 for(const e of related){
   const out=e.source===n.id,id=out?e.target:e.source,other=index.get(id);
   if(!other)continue;
   const set=sides[+out]; if(set.length<5&&!set.some(x=>x.id===id))set.push({id,e});
   const text=(out?'→ ':'← ')+id+' · '+e.relation+' · '+(e.confidence==='INFERRED'?'inferida':'extraída');
   add($('links'),'button',text).onclick=()=>focusNode(other);
 }
 const h=Math.max(2,sides[0].length,sides[1].length)*73;
 map.setAttribute('viewBox','0 0 760 '+h);
 function box(node,x,y,selected){
   const group=svg(map,'g',{class:'node',tabindex:0,role:'button','aria-label':node.id});
   svg(group,'title',{},node.id);svg(group,'rect',{x:x-107,y:y-27,width:214,height:54,rx:9,
    fill:selected?'#5b3d60':'#f5f3f8',stroke:'#dfdbe5'});
   const style={x,'text-anchor':'middle',fill:selected?'white':'#39354a'};
   svg(group,'text',{...style,y:y-5,'font-size':12},kinds[node.kind]||node.kind);
   svg(group,'text',{...style,y:y+14,'font-size':14,'font-weight':600},node.label.length>24?'…'+node.label.slice(-23):node.label);
   group.onclick=()=>focusNode(node);group.onkeydown=ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();focusNode(node)}};
 }
 sides.forEach((side,i)=>side.forEach(({id,e},j)=>{
   const x=i?649:111,y=h/2+(j-(side.length-1)/2)*73;
   svg(map,'path',{class:'link',d:'M380 '+h/2+' L'+x+' '+y,'stroke-dasharray':e.confidence==='INFERRED'?'5 4':'none'});
   box(index.get(id),x,y,false);
 }));
 box(n,380,h/2,true);filter();
}
function filter(){
 const q=$('search').value.toLowerCase(),k=$('kind').value;
 const matches=nodes.filter(n=>(!k||k===n.kind)&&n.id.toLowerCase().includes(q));
 $('count').textContent=matches.length+' coincidencias'+(matches.length>24?' · Se muestran 24, afina la búsqueda':'');
 $('matches').replaceChildren();
 for(const n of matches.slice(0,24))add($('matches'),'button',n.label,n===current?'active':'').onclick=()=>focusNode(n);
}
$('search').oninput=filter;$('kind').onchange=filter;
focusNode(nodes.find(n=>n.kind==='field'&&adj.get(n.id)?.some(e=>e.relation==='report_field'))||nodes[0]);
</script></body></html>"""
