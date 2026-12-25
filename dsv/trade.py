"""The trade calculator section of the project page.

Values are on a 0-10,000 market scale, like KeepTradeCut's.

* Players: in the order of the AI review ranking (expert-panel/expert_rankings.csv in the project files; only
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
/* the beam: every piece is a ball on a seesaw that pivots on a football */
.how{color:var(--muted);text-align:center;font-size:1rem;line-height:1.4;margin:0 auto;max-width:60ch;text-wrap:balance}
.whose{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:8px;margin:14px 0 0}.whose span{margin-right:6px;font-weight:600}@media (max-width:480px){.whose span{flex:0 0 100%;margin:0;text-align:center}}
.whose button{min-height:44px;padding:0 18px;border:0;border-radius:22px;background:var(--soft);box-shadow:inset 0 0 0 1px var(--edge);color:var(--ink);font-weight:700;font-size:.95rem;cursor:pointer}.whose button:hover{background:var(--hover)}
.beam{margin:16px 0 0}
.beam svg{display:block;width:100%;height:auto;overflow:visible}
.beam .arm{transition:transform .55s cubic-bezier(.3,1.5,.5,1)}
.beam .slot{fill:var(--page);stroke:var(--pale);stroke-width:2;stroke-dasharray:5 5}
.beam .add{cursor:pointer}
.beam .add:hover .slot{stroke:var(--ink)}
.beam .plus{stroke:var(--ink);stroke-width:3;stroke-linecap:round}
.beam text{font:700 13px var(--font);text-anchor:middle;dominant-baseline:central;pointer-events:none}
.beam text.end{text-anchor:start;font-size:22px;font-weight:800;fill:var(--muted)}
.beam text.out{fill:var(--ink)}
.verdict-box{text-align:center;padding:10px 0 0}
.verdict-box .say{font-size:clamp(2.1rem,6vw,4rem);font-weight:800;letter-spacing:-.045em;line-height:1.02;margin:0}
.verdict-box .sub{color:var(--muted);margin:4px 0 0}
#trade .sides{position:relative;display:grid;grid-template-columns:1fr 1fr;gap:0 72px;margin:22px 0 0}
.side{min-width:0;display:grid;grid-template-rows:subgrid;grid-row:span 4;scroll-margin-top:84px}
.side h3{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin:0 0 10px;font-size:1.1rem}
.side h3 .tot{font-size:1.7rem;font-weight:800;letter-spacing:-.03em;line-height:1}
.sides:has(.win) .side:not(.win) .tot{color:var(--muted)}
.find input{width:100%;font-size:1.05rem;font-weight:500;color:var(--ink);border:2px solid transparent;border-radius:14px;padding:12px 16px 12px 46px;min-height:54px;
background:var(--soft) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='18' height='18'%3E%3Cpath d='M9 1.5v15M1.5 9h15' stroke='%2315161a' stroke-width='3' stroke-linecap='round'/%3E%3C/svg%3E") 16px center no-repeat}
[data-theme=dark] .find input{background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='18' height='18'%3E%3Cpath d='M9 1.5v15M1.5 9h15' stroke='%23f2f2f3' stroke-width='3' stroke-linecap='round'/%3E%3C/svg%3E")}
.find input::placeholder{color:var(--muted);opacity:1}
.find input:hover{background-color:var(--hover)}
.find input:not(:focus){box-shadow:inset 0 0 0 1px var(--edge);border-width:0;padding:14px 18px 14px 48px;background-position:18px center}
.find input:focus{border-color:var(--ink);background-color:var(--page);outline:none}
.find{position:relative}
.opts{position:absolute;left:0;right:0;top:calc(100% + 6px);z-index:20;background:var(--raised);border-radius:14px;box-shadow:0 0 0 1px var(--raised-line),0 18px 44px rgba(21,22,26,.16);
max-height:288px;overflow:auto;margin:0;padding:6px;list-style:none;display:none}
.opts.open{display:block}
.opts li{display:flex;gap:12px;align-items:center;min-height:46px;padding:6px 12px;border-radius:9px;cursor:pointer;font-weight:600;line-height:1.3}
.opts li[aria-selected=true],.opts li:hover{background:var(--hover)}
.opts li[aria-selected=true]{box-shadow:inset 3px 0 0 var(--ink)}
.opts li .v{margin-left:auto;font-weight:700}
.opts li .m{color:var(--muted);font-size:.88rem;font-weight:400;white-space:nowrap}
.opts .hd{color:var(--muted);font-weight:400;cursor:default}
.opts .hd:hover{background:none}
.tag{display:inline-flex;align-items:center;justify-content:center;flex:none;width:32px;height:32px;border-radius:50%;font:800 13px/1 var(--font);letter-spacing:-.01em}
.assets{list-style:none;margin:8px 0 0;padding:0}
.assets li{display:flex;align-items:center;gap:12px;padding:8px 0;min-height:60px}
.assets li+li{border-top:1px solid var(--line)}
.assets li .nm{min-width:0;flex:1}
.assets li .nm b{display:block;font-weight:700;line-height:1.25}
.assets li .nm small{color:var(--muted);font-size:.86rem;line-height:1.3;display:block}
.assets li .v{font-weight:700}
.assets li button{background:none;border:0;color:var(--muted);font-size:1.5rem;line-height:1;cursor:pointer;width:44px;height:44px;margin-right:-12px;border-radius:12px;flex:none}
.assets li button:hover{color:var(--ink);background:var(--soft)}
.assets li.empty{color:var(--muted);font-size:.94rem;line-height:1.4;padding:6px 0 0 2px;min-height:0;display:block}
.assets li .nm small:empty{display:none}
.side .adj{color:var(--muted);font-size:.95rem;line-height:1.35;margin:-4px 0 10px}
.side .adj:empty{margin:0}
.adj b{color:var(--ink)}
.adj button{font:inherit;font-weight:700;color:var(--ink);background:none;border:0;padding:6px 4px;margin:-6px 0;cursor:pointer;text-decoration:underline;text-underline-offset:3px}
.twhy{background:var(--soft);border-radius:14px;padding:16px 20px;margin:16px 0 0;line-height:1.5}
.evens{margin:22px 0 0}
.evens .lab{font-weight:700;margin:0 0 10px}
.evens .chips{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.evens button{display:flex;align-items:center;gap:10px;font-size:1rem;font-weight:600;color:var(--ink);background:var(--soft);border:0;border-radius:14px;padding:8px 16px 8px 10px;
cursor:pointer;min-height:52px;text-align:left;line-height:1.2;min-width:0}
.evens button .nn{min-width:0}
.evens button:hover{background:var(--hover)}
.evens button .v{margin-left:auto;color:var(--muted);font-weight:500}
.trade-tools{display:flex;flex-wrap:wrap;justify-content:center;gap:0 28px;margin:18px 0 0}
.trade-tools button{font-weight:600;font-size:.95rem;color:var(--ink);background:none;border:0;padding:0 4px;cursor:pointer;min-height:44px;
text-decoration:underline;text-decoration-color:var(--pale);text-decoration-thickness:1px;text-underline-offset:5px}
.trade-tools button:hover{text-decoration-color:var(--ink);text-decoration-thickness:2px}
.trade-notes{margin:26px 0 0}.trade-notes>p{max-width:68ch}
.trade-notes details{margin-top:16px}
@media (max-width:640px){
#trade .sides{gap:0 16px;margin-top:16px}
.how{font-size:.94rem}.beam{margin-top:10px}.verdict-box{padding-top:8px}
.side h3{font-size:1rem;margin-bottom:8px}.side h3 .tot{font-size:1.35rem}
.find{position:static}.opts{top:auto;margin-top:6px;max-height:196px}.side .adj{font-size:.86rem}
.find input{font-size:1rem;padding:10px 6px 10px 36px;min-height:50px;background-position:12px center;background-size:15px}
.assets li{display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:4px 8px;padding:10px 0;align-items:center}
.assets li .nm{display:contents}
.assets li .nm b{grid-area:1/1/2/3}
.assets li button{grid-area:1/3;justify-self:end;margin:-8px -10px -8px 0}
.assets li .tag{grid-area:2/1;width:28px;height:28px;font-size:12px}
.assets li .nm small{grid-area:2/2}
.assets li .v{grid-area:2/3}
.assets li .nm small.ex{grid-area:3/1/4/4;font-size:.84rem}
.assets li .nm small.ex:empty{display:none}
.evens .chips{grid-template-columns:1fr 1fr}
.evens button{flex-wrap:wrap;gap:0 8px;padding:9px 10px;align-content:center}
.evens button .tag{grid-row:1/3}
.evens button{display:grid;grid-template-columns:32px minmax(0,1fr)}
.evens button .v{margin:0;grid-column:2;font-size:.9rem}
.trade-tools{gap:0 18px}
}
"""


