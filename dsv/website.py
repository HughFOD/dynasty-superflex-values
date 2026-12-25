"""Builds the project page, docs/index.html, from output/page_data.json and output/summary.json.
GitHub Pages serves docs/. Every number on the page is computed by run.py; nothing here is typed in by
hand except the explanatory text."""
import json

from . import trade
from .data import ROOT

OUT = ROOT / "output"
DOCS = ROOT / "docs"
REPO = "https://github.com/HughFOD/dynasty-superflex-values"
SITE = "https://hughod.com/dynasty-superflex-values/"


def _ordinal(k):
    if not k:
        return "best"
    return f"{k}{'th' if 10 <= k % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(k % 10, 'th')}-best"


def facts(t: dict, teams: int) -> dict:
    """The numbers the text quotes, for one league size (the page swaps them when you switch)."""
    n = teams
    q = t["qb"]
    te = t["test"]
    va, vb = te["vs_adp"], te["vs_board"]
    er = te["early_read"]
    idx = t["index"]
    return {
        "teams": teams,
        "picks": 4 * teams,
        "last_pick": t["labels"][-1], "last1_label": t["labels"][n - 1],
        "v201": round(idx[n]), "s201": round(t["std_sf"][n], 1), "q201": round(t["std_1qb"][n], 1),
        "v301": round(idx[2 * n]), "s301": round(t["std_sf"][2 * n], 1),
        "v110": round(idx[n - 1]), "s110": round(t["std_sf"][n - 1]),
        "pts101": round(t["pts3"][0]), "hit101": round(100 * t["hit"][0]),
        "pts201": round(t["pts3"][n]), "hit201": round(100 * t["hit"][n]),
        "pts401": round(t["pts3"][3 * n]), "hit401": round(100 * t["hit"][3 * n]),
        "two_seconds": round(2 * idx[n]),
        "pair_pick": t["labels"][min(range(n), key=lambda k: abs(idx[k] - 2 * idx[n]))],
        "eq_201_301": t["labels"][min(range(len(idx)), key=lambda k: abs(idx[k] - idx[n] - idx[2 * n]))],
        "eq_301x2": t["labels"][min(range(len(idx)), key=lambda k: abs(idx[k] - 2 * idx[2 * n]))],
        "eq_401x3": t["labels"][min(range(len(idx)), key=lambda k: abs(idx[k] - 3 * idx[3 * n]))],
        "v401": round(idx[3 * n]), "s401": round(t["std_sf"][3 * n], 1),
        "x201": round(idx[n] / max(t["std_sf"][n], 0.1), 1),
        "qb12_yours": q["yours"]["qb_par_per_week"]["12"], "qb12_std": q["standard"]["qb_par_per_week"]["12"],
        "qb1_yours": q["yours"]["qb_par_per_week"]["1"], "qb1_std": q["standard"]["qb_par_per_week"]["1"],
        "qb6_yours": q["yours"]["qb_par_per_week"]["6"], "qb6_std": q["standard"]["qb_par_per_week"]["6"],
        "qb20_yours": q["yours"]["qb_par_per_week"]["20"],
        "qb12_wr": q["yours"]["same_as_wr"]["12"], "qb12_wr_std": q["standard"]["same_as_wr"]["12"],
        "qb6_wr": _ordinal(q["yours"]["same_as_wr"]["6"]),
        "same_round": round(100 * te["board_vs_adp"]["same_round_share"]),
        "share_yours": round(100 * q["yours"]["qb_share_of_value"]), "share_std": round(100 * q["standard"]["qb_share_of_value"]),
        "share_sf4": round(100 * q["sf_4pt"]["qb_share_of_value"]), "share_6pt": round(100 * q["1qb_6pt"]["qb_share_of_value"]),
        "repl_qb_yours": round(q["yours"]["replacement"]["QB"]), "repl_qb_std": round(q["standard"]["replacement"]["QB"]),
        "repl_qb_yours_pw": round(q["yours"]["replacement"]["QB"] / 17, 1),
        "repl_qb_std_pw": round(q["standard"]["replacement"]["QB"] / 17, 1),
        "qbs_started": round(q["yours"]["qbs_started"]),
        "qb_r1_board": round(100 * te["board_vs_adp"]["qbs_round1_board"]),
        "qb_r1_adp": round(100 * te["board_vs_adp"]["qbs_round1_adp"]),
        "mae_ours": round(va["model"]["pick_mae"]), "mae_std": round(va["standard_sf"]["pick_mae"]),
        "mae_std1": round(va["standard_1qb"]["pick_mae"]),
        "mae_ktc": round(va["ktc"]["pick_mae"]), "r1_ktc": round(va["ktc"]["round_pred"][0]),
        "r3_ktc": round(va["ktc"]["round_pred"][2]), "fs_ktc": round(va["ktc"]["first_vs_second_pred"], 1),
        "k201": round(t["ktc"][n]), "k301": round(t["ktc"][2 * n]),
        "maeb_ours": round(vb["model"]["pick_mae"]), "maeb_std": round(vb["standard_sf"]["pick_mae"]),
        "fs_real": round(va["model"]["first_vs_second_real"], 1), "fs_ours": round(va["model"]["first_vs_second_pred"], 1),
        "fs_std": round(va["standard_sf"]["first_vs_second_pred"], 1),
        "r1_real": round(va["model"]["round_real"][0]), "r1_ours": round(va["model"]["round_pred"][0]),
        "r1_gap": round(100 * (va["model"]["round_real"][0] / va["model"]["round_pred"][0] - 1)),
        "r3_real": round(va["model"]["round_real"][2]), "r3_ours": round(va["model"]["round_pred"][2]),
        "r3_std": round(va["standard_sf"]["round_pred"][2]),
        "hit_r1_train": round(100 * te["hit_rate_by_round"]["train"][0]),
        "hit_r1_test": round(100 * te["hit_rate_by_round"]["test_adp"][0]),
        "corr_chart": f"{te['players']['rank_corr_chart']:.2f}", "corr_model": f"{te['players']['rank_corr_model']:.2f}",
        "taken_board": round(te["value_taken"]["board_par3"]), "taken_adp": round(te["value_taken"]["adp_par3"]),
        "early_r1_real": round(er["rookie_year_par_real"][0]), "early_r1_exp": round(er["rookie_year_par_expected"][0]),
        "early_x": round(er["rookie_year_par_real"][0] / max(er["rookie_year_par_expected"][0], 1e-9), 1),
        "tail_qb": round(100 * t["pos_value"]["QB"]["value_tail"] / t["pos_value"]["QB"]["value"]),
        "tail_rb": round(100 * t["pos_value"]["RB"]["value_tail"] / t["pos_value"]["RB"]["value"]),
        "tail_wr": round(100 * t["pos_value"]["WR"]["value_tail"] / t["pos_value"]["WR"]["value"]),
        "tail_te": round(100 * t["pos_value"]["TE"]["value_tail"] / t["pos_value"]["TE"]["value"]),
    }


# Page themes. Charts, tables and stat boxes always sit on a light card, so the position colours
# (validated all-pairs for colour-blind separation on these card colours) never change; only the page around them does.
THEMES = {
    "blue": {"page": "#1f3bff", "ink": "#fff6dc", "muted": "#c9cdfa", "rule": "#4a62ff", "accent": "#d9ff3c",
             "card": "#fff6dc", "cardline": "#e9dfc2", "font": "Space Grotesk", "stretch": "100%",
             "css": "family=Space+Grotesk:wght@400..700&family=Space+Mono:wght@400;700"},
    "field": {"page": "#12352a", "ink": "#f5efdc", "muted": "#b9c6b8", "rule": "#2c5546", "accent": "#f2c14e",
              "card": "#fbf7ec", "cardline": "#e6dfcc", "font": "Archivo", "stretch": "112%",
              "css": "family=Archivo:wdth,wght@62..125,400..800"},
    "charcoal": {"page": "#16181b", "ink": "#f2f2f0", "muted": "#a7acb2", "rule": "#33373d", "accent": "#ff5a36",
                 "card": "#ffffff", "cardline": "#e6e6e3", "font": "Archivo", "stretch": "112%",
                 "css": "family=Archivo:wdth,wght@62..125,400..800"},
}
THEME = "blue"


