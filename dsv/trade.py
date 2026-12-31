"""The trade calculator section of the project page.

Prices are on our own 0-10,000 scale (dsv/scale.py). They come from output/prices.json (dsv/prices.py): our own
order of the players, the experts' order, and our own price for each rookie pick, for every scoring format.

A side is scored as a package, not a plain sum, so three average players don't add up to a star: the package value is
(sum of value^2)^(1/2). A price is the square root of the points it stands for, so this is the same as adding up points.
One-for-one trades are unaffected.
"""
import datetime as dt
import json

import settings
from . import forecast, myleague, scale
from .data import ROOT
from .prices import INPUTS

PRICES_JSON = ROOT / "output" / "prices.json"
OLD_LINKS = ROOT / "data" / "review" / "old_link_ids.json"
PACKAGE_POWER = 2.0
# the trade a first-time visitor sees, by Sleeper ID: Justin Jefferson for Breece Hall and next-but-one year's 1st
EXAMPLE = {"a": ["s6794"], "b": ["s8155", f"f{settings.PICK_YEARS[1]}-1m"]}


def prices() -> dict:
    return json.loads(PRICES_JSON.read_text())


def on_page() -> dict:
    """The prices the calculator uses. FantasyPros's own prices are only needed to build the page."""
    P = prices()
    return {**P, "formats": {k: {"o": f["o"], "picks": f["picks"]} for k, f in P["formats"].items()}}


