"""Generate kb_viewer.html: self-contained interactive graph + search viewer."""
import json
from pathlib import Path

KB = Path(r"D:\data\the-ai-search\kb")
graph = json.loads((KB / "graph.json").read_text(encoding="utf-8"))

# keep graph manageable: top nodes by mentions, edges between kept nodes
nodes = graph["nodes"]
keep = {n["id"] for n in sorted(nodes, key=lambda n: -n["mentions"])[:600]}
nodes_out = [n for n in nodes if n["id"] in keep]
edges_out = [e for e in graph["edges"]
             if e["source"] in keep and e["target"] in keep]
videos_out = graph["videos"]

DATA = json.dumps({"nodes": nodes_out, "edges": edges_out, "videos": videos_out},
                  ensure_ascii=False, separators=(",", ":"))

HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Search Channel — Knowledge Graph</title>
<style>
  :root{--bg:#0d1117;--panel:#161b22;--border:#30363d;--text:#e6edf3;--dim:#8b949e;
        --accent:#58a6ff;--llm:#f778ba;--image:#7ee787;--video:#ffa657;--audio:#d2a8ff;
        --agent:#79c0ff;--coding:#ff7b72;--infra:#a5d6ff;--other:#8b949e;}
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:var(--bg);color:var(--text);font:14px/1.5 system-ui,sans-serif;height:100vh;display:flex;flex-direction:column;overflow:hidden}
  header{padding:10px 16px;background:var(--panel);border-bottom:1px solid var(--border);display:flex;gap:10px;align-items:center;flex-wrap:wrap}
  header h1{font-size:16px;margin-right:8px;white-space:nowrap}
  #search{flex:1;min-width:200px;background:var(--bg);border:1px solid var(--border);border-radius:6px;color:var(--text);padding:7px 12px;font-size:14px}
  #search:focus{outline:none;border-color:var(--accent)}
  select{background:var(--bg);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:7px 8px}
  main{flex:1;display:flex;min-height:0}
  #graphwrap{flex:1;position:relative;min-width:0}
  canvas{display:block;width:100%;height:100%;cursor:grab}
  #sidebar{width:340px;background:var(--panel);border-left:1px solid var(--border);overflow-y:auto;padding:14px;flex-shrink:0}
  #sidebar h2{font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:var(--dim);margin:14px 0 6px}
  #sidebar h2:first-child{margin-top:0}
  .node-title{font-size:18px;font-weight:600;margin-bottom:2px}
  .cat-chip{display:inline-block;padding:1px 8px;border-radius:10px;font-size:11px;font-weight:600;color:#0d1117}
  .vlink{display:block;color:var(--accent);text-decoration:none;padding:4px 0;border-bottom:1px solid var(--border);font-size:13px}
  .vlink:hover{text-decoration:underline}
  .vmeta{color:var(--dim);font-size:11px}
  #legend{position:absolute;left:12px;bottom:12px;background:rgba(22,27,34,.92);border:1px solid var(--border);border-radius:8px;padding:10px 12px;font-size:12px}
  #legend div{display:flex;align-items:center;gap:6px;margin:2px 0}
  .dot{width:10px;height:10px;border-radius:50%}
  #hint{position:absolute;right:12px;bottom:12px;color:var(--dim);font-size:11px;background:rgba(22,27,34,.92);padding:6px 10px;border-radius:6px;border:1px solid var(--border)}
  #stats{color:var(--dim);font-size:12px;white-space:nowrap}
  @media(max-width:800px){#sidebar{position:absolute;right:0;top:0;bottom:0;z-index:5;transform:translateX(100%);transition:transform .2s}#sidebar.open{transform:none}}
</style>
</head>
<body>
<header>
  <h1>AI Search KB</h1>
  <input id="search" type="search" placeholder="Search tools, videos… (e.g. kling, voice cloning)">
  <select id="catfilter"><option value="">All categories</option></select>
  <span id="stats"></span>
</header>
<main>
  <div id="graphwrap">
    <canvas id="canvas"></canvas>
    <div id="legend"></div>
    <div id="hint">drag nodes · scroll to zoom · drag bg to pan · click node for details</div>
  </div>
  <aside id="sidebar">
    <h2>Selected tool</h2>
    <div id="sel-info" class="vmeta">Click a node…</div>
    <h2>Videos (<span id="vcount">0</span>)</h2>
    <div id="videos"></div>
  </aside>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const DATA = JSON.parse(document.getElementById('data').textContent);
const CATS = {LLM:'var(--llm)',Image:'var(--image)',Video:'var(--video)',Audio:'var(--audio)',Agent:'var(--agent)',Coding:'var(--coding)',Infra:'var(--infra)',Other:'var(--other)'};
const CATCOLOR = {LLM:'#f778ba',Image:'#7ee787',Video:'#ffa657',Audio:'#d2a8ff',Agent:'#79c0ff',Coding:'#ff7b72',Infra:'#a5d6ff',Other:'#8b949e'};

// ---- index ----
const nodes = DATA.nodes.map((n,i)=>({...n, idx:i, x:0,y:0,vx:0,vy:0, deg:0}));
const byId = new Map(nodes.map(n=>[n.id,n]));
const adj = new Map(nodes.map(n=>[n.id,[]]));
const edges = [];
for(const e of DATA.edges){
  const a=byId.get(e.source), b=byId.get(e.target);
  if(!a||!b) continue;
  a.deg++; b.deg++;
  adj.get(e.source).push({other:b,kind:e.kind,weight:e.weight});
  adj.get(e.target).push({other:a,kind:e.kind,weight:e.weight});
  edges.push({a,b,weight:e.weight});
}
// video lookup: tool -> videos mentioning it
const toolVideos = new Map();
for(const v of DATA.videos) for(const t of v.tools){
  const key=t.toLowerCase();
  if(!toolVideos.has(key)) toolVideos.set(key,[]);
  toolVideos.get(key).push(v);
}
const videosById = new Map(DATA.videos.map(v=>[v.id,v]));

// ---- canvas ----
const canvas=document.getElementById('canvas'), ctx=canvas.getContext('2d');
let W=0,H=0,dpr=window.devicePixelRatio||1;
function resize(){const r=canvas.parentElement.getBoundingClientRect();W=r.width;H=r.height;canvas.width=W*dpr;canvas.height=H*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);}
window.addEventListener('resize',resize);resize();

// init positions in category clusters
const catList=[...new Set(nodes.map(n=>n.category))];
nodes.forEach(n=>{
  const ci=catList.indexOf(n.category||'Other');
  const ang=ci/catList.length*Math.PI*2;
  const r=Math.min(W,H)*0.3;
  n.x=W/2+Math.cos(ang)*r+(Math.random()-0.5)*120;
  n.y=H/2+Math.sin(ang)*r+(Math.random()-0.5)*120;
});

// ---- view transform ----
let scale=1,ox=0,oy=0;
function toScreen(x,y){return [x*scale+ox,y*scale+oy];}
function toWorld(sx,sy){return [(sx-ox)/scale,(sy-oy)/scale];}

// ---- force sim ----
let alpha=1;
function tick(){
  if(alpha<0.003) return false;
  alpha*=0.985;
  const repulse=900*(0.3+alpha);
  // repulsion (grid-bucketed for speed)
  const cell=120, grid=new Map();
  for(const n of nodes){const k=((n.x/cell)|0)+','+((n.y/cell)|0);if(!grid.has(k))grid.set(k,[]);grid.get(k).push(n);}
  for(const n of nodes){
    const gx=(n.x/cell)|0, gy=(n.y/cell)|0;
    for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++){
      const bucket=grid.get((gx+dx)+','+(gy+dy)); if(!bucket)continue;
      for(const m of bucket){ if(m===n)continue;
        let ddx=n.x-m.x, ddy=n.y-m.y; let d2=ddx*ddx+ddy*ddy;
        if(d2<1){ddx=Math.random()-0.5;ddy=Math.random()-0.5;d2=1;}
        if(d2>cell*cell*4)continue;
        const f=repulse/d2; const d=Math.sqrt(d2);
        n.vx+=ddx/d*f*alpha; n.vy+=ddy/d*f*alpha;
      }
    }
  }
  // springs
  for(const e of edges){
    let dx=e.b.x-e.a.x, dy=e.b.y-e.a.y; const d=Math.sqrt(dx*dx+dy*dy)||1;
    const rest=90+40/Math.sqrt(e.weight);
    const f=(d-rest)*0.02*alpha*(1+Math.min(e.weight,10)/10);
    const fx=dx/d*f, fy=dy/d*f;
    e.a.vx+=fx; e.a.vy+=fy; e.b.vx-=fx; e.b.vy-=fy;
  }
  // gravity to center + integrate
  for(const n of nodes){
    n.vx+=(W/2-n.x)*0.0008*alpha*50; n.vy+=(H/2-n.y)*0.0008*alpha*50;
    n.vx*=0.85; n.vy*=0.85;
    n.x+=n.vx; n.y+=n.vy;
  }
  return true;
}