def theme_css(t: dict) -> str:
    return (f":root{{--turf:{t['page']};--chalk:{t['ink']};--dust:{t['muted']};--faint:{t['muted']};--line:{t['rule']};"
            f"--panel:rgba(255,255,255,.08);--accent:{t['accent']};--card:{t['card']};--wide:\"{t['font']}\",system-ui,sans-serif}}\n"
            # inside cards: dark ink on the light card
            f"figure,.scroll,.vs>div,.fact,.short,.age,.eq,.tip,.side,.verdict-box{{--turf:{t['card']};--chalk:#1a1c1e;--dust:#585d64;--faint:#999ea5;"
            f"--line:{t['cardline']};--panel:#efe9da;color:#1a1c1e}}\n"
            f"h1,h2,h3{{font-stretch:{t['stretch']}}}")


CSS = r"""
:root{--qb:#257de0;--rb:#ec4647;--wr:#008a17;--te:#f2a600;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--turf);color:var(--chalk);font:400 17px/1.6 var(--wide);font-stretch:100%}
a{color:var(--chalk);text-decoration-color:var(--dust);text-underline-offset:3px}
a:hover{text-decoration-color:var(--chalk)}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px;border-radius:2px}
.wrap{max-width:1080px;margin:0 auto;padding:0 24px}
.read{max-width:66ch}
header.top{display:flex;flex-wrap:wrap;justify-content:space-between;gap:6px 24px;align-items:baseline;padding:22px 0 0;color:var(--dust);font-size:.92rem}
header.top a{color:var(--dust)}
h1,h2,h3{font-stretch:125%;font-weight:800;line-height:1.02;letter-spacing:-.01em;margin:0}
h1{font-size:clamp(2.3rem,6vw,4.4rem);margin:56px 0 18px;max-width:14em}
h2{font-size:clamp(1.6rem,3.4vw,2.4rem);margin:0 0 14px}
h3{font-size:1.15rem;margin:0 0 6px}
.lede{font-size:1.2rem;color:var(--dust);margin:0 0 26px;max-width:40em}
p{margin:0 0 1em}
section{padding:96px 0 0}
.muted,.note{color:var(--dust)}
.note{font-size:.92rem}
.num{font-variant-numeric:tabular-nums;font-stretch:112%;font-weight:700}
.switch{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:0 0 8px;position:sticky;top:0;z-index:5;
background:var(--turf);padding:10px 0;border-bottom:1px solid var(--line)}
.switch span{color:var(--dust);font-size:.92rem;margin-right:4px}
.switch.inline{position:static;border-bottom:0;padding:0;margin:0 0 10px}
.switch button{font:600 .92rem var(--wide);font-stretch:110%;color:var(--dust);background:transparent;border:1px solid var(--line);
border-radius:999px;padding:6px 14px;cursor:pointer;min-height:36px}
.switch button[aria-pressed=true]{color:var(--turf);background:var(--chalk);border-color:var(--chalk)}
.switch button:hover{color:var(--chalk);border-color:var(--dust)}
.switch button[aria-pressed=true]:hover{color:var(--turf)}
.settings{color:var(--dust);font-size:.92rem;margin:0}
.why{color:var(--dust);font-size:1.05rem;margin:0 0 18px}
.kicker{font:700 .8rem var(--wide);letter-spacing:.08em;text-transform:uppercase;margin:0 0 10px}
.short{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:22px 26px;margin:0 0 56px;max-width:66ch}
.short h2{font-size:1.2rem;margin:0 0 12px}
.short ul{margin:0;padding-left:1.2em}.short li{margin:0 0 .6em}.short li:last-child{margin:0}
.vs{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin:26px 0 0}
.vs>div{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px}
.vs .lbl{color:var(--dust);font-size:.92rem;margin:0 0 4px}
.vs .big{font-size:2.4rem;font-weight:800;font-stretch:118%;line-height:1.05;font-variant-numeric:tabular-nums}
.vs .big small{font-size:1rem;color:var(--dust);font-weight:600}
.vs .was{color:var(--dust);font-size:.92rem;margin:6px 0 0}
.eq{display:flex;flex-direction:column;gap:10px;margin:14px 0 0}
.eq div{display:flex;flex-wrap:wrap;align-items:center;gap:8px;color:var(--dust)}
.chip{display:inline-block;border:1px solid var(--line);background:var(--card);color:var(--chalk);font-weight:700;border-radius:999px;padding:4px 12px;font-variant-numeric:tabular-nums}
.chip.one{background:var(--chalk);color:var(--turf);border-color:var(--chalk)}
.chart{width:100%;height:auto;display:block;overflow:visible}
.chart text{fill:var(--dust);font:500 13px var(--wide)}
.chart .grid{stroke:var(--line);stroke-width:1}
.chart .lab{fill:var(--chalk);font-weight:700}
.legend{display:flex;flex-wrap:wrap;gap:6px 18px;margin:10px 0 0;font-size:.9rem;color:var(--dust)}
.legend i{display:inline-block;width:22px;height:0;border-top:3px solid var(--dust);vertical-align:middle;margin-right:6px}
.legend i.dash{border-top-style:dashed}
.legend b{display:inline-block;width:12px;height:12px;border-radius:3px;vertical-align:-1px;margin-right:6px}
.tip{position:absolute;pointer-events:none;background:var(--card);border:1px solid var(--line);box-shadow:0 4px 14px rgba(0,0,0,.08);border-radius:6px;padding:8px 10px;
font-size:.85rem;line-height:1.4;color:var(--chalk);min-width:150px;opacity:0;transition:opacity .1s;z-index:10}
.tip .k{color:var(--dust)}
figure{margin:0;position:relative;background:var(--card);border-radius:14px;padding:18px 18px 14px}
.scroll{background:var(--card);border-radius:14px;padding:6px 16px}
.picks.scroll{padding-top:0}
.ages{gap:14px}.age{background:var(--card);border-radius:12px;padding:14px 16px}
.eq{background:var(--card);border-radius:14px;padding:16px 18px;max-width:640px}
.kicker{color:var(--accent)}
.chip.one{background:#1a1c1e;color:#fff;border-color:#1a1c1e}
.picks thead th{background:var(--card)}
@media (max-width:600px){figure{padding:12px 10px 10px;border-radius:10px}.scroll{padding:4px 10px}}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:28px;margin:26px 0 0}
.fact{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px}
.fact .lbl{color:var(--dust);margin:0 0 4px;font-size:.95rem}
.fact .big{font-size:2.4rem;line-height:1.05;font-stretch:118%;font-weight:800;margin:0 0 6px;font-variant-numeric:tabular-nums}
.fact p{color:var(--dust);margin:0;font-size:.92rem}
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
table{border-collapse:collapse;width:100%;font-size:.95rem}
td,th{padding:9px 14px 9px 0;border-top:1px solid var(--line);vertical-align:top;text-align:left}
thead th{font-weight:600;color:var(--dust);font-size:.85rem;border-top:0;vertical-align:bottom}
td{color:var(--dust)}
td.n{font-variant-numeric:tabular-nums;color:var(--chalk);white-space:nowrap}
td.pk{font-weight:700;color:var(--chalk);font-stretch:112%}
.picks{max-height:560px;overflow:auto;border-bottom:1px solid var(--line)}
.picks thead th{position:sticky;top:0;background:var(--turf)}
.picks tr.r1 td{}
.picks tr.rs td{border-top:2px solid var(--dust)}
.posbar{display:flex;height:12px;width:120px;border-radius:3px;overflow:hidden;background:var(--panel);margin-top:5px}
.posbar span{display:block;height:100%;border-right:2px solid var(--turf)}
.posbar span:last-child{border-right:0}
.who{font-size:.85rem}
.ages{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:22px;margin:24px 0 0}
.age h3{display:flex;align-items:center;gap:8px}
.age h3 b{display:inline-block;width:12px;height:12px;border-radius:3px}
.age dl{display:grid;grid-template-columns:auto 1fr;gap:2px 12px;margin:6px 0 0;font-size:.95rem}
.age dt{color:var(--dust)}.age dd{margin:0;font-variant-numeric:tabular-nums;font-weight:700}
.grid4 td,.grid4 th{text-align:right}.grid4 td:first-child{white-space:nowrap}.grid4 th:first-child,.grid4 td:first-child{text-align:left}
.verdict{display:inline-block;font-weight:700;color:var(--chalk);margin-right:6px}
table.tried th{font-weight:700;width:32%;color:var(--chalk)}
footer{margin:110px 0 48px;padding-top:18px;border-top:1px solid var(--line);color:var(--dust);font-size:.92rem}
@media (max-width:600px){body{font-size:16px}.wrap{padding:0 16px}h1{margin-top:40px}section{padding-top:72px}
td,th{padding-right:10px}.posbar{width:80px}.hide-s{display:none}
.switch:not(.inline){gap:5px;flex-wrap:nowrap}.switch:not(.inline) span{font-size:.82rem;margin-right:0;white-space:nowrap}.switch:not(.inline) button{padding:6px 10px;font-size:.85rem;white-space:nowrap}}
"""

