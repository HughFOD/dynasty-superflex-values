"""The trade calculator section of the project page: pick players and rookie picks for each side and see
which side gets more value by this project's numbers.

Values are on the page's pick scale, where 1.01 = 100. A pick is worth what the players taken there went on to
score in this league (points above replacement, later seasons counting 85% as much). A current player is worth
what similar players scored over their next six seasons, on the same footing. Both come from run.py; nothing here
is typed in.

Current players come from output/league_players.csv (one row per rostered player in my league, made by the
league/ scripts). If that file isn't there the calculator still works, with picks only.
"""
import csv

from .data import ROOT

PLAYERS_CSV = ROOT / "output" / "league_players.csv"
PLAYER_TEAMS = 10      # the league size the player values were computed for
FUTURE_YEARS = (2027, 2028, 2029)


def players() -> list:
    """[name, position, age, value, model value, market value] for every rostered player, in points above
    replacement. value is the average of the two (or the model alone when the market has no price). The
    league's team names are left out on purpose: the page is public."""
    if not PLAYERS_CSV.exists():
        return []
    with PLAYERS_CSV.open() as f:
        num = lambda x: round(float(x), 1) if x not in ("", None) else None
        rows = [[r["name"], r["position"], round(float(r["age"]), 1), round(float(r["value"]), 1),
                 num(r.get("model")), num(r.get("market"))]
                for r in csv.DictReader(f) if r["position"] in ("QB", "RB", "WR", "TE")]
    return sorted(rows, key=lambda r: -r[3])


CSS = r"""
#trade .sides{display:grid;grid-template-columns:1fr 1fr;gap:22px;margin:22px 0 0}
.side{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px 16px 12px;min-width:0}
.side h3{display:flex;justify-content:space-between;align-items:baseline;gap:10px;margin:0 0 12px}
.side h3 .tot{font-variant-numeric:tabular-nums;font-stretch:112%;font-size:1.6rem}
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
.opts li .m{color:var(--dust);font-size:.82rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.opts .hd{color:var(--faint);font-size:.78rem;text-transform:uppercase;letter-spacing:.06em;padding:8px 12px 2px;cursor:default}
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
.quick{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0}
.quick button{font:600 .8rem var(--wide);color:var(--dust);background:transparent;border:1px dashed var(--line);border-radius:999px;
padding:4px 10px;cursor:pointer;min-height:30px}
.quick button:hover{color:var(--chalk);border-color:var(--dust)}
.verdict-box{margin:22px 0 0;padding:18px 0 0;border-top:1px solid var(--line)}
.verdict-box .say{font-size:clamp(1.3rem,2.6vw,1.8rem);font-weight:800;font-stretch:125%;line-height:1.1;margin:0 0 12px}
.scale{display:flex;height:14px;border-radius:4px;overflow:hidden;background:var(--panel)}
.scale span{display:block;height:100%;transition:width .2s}
.scale .a{background:var(--chalk)}.scale .b{background:var(--dust);opacity:.45}
.scale-lab{display:flex;justify-content:space-between;color:var(--dust);font-size:.85rem;margin:6px 0 0;font-variant-numeric:tabular-nums}
.trade-tools{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 0}
.trade-tools button{font:600 .85rem var(--wide);color:var(--dust);background:transparent;border:1px solid var(--line);border-radius:999px;
padding:6px 14px;cursor:pointer;min-height:36px}
.trade-tools button:hover{color:var(--chalk);border-color:var(--dust)}
.trade-warn{color:var(--te);font-size:.9rem;margin:10px 0 0}
@media (max-width:760px){#trade .sides{grid-template-columns:1fr}}
"""


def html(has_players: bool) -> str:
    what = "players and rookie picks" if has_players else "rookie picks"
    ph = "Add a player or pick" if has_players else "Add a pick"
    side = lambda k, name: f"""<div class="side" data-side="{k}">
<h3><span>{name}</span><span class="tot num" data-tot="{k}">0</span></h3>
<div class="find"><input type="text" role="combobox" aria-expanded="false" aria-autocomplete="list" aria-controls="opts{k}"
autocomplete="off" spellcheck="false" placeholder="{ph}" aria-label="{name}: add a player or pick">
<ul class="opts" id="opts{k}" role="listbox"></ul></div>
<div class="quick" aria-label="Quick add"></div>
<ul class="assets"></ul></div>"""
    players_note = (
        f"A player's value is the average of two numbers, both on the pick scale and both for my {PLAYER_TEAMS}-team league. "
        "The model: what players at his position, age and scoring level went on to score over the next ten seasons, the same "
        "span a pick is valued over. The market: his place in KeepTradeCut's superflex rankings, given the model's value for "
        "that place. The model knows this league's scoring and how each position ages. The market knows things it can't, "
        "such as landing spots, injuries and new roles. " if has_players else "")
    return f"""
<section id="trade">
<div class="read">
<h2>Trade calculator</h2>
<p>Put {what} on each side and see which side gets more, by this page's values. Everything is on the pick
scale, where 1.01 = 100, so a player worth 200 is worth two 1.01s. Type a name, a position, a pick like 1.04,
or a future pick like 2028 1st.</p>
</div>
<div class="sides">{side("a", "Side A gets")}{side("b", "Side B gets")}</div>
<div class="verdict-box" aria-live="polite">
<p class="say" id="tsay">Add something to each side.</p>
<div class="scale" aria-hidden="true"><span class="a" id="tbar-a" style="width:50%"></span><span class="b" id="tbar-b" style="width:50%"></span></div>
<div class="scale-lab"><span id="tlab-a">Side A</span><span id="tlab-b">Side B</span></div>
<p class="trade-warn" id="twarn" hidden></p>
<div class="trade-tools"><button type="button" id="tswap">Swap sides</button><button type="button" id="tclear">Clear</button><button type="button" id="tcopy">Copy link to this trade</button></div>
</div>
<div class="read" style="margin-top:22px">
<p class="note">{players_note}2027 picks are valued at their exact slot. For 2028 and 2029 picks the slot isn't known yet,
so early, mid and late are the average of the first, middle and last third of that round, and each year further out counts
85% as much, the same discount used everywhere else here. The values add up as if every player starts. They don't, so
the side getting fewer, better players usually deserves a bit of extra credit. Treat a gap under 5% as even.</p>
</div>
</section>"""