// ---- render ----
let hover=null, selected=null, filterText='', filterCat='';
function nodeVisible(n){
  if(filterCat && n.category!==filterCat) return false;
  if(filterText){
    const hay=(n.id+' '+n.label).toLowerCase();
    if(!hay.includes(filterText)) return false;
  }
  return true;
}
function draw(){
  ctx.clearRect(0,0,W,H);
  ctx.save();
  // edges
  ctx.lineWidth=Math.max(0.4,0.8*scale);
  for(const e of edges){
    if(!nodeVisible(e.a)||!nodeVisible(e.b))continue;
    const [x1,y1]=toScreen(e.a.x,e.a.y),[x2,y2]=toScreen(e.b.x,e.b.y);
    const hot=(e.a===selected||e.b===selected)||(e.a===hover||e.b===hover);
    ctx.strokeStyle=hot?'rgba(88,166,255,.8)':'rgba(139,148,158,'+Math.min(0.05+e.weight*0.03,0.35)+')';
    ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke();
  }
  // nodes
  ctx.textAlign='center';
  for(const n of nodes){
    if(!nodeVisible(n))continue;
    const [x,y]=toScreen(n.x,n.y);
    if(x<-50||x>W+50||y<-50||y>H+50)continue;
    const r=Math.max(2.5,Math.min(3+Math.sqrt(n.deg)*1.6,18)*Math.max(scale,0.6));
    ctx.beginPath();ctx.arc(x,y,r,0,7);
    ctx.fillStyle=CATCOLOR[n.category]||'#8b949e';
    ctx.globalAlpha=(selected&&selected!==n&&!adj.get(selected.id).some(a=>a.other===n))?0.25:1;
    ctx.fill();
    if(n===selected||n===hover){ctx.strokeStyle='#fff';ctx.lineWidth=2;ctx.stroke();}
    ctx.globalAlpha=1;
    if(scale>0.7&&r>4){
      ctx.fillStyle=(selected===n||hover===n)?'#fff':'rgba(230,237,243,.75)';
      ctx.font=(Math.min(12,8+r/3))+'px system-ui';
      ctx.fillText(n.label.length>22?n.label.slice(0,20)+'…':n.label,x,y-r-4);
    }
  }
  ctx.restore();
}