JS = r"""
const DATA = __DATA__;
const FACTS = __FACTS__;
const POS = ['QB','RB','WR','TE'];
const COL = {QB:'var(--qb)', RB:'var(--rb)', WR:'var(--wr)', TE:'var(--te)'};
const NAME = {QB:'quarterback', RB:'running back', WR:'receiver', TE:'tight end'};
let teams = DATA.default;
function el(tag, attrs, parent){
  const e=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const k in attrs) e.setAttribute(k, attrs[k]); if(parent) parent.appendChild(e); return e;
}
function size(svg, hDesk){
  const W=Math.max(300, Math.round(svg.parentNode.clientWidth||720));
  const H=W<560?Math.round(W*0.82):hDesk; svg.setAttribute('viewBox',`0 0 ${W} ${H}`); return [W,H];
}
function tip(fig, html, x, y){
  const t=fig.querySelector('.tip'); t.innerHTML=html; t.style.opacity=1;
  const fw=fig.clientWidth, tw=t.offsetWidth;
  t.style.left=Math.min(Math.max(0,x+14), fw-tw)+'px'; t.style.top=Math.max(0,y-10)+'px';
}
function hideTip(fig){ fig.querySelector('.tip').style.opacity=0; }

/* 1. pick value chart: this project's values vs the standard chart, 1.01 = 100 */
function drawPicks(){
  const t=DATA.teams[teams], svg=document.getElementById('pickchart'); svg.innerHTML='';
  const [W,H]=size(svg,360), L=46,R=W<560?40:112,T=12,B=40, n=t.labels.length;
  const x=k=>L+(W-L-R)*k/(n-1), y=v=>T+(H-T-B)*(1-v/100);
  for(const v of [0,25,50,75,100]){ el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:'grid'},svg);
    el('text',{x:L-8,y:y(v)+4,'text-anchor':'end'},svg).textContent=v+'%'; }
  for(let r=0;r<4;r++){ const k=r*teams; el('text',{x:x(k),y:H-B+20,'text-anchor':'start'},svg).textContent=`Round ${r+1}`;
    if(r) el('line',{x1:x(k),x2:x(k),y1:T,y2:H-B,class:'grid','stroke-dasharray':'2 4'},svg); }
  const path=a=>a.map((v,i)=>(i?'L':'M')+x(i).toFixed(1)+','+y(v).toFixed(1)).join('');
  el('path',{d:path(t.std_sf),fill:'none',stroke:'var(--faint)','stroke-width':2,'stroke-dasharray':'6 5'},svg);
  el('path',{d:path(t.ktc),fill:'none',stroke:'var(--rb)','stroke-width':2.5},svg);
  el('path',{d:path(t[mode]),fill:'none',stroke:'var(--chalk)','stroke-width':2.5},svg);
  if(W>=560){
    {const a=y(t[mode][n-1])+4, b=y(t.ktc[n-1])+4; const [ya,yb]=Math.abs(a-b)<15?(a<b?[a,a+15]:[b+15,b]):[a,b];
    el('text',{x:W-R+8,y:ya,class:'lab'},svg).textContent='Actual results'; window._kty=yb;}
    el('text',{x:W-R+8,y:y(t.std_sf[n-1])+18},svg).textContent='DynastyProcess';
    el('text',{x:W-R+8,y:window._kty,class:'lab'},svg).textContent='KeepTradeCut';
  }
  const dot=el('circle',{r:5,fill:'var(--chalk)',stroke:'var(--turf)','stroke-width':2,opacity:0},svg);
  const fig=svg.parentNode;
  const move=ev=>{
    const b=svg.getBoundingClientRect(), px=(ev.touches?ev.touches[0].clientX:ev.clientX)-b.left;
    const k=Math.max(0,Math.min(n-1,Math.round((px*W/b.width-L)/(W-L-R)*(n-1))));
    dot.setAttribute('cx',x(k)); dot.setAttribute('cy',y(t[mode][k])); dot.setAttribute('opacity',1);
    tip(fig, `<b>Pick ${t.labels[k]}</b><br><span class="k">Actual results${MODES[mode][1]}:</span> ${t[mode][k].toFixed(0)}% of a 1.01<br>
      <span class="k">KeepTradeCut:</span> ${t.ktc[k].toFixed(0)}%<br><span class="k">DynastyProcess:</span> ${t.std_sf[k].toFixed(1)}%<br>
      <span class="k">Points a season, years 1-3:</span> ${t.pts3[k].toFixed(0)}`, x(k)*b.width/W, y(t[mode][k])*b.height/H);
  };
  svg.onmousemove=move; svg.ontouchstart=move; svg.ontouchmove=move;
  svg.onmouseleave=()=>{hideTip(fig); dot.setAttribute('opacity',0);};
}

/* pick table */
function posbar(t,k){
  const w=document.createElement('div'); w.className='posbar';
  for(const p of POS){ const v=t.share[p][k]; if(v<=0) continue;
    const s=document.createElement('span'); s.style.width=(100*v)+'%'; s.style.background=COL[p];
    s.title=`${p} ${Math.round(100*v)}%`; w.appendChild(s); }
  return w;
}
function topPos(t,k){
  const s=POS.map(p=>[p,t.share[p][k]]).sort((a,b)=>b[1]-a[1]);
  return s.filter(a=>a[1]>=0.2).map(a=>`${a[0]} ${Math.round(100*a[1])}%`).join(', ');
}
function drawTable(){
  const t=DATA.teams[teams], body=document.querySelector('#picktable tbody'); body.innerHTML='';
  t.labels.forEach((lab,k)=>{
    const ex=t.examples[k+1]||[];
    const best=ex[0], worst=ex[ex.length-1];
    const tr=document.createElement('tr'); if(k && k%teams===0) tr.className='rs';
    tr.innerHTML=`<td class="pk">${lab}</td><td class="n">${t.index[k].toFixed(0)}</td>
      <td class="n">${t.pts3[k].toFixed(0)}</td><td class="n">${Math.round(100*t.hit[k])}%</td>
      <td><span class="who">${topPos(t,k)}</span></td>
      <td class="who hide-s">${best?`${best.name} (${best.year})`:''}${worst&&worst!==best?` · ${worst.name} (${worst.year})`:''}</td>`;
    tr.children[4].appendChild(posbar(t,k));
    body.appendChild(tr);
  });
}
function drawHits(){
  const t=DATA.teams[teams], body=document.querySelector('#hits tbody'); body.innerHTML='';
  for(let r=1;r<=4;r++){
    const tr=document.createElement('tr'); tr.innerHTML=`<td>Round ${r}</td>`;
    for(const p of POS){ const h=t.hits_pos.find(o=>o.round===r&&o.position===p);
      tr.innerHTML+= h&&h.size>=5 ? `<td class="n">${Math.round(100*h.mean)}% <span class="muted">(${h.size})</span></td>` : `<td class="muted">${h?h.size+' picks':'none'}</td>`; }
    body.appendChild(tr);
  }
}

/* contender / rebuilder view of the pick values */
let mode='index';
const MODES={index:['Whole career',''],index_now:['Contender',' (next 2 seasons)'],index_later:['Rebuilder',' (year 3 on)']};
function drawMode(){
  const t=DATA.teams[teams], v=t[mode], n=teams, L=t.labels;
  const at={first:0,last1:n-1,first2:n,first3:2*n,first4:3*n};
  document.querySelectorAll('[data-m]').forEach(e=>{e.textContent=Math.round(v[at[e.dataset.m]]);});
  document.querySelectorAll('[data-k]').forEach(e=>{e.textContent=Math.round(t.ktc[at[e.dataset.k]]);});
  const near=x=>L[v.reduce((b,y,i)=>Math.abs(y-x)<Math.abs(v[b]-x)?i:b,0)];
  const eq=document.querySelectorAll('.eq .chip.one');
  [2*v[n], v[n]+v[2*n], 2*v[2*n], 3*v[3*n]].forEach((x,i)=>{eq[i].textContent= x>=100*1.04?'more than a '+L[0]:near(x);});
  document.querySelectorAll('.modetip').forEach(e=>e.hidden=e.dataset.mode!==mode);
  document.querySelectorAll('#mode button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
}
document.querySelectorAll('#mode button').forEach(b=>b.addEventListener('click',()=>{mode=b.dataset.mode; drawPicks(); drawMode();}));

/* 1b. the same picks as positional finishes */
const ord=k=>k+(k%100>=11&&k%100<=13?'th':{1:'st',2:'nd',3:'rd'}[k%10]||'th');
function drawFinishes(){
  const t=DATA.teams[teams], f=t.finishes.per_pick, n=teams, body=document.querySelector('#finish tbody'); body.innerHTML='';
  const pc=v=>Math.round(100*v)+'%';
  for(const k of [0,2,4,n-1,n,n+4,2*n,3*n]){
    const tr=document.createElement('tr');
    const b=f.best_median[k];
    tr.innerHTML=`<td class="pk">${t.labels[k]}</td><td class="n">${t.index[k].toFixed(0)}%</td><td class="n">${pc(f.start_rookie[k])}</td><td class="n">${pc(f.start_3[k])}</td><td class="n">${pc(f.top12[k])}</td><td class="n">${pc(f.top5[k])}</td><td class="n">${b>60?'outside top 60':ord(Math.round(b))}</td><td class="n">${f.start_seasons[k].toFixed(1)}</td>`;
    body.appendChild(tr);
  }
  const pb=document.querySelector('#develop tbody'); pb.innerHTML='';
  const fr=r=>r>60?'60+':Math.round(r);
  for(const r of [1,2]) for(const p of POS){
    const o=t.finishes.by_pos.find(x=>x.round===r&&x.position===p); if(!o||o.n<5) continue;
    const tr=document.createElement('tr');
    tr.innerHTML=`<td>Round ${r} ${p} <span class="muted">(${o.n})</span></td><td class="n">${p}${fr(o.rookie)}</td><td class="n">${p}${fr(o.best3)}</td><td class="n">${p}${fr(o.best)}</td><td class="n">${pc(o.top5)}</td>`;
    pb.appendChild(tr);
  }
}

/* 2. age curves (same for every league size) */
function drawAges(){
  const svg=document.getElementById('agechart'); svg.innerHTML='';
  const [W,H]=size(svg,340), L=44,R=40,T=14,B=40, A0=21, A1=36;
  const x=a=>L+(W-L-R)*(a-A0)/(A1-A0), y=v=>T+(H-T-B)*(1-(v-0.2)/0.85);
  for(const v of [0.2,0.4,0.6,0.8,1.0]){ el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:'grid'},svg);
    el('text',{x:L-8,y:y(v)+4,'text-anchor':'end'},svg).textContent=Math.round(v*100)+'%'; }
  for(let a=22;a<=34;a+=2) el('text',{x:x(a),y:H-B+20,'text-anchor':'middle'},svg).textContent=a;
  el('text',{x:(L+W-R)/2,y:H-4,'text-anchor':'middle'},svg).textContent='Age';
  const pts={}, labs=[];
  for(const p of POS){
    const c=DATA.ages[p]; const keep=c.age.map((a,i)=>[a,c.level[i],c.n[i]]).filter(o=>o[0]>=A0&&o[0]<=A1&&o[2]>=15);
    pts[p]=keep;
    el('path',{d:keep.map((o,i)=>(i?'L':'M')+x(o[0]).toFixed(1)+','+y(o[1]).toFixed(1)).join(''),fill:'none',stroke:COL[p],'stroke-width':2.5},svg);
    const last=keep[keep.length-1];
    labs.push([p,x(last[0])+6,y(last[1])+4]);
  }
  labs.sort((a,b)=>a[2]-b[2]); for(let i=1;i<labs.length;i++) if(labs[i][2]-labs[i-1][2]<14) labs[i][2]=labs[i-1][2]+14;
  for(const [p,lx,ly] of labs) el('text',{x:lx,y:ly,class:'lab'},svg).textContent=p;
  const fig=svg.parentNode, cross=el('line',{y1:T,y2:H-B,stroke:'var(--dust)','stroke-width':1,opacity:0},svg);
  const move=ev=>{
    const b=svg.getBoundingClientRect(), px=(ev.touches?ev.touches[0].clientX:ev.clientX)-b.left;
    const a=Math.max(A0,Math.min(A1,Math.round(A0+(px*W/b.width-L)/(W-L-R)*(A1-A0))));
    cross.setAttribute('x1',x(a)); cross.setAttribute('x2',x(a)); cross.setAttribute('opacity',0.6);
    const rows=POS.map(p=>{const o=pts[p].find(q=>q[0]===a); return o?`<span style="color:${COL[p]}">■</span> ${p}: ${Math.round(100*o[1])}% of peak`:''}).filter(Boolean).join('<br>');
    tip(fig, `<b>Age ${a}</b><br>${rows||'too few players'}`, x(a)*b.width/W, 20);
  };
  svg.onmousemove=move; svg.ontouchstart=move; svg.ontouchmove=move;
  svg.onmouseleave=()=>{hideTip(fig); cross.setAttribute('opacity',0);};
}

/* 2b. player value by age, elite / starter / fringe (same for every league size: 10 teams) */
let ppos='WR';
const TIER=[['elite','Elite',''],['starter','Average starter','7 5'],['fringe','Fringe','2 4']];
function drawPlayers(){
  const c=DATA.players.curves[ppos], svg=document.getElementById('playerchart'); svg.innerHTML='';
  const [W,H]=size(svg,340), L=44,R=118,T=14,B=40, A0=22, A1=c.age[c.age.length-1];
  const all=TIER.flatMap(([k])=>c.value[k]); const mx=Math.ceil(Math.max(...all)/100)*100;
  const x=a=>L+(W-L-R)*(a-A0)/(A1-A0), y=v=>T+(H-T-B)*(1-v/mx);
  for(let v=0;v<=mx;v+=100){ el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:'grid'},svg);
    el('text',{x:L-8,y:y(v)+4,'text-anchor':'end'},svg).textContent=v; }
  for(let a=22;a<=A1;a+=2) el('text',{x:x(a),y:H-B+20,'text-anchor':'middle'},svg).textContent=a;
  el('text',{x:(L+W-R)/2,y:H-4,'text-anchor':'middle'},svg).textContent='Age';
  const labs=[];
  for(const [k,name,dash] of TIER){
    const v=c.value[k];
    el('path',{d:c.age.map((a,i)=>(i?'L':'M')+x(a).toFixed(1)+','+y(v[i]).toFixed(1)).join(''),fill:'none',stroke:COL[ppos],'stroke-width':2.5,'stroke-dasharray':dash},svg);
    labs.push([name,x(c.age[c.age.length-1])+6,y(v[v.length-1])+4]);
  }
  labs.sort((a,b)=>a[2]-b[2]); for(let i=1;i<labs.length;i++) if(labs[i][2]-labs[i-1][2]<14) labs[i][2]=labs[i-1][2]+14;
  for(const [n,lx,ly] of labs) el('text',{x:lx,y:ly,class:'lab'},svg).textContent=n;
  const fig=svg.parentNode, cross=el('line',{y1:T,y2:H-B,stroke:'var(--dust)','stroke-width':1,opacity:0},svg);
  const move=ev=>{
    const b=svg.getBoundingClientRect(), px=(ev.touches?ev.touches[0].clientX:ev.clientX)-b.left;
    const a=Math.max(c.age[0],Math.min(c.age[c.age.length-1],Math.round(A0+(px*W/b.width-L)/(W-L-R)*(A1-A0))));
    const i=c.age.indexOf(a);
    cross.setAttribute('x1',x(a)); cross.setAttribute('x2',x(a)); cross.setAttribute('opacity',0.6);
    tip(fig, `<b>${ppos}, age ${a}</b><br>`+TIER.map(([k,n])=>`<span class="k">${n}:</span> ${Math.round(c.value[k][i])}`).join('<br>'), x(a)*b.width/W, 20);
  };
  svg.onmousemove=move; svg.ontouchstart=move; svg.ontouchmove=move;
  svg.onmouseleave=()=>{hideTip(fig); cross.setAttribute('opacity',0);};
  document.querySelectorAll('#ppos button').forEach(b=>b.setAttribute('aria-pressed', b.dataset.p===ppos));
}
document.querySelectorAll('#ppos button').forEach(b=>b.addEventListener('click',()=>{ppos=b.dataset.p; drawPlayers();}));

/* 3. QB share of all value, four leagues */
function drawQB(){
  const q=DATA.teams[teams].qb, svg=document.getElementById('qbchart'); svg.innerHTML='';
  const rows=[['Normal: 1 QB, 4-pt TDs','standard'],['1 QB, 6-pt TDs','1qb_6pt'],['Superflex, 4-pt TDs','sf_4pt'],['Superflex, 6-pt TDs (this page)','yours']];
  const W=Math.max(300, Math.round(svg.parentNode.clientWidth||720)), narrow=W<560;
  const L=narrow?0:250, rowh=narrow?56:44, H=rows.length*rowh+6; svg.setAttribute('viewBox',`0 0 ${W} ${H}`);
  const xs=v=>L+(W-L-60)*v/0.4;
  rows.forEach(([lab,k],i)=>{
    const v=q[k].qb_share_of_value, yy=i*rowh+(narrow?20:6);
    el('text',{x:0,y:narrow?yy-6:yy+18,class:k==='yours'?'lab':''},svg).textContent=lab;
    el('rect',{x:L,y:yy+2,width:Math.max(4,xs(v)-L),height:22,rx:4,fill:k==='yours'?'var(--qb)':'var(--faint)'},svg);
    el('text',{x:xs(v)+8,y:yy+19,class:'lab'},svg).textContent=Math.round(100*v)+'%';
  });
}

/* 4. the test: value by round, predicted vs what 2020-2023 returned */
function drawTest(){
  const t=DATA.teams[teams].test, svg=document.getElementById('testchart'); svg.innerHTML='';
  const [W,H]=size(svg,320), L=44,R=10,T=12,B=40;
  const rd=a=>[0,1,2,3].map(r=>a.slice(r*teams,(r+1)*teams).reduce((s,v)=>s+v,0)/teams);
  const series=[['What the 2020-2023 picks returned',rd(t.real_adp),'var(--chalk)'],['This project\'s values',rd(t.charts.model),'var(--qb)'],['KeepTradeCut',rd(t.charts.ktc),'var(--rb)'],['DynastyProcess',rd(t.charts.standard_sf),'var(--faint)']];
  const mx=Math.ceil(Math.max(...series.flatMap(s=>s[1]))/50)*50;
  const y=v=>T+(H-T-B)*(1-v/mx), gw=(W-L-R)/4, bw=Math.min(30,(gw-18)/4);
  for(let v=0;v<=mx;v+=50){ el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:'grid'},svg);
    el('text',{x:L-8,y:y(v)+4,'text-anchor':'end'},svg).textContent=v; }
  const fig=svg.parentNode;
  for(let r=0;r<4;r++){
    const gx=L+gw*r+(gw-4*bw-6)/2;
    el('text',{x:L+gw*r+gw/2,y:H-B+20,'text-anchor':'middle'},svg).textContent=`Round ${r+1}`;
    series.forEach((s,i)=>{
      const v=s[1][r], bx=gx+i*(bw+2);
      const rect=el('rect',{x:bx,y:y(v),width:bw,height:Math.max(1,y(0)-y(v)),rx:3,fill:s[2]},svg);
      const hit=el('rect',{x:bx-1,y:T,width:bw+2,height:H-B-T,fill:'transparent'},svg);
      const show=()=>{const b=svg.getBoundingClientRect(); tip(fig,`<b>Round ${r+1}</b><br><span class="k">${s[0]}:</span> ${v.toFixed(0)} points above replacement per pick, years 1-3`, (bx+bw)*b.width/W, y(v)*b.height/H);};
      hit.addEventListener('mouseenter',show); hit.addEventListener('touchstart',show,{passive:true});
      hit.addEventListener('mouseleave',()=>hideTip(fig));
    });
  }
}

function fill(){
  const f=FACTS[teams];
  document.querySelectorAll('[data-f]').forEach(e=>{ e.textContent=f[e.dataset.f]; });
}
function render(){ fill(); drawPicks(); drawMode(); drawFinishes(); drawTable(); drawHits(); drawAges(); drawPlayers(); drawQB(); drawTest(); drawTrade(); }
document.querySelectorAll('.switch:not(.inline) button').forEach(b=>b.addEventListener('click',()=>{
  teams=+b.dataset.t; document.querySelectorAll('.switch:not(.inline) button').forEach(x=>x.setAttribute('aria-pressed', x===b)); render();
}));
__TRADE_JS__
const want=+new URLSearchParams(location.search).get('teams');
if(DATA.teams[want]){ teams=want; document.querySelectorAll('.switch:not(.inline) button').forEach(x=>x.setAttribute('aria-pressed', +x.dataset.t===want)); }
render();
let rt; window.addEventListener('resize',()=>{clearTimeout(rt); rt=setTimeout(render,150);});
"""


