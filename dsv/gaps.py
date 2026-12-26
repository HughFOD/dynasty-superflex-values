"""The section on where this page's player prices differ from the experts', what moved, and the record so far."""
from . import trade


def html() -> str:
    P = trade.prices()
    c, before = P["calls"], P["before"].get("date")
    started = c["date"] == P["listed"]
    so_far = ("The next expert list, due on Friday, is the first check." if started else
              f"Since then the experts have moved toward this page on {c['toward']}, away from it on {c['away']}, and not much either way on {c['flat']}.")
    moves = f"""<details id="moves"><summary>Biggest moves since the list before</summary><div>
<p class="note">This page's price on the {trade.day(before)} expert list, and on the {trade.day(P["listed"])} one, in the default scoring.</p>
<div class="gaps"><div><h3>Up</h3><ul id="mv-up"></ul></div><div><h3>Down</h3><ul id="mv-down"></ul></div></div></div></details>""" if before else ""
    return f"""
<section id="gaps">
<div class="read"><h2>Where this page disagrees with the experts</h2>
<p class="why">These are the players it prices furthest from the expert rankings. A big gap can be a good trade or a mistake here, so look at why before you act on it.</p>
<p class="note">The experts are FantasyPros's superflex rankings from {trade.day(P["listed"])}, adjusted for your scoring and put on the same price scale. The first number is this page's price.</p></div>
<div class="gaps"><div><h3>Worth more here</h3><ul id="gap-up"></ul></div><div><h3>Worth less here</h3><ul id="gap-down"></ul></div></div>
<div class="more">{moves}
<details><summary>Keeping score</summary><div class="read">
<p>On {trade.day(c["date"])} this page wrote down its {c["n"]} biggest disagreements: at least 15% apart, for players worth 2,500 or more. That list won't be edited.
Each new expert list shows who moved. {so_far}</p>
<p>Experts changing their minds doesn't prove this page was right. What the players go on to score is the real test, and that takes a season.</p>
</div></details></div>
</section>"""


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
/* where the two price lists differ, and what moved between expert lists */
function drawGaps(){
  const row=(ul,p,big,small)=>{ const li=document.createElement('li');
    li.innerHTML=`${tagHTML(p)}<span class="nm"><b></b><small></small></span><span class="px"><b class="num">${big}</b><small>${small}</small></span>`;
    li.querySelector('.nm b').textContent=p.name; li.querySelector('.nm small').textContent=about(p)+(p.games>2?`, ${p.ppg.toFixed(1)} points a game`:'')+(p.hurt?`. ${p.hurt}`:''); ul.appendChild(li); };
  const fill=(id,list,f)=>{ const ul=document.getElementById(id); if(!ul) return; ul.innerHTML=''; list.forEach(p=>row(ul,p,...f(p))); };
  const known=PLAYERS.filter(p=>p.rated&&Math.max(p.v,p.experts)>=2500).sort((a,b)=>(b.v-b.experts)-(a.v-a.experts));
  const vs=p=>[fmt(p.v),`experts ${fmt(p.experts)}`];
  fill('gap-up',known.filter(p=>p.v>p.experts).slice(0,8),vs); fill('gap-down',known.filter(p=>p.v<p.experts).reverse().slice(0,8),vs);
  if(!PRICES.before.date) return;
  const at=Object.fromEntries(PRICES.players.map((p,i)=>['s'+p[0],[PRICES.before.prices[p[0]],PRICES.formats['ppr'+HOME.ppr+'-tep'+HOME.tep].o[i]]]));
  const moved=PLAYERS.filter(p=>at[p.id][0]&&Math.max(at[p.id][0][0],at[p.id][1])>=2500).map(p=>({...p,was:at[p.id][0][0],now:at[p.id][1]})).sort((a,b)=>(b.now-b.was)-(a.now-a.was));
  const mv=p=>[fmt(p.now),`was ${fmt(p.was)}`];
  fill('mv-up',moved.filter(p=>p.now>p.was).slice(0,6),mv); fill('mv-down',moved.filter(p=>p.now<p.was).reverse().slice(0,6),mv);
}
"""
