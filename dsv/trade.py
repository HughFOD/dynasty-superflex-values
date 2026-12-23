"""The trade calculator section of the project page.

Values are on a 0-10,000 market scale, like KeepTradeCut's.

* Players: in the order of the expert-panel ranking (expert-panel/expert_rankings.csv in the project files; only
  name, position, age and value are kept here), each given the value at that place on the KTC-shaped scale the
  market version uses. The market version (DynastyProcess ranks + league-format adjustment, made by
  league/build_values.py and league/format_adj.py) is output/league_players_market.csv: copy it over
  league_players.csv to switch back.
* Rookie picks: DynastyProcess's rank for early, mid and late picks, priced on the same scale, with each exact 2027
  slot read off a smooth line through those three.
* A side is scored as a package, not a plain sum, so three average players don't add up to a star: the package value
  is (sum of value^2)^(1/2). One-for-one trades are unaffected.
"""
import csv
import json

from .data import ROOT

PLAYERS_CSV = ROOT / "output" / "league_players.csv"
MARKET_JSON = ROOT / "output" / "market.json"
FUTURE_YEARS = (2027, 2028, 2029)
PACKAGE_POWER = 2.0


def players() -> list:
    """[name, position, age, value, market value, league-format factor] for every rostered player."""
    if not PLAYERS_CSV.exists():
        return []
    with PLAYERS_CSV.open() as f:
        rows = [[r["name"], r["position"], round(float(r["age"]), 1), round(float(r["value"])),
                 round(float(r["market"])) if r.get("market") else None, round(float(r.get("adj") or 1), 3)]
                for r in csv.DictReader(f) if r["position"] in ("QB", "RB", "WR", "TE")]
    return sorted(rows, key=lambda r: -r[3])


def market() -> dict:
    """Market pick prices ({year: {round: [early, mid, late]}}) and the date of the market data."""
    if MARKET_JSON.exists():
        return json.loads(MARKET_JSON.read_text())
    return {"picks": {}, "date": "", "source": ""}


CSS = r"""
#trade .sides{display:grid;grid-template-columns:1fr 1fr;gap:22px;margin:22px 0 0}
.side{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px 16px 12px;min-width:0}
.side h3{display:flex;justify-content:space-between;align-items:baseline;gap:10px;margin:0 0 12px}
.side h3 .tot{font-variant-numeric:tabular-nums;font-stretch:112%;font-size:1.6rem}
.side.win{border-color:var(--chalk)}
.find{position:relative}
.find input{width:100%;font:500 1rem var(--wide);color:var(--chalk);background:var(--turf);border:1px solid var(--line);
border-radius:8px;padding:10px 12px;min-height:44px}
.find input::placeholder{color:var(--faint)}
.find input:focus{border-color:var(--dust);outline:none}
.opts{position:absolute;left:0;right:0;top:calc(100% + 4px);z-index:20;background:#0f1113;border:1px solid var(--line);
border-radius:8px;max-height:300px;overflow:auto;margin:0;padding:4px 0;list-style:none;display:none}
.opts.open{display:block}
.opts li{display:flex;gap:10px;align-items:baseline;padding:8px 12px;cursor:pointer;font-size:.95rem}
.opts li[aria-selected=true],.opts li:hover{background:var(--panel)}
.opts li .v{margin-left:auto;font-variant-numeric:tabular-nums;font-weight:700}
.opts li .m{color:var(--dust);font-size:.82rem;white-space:nowrap}
.opts .hd{color:var(--faint);font-size:.85rem;cursor:default}
.opts .hd:hover{background:none}
.tag{display:inline-block;min-width:26px;text-align:center;font:700 .72rem var(--wide);border-radius:4px;padding:2px 4px;color:var(--turf)}
.assets{list-style:none;margin:12px 0 0;padding:0}
.assets li{display:flex;align-items:center;gap:10px;padding:9px 0;border-top:1px solid var(--line)}
.assets li .nm{min-width:0;flex:1}
.assets li .nm b{display:block;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.assets li .nm small{color:var(--dust);font-size:.82rem}
.assets li .v{font-variant-numeric:tabular-nums;font-weight:700;font-stretch:112%}
.assets li button{background:none;border:0;color:var(--faint);font-size:1.3rem;line-height:1;cursor:pointer;
min-width:36px;min-height:36px;border-radius:6px}
.assets li button:hover{color:var(--chalk);background:var(--turf)}
.assets .empty{color:var(--faint);font-size:.92rem;border-top:0}
.side .adj{color:var(--dust);font-size:.82rem;margin:8px 0 0;min-height:1.2em;font-variant-numeric:tabular-nums}
.verdict-box{margin:22px 0 0;padding:18px 0 0;border-top:1px solid var(--line)}
.verdict-box .say{font-size:clamp(1.3rem,2.6vw,1.8rem);font-weight:800;font-stretch:125%;line-height:1.1;margin:0 0 6px}
.verdict-box .sub{color:var(--dust);margin:0 0 12px}
.scale{display:flex;height:14px;border-radius:4px;overflow:hidden;background:var(--panel)}
.scale span{display:block;height:100%;transition:width .2s}
.scale .a{background:var(--chalk)}.scale .b{background:var(--dust);opacity:.45}
.trade-tools{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 0}
.trade-tools button{font:600 .85rem var(--wide);color:var(--dust);background:transparent;border:1px solid var(--line);border-radius:999px;
padding:6px 14px;cursor:pointer;min-height:36px}
.trade-tools button:hover{color:var(--chalk);border-color:var(--dust)}
.evens{margin:0 0 14px}
.evens .lab{color:var(--dust);font-size:.9rem;margin:0 0 8px}
.evens .chips{display:flex;flex-wrap:wrap;gap:8px}
.evens button{display:flex;align-items:center;gap:8px;font:600 .9rem var(--wide);color:var(--chalk);background:var(--panel);
border:1px solid var(--line);border-radius:999px;padding:6px 12px 6px 8px;cursor:pointer;min-height:44px;text-align:left}
.evens button:hover{border-color:var(--dust)}
.evens button .v{color:var(--dust);font-variant-numeric:tabular-nums;font-weight:600}
@media (max-width:760px){#trade .sides{grid-template-columns:1fr}.evens button{flex:1 1 100%;justify-content:flex-start}.evens button .v{margin-left:auto}}
"""