def F(k: str) -> str:
    return f'<span class="num" data-f="{k}"></span>'


def build(theme: str = None) -> str:
    th = THEMES[theme or THEME]
    page = json.loads((OUT / "page_data.json").read_text())
    summ = json.loads((OUT / "summary.json").read_text())
    fx = {int(t): facts(v, int(t)) for t, v in page["teams"].items()}
    ag = page["age_summary"]
    agt = summ["ages"]["train_only"]
    cnt = summ["counts"]
    d = fx[page["default"]]
    pl = page["players"]
    pc, pt = pl["curves"], pl["test"]
    pct = lambda r: round(abs(r - 1) * 100)
    roster = trade.players()

    def age_card(p, name):
        a = ag[p]
        sell = f"{a['sell_by']}" if a["sell_by"] else "no clear point"
        return (f'<div class="age"><h3><b style="background:var(--{p.lower()})"></b>{name}</h3><dl>'
                f'<dt>Best years</dt><dd>{a["prime"][0]} to {a["prime"][1]}</dd>'
                f'<dt>Drops 5%+ a year from</dt><dd>{a["decline"]}</dd>'
                f'<dt>Sell by</dt><dd>{sell}</dd></dl></div>')

    tried = [
        ("Pick values built from actual results", "Worked",
         f"Off by {F('mae_ours')} points above replacement (over three seasons) per pick, on average, against what the 2020-2023 picks returned, against "
         f"{F('mae_ktc')} for KeepTradeCut's superflex values and {F('mae_std')} for DynastyProcess's superflex chart."),
        ("The market's shape (KeepTradeCut)", "Too flat",
         f"KeepTradeCut makes a first worth about {F('fs_ktc')} seconds. In the test the first round returned "
         f"{F('fs_real')} times as much as the second. It overprices late picks and underprices early firsts."),
        ("DynastyProcess's shape", "Too steep",
         f"It makes a first worth about {F('fs_std')} seconds. Mid and late picks are worth much more than that."),
        ("Early firsts", "Were too low",
         f"The 2020-2023 first-rounders did {F('r1_gap')}% better than this project's values expected. "
         "Rookie receivers now score sooner than they did in the 2010s, and real drafters pick better than the "
         "rebuilt draft order. The values now include the 2022 and 2023 drafts, which moves more value to the top few "
         "picks. They may still be a little low."),
        ("Ranking rookies from NFL draft pick, position and age", "A little worse than real drafters",
         f"Players taken by real rookie drafts scored {F('taken_adp')} points above replacement per pick over three "
         f"years, against {F('taken_board')} for the model's own board. Drafters know things the NFL pick doesn't: "
         "landing spot, college production, the depth chart."),
        ("Adding position and age to the pick number", "Didn't help",
         f"For single players, the pick slot alone ranked outcomes better (agreement {F('corr_chart')} out of 1) "
         f"than a guess from position, NFL pick and age ({F('corr_model')}). The pick already carries that information."),
        ("Age curves", "Held up",
         "Fitted on seasons up to 2019 they give almost the same peak and sell-by ages as with every season to 2025, "
         "so they aren't a quirk of one era."),
        ("Valuing current players on similar players' history", "Worked, with gaps",
         f"Ranked the next six seasons better than current scoring alone ({pt['agree']:.2f} against "
         f"{pt['agree_baseline']:.2f}). It still undersells the very best and the youngest players, and oversells fringe ones."),
        ("An extra age penalty for old quarterbacks", "Not needed",
         f"Quarterbacks 33 and over in 2016-2019 scored {round(100 * pt['ratio_old_qb'])}% of what the history said."),
        ("Rookie age as a tiebreaker", "Barely matters",
         "Tuned on 2010-2019, a rookie's age only helped rank players at 10 teams, and only slightly. At 12 and 14 teams "
         "the board ignores it."),
    ]
    tried_rows = "".join(f'<tr><th scope="row">{a}</th><td><span class="verdict">{b}.</span>{c}</td></tr>'
                         for a, b, c in tried)

    body = f"""
<div class="wrap">
<header class="top"><span><a href="https://hughod.com/">Hugh O'Donnell</a></span><span><a href="{REPO}">Code and full write-up on GitHub</a></span></header>
<h1>Superflex dynasty trades and rookie picks</h1>
<p class="lede">Check a trade with the calculator, then see what each rookie pick has actually been worth, based on what the
players taken there went on to score.</p>
<div class="switch" role="group" aria-label="League size"><span>League size</span>
{''.join(f'<button type="button" data-t="{t}" aria-pressed="{str(t == page["default"]).lower()}">{t} teams</button>' for t in sorted(fx))}
</div>

{trade.html(bool(roster))}

<section id="picks">
<div class="short"><h2>The short version on picks, QBs and ages</h2><ul>
<li><b>A 2.01 is worth <span data-f="v201"></span>% of a 1.01.</b> A 3.01 is worth <span data-f="v301"></span>%. That's from what players taken there scored.</li>
<li><b>KeepTradeCut is too flat.</b> It overprices late picks and underprices early firsts.</li>
<li><b>Quarterbacks hold <span data-f="share_yours"></span>% of all the value</b> in superflex, against <span data-f="share_std"></span>% in one-QB leagues.</li>
<li><b>Running backs fade by {pc['RB']['half']['fringe']} to {pc['RB']['half']['elite']}</b>, even elite ones. Elite receivers last until about {pc['WR']['half']['elite']}.</li>
<li><b>Tested on newer drafts:</b> these pick values were off by <span data-f="mae_ours"></span> points a pick, against <span data-f="mae_ktc"></span> for KeepTradeCut.</li>
</ul></div>
<div class="read">
<p class="kicker">2 · Pick values</p>
<h2>What each rookie pick is worth</h2>
<p class="why">A trade chart gives every pick a number so you can compare them. Here every pick's value is shown as a
percentage of the 1.01, the best pick in the draft. So a pick at 50% is worth half a 1.01, and two of them make one. The dark line is what the players taken at each pick went on to score. The red line is KeepTradeCut's superflex, TE-premium market value for 2027 picks, and the dashed grey line is
DynastyProcess's superflex chart.</p>
<p class="note">KeepTradeCut prices picks as early, mid or late in each round, so its line is filled in between those. Its values
are from 30 November 2026; DynastyProcess's are from 27 November 2026. Hover or tap for any pick.</p>
</div>
<div class="switch inline" id="mode" role="group" aria-label="Whose point of view" style="margin-top:18px"><span>View as</span>
<button type="button" data-mode="index" aria-pressed="true">Whole career</button>
<button type="button" data-mode="index_now" aria-pressed="false">Contender</button>
<button type="button" data-mode="index_later" aria-pressed="false">Rebuilder</button></div>
<div class="read">
<p class="modetip note" data-mode="index">Every season of the player's career counts, later ones a bit less. This is the default.</p>
<p class="modetip note" data-mode="index_now" hidden><b>Contender:</b> only the rookie's first two seasons count, since that's
the window you're trying to win in. Rookies rarely help straight away outside the top few picks, so mid and late picks are
worth more to you as trade chips for proven players than as picks. (The KeepTradeCut and DynastyProcess lines don't change: they're one price for the whole career.)</p>
<p class="modetip note" data-mode="index_later" hidden><b>Rebuilder:</b> only year 3 onward counts, when most rookies have
grown into their roles. Value falls off more gently, so a pile of second and third-rounders is worth more to you than one late first. (The KeepTradeCut and DynastyProcess lines don't change.)</p>
</div>
<figure><svg id="pickchart" class="chart" viewBox="0 0 720 360" role="img" aria-label="Rookie pick value by pick: actual results, KeepTradeCut and DynastyProcess"></svg><div class="tip"></div>
<div class="legend"><span><i style="border-color:var(--chalk)"></i>Actual results</span><span><i style="border-color:var(--rb)"></i>KeepTradeCut (market)</span><span><i class="dash" style="border-color:var(--faint)"></i>DynastyProcess chart</span></div></figure>
<h3 style="margin:34px 0 0">Each pick as a percentage of the 1.01 <span class="muted" style="font-weight:500">(changes with the view above)</span></h3>
<div class="vs">
<div><p class="lbl">The <span data-f="last1_label"></span> is worth</p><div class="big"><span data-m="last1"></span>%<small> of a 1.01</small></div><p class="was">KeepTradeCut <span data-k="last1"></span>% · DynastyProcess <span data-f="s110"></span>%</p></div>
<div><p class="lbl">The 2.01 is worth</p><div class="big"><span data-m="first2"></span>%<small> of a 1.01</small></div><p class="was">KeepTradeCut <span data-k="first2"></span>% · DynastyProcess <span data-f="s201"></span>%</p></div>
<div><p class="lbl">The 3.01 is worth</p><div class="big"><span data-m="first3"></span>%<small> of a 1.01</small></div><p class="was">KeepTradeCut <span data-k="first3"></span>% · DynastyProcess <span data-f="s301"></span>%</p></div>
<div><p class="lbl">The 4.01 is worth</p><div class="big"><span data-m="first4"></span>%<small> of a 1.01</small></div><p class="was">KeepTradeCut <span data-k="first4"></span>% · DynastyProcess <span data-f="s401"></span>%</p></div>
</div>
<h3 style="margin:38px 0 0">The same values as trades</h3>
<p class="note" style="margin:4px 0 0">Each line is roughly an even swap on actual results. DynastyProcess's chart would call every one a big overpay for the single pick; KeepTradeCut would mostly call them an overpay the other way.</p>
<div class="eq">
<div><span class="chip">2.01</span>+<span class="chip">2.01</span>≈<span class="chip one"></span></div>
<div><span class="chip">2.01</span>+<span class="chip">3.01</span>≈<span class="chip one"></span></div>
<div><span class="chip">3.01</span>+<span class="chip">3.01</span>≈<span class="chip one"></span></div>
<div><span class="chip">4.01</span>+<span class="chip">4.01</span>+<span class="chip">4.01</span>≈<span class="chip one"></span></div>
</div>
<div class="read" style="margin-top:30px">
<p><b>Where the numbers come from.</b> Players taken at 1.01 averaged {F('pts101')} fantasy points a season in their first
three years, and {F('hit101')}% had at least one season good enough to start every week in a <span data-f="teams"></span>-team
league. At 2.01 it was {F('pts201')} points and {F('hit201')}%, and at 4.01 {F('pts401')} points and {F('hit401')}%. Value
counts each player's whole career, with later seasons counting a bit less.</p>
</div>
<h3 style="margin:46px 0 4px">The same picks as positional finishes</h3>
<div class="read"><p class="note">Points can feel abstract, so here is the same thing as where the players finished at their position
each season (QB1, RB8, WR24 and so on). A <b>starter finish</b> means top 12 for quarterbacks and tight ends, top 24 for running
backs and receivers. Players who never played count as unranked. This table uses the 2010-2021 drafts, so every player has had at least five seasons.</p></div>
<div class="scroll"><table id="finish" class="grid4"><thead><tr><th>Pick</th><th>% of a 1.01</th><th>Starter finish as a rookie</th><th>Starter finish in years 1-3</th><th>Ever top 12 at his position</th><th>Ever top 5</th><th>Typical best finish at his position</th><th>Starter seasons, first 10 years</th></tr></thead><tbody></tbody></table></div>
<div class="read" style="margin-top:18px"><p>This tells much the same story as the points values. The biggest drop is inside the first round, and it's gentle after that.
Neighbouring picks can swap places, because each one rests on only 12 drafts.</p></div>
<h3 style="margin:40px 0 4px">How each position develops</h3>
<p class="note">Typical (median) finish at the position for first and second-round picks: as a rookie, best season in years 1 to 3,
and best season ever. Number of players in brackets.</p>
<div class="scroll"><table id="develop" class="grid4" style="max-width:720px"><thead><tr><th></th><th>Rookie year</th><th>Best in years 1-3</th><th>Best ever</th><th>Ever top 5</th></tr></thead><tbody></tbody></table></div>
<h3 style="margin:44px 0 6px">Every pick</h3>
<p class="note">Points a season: average fantasy points per season in years 1 to 3 (all players, busts included).
Starter season: chance of at least one season above replacement in years 1 to 3. Position bars show who usually goes there.
The last column shows the best and worst player taken at that pick in 2010-2023 (rebuilt drafts to 2019, real rookie drafts from 2020; see the note at the end).</p>
<div class="picks scroll"><table id="picktable"><thead><tr><th>Pick</th><th>% of a 1.01</th><th>Points a season</th><th>Starter season</th><th>Usually</th><th class="hide-s">Best and worst taken here</th></tr></thead><tbody></tbody></table></div>
<h3 style="margin:44px 0 6px">Hit rate by round and position</h3>
<p class="note">Share of picks with at least one starter-level season in years 1 to 3, 2010-2023 drafts. Number of picks in brackets.</p>
<div class="scroll"><table id="hits" class="grid4" style="max-width:640px"><thead><tr><th></th><th>QB</th><th>RB</th><th>WR</th><th>TE</th></tr></thead><tbody></tbody></table></div>
</section>
<section id="ages">
<div class="read">
<p class="kicker">3 · Age</p>
<h2>When positions peak, and when to sell</h2>
<p class="why">Dynasty value is future value, so the age a player starts to fade decides when you should sell him.</p>
<p>Each line shows how a player's scoring changes with age, compared with his own best. It's built from every
QB, RB, WR and TE season from 2010 to 2025. Players who drop out of the league count too. If only the
players who lasted were counted, old players would look better than they are.</p>
</div>
<figure><svg id="agechart" class="chart" viewBox="0 0 720 340" role="img" aria-label="Scoring by age as a share of peak, by position"></svg><div class="tip"></div>
<div class="legend">{''.join(f'<span><i style="border-color:var(--{p.lower()})"></i>{p}</span>' for p in ("QB", "RB", "WR", "TE"))}</div></figure>
<div class="ages">{age_card("QB", "Quarterbacks")}{age_card("RB", "Running backs")}{age_card("WR", "Receivers")}{age_card("TE", "Tight ends")}</div>
<div class="read" style="margin-top:26px">
<p><b>Sell by</b> is the first age where keeping a fantasy-relevant player two more seasons is expected to cost more than a
fifth of his scoring, with the chance he falls out of the league included. Running backs reach it at {ag['RB']['sell_by']},
receivers at {ag['WR']['sell_by']}, tight ends at {ag['TE']['sell_by']}. Quarterbacks lose a few percent a year through their early
thirties and don't hit it until {ag['QB']['sell_by']}. Fitted only on seasons up to 2019, the sell-by ages come out as
{agt['RB']['sell_by']}, {agt['WR']['sell_by']}, {agt['TE']['sell_by']} and {agt['QB']['sell_by']}, so the pattern isn't new.</p>
<p>This feeds into the pick values. Each player's value counts his first five seasons as played, then projects seasons
six to ten from his age and these curves. For first and second-rounders, that later stretch is {F('tail_rb')}% of a
running back's value, {F('tail_qb')}% of a quarterback's, {F('tail_wr')}% of a receiver's and {F('tail_te')}% of a tight end's.
Tight ends start slowly and last, while running backs give most of what they'll give early. Later seasons
count for less (each year out is worth 85% of the one before), because a lot changes in five years.</p>
</div>
</section>

<section id="players">
<div class="read">
<p class="kicker">4 · Current players</p>
<h2>Stars age differently</h2>
<p class="why">The curves above are for a typical player. An elite one doesn't always follow them, and that changes who to hold.</p>
<p>The age curves above follow the typical player. A player already in the league is valued here on what similar
players went on to score. "Similar" means the same position, close in age, close in how much he's scoring above a free
pickup (this season, plus half of last season), and a similar NFL draft slot. Comparing on scoring level is what lets
an elite receiver age differently from an average one. Injuries, benchings and retirements are already in that history,
so there's no separate age penalty on top.</p>
<p>The chart shows a player's value over his next six seasons (points above replacement, later seasons counting less), at
each age, for three kinds of player: one scoring like the 2nd or 3rd-best at his position in recent seasons (elite), one
like a middle-of-the-pack starter, and one like the last few starters (fringe). It uses the default 10 teams.</p>
</div>
<div class="switch inline" id="ppos" role="group" aria-label="Position">{''.join(f'<button type="button" data-p="{p}" aria-pressed="false">{p}</button>' for p in ("QB", "RB", "WR", "TE"))}</div>
<figure><svg id="playerchart" class="chart" viewBox="0 0 720 340" role="img" aria-label="Value over the next six seasons by age, for elite, average and fringe players at one position"></svg><div class="tip"></div>
<div class="legend"><span><i style="border-color:var(--chalk)"></i>Elite</span><span><i class="dash" style="border-color:var(--chalk)"></i>Average starter</span><span><i style="border-top-style:dotted;border-color:var(--chalk)"></i>Fringe</span></div></figure>
<div class="read" style="margin-top:22px">
<p><b>Receivers</b> are where talent changes the curve most. An elite receiver keeps at least half his value until
{pc['WR']['half']['elite']}, while an average starter is down to half by {pc['WR']['half']['starter']}.
<b>Running backs</b> don't get that: elite or not, value halves somewhere between {pc['RB']['half']['fringe']} and {pc['RB']['half']['elite']}.
The good ones just start higher. <b>Tight ends</b> are the odd ones out. The elite ones peak around
{pc['TE']['peak']['elite']} and hold most of their value into their early thirties, while an average starter
halves by {pc['TE']['half']['starter']}. Only a handful of elite tight ends exist, so this one leans on few players.
<b>Quarterbacks</b> hold their value longest, well into their thirties. Very few have started past 36, so the far end of that line
leans on a handful of names like Brady and Brees.</p>
<p><b>Did it work?</b> Fitted on seasons up to 2015 and checked on 2016-2019, against what players actually scored in the
six seasons after. It ranked players better than going on current scoring alone (agreement {pt['agree']:.2f} against
{pt['agree_baseline']:.2f}, out of 1). Among weekly starters, it scored {pt['agree_top']:.2f} against {pt['agree_top_baseline']:.2f}.
It missed in three places. The three best at each position did {pct(pt['ratio_by_band']['1-3'])}% better than it
expected, and the fringe players {pct(pt['ratio_by_band']['31+'])}% worse. Players aged 24 and under beat it by
{pct(pt['ratio_young'])}%, and players 29 and over fell {pct(pt['ratio_older'])}% short. The game has got younger since
2010-2015, so lean younger than these numbers. Quarterbacks aged 33 and over came in {'right on' if abs(pt['ratio_old_qb'] - 1) < 0.05 else f"{pct(pt['ratio_old_qb'])}% off"}
what it expected ({pt['n_old_qb']} seasons), so the history doesn't support marking old quarterbacks down further.</p>
</div>
</section>

<section id="qb">
<div class="read">
<p class="kicker">5 · Quarterbacks</p>
<h2>The superflex QB bump</h2>
<p class="why">This is the biggest difference between superflex and a normal league.</p>
<p>A player's value is how much he outscores the best player nobody started: the one you could pick up for free.
In a normal <span data-f="teams"></span>-team league (1 QB, 4-point passing TDs) only <span data-f="teams"></span>
quarterbacks start, so the free one is decent: about {F('repl_qb_std_pw')} points a week. In superflex the extra spot always
goes to a quarterback, so <span data-f="qbs_started"></span> start, and the best free one scores about {F('repl_qb_yours_pw')} a week,
even with 6-point TDs.</p>
</div>
<div class="facts">
  <div class="fact"><p class="lbl">The 12th-best QB scores this many more points a week than a free one</p><div class="big">+<span data-f="qb12_yours"></span></div><p>In a normal league: +<span data-f="qb12_std"></span>.</p></div>
  <div class="fact"><p class="lbl">The 6th-best QB, points a week over a free one</p><div class="big">+<span data-f="qb6_yours"></span></div><p>Normally +<span data-f="qb6_std"></span>. Here that's as much as the <span data-f="qb6_wr"></span> receiver.</p></div>
  <div class="fact"><p class="lbl">Share of all the league's value that belongs to quarterbacks</p><div class="big"><span data-f="share_yours"></span>%</div><p>In a normal league: <span data-f="share_std"></span>%.</p></div>
</div>
<h3 style="margin:40px 0 10px">Share of all value that belongs to quarterbacks</h3>
<figure><svg id="qbchart" class="chart" viewBox="0 0 720 180" role="img" aria-label="Quarterbacks' share of all points above replacement in four league types"></svg></figure>
<div class="read" style="margin-top:18px">
<p>Most of the bump comes from the second QB slot (<span data-f="share_std"></span>% to <span data-f="share_sf4"></span>%).
Six-point passing TDs add a bit more on their own (to <span data-f="share_6pt"></span>%), and the two together reach
<span data-f="share_yours"></span>%. That's why quarterbacks fill about <span data-f="qb_r1_board"></span>% of the first round
in these pick values. In real rookie drafts, a mix of 1QB and superflex leagues, it's <span data-f="qb_r1_adp"></span>%.
Charts built for one-QB leagues miss most of this.</p>
<p>Superflex quarterbacks are a long-term asset too. They hold value into their thirties, which is the gap between the
QB line and the others on the age chart.</p>
</div>
</section>

<section id="test">
<div class="read">
<p class="kicker">6 · The test</p>
<h2>Did it hold up?</h2>
<p class="why">A chart built from old drafts is only useful if it predicts new ones.</p>
<p>The values above use the 2010-2023 drafts. For this test they were rebuilt from the 2010-2019 drafts only, then checked on
the 2020-2023 drafts, which they had never seen, over those players' first three seasons. Each test pick went to the player real rookie drafts took there
(MyFantasyLeague ADP, thousands of leagues a year). KeepTradeCut's and DynastyProcess's values are scaled to the same total, so
only their shape is compared: how much a 3rd is worth next to a 1st. One caveat: their values are today's prices, used here
to judge older classes, and KeepTradeCut adds extra value to the best piece in a trade, so its raw numbers flatten the gap a little.</p>
</div>
<figure><svg id="testchart" class="chart" viewBox="0 0 720 320" role="img" aria-label="Average value per pick by round: what 2020-2023 returned, this project's values, KeepTradeCut and DynastyProcess"></svg><div class="tip"></div>
<div class="legend"><span><b style="background:var(--chalk)"></b>What the 2020-2023 picks returned</span><span><b style="background:var(--qb)"></b>This project's values</span><span><b style="background:var(--rb)"></b>KeepTradeCut</span><span><b style="background:var(--faint)"></b>DynastyProcess</span></div></figure>
<div class="read" style="margin-top:22px">
<p>DynastyProcess's chart puts almost all the value in the first round and third and fourth-rounders near zero. KeepTradeCut
goes the other way. The 2020-2023 third round returned {F('r3_real')} points above replacement per pick. This project expected
{F('r3_ours')}, KeepTradeCut's shape gives {F('r3_ktc')} and DynastyProcess's {F('r3_std')}. In the first round KeepTradeCut is
furthest off: {F('r1_ktc')} per pick against {F('r1_real')} real. These values miss in the other direction at the top. The first round did
{F('r1_gap')}% better than expected. That's why the values at the top of this page now include the 2022 and 2023 drafts too.</p>
<p>An early read on the 2024 and 2025 classes points the same way. Their first-rounders were {F('early_r1_real')} points above
replacement as rookies, against {F('early_r1_exp')} for 2010-2019 first-rounders.</p>
</div>
<h3 style="margin:40px 0 10px">What worked and what didn't</h3>
<div class="scroll"><table class="tried">{tried_rows}</table></div>
<div class="read" style="margin-top:26px">
<p class="note">How the older classes' rookie drafts were rebuilt: there's no usable rookie ADP before 2020, so each class was
ranked by what earlier players with the same position, NFL draft pick and age went on to be worth in this format. The ranking
is learned from the other classes, never the class itself. This order agrees with real 2020-2025 drafts on the same round
only {F('same_round')}% of the time. It is the weakest part of the project, and part of why early firsts come out low.</p>
</div>
</section>

<section id="method" style="padding-top:70px"><div class="read">
<h3>How it's scored</h3>
<p class="note">Every season is scored as full PPR with 1.5 points a catch for tight ends and 6-point passing TDs, in a superflex
lineup (QB, 2 RB, 3 WR, TE, 2 flex, superflex). A player's value is points above the best player nobody started, so a bench season
counts as zero. The pick values use the 2010-2023 drafts, and every draft counts the same. For 2022 and 2023, seasons that haven't
been played yet are estimated from how similar players aged. Counting recent drafts more was tried, and
it made the player-by-player test slightly worse. Most findings don't depend on those details: with 4-point passing TDs, quarterbacks' share of value only drops from
<span data-f="share_yours"></span>% to <span data-f="share_sf4"></span>%. The settings live in one file, so another format means changing that file and re-running.</p>
</div></section>

<footer><p>Stats, draft picks and birthdates come from <a href="https://github.com/nflverse/nflverse-data">nflverse</a>
({cnt['player_seasons']:,} QB/RB/WR/TE seasons, {cnt['drafted']:,} drafted players 2010-2026). Rookie draft ADP comes from
<a href="https://api.myfantasyleague.com/2024/export?TYPE=adp&amp;IS_KEEPER=R&amp;JSON=1">MyFantasyLeague</a>. Player ID links and
DynastyProcess's pick chart come from <a href="https://github.com/dynastyprocess/data">DynastyProcess</a>. Market pick values are
KeepTradeCut's superflex, TE-premium values, copied from <a href="https://keeptradecut.com/dynasty-rankings">keeptradecut.com</a> on 30 November 2026.</p>
<p>The code, the data and the full write-up are <a href="{REPO}">on GitHub</a>. More of my projects are at <a href="https://hughod.com/">hughod.com</a>.</p></footer>
</div>"""

    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Superflex dynasty trades and rookie picks | Hugh O'Donnell</title>
<meta property="og:title" content="Superflex dynasty trades and rookie picks"><meta property="og:description" content="Superflex dynasty trade calculator, and what every rookie pick has actually returned."><meta property="og:image" content="https://hughod.com/dynasty-superflex-values/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:url" content="https://hughod.com/dynasty-superflex-values/"><meta property="og:type" content="website"><meta name="twitter:card" content="summary_large_image">
<meta name="description" content="Superflex dynasty trade calculator, and what every rookie pick has actually returned, tested on drafts it never saw and compared with KeepTradeCut.">
<link rel="canonical" href="{SITE}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?{th['css']}&display=swap">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Cellipse cx='16' cy='16' rx='13' ry='8' fill='%23d28e05' transform='rotate(-35 16 16)'/%3E%3C/svg%3E">
<style>{theme_css(th)}
{CSS}{trade.CSS}</style></head><body>{body}
<script>{JS.replace("__TRADE_JS__", trade.js(roster)).replace("__DATA__", json.dumps(page)).replace("__FACTS__", json.dumps(fx))}</script></body></html>"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(html)
    return str(DOCS / "index.html")