// ---- interaction ----
let dragging=null,panning=false,px=0,py=0,moved=false;
function pick(mx,my){
  const [wx,wy]=toWorld(mx,my);
  let best=null,bd=1e9;
  for(const n of nodes){
    if(!nodeVisible(n))continue;
    const dx=n.x-wx,dy=n.y-wy,d=dx*dx+dy*dy;
    const rr=Math.max(100/scale,16);
    if(d<rr&&d<bd){bd=d;best=n;}
  }
  return best;
}
canvas.addEventListener('mousedown',e=>{
  const r=canvas.getBoundingClientRect();const mx=e.clientX-r.left,my=e.clientY-r.top;
  const n=pick(mx,my);
  if(n){dragging=n;selected=n;showNode(n);}else{panning=true;}
  px=e.clientX;py=e.clientY;moved=false;alpha=Math.max(alpha,0.3);
});
window.addEventListener('mousemove',e=>{
  const dx=e.clientX-px,dy=e.clientY-py;
  if(Math.abs(dx)+Math.abs(dy)>2)moved=true;
  if(dragging){const [wx,wy]=toWorld(e.clientX-canvas.getBoundingClientRect().left,e.clientY-canvas.getBoundingClientRect().top);dragging.x=wx;dragging.y=wy;dragging.vx=dragging.vy=0;alpha=Math.max(alpha,0.1);draw();}
  else if(panning){ox+=dx;oy+=dy;px=e.clientX;py=e.clientY;draw();}
  else{
    const r=canvas.getBoundingClientRect();
    const n=pick(e.clientX-r.left,e.clientY-r.top);
    if(n!==hover){hover=n;canvas.style.cursor=n?'pointer':'grab';draw();}
  }
  px=e.clientX;py=e.clientY;
});
window.addEventListener('mouseup',()=>{dragging=null;panning=false;});
canvas.addEventListener('wheel',e=>{
  e.preventDefault();
  const r=canvas.getBoundingClientRect();
  const f=e.deltaY<0?1.15:1/1.15;
  const mx=e.clientX-r.left,my=e.clientY-r.top;
  ox=mx-(mx-ox)*f; oy=my-(my-oy)*f; scale*=f;
  scale=Math.max(0.15,Math.min(6,scale));
  draw();
},{passive:false});

