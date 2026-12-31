"""The section on where this page's player prices differ most from KeepTradeCut's, what moved, and the record against
FantasyPros's rankings.

KeepTradeCut's terms forbid scraping and reusing its full list, but its FAQ encourages citing individual values with
credit. So only the players shown are stored, copied by hand, with the date and a link.

The two sites price on different scales, so they're compared by place among players, not by price."""
import csv
import html as html_
import json

import settings
from . import data, prices, trade

KTC_DATE = "2026-11-30"
KTC = data.ROOT / "data" / f"ktc_differences_{KTC_DATE}.csv"


def html() -> str:
    P = trade.prices()
    before = P["before"].get("date")
    moves = f"""<details id="moves"><summary>Biggest moves since the list before</summary><div>
<p class="note">How this page's prices changed when FantasyPros's rankings went from their {trade.day(before)} list to the {trade.day(P["listed"])} one.</p>
<div class="gaps"><div><h3>Up</h3><ul id="mv-up"></ul></div><div><h3>Down</h3><ul id="mv-down"></ul></div></div></div></details>""" if before else ""
    return f"""
<section id="gaps">
<div class="read"><h2>Where this page differs most from KeepTradeCut</h2>
<p class="why">KeepTradeCut's prices come from fantasy managers voting. These are players it ranks very differently from this page. Either could be wrong, so check a player's news before you trade.</p>
<p class="note">The big number is his place here. The small one is his place on <a href="https://keeptradecut.com/dynasty-rankings">KeepTradeCut's</a> list on {trade.day(KTC_DATE)}.</p></div>
<div class="gaps" id="gap-lists"><div><h3>Higher here</h3><ul id="gap-up"></ul></div><div><h3>Lower here</h3><ul id="gap-down"></ul></div></div>
<button type="button" class="showall" id="gap-all" aria-controls="gap-lists" aria-expanded="false">Show more players</button>
<details class="tap"><summary>How to read this comparison</summary><div><p class="note">Places are among all players, on superflex lists. Ours use full PPR and +0.5 for tight ends. News since {trade.day(KTC_DATE)} can explain part of a gap.
<span id="gap-same"></span></p></div></details>
<div class="more">{moves}</div>
</section>"""


def score() -> str:
    """The record of disagreements, on the testing page: written down once, judged on one date fixed in advance."""
    P = trade.prices()
    c, calls = P["calls"], json.loads(prices.CALLS.read_text())["players"]
    now = c["now"]
    name = {r[0]: r[1] for r in P["players"]}
    so_far = ("No newer list has been checked yet." if c["date"] == P["listed"] else
              f"As of {trade.day(P['listed'])} FantasyPros has moved toward this page on {c['toward']}, away from it on {c['away']}, and not much either way on {c['flat']}.")
    rows = "".join(f'<tr><th scope="row">{html_.escape(name.get(i, "No longer listed"))}</th><td class="n">{ours:,}</td><td class="n">{was:,}</td>'
                   f'<td class="n">{f"{now[i]:,}" if i in now else "none"}</td></tr>' for i, (ours, was) in calls.items())
    return f"""<section id="score" class="plain"><h2>Keeping score against FantasyPros</h2><div class="read">
<p>FantasyPros averages the rankings of many fantasy football writers. For this check its superflex list is adjusted for the default scoring and put on the price scale this page used until 26 December 2026, so old and new prices can be compared.
On {trade.day(c["date"])} this page wrote down its {c["n"]} biggest disagreements with that list: at least 15% apart, for players worth 2,500 or more. That list won't be edited.
It will be judged once, on FantasyPros's {trade.day(c["check"])} list, just before the season. A move counts if it's more than 10%. {so_far}</p>
<p>Luck alone would move about as many toward this page as away, so it needs clearly more than half to mean anything. Most of the players it likes more are young and most it likes less are older, so this is closer to one big bet than {c["n"]} small ones.
FantasyPros changing doesn't prove this page was right either. What the players go on to score is the real test, and that takes a season.</p>
</div><div class="more"><details><summary>The {c["n"]} disagreements</summary><div><div class="scroll"><table><thead><tr><th>Player</th><th class="n">This page then</th><th class="n">FantasyPros then</th><th class="n">FantasyPros now</th></tr></thead><tbody>{rows}</tbody></table></div></div></details></div></section>"""