def html(has_players: bool) -> str:
    mk = market()
    what = "players and rookie picks" if has_players else "rookie picks"
    ph = "Player or pick" if has_players else "Add a pick"
    side = lambda k, name: f"""<div class="side" data-side="{k}">
<h3><span>{name}</span><span class="tot num" data-tot="{k}">0</span></h3>
<p class="adj" data-adj="{k}"></p>
<div class="find"><input type="text" role="combobox" aria-expanded="false" aria-autocomplete="list" aria-controls="opts{k}"
autocomplete="off" spellcheck="false" placeholder="{ph}" aria-label="{name}: add a player or pick">
<ul class="opts" id="opts{k}" role="listbox"></ul></div>
<ul class="assets"></ul></div>"""
    players_note = (
        "Players are ranked by an AI review of their role, efficiency, age, health, trade market and scoring, for a 10-team "
        "superflex league with full PPR, +0.5 for tight ends and 6-point passing TDs. It's an opinion, so it can't be tested "
        "on past seasons. Rankings are from 23 December 2026. If you change PPR or TE premium, players and picks move up or "
        "down from there. League size doesn't change player values. " if has_players else "")
    price_note = (
        "Each place on the list gets the price KeepTradeCut's superflex list had at that "
        "place on 30 November 2026. " if has_players else "")
    scoring_note = (
        "<p class=\"note\">When you change the scoring, each player moves by what his own catches over the last two seasons "
        "gain or lose, compared with a free player at his position. Then the list is sorted again. Picks move by how "
        "much the pick values further down change. In past seasons this was closer to what happened than ignoring the "
        "scoring, but most of the gain came from the player's position. His own catches added only a little. It hasn't been "
        "checked against real trades in those formats.</p>\n" if has_players else "")
    two = int(round((2 * 5000 ** PACKAGE_POWER) ** (1 / PACKAGE_POWER), -1))
    return f"""
<section id="trade">
<h2 class="sr">Who wins the trade?</h2>
<p class="how">Type a name, a pick like 1.04, or a future pick like 2028 1st. A 1st with no slot counts as a mid 1st.</p>
<p class="whose" id="whose" hidden><span>Someone shared this trade.</span> <button type="button" data-mine="a">I'm Side A</button><button type="button" data-mine="b">I'm Side B</button></p>
<div class="beam" aria-hidden="true"><svg id="tbeam"></svg></div>
<div class="verdict-box" aria-live="polite">
<p class="say" id="tsay">Add a trade.</p>
<p class="sub" id="tsub"></p>
</div>
<div class="sides">{side("a", "You get")}{side("b", "They get")}</div>
<p class="twhy" id="twhy" hidden>Several average players don't add up to a star, so each extra piece counts for less than its full price. Two players worth 5,000 each count as about {two:,}, not 10,000. How much less is a judgement call. One-for-one trades aren't affected.</p>
<div class="evens" id="tevens" hidden><p class="lab" id="tevens-lab"></p><div class="chips" id="tevens-list"></div></div>
<div class="trade-tools"><button type="button" id="tswap">Swap sides</button><button type="button" id="tclear">Clear</button><button type="button" id="tcopy">Copy link to this trade</button></div>
<div class="trade-notes">
<p>Values run from 0 to about 10,000. A gap under 5% is even.{" Player values follow an AI review from 23 December 2026, so treat them as an opinion." if has_players else ""}</p>
<p><b>Why pick numbers differ.</b> The calculator goes by where experts rank each pick (collected by DynastyProcess, 18 December 2026).
That puts the <span data-f="last1_label"></span> at <b id="px-expert"></b> of a 1.01. KeepTradeCut, where fantasy managers vote on prices, puts it at <b id="px-ktc"></b>. Past results, meaning
what players taken there went on to score, say <b id="px-past"></b>. Each 2027 pick you add shows the experts' number next to past results.</p>
<details><summary>Where the values come from</summary><div>
<p class="note">{players_note}</p>
<p class="note">{price_note}Picks sit on the same price scale, at the place experts rank them among the players.</p>
{scoring_note}<p class="note">A side with several pieces counts as the square root of its squared values added together.
The balls on the beam show this: a bigger ball is a more valuable piece in that trade.</p>
</div></details>
</div>
</section>"""