// ---- sidebar ----
function fmtDate(d){if(!d||d.length!==8)return d||'';return d.slice(0,4)+'-'+d.slice(4,6)+'-'+d.slice(6);}
function showNode(n){
  document.getElementById('sel-info').innerHTML=
    '<div class="node-title">'+esc(n.label)+'</div>'+
    '<span class="cat-chip" style="background:'+(CATCOLOR[n.category]||'#8b949e')+'">'+esc(n.category)+'</span>'+
    ' <span class="vmeta">'+n.mentions+' mention'+(n.mentions!==1?'s':'')+' · '+adj.get(n.id).length+' links</span>';
  const vids=(toolVideos.get(n.id)||[]).slice(0,50);
  document.getElementById('vcount').textContent=vids.length;
  document.getElementById('videos').innerHTML=vids.map(v=>
    '<a class="vlink" href="'+v.url+'" target="_blank">'+esc(v.title||'(untitled)')+
    '<div class="vmeta">'+fmtDate(v.upload_date)+' · '+(v.view_count??'?').toLocaleString()+' views</div></a>').join('');
  document.getElementById('sidebar').classList.add('open');
}
function esc(s){return String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}

// ---- filters ----
const catSel=document.getElementById('catfilter');
for(const c of catList.sort()){const o=document.createElement('option');o.value=c;o.textContent=c;catSel.appendChild(o);}
catSel.onchange=()=>{filterCat=catSel.value;updateStats();draw();};
document.getElementById('search').addEventListener('input',e=>{
  filterText=e.target.value.trim().toLowerCase();
  // if searching videos, list matches in sidebar
  updateStats();draw();
  if(filterText.length>1){
    const matches=DATA.videos.filter(v=>(v.title||'').toLowerCase().includes(filterText)).slice(0,30);
    document.getElementById('vcount').textContent=matches.length;
    document.getElementById('videos').innerHTML=matches.map(v=>
      '<a class="vlink" href="'+v.url+'" target="_blank">'+esc(v.title)+
      '<div class="vmeta">'+fmtDate(v.upload_date)+' · '+(v.view_count??'?').toLocaleString()+' views</div></a>').join('');
    document.getElementById('sel-info').innerHTML='<span class="vmeta">video title matches for “'+esc(filterText)+'”</span>';
  }
});
function updateStats(){
  const vis=nodes.filter(nodeVisible).length;
  document.getElementById('stats').textContent=vis+' / '+nodes.length+' nodes';
}

// legend
document.getElementById('legend').innerHTML=catList.sort().map(c=>
  '<div><span class="dot" style="background:'+(CATCOLOR[c]||'#8b949e')+'"></span>'+esc(c)+'</div>').join('');

// ---- run ----
updateStats();
let running=true;
function loop(){
  const active=tick();
  draw();
  if(active||running)requestAnimationFrame(loop);
}
for(let i=0;i<150;i++)tick(); // pre-settle
loop();
setTimeout(()=>{running=false;},8000);
canvas.addEventListener('mousedown',()=>{running=true;loop();});
</script>
</body>
</html>
"""

out = HTML.replace("__DATA__", DATA)
(KB / "kb_viewer.html").write_text(out, encoding="utf-8")
print(f"wrote kb_viewer.html ({len(out)/1e6:.1f} MB): {len(nodes_out)} nodes, {len(edges_out)} edges, {len(videos_out)} videos")