CSS = r"""
#gaps{padding:72px 0 0}
.gaps{display:grid;grid-template-columns:1fr 1fr;gap:28px 72px;margin:26px 0 0}
.gaps ul{list-style:none;margin:0;padding:0}
.gaps li{display:flex;align-items:center;gap:12px;padding:10px 0;border-top:1px solid var(--line);min-height:62px}
.gaps li .nm{flex:1;min-width:0}.gaps li b{display:block;line-height:1.25}
.gaps li small{color:var(--muted);font-size:.88rem;line-height:1.35;display:block}
.gaps li .px{text-align:right;white-space:nowrap}.gaps li .px b{font-size:1.1rem}
@media (max-width:640px){#gaps{padding-top:56px}.gaps{grid-template-columns:1fr}}
"""

JS = r"""
const KTC = __KTC__;   // places on KeepTradeCut's list, for the players on the board
/* where the two price lists differ, and what moved between FantasyPros lists */
function drawGaps(){
  const row=(ul,p,big,small)=>{ const li=document.createElement('li');
    li.innerHTML=`${tagHTML(p)}<span class="nm"><b></b><small></small></span><span class="px"><b class="num">${big}</b><small>${small}</small></span>`;
    li.querySelector('.nm b').textContent=p.name; li.querySelector('.nm small').textContent=about(p)+(p.games>2?`, ${p.ppg.toFixed(1)} points a game`:'')+(p.hurt?`. ${p.hurt}`:''); ul.appendChild(li); };
  const fill=(id,list,f)=>{ const ul=document.getElementById(id); if(!ul) return; ul.innerHTML=''; list.forEach(p=>row(ul,p,...f(p))); };
  const usual=PRICES.formats['ppr'+HOME.ppr+'-tep'+HOME.tep].o, own=Object.fromEntries(PRICES.players.map((p,i)=>['s'+p[0],usual[i]]));
  const place=Object.fromEntries(Object.entries(own).sort((a,b)=>b[1]-a[1]).map(([id],i)=>[id,i+1]));
  const known=PLAYERS.filter(p=>KTC[p.id]).map(p=>({...p,at:place[p.id],ktc:KTC[p.id]})).sort((a,b)=>b.ktc/b.at-a.ktc/a.at);
  const vs=p=>[ord(p.at),`KeepTradeCut ${ord(p.ktc)}`];
  const all=document.getElementById('gap-all'), n=all.getAttribute('aria-expanded')==='true'?8:4, up=known.filter(p=>p.at<p.ktc), down=known.filter(p=>p.at>p.ktc).reverse();
  fill('gap-up',up.slice(0,n),vs); fill('gap-down',down.slice(0,n),vs);
  // several players at one position is one opinion, not several, so say so
  const NAMES={QB:'quarterbacks',RB:'running backs',WR:'receivers',TE:'tight ends'}, say=[[up,'higher'],[down,'lower']].map(([l,w])=>{ const c={}; l.forEach(p=>{ c[p.pos]=(c[p.pos]||0)+1; }); const [pos,k]=Object.entries(c).sort((a,b)=>b[1]-a[1])[0]||[]; return k>=5?`Of the ${l.length} ranked ${w} here, ${k} are ${NAMES[pos]}, so treat that as one opinion, not ${k}.`:''; });
  document.getElementById('gap-same').textContent=say.filter(Boolean).join(' ');
  if(!PRICES.before.date) return;
  const at=Object.fromEntries(PRICES.players.map((p,i)=>['s'+p[0],[PRICES.before.prices[p[0]],usual[i]]]));
  const moved=PLAYERS.filter(p=>!PRICES.by_hand.includes(p.id.slice(1))&&at[p.id][0]&&Math.max(at[p.id][0][0],at[p.id][1])>=2500).map(p=>({...p,was:at[p.id][0][0],now:at[p.id][1]})).sort((a,b)=>(b.now-b.was)-(a.now-a.was));
  const mv=p=>[fmt(p.now),`was ${fmt(p.was)}`];
  fill('mv-up',moved.filter(p=>p.now>p.was).slice(0,6),mv); fill('mv-down',moved.filter(p=>p.now<p.was).reverse().slice(0,6),mv);
}
const GAPALL=document.getElementById('gap-all');
if(GAPALL) GAPALL.addEventListener('click',()=>{ const on=GAPALL.getAttribute('aria-expanded')!=='true'; GAPALL.setAttribute('aria-expanded',on); GAPALL.textContent=on?'Show fewer':'Show more players'; drawGaps(); });
"""


def js() -> str:
    with KTC.open() as f:
        return JS.replace("__KTC__", json.dumps({f"s{r['sleeper_id']}": int(r["ktc_place"]) for r in csv.DictReader(f)}))