JS = r"""
/* trade calculator */
let PLAYERS = __PLAYERS__, PICKMKT = __PICKMKT__;   // prices for the default scoring; swapped when it changes
const YEARS = __YEARS__, POW = __POW__;
const TRADE = {a:[], b:[]};
// Your own trade says You and They. A trade opened from someone's link says Side A and Side B, because the page
// can't know which side the reader is on, until they say so.
const MINE = {a:{end:'You', gets:'You get', wins:'You win', ahead:"You're ahead", to:'what you get'},
              b:{end:'They', gets:'They get', wins:'They win', ahead:"They're ahead", to:'what they get'}};
const SHARED = {a:{end:'A', gets:'Side A gets', wins:'Side A wins', ahead:'Side A is ahead', to:'what Side A gets'},
                b:{end:'B', gets:'Side B gets', wins:'Side B wins', ahead:'Side B is ahead', to:'what Side B gets'}};
let WHO = MINE;
function speak(who){
  WHO=who; ARM=null; document.getElementById('whose').hidden=who===MINE;
  document.querySelectorAll('#trade .side').forEach(sd=>{ const w=who[sd.dataset.side];
    sd.querySelector('h3 span').textContent=w.gets; sd.querySelector('input').setAttribute('aria-label',`${w.gets}: add a player or pick`); });
}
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
  const top=slotValue(PICKMKT[y0][1],0.5/teams);
  for(let r=1;r<=4;r++) for(let s=1;s<=teams;s++){
    const lab=r+'.'+String(s).padStart(2,'0');
    const v=slotValue(PICKMKT[y0][r],(s-0.5)/teams), k=(r-1)*teams+s-1;
    out.push({id:'p'+y0+'-'+lab, kind:'pick', name:y0+' '+lab, meta:'Round '+r, pos:null, v, round:r, year:+y0,
      more:k?`Experts: ${Math.round(100*v/top)}% of a 1.01. Past results: ${Math.round(DATA.teams[teams].index[k])}%.`:''});
  }
  YEARS.slice(1).forEach(yr=>{ const m=PICKMKT[String(yr)]; if(!m) return;
    for(let r=1;r<=4;r++) ['early','mid','late'].forEach((nm,j)=>out.push({id:'f'+yr+'-'+r+nm[0], kind:'pick', name:`${yr} ${nm} ${ROUND_NAME[r-1]}`, meta:'Round '+r, more:'Slot not known yet', pos:null, v:m[r][j], round:r, year:yr}));
  });
  return out;
}
function pct(x){ const d=Math.round((x-1)*100); return (d>0?'+':d<0?'−':'±')+Math.abs(d)+'%'; }
function playerAssets(){
  return PLAYERS.map((p,i)=>({id:'x'+i, kind:'player', name:p[0], pos:p[1], v:p[3],
    meta:`Age ${p[2].toFixed(0)}`, more:p[4]!=null?`market ${fmt(p[4])} · format ${pct(p[5])}`:''}));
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
  // "2028 1st" doesn't say which 1st, so offer the middle one first, not the dearest
  const h=hits[0];
  if(h && h.kind==='pick' && !/early|mid|late|\d\.\d/.test(q)){
    const same=hits.filter(a=>a.kind==='pick'&&a.year===h.year&&a.round===h.round), mid=same[Math.floor(same.length/2)];
    hits.splice(hits.indexOf(mid),1); hits.unshift(mid);
  }
  return hits.slice(0,30);
}
const ON={QB:'var(--on-qb)', RB:'var(--on-rb)', WR:'var(--on-wr)', TE:'var(--on-te)'};  // lettering that reads on each position colour
function tagHTML(a){
  return a.pos ? `<span class="tag" style="background:${COL[a.pos]};color:${ON[a.pos]}">${a.pos}</span>` : `<span class="tag" style="background:var(--ink);color:var(--on-pick)">PK</span>`;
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
// Ball radius goes with value, so ball area goes with value squared. A side's package value is the root of its summed
// squares, so whichever side has more ball on the beam is the side that wins. The best piece in the trade is drawn full size.
let ARM=null, ARMW=0;
function football(svg,x,y,fx,fy){
  const g=el('g',{transform:`translate(${x} ${y})`},svg), w=fx*.36;
  el('path',{d:`M${-fx} 0C${-fx*.55} ${-fy*1.33} ${fx*.55} ${-fy*1.33} ${fx} 0C${fx*.55} ${fy*1.33} ${-fx*.55} ${fy*1.33} ${-fx} 0Z`,fill:'var(--accent)'},g);
  let d=`M${-w} 0H${w}`; for(const t of [-.8,-.27,.27,.8]) d+=`M${w*t} ${-fy*.24}V${fy*.24}`;
  el('path',{d,stroke:'var(--lace)','stroke-width':fx/15.5,'stroke-linecap':'round'},g);
}
function ballName(a){
  const w=a.name.split(' ');
  if(a.kind==='pick') return w.length===2?w[1]:`${w[0]} ${w[2]}`;
  return a.name.replace(/ (Jr\.?|Sr\.?|I{2,3}|IV)$/,'').replace(/ (St\.) /,' $1\u00a0').split(' ').pop();
}
function drawBeam(tot){
  const svg=document.getElementById('tbeam'), W=Math.max(280,svg.parentNode.clientWidth), small=W<640;
  const rmax=small?60:90, fx=small?26:34, fy=small?14:19, H=2*rmax+fy*2+9+30, gy=H-3, cx=W/2, by=gy-2*fy-3, half=W/2-3;
  if(!ARM||ARMW!==W){
    svg.innerHTML=''; svg.setAttribute('viewBox',`0 0 ${W} ${H}`); ARMW=W;
    el('line',{x1:cx-half*.36,x2:cx+half*.36,y1:gy,y2:gy,stroke:'var(--line)','stroke-width':3,'stroke-linecap':'round'},svg);
    football(svg,cx,gy-fy-1,fx,fy);
    for(const [t,x] of [[WHO.a.end,0],[WHO.b.end,W]]) el('text',{x,y:12,class:'end',style:x?'text-anchor:end':''},svg).textContent=t;
    ARM=el('g',{class:'arm'},svg); ARM.style.transformOrigin=`${cx}px ${by}px`;
  }
  ARM.innerHTML='';
  el('line',{x1:cx-half,x2:cx+half,y1:by,y2:by,stroke:'var(--beam)','stroke-width':6,'stroke-linecap':'round'},ARM);
  const gap=small?3:5, room=half-(small?14:40), items={};
  const best=Math.max(3000,...[...TRADE.a,...TRADE.b].map(id=>ASSETS[id].v));
  let k=10000/best;
  for(const s of ['a','b']){
    items[s]=TRADE[s].map(id=>ASSETS[id]).sort((x,y)=>s==='a'?y.v-x.v:x.v-y.v);
    const need=items[s].reduce((n,a)=>n+2*rmax*a.v/10000,0), free=room-gap*Math.max(0,items[s].length-1);
    if(need*k>free) k=free/need;
  }
  for(const s of ['a','b']){
    const mid=cx+(s==='a'?-1:1)*half*.54;
    if(!items[s].length){
      const r=small?32:44, g=el('g',{class:'add'},ARM), y=by-4-r;
      el('circle',{cx:mid,cy:y,r,class:'slot'},g); el('path',{d:`M${mid-8} ${y}H${mid+8}M${mid} ${y-8}V${y+8}`,class:'plus'},g);
      g.addEventListener('click',()=>document.querySelector(`.side[data-side="${s}"] input`).focus()); continue;
    }
    const rs=items[s].map(a=>Math.max(2.5,rmax*k*a.v/10000)), w=rs.reduce((n,r)=>n+2*r,0)+gap*(rs.length-1);
    let x=Math.min(Math.max(mid-w/2, s==='a'?cx-half:cx+half-room), (s==='a'?cx-half+room:cx+half)-w);
    const names=[{x:s==='a'?24:W-28,y:12,w:56}], balls=rs.map((r,i)=>({r, y:by-3-r, x:x+r+rs.slice(0,i).reduce((n,q)=>n+2*q+gap,0)}));
    items[s].forEach((a,i)=>{
      const r=rs[i], y=by-3-r;
      el('circle',{cx:x+r,cy:y,r,fill:a.pos?COL[a.pos]:'var(--ink)'},ARM);
      const name=ballName(a), nw=name.length*7.6;
      if(nw<2*r-10) el('text',{x:x+r,y,fill:a.pos?ON[a.pos]:'var(--on-pick)'},ARM).textContent=name;
      else {
        // too long for its ball: the name goes above it, moved up until it clears the other balls and names
        const tx=Math.min(Math.max(x+r,nw/2+2),W-nw/2-2); let ty=y-r-10;
        const hits=()=>balls.some(b=>Math.hypot(Math.max(0,Math.abs(b.x-tx)-nw/2),Math.max(0,Math.abs(b.y-ty)-7))<b.r+1)
          || names.some(n=>Math.abs(n.x-tx)<(n.w+nw)/2+4&&Math.abs(n.y-ty)<15);
        while(hits()&&ty>-20) ty-=2;
        names.push({x:tx,y:ty,w:nw});
        el('text',{x:tx,y:ty,class:'out'},ARM).textContent=name;
        if(ty<y-r-14) el('line',{x1:x+r,x2:x+r,y1:ty+8,y2:y-r-2,stroke:'var(--pale)','stroke-width':1},ARM);
      }
      x+=2*r+gap;
    });
  }
  // the heavy end stops just short of the ground
  const m=Math.max(tot.a,tot.b), lean=m?(tot.b-tot.a)/m:0, most=Math.asin((2*fy-3)/half)*180/Math.PI;
  ARM.style.transform=`rotate(${(lean*most).toFixed(2)}deg)`;
}
function drawTrade(){
  rebuildAssets();
  { const t=DATA.teams[teams], y=YEARS[0], at=s=>ASSETS[`p${y}-1.${String(s).padStart(2,'0')}`].v, put=(id,v)=>{document.getElementById(id).textContent=Math.round(v)+'%';};
    put('px-expert',100*at(teams)/at(1)); put('px-ktc',t.ktc[teams-1]); put('px-past',t.index[teams-1]); }
  for(const k of ['a','b']) TRADE[k]=TRADE[k].filter(id=>ASSETS[id]);
  const tot={}, raw={};
  document.querySelectorAll('#trade .side').forEach(sd=>{
    const k=sd.dataset.side, ul=sd.querySelector('.assets'); ul.innerHTML='';
    const items=TRADE[k].map(id=>ASSETS[id]);
    raw[k]=items.reduce((s,a)=>s+a.v,0); tot[k]=pkg(items.map(a=>a.v));
    if(!items.length){ const li=document.createElement('li'); li.className='empty'; li.textContent='Nothing yet.'; ul.appendChild(li); }
    items.forEach(a=>{
      const li=document.createElement('li');
      li.innerHTML=`${tagHTML(a)}<span class="nm"><b></b><small></small><small class="ex"></small></span><span class="v">${fmt(a.v)}</span><button type="button">×</button>`;
      li.querySelector('button').setAttribute('aria-label',`Remove ${a.name}`);
      li.querySelector('b').textContent=a.name; li.querySelector('small').textContent=a.meta; li.querySelector('.ex').textContent=a.more;
      li.querySelector('button').addEventListener('click',()=>{ TRADE[k]=TRADE[k].filter(x=>x!==a.id); drawTrade(); });
      ul.appendChild(li);
    });
    sd.querySelector('[data-tot]').textContent=fmt(tot[k]);
    sd.querySelector('[data-adj]').innerHTML = items.length>1 ? `<b>${fmt(raw[k])}</b> added up, counts as <b>${fmt(tot[k])}</b>. <button type="button" class="why" aria-controls="twhy">Why?</button>` : '';
  });
  const A=tot.a, B=tot.b, say=document.getElementById('tsay'), sub=document.getElementById('tsub');
  drawBeam(tot);
  document.querySelectorAll('#trade .side').forEach(sd=>sd.classList.remove('win'));
  sub.textContent='';
  const evBox=document.getElementById('tevens'), evList=document.getElementById('tevens-list'); evBox.hidden=true; evList.innerHTML='';
  if(!(TRADE.a.length>1||TRADE.b.length>1)) document.getElementById('twhy').hidden=true;
  if(!TRADE.a.length && !TRADE.b.length) say.textContent='Add a trade.';
  else if(!TRADE.a.length || !TRADE.b.length) say.textContent=`Now add ${WHO[TRADE.a.length?'b':'a'].to}.`;
  else {
    const gap=Math.abs(A-B), p=100*gap/Math.max(A,B), w=A>B?'a':'b', l=w==='a'?'b':'a';
    if(p<5){ say.textContent='Fair trade.'; sub.textContent=fmt(gap)==='0'?'Dead even.':`${WHO[A>B?'a':'b'].ahead} by ${fmt(gap)}, ${p<1?'less than 1':'about '+Math.round(p)}%.`; }
    else {
      say.textContent=`${WHO[w].wins} by ${fmt(gap)}.`;
      document.querySelector(`#trade .side[data-side="${w}"]`).classList.add('win');
      sub.textContent=`${WHO[w].gets} ${Math.round(100*gap/Math.min(A,B))}% more.`;
      const ev=evenUps(l, Math.max(A,B));
      if(ev.length){
        evBox.hidden=false; document.getElementById('tevens-lab').textContent=`To even it up, add one of these to ${WHO[l].to}:`;
        ev.forEach(({a,d})=>{
          const b=document.createElement('button'); b.type='button';
          b.innerHTML=`${tagHTML(a)}<span class="nn"></span><span class="v">${fmt(a.v)}</span>`;
          b.querySelector('.nn').textContent=a.name;
          b.setAttribute('aria-label',`Add ${a.name} to ${WHO[l].to}`);
          b.addEventListener('click',()=>{ TRADE[l].push(a.id); drawTrade(); });
          evList.appendChild(b);
        });
      }
    }
  }
  document.getElementById('mini').textContent=TRADE.a.length&&TRADE.b.length?say.textContent:'';
  saveTrade();
}
// pick ids contain a dot ("p2027-1.04"), so it's swapped for "_" in the link
const enc=id=>id.replace('.','_'), dec=id=>id.replace('_','.');
function saveTrade(){
  const s=['a','b'].map(k=>TRADE[k].map(enc).join('.')).join('~'), u=new URL(location.href);
  if(TRADE.a.length||TRADE.b.length) u.searchParams.set('trade',s); else u.searchParams.delete('trade');
  try{ if(WHO===MINE) sessionStorage.setItem('mytrade',s); else sessionStorage.removeItem('mytrade'); }catch(e){}   // so a reload still says You
  saveLeague(u);   // the same trade is worth something else in another league
  history.replaceState(null,'',u);
}
function loadTrade(){
  const s=new URLSearchParams(location.search).get('trade'); if(!s) return;
  const [a,b]=s.split('~'); TRADE.a=(a||'').split('.').filter(Boolean).map(dec); TRADE.b=(b||'').split('.').filter(Boolean).map(dec);
  let mine=null; try{ mine=sessionStorage.getItem('mytrade'); }catch(e){}
  if(mine!==s) speak(SHARED);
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
  // on a phone, bring the search box to the top so the keyboard doesn't cover the list
  inp.addEventListener('focus',()=>{ if(innerWidth<=640) sd.scrollIntoView({block:'start'}); });
  inp.addEventListener('blur',()=>setTimeout(close,120));
});
document.querySelector('#trade .sides').addEventListener('click',e=>{ if(e.target.closest('.why')){ const w=document.getElementById('twhy'); w.hidden=!w.hidden; } });
document.getElementById('tswap').addEventListener('click',()=>{ [TRADE.a,TRADE.b]=[TRADE.b,TRADE.a]; drawTrade(); });
document.getElementById('tclear').addEventListener('click',()=>{ TRADE.a=[]; TRADE.b=[]; speak(MINE); drawTrade(); });
document.getElementById('whose').addEventListener('click',e=>{
  const s=e.target.dataset.mine; if(!s) return;
  if(s==='b') [TRADE.a,TRADE.b]=[TRADE.b,TRADE.a];
  speak(MINE); drawTrade();
});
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