def html(has_players: bool) -> str:
    mk = market()
    what = "players and rookie picks" if has_players else "rookie picks"
    ph = "Add a player or pick" if has_players else "Add a pick"
    side = lambda k, name: f"""<div class="side" data-side="{k}">
<h3><span>{name}</span><span class="tot num" data-tot="{k}">0</span></h3>
<div class="find"><input type="text" role="combobox" aria-expanded="false" aria-autocomplete="list" aria-controls="opts{k}"
autocomplete="off" spellcheck="false" placeholder="{ph}" aria-label="{name}: add a player or pick">
<ul class="opts" id="opts{k}" role="listbox"></ul></div>
<ul class="assets"></ul><p class="adj" data-adj="{k}"></p></div>"""
    src = (f'<a href="https://github.com/dynastyprocess/data">DynastyProcess</a> superflex values'
           f'{" from " + mk["date"] if mk.get("date") else ""}')
    players_note = (
        "Players are in the order of an expert-panel ranking made for this league (10 teams, superflex, 6-point passing "
        "TDs, tight ends 1.5 a catch), built from underlying stats: role, efficiency, age and health, the trade market "
        "and this scoring. Each player gets the value held by that place on KeepTradeCut's superflex scale (saved "
        "2026-11-30), so values fall off the way KTC's do. The market-based version is kept in "
        "output/league_players_market.csv. " if has_players else "")
    return f"""
<section id="trade">
<div class="read">
<h2>Trade calculator</h2>
<p>Put {what} on each side. Values are on a 0-10,000 market scale like KeepTradeCut's. Type a name,
a pick like 1.04, or a future pick like 2028 1st.</p>
</div>
<div class="sides">{side("a", "Side A gets")}{side("b", "Side B gets")}</div>
<div class="verdict-box" aria-live="polite">
<p class="say" id="tsay">Add something to each side.</p>
<p class="sub" id="tsub"></p>
<div class="evens" id="tevens" hidden><p class="lab" id="tevens-lab"></p><div class="chips" id="tevens-list"></div></div>
<div class="scale" aria-hidden="true"><span class="a" id="tbar-a" style="width:50%"></span><span class="b" id="tbar-b" style="width:50%"></span></div>
<div class="trade-tools"><button type="button" id="tswap">Swap sides</button><button type="button" id="tclear">Clear</button><button type="button" id="tcopy">Copy link to this trade</button></div>
</div>
<div class="read" style="margin-top:22px">
<p class="note">{players_note}Picks are market prices too: early, mid and late in each round, with each 2027 slot
read off a smooth line through those. (The pick values higher up this page come out much flatter, because they
measure what players taken there went on to score. The calculator follows the market, since that's who you're
trading with.) When a trade is uneven, the calculator lists players and picks that would even it; tap one to add it. A side is valued as a package, so two average players don't add up to a star (the "package" line on
each side). Treat a gap under 5% as even.</p>
</div>
</section>"""