def day(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


CSS = myleague.CSS + r"""
/* the beam: every piece is a ball on a seesaw that pivots on a football */
.how{color:var(--muted);text-align:center;font-size:1rem;line-height:1.4;margin:22px auto 0;max-width:72ch;text-wrap:balance}
.eg{text-align:center;max-width:62ch;margin:0 auto}.eg p{margin:0;line-height:1.45;text-wrap:balance}
.eg button{font:600 .95rem var(--font);color:var(--ink);background:none;border:0;padding:0 4px;min-height:44px;cursor:pointer;text-decoration:underline;text-decoration-color:var(--pale);text-underline-offset:5px}.eg button:hover{text-decoration-color:var(--ink);text-decoration-thickness:2px}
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
.from{margin:-2px 0 10px;color:var(--muted);font-size:.95rem;display:flex;align-items:center;gap:8px;min-width:0}
#trade .sides{position:relative;display:grid;grid-template-columns:1fr 1fr;gap:0 72px;margin:22px 0 0}
.side{min-width:0;display:grid;grid-template-rows:subgrid;grid-row:span 5;scroll-margin-top:84px}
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
.assets li .nm small.off{font-weight:700;color:var(--ink)}.assets li .nm small.off:empty{display:none}
.evens{margin:22px 0 0}
.evens .lab{font-weight:700;margin:0}.evens .note{margin:2px 0 10px}.evens .note:empty{display:none}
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
.how{font-size:.94rem;margin-top:16px}.beam{margin-top:10px}.verdict-box{padding-top:8px}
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
.assets li .nm small.ex:empty{display:none}.assets li .nm small.off{grid-area:4/1/5/4}
.evens .chips{grid-template-columns:1fr 1fr}
.evens button{flex-wrap:wrap;gap:0 8px;padding:9px 10px;align-content:center}
.evens button .tag{grid-row:1/3}
.evens button{display:grid;grid-template-columns:32px minmax(0,1fr)}
.evens button .v{margin:0;grid-column:2;font-size:.9rem}
.trade-tools{gap:0 18px}
}
"""


def by_hand(P: dict) -> str:
    name = {p[0]: p[1] for p in P["players"]}
    if not P["by_hand"]:
        return ""
    who = [name[i] for i in P["by_hand"]]
    names = who[0] if len(who) == 1 else ", ".join(who[:-1]) + " and " + who[-1]
    return f'''<p class="note">{names} {"was" if len(who) == 1 else "were"} priced one by one instead. They have no team, and neither our numbers nor FantasyPros's rankings account for that well.</p>'''


def html() -> str:
    P = prices()
    ph = "Player or pick"
    side = lambda k, name: f"""<div class="side" data-side="{k}">
<h3><span>{name}</span><span class="tot num" data-tot="{k}">0</span></h3>
<p class="adj" data-adj="{k}"></p>
<p class="from" data-from="{k}" hidden></p>
<div class="find"><input type="text" role="combobox" aria-expanded="false" aria-autocomplete="list" aria-controls="opts{k}"
autocomplete="off" spellcheck="false" placeholder="{ph}" aria-label="{name}: add a player or pick">
<ul class="opts" id="opts{k}" role="listbox"></ul></div>
<ul class="assets"></ul></div>"""
    sc = json.loads(scale.SCALE.read_text())
    at = lambda place: f"{round(sc['price'][place - 1], -2):,.0f}"
    first = json.loads(INPUTS.read_text())["formats"][settings.format_key(*settings.DEFAULT_FORMAT)]["first"]
    low, high = (f"{round(float(scale.TOP * (x / sc['points'][0]) ** 0.5), -2):,.0f}" for x in first)
    two = int(round((2 * 5000 ** PACKAGE_POWER) ** (1 / PACKAGE_POWER), -1))
    return f"""
<section id="trade">
<h2 class="sr">Who wins the trade?</h2>
{myleague.HTML}
<div class="eg" id="eg" hidden><p><b>Example trade.</b> <span id="eg-say"></span></p><button type="button" id="eg-clear">Clear it and check your own</button></div>
<p class="whose" id="whose" hidden><span>Someone shared this trade.</span> <button type="button" data-mine="a">I'm Side A</button><button type="button" data-mine="b">I'm Side B</button></p>
<div class="beam" aria-hidden="true"><svg id="tbeam"></svg></div>
<div class="verdict-box" aria-live="polite">
<p class="say" id="tsay">Add a trade.</p>
<p class="sub" id="tsub"></p>
</div>
<p class="how">Type a player's name, or a pick in the draft of new NFL players (rookies) that dynasty leagues hold each year. 1.04 means round 1, pick 4. For a later year, type something like 2028 1st, which counts as a middle first-round pick. Prices run from 0 to 10,000.</p>
<div class="sides">{side("a", "You get")}{side("b", "They get")}</div>
<p class="twhy" id="twhy" hidden>Several average players don't add up to a star, so each extra piece counts for less than its full price. Two players worth 5,000 each count as about {two:,}, not 10,000. That's because prices are the square root of points: a player at 5,000 is expected to bring a quarter of the points of one at 10,000, not half. One-for-one trades aren't affected. The price doesn't include the roster spots that extra players take up, so if you'd have to drop someone good, count that yourself.</p>
<div class="evens" id="tevens" hidden><p class="lab" id="tevens-lab"></p><p class="note" id="tevens-note"></p><div class="chips" id="tevens-list"></div></div>
<div class="trade-tools"><button type="button" id="tswap">Swap sides</button><button type="button" id="tclear">Clear</button><button type="button" id="tcopy">Copy link to this trade</button></div>
{myleague.TABLE}
<div class="trade-notes">
<p>A gap under 5% is even. Prices for the top {forecast.TOP} players are mostly an opinion: an AI review from {day(P["review"])}, updated with FantasyPros's {day(P["listed"])} rankings. Below that they come from our own numbers. Teams and injuries were checked on {day(P["checked"])}.</p>
<details><summary>How picks are priced</summary><div><p>Pick prices are this page's own. They come from what the rookies taken at each pick in the 14 drafts from 2010 to 2023 went on to score over their first six seasons, so they can be compared with players. Seasons the newer rookies haven't played yet are estimated, and so is the draft order before 2020.</p>
<p>A 2028 pick is expected to bring 85% of the points of the same 2027 pick, and a 2029 pick 85% of that, because you wait longer. In price, that's about 8% less each year.</p>
<p>They assume a normal class. They don't know if 2027 or 2028 looks strong or weak, so adjust if you have a view. And 14 drafts can't settle it: with this page's usual scoring, the 1.01 could fairly be anywhere from about {low} to {high}.</p></div></details>
<details><summary>Where the values come from</summary><div>
<p class="note">Values run from 0 to about 10,000. An AI review ranked the players on role, efficiency, age, health, trade market and scoring, for a 10-team
superflex league with full PPR, +0.5 for tight ends and 6-point passing TDs. It's an opinion, so it can't be tested on past seasons.</p>
<p class="note">We also have our own numbers. They look at each player's age, position, draft pick, games, usage and efficiency over the last three seasons, and at what similar players since 2012 went on to score. Among the review's top {forecast.TOP} players they count for a quarter of the order.
The other {sum(not p[7] for p in P["players"])} players are ordered by those numbers alone. On past seasons that did as well as FantasyPros's rankings there, not better. <a href="testing.html#tried">What we tested</a>.</p>
<p class="note">The review isn't redone every week. When this page is updated in between, each top-{forecast.TOP} player's price moves by about the same percentage as FantasyPros's superflex rankings have moved him, so news about injuries and jobs gets in.
If FantasyPros comes toward this page's price, it stays where it is until they meet. The FantasyPros list this starts from is five days older than the review, so some news may be counted twice.
FantasyPros averages the rankings of many fantasy football writers, and DynastyProcess collects that average every Friday. Its list also decides which lesser-known players are included here.
Their prices follow what they do on the field, so news like a new starting job reaches them more slowly.</p>
{by_hand(P)}
<p class="note">The price scale is this page's own. After each season from {sc["seasons"][0]} to {sc["seasons"][1]}, players were ranked by what similar players had gone on to score. Then we looked at what the player at each place did over his next six seasons.
The first place is 10,000 and the rest follow a smooth curve through those results: the 24th is about {at(24)}, the 50th {at(50)} and the 100th {at(100)}. Until 26 December 2026 the scale came from KeepTradeCut. Picks sit on the same price scale, at the points their rookies are expected to bring.
League size doesn't change player values.</p>
<p class="note">When you change the scoring, each player moves by what his own catches over the last two seasons gain or lose, compared with a free player at his position.
Picks move by what the scoring would have done to the rookies taken there. In past seasons this was closer to what happened than ignoring the scoring, but most of the gain came from the player's position.
It hasn't been checked against real trades in those formats.</p>
<p class="note">A side with several pieces counts as the square root of its squared values added together. The balls on the beam show this: a bigger ball is a more valuable piece in that trade.</p>
</div></details>
</div>
</section>"""


JS = r"""
/* trade calculator */
const LATER = __LATER__;           // points next year count this much of points this year
const PRICES = __PRICES__, OLD_IDS = __OLD_IDS__, YEARS = __YEARS__, POW = __POW__;
let PLAYERS = [], ROOKIES = [];   // for the scoring on show. ROOKIES: what the 1st, 2nd, 3rd ... rookie of a draft costs
// a player: [Sleeper ID, name, position, birth date, age if that's unknown, team, injury, in the review, [points a game without catches, catches a game, games]]
function usePrices(ppr,tep){
  ROOKIES=PRICES.formats[`ppr${ppr}-tep${tep}`].picks; PLAYERS=pricedPlayers(ppr,tep);
}
// gone: out for longer than a week, so not in this season's lineup
function pricedPlayers(ppr,tep){
  const f=PRICES.formats[`ppr${ppr}-tep${tep}`];
  return PRICES.players.map((p,i)=>({id:'s'+p[0], name:p[1], pos:p[2], age:ageOf(p), team:p[5], hurt:HURT[p[6]]||'', gone:['IR','PUP','DNR','Sus'].includes(p[6]), rated:p[7],
    ppg:p[8][0]+p[8][1]*(+ppr+(p[2]==='TE'?+tep:0)), games:p[8][2], v:f.o[i]}));
}
// "Out this week" is only true for about a week after the teams and injuries were checked
const HURT = Date.now()-Date.parse(PRICES.checked)>8*864e5 ? {} : {IR:'On injured reserve', Out:'Out this week', Doubtful:'Doubtful this week', Questionable:'Questionable this week', PUP:"Can't play yet (PUP list)", Sus:'Suspended', DNR:'Out for the season'};
function ageOf(p){
  if(!p[3]) return p[4]==null?null:Math.floor(p[4]);
  const [y,m,d]=p[3].split('-').map(Number), n=new Date();
  return n.getFullYear()-y-((n.getMonth()+1)*100+n.getDate()<m*100+d?1:0);
}
const about=p=>[p.team||'No team',p.age==null?'':'age '+p.age].filter(Boolean).join(', ');
const TRADE = {a:[], b:[]};
// Your own trade says You and They. A trade opened from someone's link says Side A and Side B, because the page
// can't know which side the reader is on, until they say so.
const MINE = {a:{end:'You', gets:'You get', wins:'You win', ahead:"You're ahead", to:'what you get'},
              b:{end:'They', gets:'They get', wins:'They win', ahead:"They're ahead", to:'what they get'}};
const SHARED = {a:{end:'A', gets:'Side A gets', wins:'Side A wins', ahead:'Side A is ahead', to:'what Side A gets'},
                b:{end:'B', gets:'Side B gets', wins:'Side B wins', ahead:'Side B is ahead', to:'what Side B gets'}};
let WHO = MINE;
// a first-time visitor sees a finished trade. EG is true until they change it, clear it or load a league, and it never goes in the link
const EXAMPLE = __EXAMPLE__;
let EG = false;
function dropExample(){ if(!EG) return; EG=false; TRADE.a=[]; TRADE.b=[]; }
function drawExample(){
  document.getElementById('eg').hidden=!EG; if(!EG) return;
  const say=id=>{ const a=ASSETS[id]; return a.kind==='pick'?`a ${a.year} ${['first','second','third','fourth'][a.round-1]}-round draft pick`:a.name; };
  const list=k=>TRADE[k].map(say).join(' and ');
  document.getElementById('eg-say').textContent=`You get ${list('a')}. They get ${list('b')}.`;
}
function speak(who){
  WHO=who; ARM=null; document.getElementById('whose').hidden=who===MINE;
  document.querySelectorAll('#trade .side').forEach(sd=>{ const w=who[sd.dataset.side];
    sd.querySelector('h3 span').textContent=w.gets; sd.querySelector('input').setAttribute('aria-label',`${w.gets}: add a player or pick`); });
}
const ROUND_NAME = ['1st','2nd','3rd','4th'];
function pickAssets(){
  const out=[], pts=k=>ROOKIES[k]**2;    // points go up with the square of the price
  for(let r=1;r<=4;r++) for(let s=1;s<=teams;s++){
    const lab=r+'.'+String(s).padStart(2,'0'), k=(r-1)*teams+s-1;
    out.push({id:'p'+YEARS[0]+'-'+lab, kind:'pick', name:YEARS[0]+' '+lab, meta:'Round '+r, pos:null, v:ROOKIES[k], round:r, year:YEARS[0],
      more:k?`${Math.round(100*pts(k)/pts(0))}% of the points of a 1.01`:''});
  }
  return [...out,...futurePicks(ROOKIES,teams)];
}
function futurePicks(rookies,size){
  const out=[], pts=k=>rookies[k]**2, cut=[0,1,2,3].map(j=>Math.round(size*j/3));
  // an early, mid or late pick is the average of its third of the round, in points. Next year's picks are listed by slot,
  // so its early, mid and late ones only show up in a loaded league
  YEARS.forEach((yr,i)=>{
    for(let r=1;r<=4;r++) ['early','mid','late'].forEach((nm,j)=>{
      let sum=0; for(let s=cut[j];s<cut[j+1];s++) sum+=pts((r-1)*size+s);
      const v=Math.round(Math.sqrt(sum/(cut[j+1]-cut[j])*LATER**i));
      out.push({id:'f'+yr+'-'+r+nm[0], kind:'pick', hide:!i, name:`${yr} ${nm} ${ROUND_NAME[r-1]}`, meta:'Round '+r, more:'Slot not known yet', pos:null, v, round:r, year:yr}); });
  });
  return out;
}
function playerAssets(){ return PLAYERS.map(p=>({...p, kind:'player', meta:about(p), more:p.hurt})); }
let ASSETS={};
function rebuildAssets(){ ASSETS={}; for(const a of [...playerAssets(), ...pickAssets()]) ASSETS[a.id]=a; }
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/['\u2018\u2019`]|\.(?!\d)/g,'').replace(/[^a-z0-9. ]/g,' ').replace(/\s+/g,' ').trim();
const CLUB={ARI:'cardinals',ATL:'falcons',BAL:'ravens',BUF:'bills',CAR:'panthers',CHI:'bears',CIN:'bengals',CLE:'browns',DAL:'cowboys',DEN:'broncos',DET:'lions',GB:'packers',HOU:'texans',IND:'colts',JAX:'jaguars',KC:'chiefs',LV:'raiders',LAC:'chargers',LAR:'rams',MIA:'dolphins',MIN:'vikings',NE:'patriots',NO:'saints',NYG:'giants',NYJ:'jets',PHI:'eagles',PIT:'steelers',SF:'49ers',SEA:'seahawks',TB:'buccaneers bucs',TEN:'titans',WAS:'commanders'};
const SAME={jsn:'jaxon smith njigba',cmc:'christian mccaffrey',arsb:'amon ra st brown'};
// picks also match "pick", "round 2" and "2nd", so "2028 1st" or "2nd" find them
const hay=a=>a.hay||(a.hay=norm(a.name+' '+(a.kind==='pick'?`pick round ${a.round} ${ROUND_NAME[a.round-1]}`:`${a.pos} ${a.team} ${CLUB[a.team]||''}`)));
// a slot like 2027 1.04 exists once. "2028 mid 1st" doesn't, so it can be added again
const taken=id=>id[0]!=='f'&&(TRADE.a.includes(id)||TRADE.b.includes(id));
function search(q){
  q=norm(q); q=SAME[q]||q; if(!q) return [];
  const terms=q.replace(/\bfirst\b/g,'1st').replace(/\bsecond\b/g,'2nd').replace(/\bthird\b/g,'3rd').replace(/\bfourth\b/g,'4th').replace(/\bpicks\b/g,'pick').split(' ');
  const hits=Object.values(ASSETS).filter(a=>!a.hide && (EG||!taken(a.id)) && !(a.kind==='pick'&&noPicks()) && terms.every(t=>hay(a).includes(t)));
  hits.sort((x,y)=>(norm(x.name).startsWith(q)?0:1)-(norm(y.name).startsWith(q)?0:1) || y.v-x.v);
  // "2028 1st" doesn't say which 1st, so offer the middle one first, not the dearest
  const h=hits[0];
  if(h && h.kind==='pick' && !/early|mid|late|\d\.\d/.test(q)){
    const same=hits.filter(a=>a.kind==='pick'&&a.year===h.year&&a.round===h.round), mid=same[Math.floor(same.length/2)];
    hits.splice(hits.indexOf(mid),1); hits.unshift(mid);
  }
  return hits.slice(0,30);
}
// how many letters apart two words are
function apart(a,b){
  let row=[...Array(b.length+1).keys()];
  for(let i=1;i<=a.length;i++){ let up=row[0]; row[0]=i;
    for(let j=1;j<=b.length;j++){ const was=row[j]; row[j]=Math.min(row[j]+1,row[j-1]+1,up+(a[i-1]!==b[j-1])); up=was; } }
  return row[b.length];
}
function nearly(q){
  q=norm(q); if(q.length<4||/\d/.test(q)) return [];
  const most=q.length<6?1:q.length<12?2:3;
  return Object.values(ASSETS).filter(a=>a.pos&&(EG||!taken(a.id))).map(a=>{ const n=norm(a.name), w=n.split(' ');
    return {a, d:Math.min(apart(q,n), ...(q.includes(' ')?[]:w.filter(x=>x.length>3).map(x=>apart(q,x))))}; })
    .filter(x=>x.d<=most).sort((x,y)=>x.d-y.d||y.a.v-x.a.v).slice(0,5).map(x=>x.a);
}
const ON={QB:'var(--on-qb)', RB:'var(--on-rb)', WR:'var(--on-wr)', TE:'var(--on-te)'};  // lettering that reads on each position colour
function tagHTML(a){
  return a.pos ? `<span class="tag" style="background:${COL[a.pos]};color:${ON[a.pos]}">${a.pos}</span>` : `<span class="tag" style="background:var(--ink);color:var(--on-pick)">PK</span>`;
}
function fmt(v){ return Math.round(v).toLocaleString('en-US'); }
// a side's value as a package: three average players don't add up to a star
function pkg(vals){ return vals.length ? Math.pow(vals.reduce((s,v)=>s+Math.pow(v,POW),0),1/POW) : 0; }
// which piece of its team each piece in the trade is. Two of a team's picks can look the same, so FROM keeps whose was chosen
const FROM={};
function owned(s){
  const team=rosterFor(s); if(!team) return null;
  const free=[...team.have], want={}, take=f=>{ const i=free.findIndex(f); return i<0?null:free.splice(i,1)[0]; };
  for(const id in FROM[s]||{}) want[id]=[...FROM[s][id]];
  const got=TRADE[s].map(id=>{ const f=want[id]&&want[id].shift(); return f?take(h=>h.id===id&&h.from===f):null; });
  TRADE[s].forEach((id,i)=>{ got[i]=got[i]||take(h=>h.id===id); });
  return {got, free};
}
function put(s,a){ EG=false; TRADE[s].push(a.id); if(a.from){ FROM[s]=FROM[s]||{}; (FROM[s][a.id]=FROM[s][a.id]||[]).push(a.from); } }
function evenUps(short, target){
  // players and picks that make it a fair trade when added to the short side (counted as a package, like the totals).
  // With a league loaded, only what that team has. Otherwise mostly players and a couple of picks.
  const base=TRADE[short].map(id=>ASSETS[id].v), theirs=rosterFor(short);
  const pool=theirs?left(short):Object.values(ASSETS).filter(a=>!a.hide&&!taken(a.id)&&!(a.kind==='pick'&&noPicks()));
  const fits=pool.map(a=>({a, d:(pkg([...base,a.v])-target)/target})).filter(x=>Math.abs(x.d)<0.05).sort((x,y)=>Math.abs(x.d)-Math.abs(y.d));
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
  for(const k of ['a','b']) TRADE[k]=TRADE[k].filter(id=>ASSETS[id]);
  const tot={}, raw={};
  document.querySelectorAll('#trade .side').forEach(sd=>{
    const k=sd.dataset.side, ul=sd.querySelector('.assets'); ul.innerHTML='';
    const items=TRADE[k].map(id=>ASSETS[id]), own=owned(k);
    raw[k]=items.reduce((s,a)=>s+a.v,0); tot[k]=pkg(items.map(a=>a.v));
    if(!items.length){ const li=document.createElement('li'); li.className='empty'; li.textContent='Nothing yet.'; ul.appendChild(li); }
    items.forEach((a,at)=>{
      const li=document.createElement('li');
      li.innerHTML=`${tagHTML(a)}<span class="nm"><b></b><small></small><small class="ex"></small><small class="off"></small></span><span class="v">${fmt(a.v)}</span><button type="button">×</button>`;
      li.querySelector('button').setAttribute('aria-label',`Remove ${a.name}`);
      li.querySelector('b').textContent=a.name; li.querySelector('small').textContent=a.meta; li.querySelector('.ex').textContent=own&&own.got[at]&&own.got[at].from?own.got[at].from[0].toUpperCase()+own.got[at].from.slice(1):a.more;
      if(own&&!own.got[at]) li.querySelector('.off').textContent='Not on this team';
      li.querySelector('button').addEventListener('click',()=>{
        EG=false; TRADE[k].splice(at,1); const f=FROM[k]&&FROM[k][a.id]; if(f&&own&&own.got[at]&&f.includes(own.got[at].from)) f.splice(f.indexOf(own.got[at].from),1);
        drawTrade(); (sd.querySelectorAll('.assets button')[Math.min(at,items.length-2)]||sd.querySelector('input')).focus({preventScroll:true}); });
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
    if(p<5){ say.textContent='Fair trade.'; sub.textContent=fmt(gap)==='0'?'Dead even.':`${WHO[w].ahead} by ${p<1?'less than 1':'about '+Math.round(p)}%.`; }
    else {
      say.textContent=`${WHO[w].wins} by ${Math.round(100*gap/Math.min(A,B))}%.`;
      document.querySelector(`#trade .side[data-side="${w}"]`).classList.add('win');
      sub.textContent=`${WHO.a.gets} ${fmt(A)} of value. ${WHO.b.gets} ${fmt(B)}.`;
      const ev=evenUps(l, Math.max(A,B));
      const lab=document.getElementById('tevens-lab'), note=document.getElementById('tevens-note'), own=rosterFor(l);
      evBox.hidden=false; note.textContent='';
      if(!ev.length) lab.textContent=own?`Nothing else ${l==='a'?'they have':'you have'} evens this out on its own.`:`No single player${noPicks()?'':' or pick'} evens this out.`;
      else {
        lab.textContent=`To even it up, add one of these to ${WHO[l].to}:`;
        note.textContent=`Extra pieces count for less than their full price, so it takes more than the ${fmt(gap)} gap.`;
        ev.forEach(({a,d})=>{
          const b=document.createElement('button'); b.type='button';
          b.innerHTML=`${tagHTML(a)}<span class="nn"></span><span class="v">${fmt(a.v)}</span>`;
          const nm=a.name+(a.from?` (${a.from})`:'');
          b.querySelector('.nn').textContent=nm;
          b.setAttribute('aria-label',`Add ${nm} to ${WHO[l].to}`);
          b.addEventListener('click',()=>{ put(l,a); drawTrade(); document.getElementById('tcopy').focus({preventScroll:true}); });
          evList.appendChild(b);
        });
      }
    }
  }
  drawLeague(); drawExample();
  document.getElementById('mini').textContent=TRADE.a.length&&TRADE.b.length?say.textContent:'';
  saveTrade();
}
// pick ids contain a dot ("p2027-1.04"), so it's swapped for "_" in the link
const enc=id=>id.replace('.','_'), dec=id=>id.replace('_','.');
function saveTrade(){
  if(EG){ const u=new URL(location.href); saveLeague(u); history.replaceState(null,'',u); return; }
  const s=['a','b'].map(k=>TRADE[k].map(enc).join('.')).join('~'), u=new URL(location.href);
  if(TRADE.a.length||TRADE.b.length) u.searchParams.set('trade',s); else u.searchParams.delete('trade');
  try{ if(WHO===MINE) sessionStorage.setItem('mytrade',s); else sessionStorage.removeItem('mytrade'); }catch(e){}   // so a reload still says You
  saveLeague(u);   // the same trade is worth something else in another league
  history.replaceState(null,'',u);
}
function loadTrade(){
  const s=new URLSearchParams(location.search).get('trade');
  if(!s){
    let seat=null; try{ seat=localStorage.getItem('league'); }catch(e){}
    if(!seat){ TRADE.a=[...EXAMPLE.a]; TRADE.b=[...EXAMPLE.b]; EG=true; }
    return;
  }
  // links made before 26 December 2026 have a player's place on the list at the time (x6) instead of his ID
  const ids=t=>(t||'').split('.').filter(Boolean).map(dec).map(id=>id[0]==='x'?'s'+OLD_IDS[+id.slice(1)]:id);
  const [a,b]=s.split('~'); TRADE.a=ids(a); TRADE.b=ids(b);
  let mine=null; try{ mine=sessionStorage.getItem('mytrade'); }catch(e){}
  if(mine!==s) speak(SHARED);
}
document.querySelectorAll('#trade .side').forEach(sd=>{
  const k=sd.dataset.side, inp=sd.querySelector('input'), ul=sd.querySelector('.opts');
  let res=[], sel=-1, hd='';
  const close=()=>{ ul.classList.remove('open'); inp.setAttribute('aria-expanded','false'); sel=-1; };
  const add=a=>{ dropExample(); put(k,a); inp.value=''; res=[]; close(); drawTrade(); inp.focus({preventScroll:true}); };
  const paint=()=>{
    document.getElementById('lg-live').textContent=hd;
    ul.innerHTML='';
    if(hd){ const li=document.createElement('li'); li.className='hd'; li.textContent=hd; ul.appendChild(li); }
    res.forEach((a,i)=>{
      const li=document.createElement('li'); li.setAttribute('role','option'); li.id=`o${k}${i}`; li.setAttribute('aria-selected', i===sel);
      li.innerHTML=`${tagHTML(a)}<span><span class="nn"></span> <span class="m"></span></span><span class="v">${fmt(a.v)}</span>`;
      li.querySelector('.nn').textContent=a.name; li.querySelector('.m').textContent=a.from||a.meta;
      li.addEventListener('mousedown',e=>e.preventDefault()); li.addEventListener('click',()=>add(a));
      ul.appendChild(li);
    });
    ul.classList.toggle('open', !!(hd||res.length)); inp.setAttribute('aria-expanded', ul.classList.contains('open'));
    if(sel>=0){ inp.setAttribute('aria-activedescendant',`o${k}${sel}`); const on=ul.children[sel+(hd?1:0)]; on&&on.scrollIntoView({block:'nearest'}); }
    else inp.removeAttribute('aria-activedescendant');
  };
  // with a league loaded, an empty box lists that team, and its players come first in a search
  const look=()=>{
    const q=inp.value.trim(), team=rosterFor(k); hd='';
    if(!q){ res=team?left(k):[]; sel=-1; if(team&&!res.length) hd='Nothing left on this team'; }
    else {
      res=search(q);
      if(team){ const own=left(k).filter(a=>res.some(r=>r.id===a.id)||norm(q).split(' ').every(t=>hay(a).includes(t))), ids=new Set(own.map(a=>a.id)); res=[...own,...res.filter(a=>!ids.has(a.id))]; }
      const there=!res.length&&[...TRADE.a,...TRADE.b].map(id=>ASSETS[id]).find(a=>norm(q).split(' ').every(t=>hay(a).includes(t)));
      if(there) hd=`${there.name} is already in this trade.`;
      else if(!res.length&&noPicks()&&/\d|\b(pick|first|second|third|fourth)/.test(norm(q))) hd="Redraft leagues don't have rookie picks.";
      else if(!res.length){ res=nearly(q); hd=res.length?'Did you mean':`No match. The list has the top ${Math.floor(PLAYERS.length/50)*50} or so players.`; }
      sel=res.length?0:-1;
    }
    paint();
  };
  inp.addEventListener('input',look);
  inp.addEventListener('keydown',e=>{
    if(e.key==='ArrowDown'){ e.preventDefault(); if(res.length){ sel=(sel+1)%res.length; paint(); } }
    else if(e.key==='ArrowUp'){ e.preventDefault(); if(res.length){ sel=(sel-1+res.length)%res.length; paint(); } }
    else if(e.key==='Enter'){ if(sel>=0&&res[sel]){ e.preventDefault(); add(res[sel]); } }
    else if(e.key==='Escape'){ close(); }
  });
  // on a phone, bring the search box to the top so the keyboard doesn't cover the list
  inp.addEventListener('focus',()=>{ if(innerWidth<=640) sd.scrollIntoView({block:'start'}); if(rosterFor(k)) look(); });
  inp.addEventListener('click',()=>{ if(rosterFor(k)&&!ul.classList.contains('open')) look(); });
  inp.addEventListener('blur',()=>setTimeout(close,120));
});
document.querySelector('#trade .sides').addEventListener('click',e=>{ if(e.target.closest('.why')){ const w=document.getElementById('twhy'); w.hidden=!w.hidden; } });
document.getElementById('tswap').addEventListener('click',()=>{ [TRADE.a,TRADE.b]=[TRADE.b,TRADE.a]; drawTrade(); });
document.getElementById('tclear').addEventListener('click',()=>{ EG=false; TRADE.a=[]; TRADE.b=[]; speak(MINE); drawTrade(); });
document.getElementById('eg-clear').addEventListener('click',()=>{ dropExample(); drawTrade(); document.querySelector('.side input').focus(); });
document.getElementById('whose').addEventListener('click',e=>{
  const s=e.target.dataset.mine; if(!s) return;
  if(s==='b') [TRADE.a,TRADE.b]=[TRADE.b,TRADE.a];
  speak(MINE); lgNoPicks(); lgPartner(); drawTrade();
});
document.getElementById('tcopy').addEventListener('click',e=>{
  const b=e.currentTarget; navigator.clipboard && navigator.clipboard.writeText(location.href).then(()=>{ b.textContent='Link copied'; setTimeout(()=>b.textContent='Copy link to this trade',1500); });
});
loadTrade();
__LEAGUE_JS__
"""


def embed(data) -> str:
    """JSON that is safe inside a <script>: text from outside can't close the tag."""
    return json.dumps(data, separators=(",", ":")).replace("</", "<\\/")


def js() -> str:
    return (JS.replace("__LEAGUE_JS__", myleague.JS)
              .replace("__PRICES__", embed(on_page()))
              .replace("__OLD_IDS__", json.dumps(json.loads(OLD_LINKS.read_text()), separators=(",", ":")))
              .replace("__LATER__", str(settings.DISCOUNT)).replace("__YEARS__", json.dumps(list(settings.PICK_YEARS)))
              .replace("__EXAMPLE__", json.dumps(EXAMPLE))
              .replace("__POW__", str(PACKAGE_POWER)))