JS = r"""
/* trade calculator */
const PLAYERS = __PLAYERS__, PLAYER_TEAMS = __PLAYER_TEAMS__, YEARS = __YEARS__;
const TRADE = {a:[], b:[]};
const ROUND_NAME = ['1st','2nd','3rd','4th'];
function pickAssets(){
  const t=DATA.teams[teams], base=t.value[0], out=[];
  t.labels.forEach((lab,i)=>out.push({id:'p'+YEARS[0]+'-'+lab, kind:'pick', name:YEARS[0]+' '+lab, meta:'Round '+lab[0]+', pick '+(+lab.slice(2)), pos:null, v:100*t.value[i]/base, round:+lab[0], year:YEARS[0]}));
  YEARS.slice(1).forEach((yr,j)=>{
    const disc=Math.pow(0.85,j+1);
    for(let r=0;r<4;r++){
      const vals=t.value.slice(r*teams,(r+1)*teams), third=Math.max(1,Math.round(teams/3));
      const parts={early:vals.slice(0,third), mid:vals.slice(third,teams-third), late:vals.slice(teams-third)};
      for(const [k,a] of Object.entries(parts)){
        const avg=a.reduce((s,x)=>s+x,0)/a.length;
        out.push({id:'f'+yr+'-'+(r+1)+k[0], kind:'pick', name:`${yr} ${k} ${ROUND_NAME[r]}`, meta:'Slot not known yet', pos:null, v:100*disc*avg/base, round:r+1, year:yr});
      }
    }
  });
  return out;
}
function playerAssets(){
  const base=DATA.teams[PLAYER_TEAMS].value[0];
  return PLAYERS.map((p,i)=>({id:'x'+i, kind:'player', name:p[0], pos:p[1], meta:`Age ${p[2].toFixed(0)}`+(p[4]!=null?` · model ${fmt(100*p[4]/base)}`:'')+(p[5]!=null?` · market ${fmt(100*p[5]/base)}`:''), v:100*p[3]/base}));
}
let ASSETS={};
function rebuildAssets(){ ASSETS={}; for(const a of [...playerAssets(), ...pickAssets()]) ASSETS[a.id]=a; }
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9. ]/g,' ').replace(/\s+/g,' ').trim();
function search(q){
  q=norm(q); if(!q) return [];
  const terms=q.split(' '), all=Object.values(ASSETS), taken=new Set([...TRADE.a,...TRADE.b]);
  // picks also match "pick", "round 2" and "2nd", so "2028 1st" or "2nd" find them
  const hay=a=>norm(a.name+' '+(a.kind==='pick'?`pick round ${a.round} ${ROUND_NAME[a.round-1]} `+a.meta:a.pos+' '+a.meta));
  const hits=all.filter(a=>!taken.has(a.id) && terms.every(t=>hay(a).includes(t)));
  hits.sort((x,y)=>{
    const sx=norm(x.name).startsWith(q)?0:1, sy=norm(y.name).startsWith(q)?0:1;
    return sx-sy || y.v-x.v;
  });
  return hits.slice(0,30);
}
function tagHTML(a){
  return a.pos ? `<span class="tag" style="background:${COL[a.pos]}">${a.pos}</span>` : `<span class="tag" style="background:var(--dust)">PK</span>`;
}
function fmt(v){ return v===0 ? "0" : v>=10 ? Math.round(v).toString() : v.toFixed(1); }
function drawTrade(){
  rebuildAssets();
  for(const k of ['a','b']){ TRADE[k]=TRADE[k].filter(id=>ASSETS[id]); }
  const tot={};
  document.querySelectorAll('#trade .side').forEach(sd=>{
    const k=sd.dataset.side, ul=sd.querySelector('.assets'); ul.innerHTML='';
    const items=TRADE[k].map(id=>ASSETS[id]); tot[k]=items.reduce((s,a)=>s+a.v,0);
    if(!items.length){ const li=document.createElement('li'); li.className='empty'; li.textContent='Nothing yet.'; ul.appendChild(li); }
    items.forEach(a=>{
      const li=document.createElement('li');
      li.innerHTML=`${tagHTML(a)}<span class="nm"><b></b><small></small></span><span class="v">${fmt(a.v)}</span><button type="button" aria-label="Remove">×</button>`;
      li.querySelector('b').textContent=a.name; li.querySelector('small').textContent=a.meta;
      li.querySelector('button').addEventListener('click',()=>{ TRADE[k]=TRADE[k].filter(x=>x!==a.id); drawTrade(); });
      ul.appendChild(li);
    });
    sd.querySelector('[data-tot]').textContent=fmt(tot[k]);
    const q=sd.querySelector('.quick'); q.innerHTML='';
    for(const lab of ['1.01', '1.'+String(Math.ceil(teams/2)).padStart(2,'0'), '2.01', YEARS[1]+' mid 1st', YEARS[1]+' mid 2nd']){
      const a=Object.values(ASSETS).find(x=>x.name===(lab.includes(' ')?lab:YEARS[0]+' '+lab)); if(!a) continue;
      const b=document.createElement('button'); b.type='button'; b.textContent='+ '+(lab.includes(' ')?lab:YEARS[0]+' '+lab);
      b.addEventListener('click',()=>{ if(!TRADE.a.includes(a.id)&&!TRADE.b.includes(a.id)){ TRADE[k].push(a.id); drawTrade(); } });
      q.appendChild(b);
    }
  });
  const A=tot.a, B=tot.b, say=document.getElementById('tsay'), sum=A+B;
  document.getElementById('tbar-a').style.width=(sum?100*A/sum:50)+'%';
  document.getElementById('tbar-b').style.width=(sum?100*B/sum:50)+'%';
  document.getElementById('tlab-a').textContent='Side A '+fmt(A); document.getElementById('tlab-b').textContent=fmt(B)+' Side B';
  if(!TRADE.a.length && !TRADE.b.length) say.textContent='Add something to each side.';
  else if(!TRADE.a.length || !TRADE.b.length) say.textContent=`Side ${TRADE.a.length?'A':'B'} gets ${fmt(Math.max(A,B))}. Add something to the other side.`;
  else {
    const gap=Math.abs(A-B), pct=100*gap/Math.max(A,B), w=A>B?'A':'B';
    say.textContent = pct<5 ? `About even. Side ${w} is ahead by ${fmt(gap)} (${pct.toFixed(0)}%).`
      : `Side ${w} wins by ${fmt(gap)}, ${pct.toFixed(0)}% more.` + ` To even it up, Side ${w==='A'?'B':'A'} would need ${evenUp(gap)}.`;
  }
  const warn=document.getElementById('twarn'), hasPlayer=[...TRADE.a,...TRADE.b].some(id=>ASSETS[id].kind==='player');
  warn.hidden=!(hasPlayer && teams!==PLAYER_TEAMS);
  warn.textContent=`Player values are for a ${PLAYER_TEAMS}-team league and picks here are for ${teams} teams, so this mix is rough. Switch to ${PLAYER_TEAMS} teams at the top for a like-for-like comparison.`;
  saveTrade();
}
function evenUp(gap){
  // the 2027 pick closest in value to the gap, so the shortfall reads as something you can trade
  const picks=Object.values(ASSETS).filter(a=>a.kind==='pick' && a.id[0]==='p');
  let best=picks[0]; for(const p of picks) if(Math.abs(p.v-gap)<Math.abs(best.v-gap)) best=p;
  return gap>best.v*1.6 ? `about ${fmt(gap)} more, which is more than any one pick` : `about ${fmt(gap)} more, roughly pick ${best.name.split(' ')[1]}`;
}
// pick ids contain a dot ("p2027-1.04"), so it's swapped for "_" in the link
const enc=id=>id.replace('.','_'), dec=id=>id.replace('_','.');
function saveTrade(){
  const s=['a','b'].map(k=>TRADE[k].map(enc).join('.')).join('~'), u=new URL(location.href);
  if(TRADE.a.length||TRADE.b.length) u.searchParams.set('trade',s); else u.searchParams.delete('trade');
  u.searchParams.set('teams',teams); history.replaceState(null,'',u);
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
    if(!res.length){ const li=document.createElement('li'); li.className='hd'; li.textContent=inp.value.trim()?'No match':''; if(inp.value.trim()) ul.appendChild(li); }
    res.forEach((a,i)=>{
      const li=document.createElement('li'); li.setAttribute('role','option'); li.id=`o${k}${i}`; li.setAttribute('aria-selected', i===sel);
      li.innerHTML=`${tagHTML(a)}<span><span class="nn"></span> <span class="m"></span></span><span class="v">${fmt(a.v)}</span>`;
      li.querySelector('.nn').textContent=a.name; li.querySelector('.m').textContent=a.meta;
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
    import json
    return (JS.replace("__PLAYERS__", json.dumps(rows))
              .replace("__PLAYER_TEAMS__", str(PLAYER_TEAMS))
              .replace("__YEARS__", json.dumps(list(FUTURE_YEARS))))