JS = r"""
/* trade calculator */
const PLAYERS = __PLAYERS__, YEARS = __YEARS__, PICKMKT = __PICKMKT__, POW = __POW__;
const TRADE = {a:[], b:[]};
const ROUND_NAME = ['1st','2nd','3rd','4th'];
function slotValue(tiers, f){
  // early, mid and late prices sit at the middle of each third of the round; log-linear between and beyond them
  const xs=[1/6,1/2,5/6], ys=tiers.map(Math.log);
  const seg = f<=xs[1] ? 0 : 1, t=(f-xs[seg])/(xs[seg+1]-xs[seg]);
  return Math.exp(ys[seg]+t*(ys[seg+1]-ys[seg]));
}
function pickAssets(){
  const out=[], y0=String(YEARS[0]);
  if(!PICKMKT[y0]) return out;
  for(let r=1;r<=4;r++) for(let s=1;s<=teams;s++){
    const lab=r+'.'+String(s).padStart(2,'0');
    out.push({id:'p'+y0+'-'+lab, kind:'pick', name:y0+' '+lab, meta:'Round '+r+', pick '+s, pos:null, v:slotValue(PICKMKT[y0][r],(s-0.5)/teams), round:r, year:+y0});
  }
  YEARS.slice(1).forEach(yr=>{ const m=PICKMKT[String(yr)]; if(!m) return;
    for(let r=1;r<=4;r++) ['early','mid','late'].forEach((nm,j)=>out.push({id:'f'+yr+'-'+r+nm[0], kind:'pick', name:`${yr} ${nm} ${ROUND_NAME[r-1]}`, meta:'Slot not known yet', pos:null, v:m[r][j], round:r, year:yr}));
  });
  return out;
}
function pct(x){ const d=Math.round((x-1)*100); return (d>0?'+':d<0?'−':'±')+Math.abs(d)+'%'; }
function playerAssets(){
  return PLAYERS.map((p,i)=>({id:'x'+i, kind:'player', name:p[0], pos:p[1], v:p[3],
    meta:`Age ${p[2].toFixed(0)}`+(p[4]!=null?` · market ${fmt(p[4])} · format ${pct(p[5])}`:'')}));
}
let ASSETS={};
function rebuildAssets(){ ASSETS={}; for(const a of [...playerAssets(), ...pickAssets()]) ASSETS[a.id]=a; }
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9. ]/g,' ').replace(/\s+/g,' ').trim();
function search(q){
  q=norm(q); if(!q) return [];
  const terms=q.split(' '), taken=new Set([...TRADE.a,...TRADE.b]);
  // picks also match "pick", "round 2" and "2nd", so "2028 1st" or "2nd" find them
  const hay=a=>norm(a.name+' '+(a.kind==='pick'?`pick round ${a.round} ${ROUND_NAME[a.round-1]}`:a.pos));
  const hits=Object.values(ASSETS).filter(a=>!taken.has(a.id) && terms.every(t=>hay(a).includes(t)));
  hits.sort((x,y)=>(norm(x.name).startsWith(q)?0:1)-(norm(y.name).startsWith(q)?0:1) || y.v-x.v);
  return hits.slice(0,30);
}
function tagHTML(a){
  return a.pos ? `<span class="tag" style="background:${COL[a.pos]}">${a.pos}</span>` : `<span class="tag" style="background:var(--dust)">PK</span>`;
}
function fmt(v){ return Math.round(v).toLocaleString('en-US'); }
// a side's value as a package: three average players don't add up to a star
function pkg(vals){ return vals.length ? Math.pow(vals.reduce((s,v)=>s+Math.pow(v,POW),0),1/POW) : 0; }
function evenUps(short, target){
  // players and picks that, added to the short side, bring it closest to even (counted as a package, like the totals).
  // Mostly players, a couple of picks, and nothing that would flip the trade by more than 10% the other way.
  const taken=new Set([...TRADE.a,...TRADE.b]), base=TRADE[short].map(id=>ASSETS[id].v);
  const fits=Object.values(ASSETS).filter(a=>!taken.has(a.id)).map(a=>({a, d:(pkg([...base,a.v])-target)/target}))
    .filter(x=>x.d<=0.10).sort((x,y)=>Math.abs(x.d)-Math.abs(y.d));
  const players=fits.filter(x=>x.a.kind==='player').slice(0,4), picks=fits.filter(x=>x.a.kind==='pick').slice(0,2);
  return [...players,...picks].sort((x,y)=>Math.abs(x.d)-Math.abs(y.d));
}
function drawTrade(){
  rebuildAssets();
  for(const k of ['a','b']) TRADE[k]=TRADE[k].filter(id=>ASSETS[id]);
  const tot={}, raw={};
  document.querySelectorAll('#trade .side').forEach(sd=>{
    const k=sd.dataset.side, ul=sd.querySelector('.assets'); ul.innerHTML='';
    const items=TRADE[k].map(id=>ASSETS[id]);
    raw[k]=items.reduce((s,a)=>s+a.v,0); tot[k]=pkg(items.map(a=>a.v));
    if(!items.length){ const li=document.createElement('li'); li.className='empty'; li.textContent='Nothing yet.'; ul.appendChild(li); }
    items.forEach(a=>{
      const li=document.createElement('li');
      li.innerHTML=`${tagHTML(a)}<span class="nm"><b></b><small></small></span><span class="v">${fmt(a.v)}</span><button type="button" aria-label="Remove">×</button>`;
      li.querySelector('b').textContent=a.name; li.querySelector('small').textContent=a.meta;
      li.querySelector('button').addEventListener('click',()=>{ TRADE[k]=TRADE[k].filter(x=>x!==a.id); drawTrade(); });
      ul.appendChild(li);
    });
    sd.querySelector('[data-tot]').textContent=fmt(tot[k]);
    sd.querySelector('[data-adj]').textContent = items.length>1 ? `Sum ${fmt(raw[k])}, as a package ${fmt(tot[k])}` : '';
  });
  const A=tot.a, B=tot.b, say=document.getElementById('tsay'), sub=document.getElementById('tsub'), sum=A+B;
  document.getElementById('tbar-a').style.width=(sum?100*A/sum:50)+'%';
  document.getElementById('tbar-b').style.width=(sum?100*B/sum:50)+'%';
  document.querySelectorAll('#trade .side').forEach(sd=>sd.classList.remove('win'));
  sub.textContent='';
  const evBox=document.getElementById('tevens'), evList=document.getElementById('tevens-list'); evBox.hidden=true; evList.innerHTML='';
  if(!TRADE.a.length && !TRADE.b.length) say.textContent='Add something to each side.';
  else if(!TRADE.a.length || !TRADE.b.length) say.textContent=`Now add something to Side ${TRADE.a.length?'B':'A'}.`;
  else {
    const gap=Math.abs(A-B), p=100*gap/Math.max(A,B), w=A>B?'a':'b', l=w==='a'?'b':'a';
    if(p<5){ say.textContent='Fair trade.'; sub.textContent=`Within ${Math.max(1,Math.round(p))}% either way.`; }
    else {
      say.textContent=`Side ${w.toUpperCase()} wins by ${fmt(gap)}.`;
      document.querySelector(`#trade .side[data-side="${w}"]`).classList.add('win');
      sub.textContent=`Side ${w.toUpperCase()} gets ${Math.round(p)}% more.`;
      const ev=evenUps(l, Math.max(A,B));
      if(ev.length){
        evBox.hidden=false; document.getElementById('tevens-lab').textContent=`To even it up, add one of these to Side ${l.toUpperCase()}:`;
        ev.forEach(({a,d})=>{
          const b=document.createElement('button'); b.type='button';
          b.innerHTML=`${tagHTML(a)}<span class="nn"></span><span class="v">${fmt(a.v)}</span>`;
          b.querySelector('.nn').textContent=a.name;
          b.setAttribute('aria-label',`Add ${a.name} to Side ${l.toUpperCase()}`);
          b.addEventListener('click',()=>{ TRADE[l].push(a.id); drawTrade(); });
          evList.appendChild(b);
        });
      }
    }
  }
  saveTrade();
}
// pick ids contain a dot ("p2027-1.04"), so it's swapped for "_" in the link
const enc=id=>id.replace('.','_'), dec=id=>id.replace('_','.');
function saveTrade(){
  const s=['a','b'].map(k=>TRADE[k].map(enc).join('.')).join('~'), u=new URL(location.href);
  if(TRADE.a.length||TRADE.b.length) u.searchParams.set('trade',s); else u.searchParams.delete('trade');
  history.replaceState(null,'',u);
}
function loadTrade(){
  const s=new URLSearchParams(location.search).get('trade'); if(!s) return;
  const [a,b]=s.split('~'); TRADE.a=(a||'').split('.').filter(Boolean).map(dec); TRADE.b=(b||'').split('.').filter(Boolean).map(dec);
}
document.querySelectorAll('#trade .side').forEach(sd=>{
  const k=sd.dataset.side, inp=sd.querySelector('input'), ul=sd.querySelector('.opts');
  let res=[], sel=-1;
  const close=()=>{ ul.classList.remove('open'); inp.setAttribute('aria-expanded','false'); sel=-1; };
  const add=a=>{ TRADE[k].push(a.id); inp.value=''; close(); drawTrade(); inp.focus(); };
  const paint=()=>{
    ul.innerHTML='';
    if(!res.length && inp.value.trim()){ const li=document.createElement('li'); li.className='hd'; li.textContent='No match'; ul.appendChild(li); }
    res.forEach((a,i)=>{
      const li=document.createElement('li'); li.setAttribute('role','option'); li.id=`o${k}${i}`; li.setAttribute('aria-selected', i===sel);
      li.innerHTML=`${tagHTML(a)}<span><span class="nn"></span> <span class="m"></span></span><span class="v">${fmt(a.v)}</span>`;
      li.querySelector('.nn').textContent=a.name; li.querySelector('.m').textContent=a.kind==='player'?a.meta.split(' · ')[0]:a.meta;
      li.addEventListener('mousedown',e=>{ e.preventDefault(); add(a); });
      ul.appendChild(li);
    });
    ul.classList.toggle('open', !!inp.value.trim()); inp.setAttribute('aria-expanded', ul.classList.contains('open'));
    if(sel>=0){ inp.setAttribute('aria-activedescendant',`o${k}${sel}`); ul.children[sel]&&ul.children[sel].scrollIntoView({block:'nearest'}); }
    else inp.removeAttribute('aria-activedescendant');
  };
  inp.addEventListener('input',()=>{ res=search(inp.value); sel=res.length?0:-1; paint(); });
  inp.addEventListener('keydown',e=>{
    if(e.key==='ArrowDown'){ e.preventDefault(); if(res.length){ sel=(sel+1)%res.length; paint(); } }
    else if(e.key==='ArrowUp'){ e.preventDefault(); if(res.length){ sel=(sel-1+res.length)%res.length; paint(); } }
    else if(e.key==='Enter'){ if(sel>=0&&res[sel]){ e.preventDefault(); add(res[sel]); } }
    else if(e.key==='Escape'){ close(); }
  });
  inp.addEventListener('blur',()=>setTimeout(close,120));
});
document.getElementById('tswap').addEventListener('click',()=>{ [TRADE.a,TRADE.b]=[TRADE.b,TRADE.a]; drawTrade(); });
document.getElementById('tclear').addEventListener('click',()=>{ TRADE.a=[]; TRADE.b=[]; drawTrade(); });
document.getElementById('tcopy').addEventListener('click',e=>{
  const b=e.currentTarget; navigator.clipboard && navigator.clipboard.writeText(location.href).then(()=>{ b.textContent='Link copied'; setTimeout(()=>b.textContent='Copy link to this trade',1500); });
});
loadTrade();
"""


def js(rows: list) -> str:
    return (JS.replace("__PLAYERS__", json.dumps(rows))
              .replace("__YEARS__", json.dumps(list(FUTURE_YEARS)))
              .replace("__PICKMKT__", json.dumps(market().get("picks", {})))
              .replace("__POW__", str(PACKAGE_POWER)))
