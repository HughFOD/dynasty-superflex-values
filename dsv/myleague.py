"""Loading a Sleeper league into the calculator. All of it runs in the visitor's browser: the page asks Sleeper's free
public API for the league, and only remembers which league it was on that device."""

HTML = """<div class="mine" id="mine">
<button type="button" class="open" id="lg-open" aria-expanded="false" aria-controls="lg-form">Use my league from the Sleeper app</button>
<form id="lg-form" hidden><label for="lg-name">Your Sleeper username, or a league ID</label>
<div class="row"><input id="lg-name" type="text" autocomplete="off" autocapitalize="none" spellcheck="false"><button type="submit">Find</button></div>
<p class="note">Your league comes straight from Sleeper. Only this device remembers which one, and it loads again on your next visit.</p></form>
<div id="lg-pick" hidden></div>
<p id="lg-say" hidden></p><p class="sr" id="lg-live" role="status"></p>
<div id="lg-on" hidden><p><b id="lg-title"></b> <span id="lg-set"></span><span id="lg-fmt"></span></p><button type="button" id="lg-off">Remove league</button></div>
<p class="note" id="lg-warn" hidden></p>
</div>"""

TABLE = """<div class="more" id="lg-more" hidden><details id="lg-table"><summary>How the teams in your league compare</summary><div>
<p id="lg-tip"></p>
<p class="note">Total is the team's value, counted the way a trade is, so stars matter more than depth. The rest are places in your league, 1st being the best. Tap a team to trade with them.
<span id="lg-pknote">Next year's picks are guessed as early, mid or late from this season's record.</span></p>
<div class="scroll"><table class="grid4"><thead><tr><th>Team</th><th>Total</th><th>QB</th><th>RB</th><th>WR</th><th>TE</th><th>Picks</th></tr></thead><tbody></tbody></table></div>
</div></details></div>"""

CSS = r"""
/* a visitor's own league */
.mine{max-width:640px;margin:0 auto 16px;text-align:center}
.mine button{font:700 1rem var(--font);color:var(--ink);background:var(--soft);border:0;border-radius:22px;min-height:44px;padding:0 20px;cursor:pointer}
.mine button:hover{background:var(--hover)}
.mine .open{box-shadow:inset 0 0 0 2px var(--ink);background:none}
.mine form{margin:14px 0 0;text-align:left}.mine label{font-weight:700}
.mine .row{display:flex;gap:8px;margin:8px 0}
.mine .row input{flex:1;min-width:0;font-size:1rem;color:var(--ink);background:var(--soft);border:1px solid var(--edge);border-radius:14px;min-height:48px;padding:0 16px}
.mine .row button{background:var(--ink);color:var(--page);border-radius:14px;min-height:48px}
.mine .note{margin:0}#lg-say{margin:12px 0 0;font-weight:600}
#lg-pick{display:grid;gap:8px;margin:14px 0 0}#lg-pick p{margin:0;font-weight:700}#lg-pick button{border-radius:14px;min-height:52px;text-align:left}#lg-pick button{padding:9px 18px;line-height:1.35;overflow-wrap:anywhere}#lg-pick small{display:block;font-weight:400;font-size:.94rem;color:var(--muted)}
#lg-on{display:flex;align-items:center;justify-content:space-between;gap:16px;text-align:left;background:var(--soft);border-radius:16px;padding:8px 8px 8px 18px}
#lg-on p{margin:0;line-height:1.35;overflow-wrap:anywhere}#lg-on span{color:var(--muted);font-size:.94rem;display:block}#lg-on button{background:none;font-size:.92rem;flex:none;padding:0 12px;text-decoration:underline;text-underline-offset:4px}
#lg-warn{margin-top:10px}
.from select{font:700 1rem var(--font);color:var(--ink);background:var(--page);border:1px solid var(--edge);border-radius:12px;min-height:44px;padding:0 10px;flex:1;min-width:0;width:100%;text-overflow:ellipsis}
.from option{color:var(--ink);background:var(--page)}
#lg-more{margin:22px 0 0}
#lg-table td:first-child{white-space:normal;min-width:120px}#lg-table td button{font:700 1rem/1.3 var(--font);color:var(--ink);background:none;border:0;padding:8px 0;min-height:44px;text-align:left;cursor:pointer;text-decoration:underline;text-decoration-color:var(--pale);text-underline-offset:4px;overflow-wrap:anywhere}
#lg-table td{vertical-align:middle;padding-top:4px;padding-bottom:4px;color:var(--ink)}#lg-table tr.me td{background:var(--soft)}#lg-table tr.me td:first-child{font-weight:700;padding-left:8px}
#lg-table td.top{font-weight:800}#lg-table td.low{color:var(--muted)}
@media (max-width:640px){.from{font-size:.86rem;gap:6px}.from>span{display:none}.from select{font-size:1rem;padding:0 6px}#lg-table table{font-size:.9rem}#lg-table td,#lg-table th{padding-right:9px}#lg-table td:first-child{min-width:104px}}
"""

JS = r"""
/* the visitor's Sleeper league: LG = {name, teams:[{rid, name, have:[{id, from}], other}], me, them} */
let LG=null;
// a redraft league has no rookie picks, so they're left out of everything while one is loaded. A trade someone shared stays as they made it
const noPicks=()=>!!LG&&!LG.picks&&WHO===MINE;
const $=id=>document.getElementById(id);
const rosterFor=side=>LG&&WHO===MINE?LG.teams[side==='a'?LG.them:LG.me]||null:null;
// what the team on one side still has, once the pieces already in the trade are taken out
function left(side){
  return owned(side).free.filter(h=>ASSETS[h.id]&&!taken(h.id)).map(h=>({...ASSETS[h.id],from:h.from})).sort((x,y)=>y.v-x.v);
}
async function sleeper(path){
  const stop=new AbortController(), t=setTimeout(()=>stop.abort(),15000);
  try{ const r=await fetch('https://api.sleeper.app/v1/'+path,{signal:stop.signal}); if(r.status===404) return null; if(!r.ok) throw new Error(r.status); return await r.json(); }
  finally{ clearTimeout(t); }
}
function lgSay(t){ $('lg-say').hidden=!t; $('lg-say').textContent=t||''; $('lg-live').textContent=t||''; }
const KIND={0:'Redraft',1:'Keeper',2:'Dynasty'}, kind=l=>KIND[l.settings&&l.settings.type]||'';
/* is this league still going? `now` is Sleeper's state/nfl: league_season is the season leagues are on, season_type is pre, regular, post or off.
   A dynasty or keeper league whose season has ended is between seasons, not dead. A redraft league is over. */
function lgState(l,now){
  const on=text=>({on:true,text}), off=text=>({on:false,text}), rolls=['Keeper','Dynasty'].includes(kind(l));
  const behind=now?now.league_season-l.season:0, playing=!!now&&['regular','post'].includes(now.season_type);
  if(behind>1||(behind===1&&(playing||!rolls))) return off(l.status==='pre_draft'?`from ${l.season}, never drafted`:`last played in ${l.season}`);
  if(behind===1) return on('between seasons');
  if(l.status==='in_season') return on('in season');
  if(l.status==='post_season') return on('in the playoffs');
  if(l.status==='complete') return rolls?on('between seasons'):off('season over');
  if(l.status==='drafting') return on('drafting now');
  if(l.status==='pre_draft') return !behind&&playing&&now.week>3?off("hasn't drafted"):on('draft to come');
  return null;
}
const stateText=s=>s?`${s.on?'Active':'Not active'}, ${s.text}`:'';
// a renewed league is on Sleeper once per season. Keep the newest, unless the older one is still being played
function lgOnce(all){
  const by=Object.fromEntries(all.map(l=>[l.league_id,l])), drop=new Set();
  all.forEach(l=>{ const old=by[l.previous_league_id]; if(old) drop.add(['in_season','post_season'].includes(old.status)?l:old); });
  return all.filter(l=>!drop.has(l));
}
let lgAsk=0;
async function lgFind(text){
  const me=++lgAsk, id=(text.match(/\d{15,20}/)||[])[0], late=()=>me!==lgAsk;
  $('lg-pick').hidden=true; lgSay('Looking on Sleeper\u2026');
  try{
    if(id){ await lgLoad(id,null,late); return; }
    const user=await sleeper('user/'+encodeURIComponent(text.replace(/^@/,''))); if(late()) return;
    if(!user||!user.user_id){ lgSay("Sleeper doesn't know that username. Check the spelling, or paste the league ID."); return; }
    const now=await sleeper('state/nfl'), years=[...new Set([now.league_create_season,now.league_season,now.league_season-1].map(Number).filter(Boolean))];
    const all=(await Promise.all(years.map(y=>sleeper(`user/${user.user_id}/leagues/nfl/${y}`)))).flatMap(x=>x||[]);
    if(late()) return;
    // going ones first, then dynasty, keeper, redraft
    const rank=l=>{ const s=lgState(l,now); return (s&&!s.on?10:0)+2-((l.settings&&l.settings.type)||0); }, list=lgOnce(all).sort((a,b)=>rank(a)-rank(b));
    if(!list.length){ lgSay('That account has no leagues from this season or last.'); return; }
    if(list.length===1){ await lgLoad(list[0].league_id,user.user_id,late); return; }
    lgSay(''); const box=$('lg-pick'); box.innerHTML='<p>Which league?</p>'; box.hidden=false;
    $('lg-live').textContent='Which league?';
    for(const l of list){ const b=document.createElement('button'), s=document.createElement('small'); b.type='button'; b.textContent=l.name; s.textContent=[kind(l),`${l.total_rosters} teams`,stateText(lgState(l,now))].filter(Boolean).join(' \u00b7 '); b.appendChild(s);
      b.addEventListener('click',()=>{ const n=++lgAsk; lgSay('Loading\u2026'); lgLoad(l.league_id,user.user_id,()=>n!==lgAsk).catch(lgFail); }); box.appendChild(b); }
    box.querySelector('button').focus();
  }catch(e){ if(!late()) lgFail(); }
}
function lgFail(){ lgSay("Couldn't reach Sleeper. Try again in a minute."); }
async function lgLoad(id,userId,late,keep){
  const [l,rosters,users,moved,now]=await Promise.all([sleeper('league/'+id),sleeper(`league/${id}/rosters`),sleeper(`league/${id}/users`),sleeper(`league/${id}/traded_picks`),sleeper('state/nfl').catch(()=>null)]);
  if(late()) return;
  if(!l||!rosters||!rosters.length){ lgSay("Sleeper doesn't have a league with that ID."); return; }
  const who={}; (users||[]).forEach(u=>{ who[u.user_id]=(u.metadata&&u.metadata.team_name)||u.display_name; });
  const teams_=rosters.map(r=>({rid:r.roster_id, name:who[r.owner_id]||`Team ${r.roster_id}`, own:[r.owner_id,...(r.co_owners||[])],
    win:r.settings?(r.settings.wins||0)+(r.settings.ties||0)/2:0, pts:r.settings?r.settings.fpts||0:0, players:r.players||[], have:[], other:0}));
  const by=Object.fromEntries(teams_.map(t=>[t.rid,t]));
  // worst record picks first, so its picks count as early
  const order=[...teams_].sort((a,b)=>a.win-b.win||a.pts-b.pts), third=t=>'eml'[Math.min(2,Math.floor(3*order.indexOf(t)/order.length))];
  const played=teams_.some(t=>t.win>0), swaps=moved||[], done=!['pre_draft','drafting'].includes(l.status);
  teams_.forEach(t=>t.players.forEach(p=>{ if(HAS.has(p)) t.have.push({id:'s'+p}); else if(/^\d+$/.test(p)) t.other++; }));
  const picks=kind(l)!=='Redraft';
  if(picks) YEARS.forEach((y,i)=>{ if(y<+l.season||(y===+l.season&&done)) return;
    for(let r=1;r<=Math.min(4,(l.settings&&l.settings.draft_rounds)||4);r++) teams_.forEach(t=>{
      const m=swaps.find(x=>+x.season===y&&x.round===r&&x.roster_id===t.rid), to=by[m?m.owner_id:t.rid]; if(!to) return;
      to.have.push({id:`f${y}-${r}${!i&&played?third(t):'m'}`, from:to===t?'their own':`from ${t.name}`});
    }); });
  teams_.sort((a,b)=>a.name.localeCompare(b.name));
  const mine=userId?teams_.findIndex(t=>t.own.includes(userId)):-1;
  dropExample();
  // loaded by ID, nobody is "you" until you say so
  LG={id, name:l.name||'Your league', teams:teams_, picks, me:mine, them:mine===0?1:0};
  let seat=null; try{ seat=JSON.parse(localStorage.getItem('league')||'null'); }catch(e){}
  if(seat&&seat.id===id){
    const at=rid=>rid==null?-1:teams_.findIndex(t=>t.rid===rid);
    if(mine<0) LG.me=at(seat.rid);
    LG.them=at(seat.them); if(LG.them<0||LG.them===LG.me) LG.them=LG.me===0?1:0;
  }
  LG.user=userId; lgPartner(); lgKeep();
  // the page's settings follow the league's, as near as they go
  const near=(v,o)=>o.reduce((a,b)=>Math.abs(b-v)<Math.abs(a-v)?b:a), sc=l.scoring_settings||{}, pos=l.roster_positions||[];
  const want={teams:String(near(rosters.length,[10,12,14])), ppr:String(near(sc.rec||0,[0,.5,1])), tep:String(near(sc.bonus_rec_te||0,[0,.5,1]))};
  const warn=[], qbs=pos.filter(p=>p==='QB'||p==='SUPER_FLEX').length;
  if(pos.length&&qbs<2) warn.push('Your league starts one quarterback. These prices are for leagues that can start two, so quarterbacks are priced too high for you.');
  if(picks&&+want.teams!==rosters.length) warn.push(`Pick values are worked out for 10, 12 or 14 teams, so yours uses ${want.teams}.`);
  if(+want.ppr!==(sc.rec||0)||+want.tep!==(sc.bonus_rec_te||0)) warn.push(`Your league gives ${sc.rec||0} a catch and ${sc.bonus_rec_te||0} extra for tight ends, so this uses the nearest options.`);
  if(now&&l.season<now.league_season) warn.push(`This is the ${l.season} version of your league, so teams may be out of date. If it has been renewed, remove it and search your username to get the new one.`);
  if(l.settings&&l.settings.type!==2) warn.push(`${kind(l)?`This is a ${kind(l).toLowerCase()} league`:"This doesn't look like a dynasty league"}. These prices count future seasons, so young players${picks?' and picks':''} will look too valuable here${picks?'':', and older ones too cheap'}.`);
  if(sc.pass_td!=null&&sc.pass_td!==6) warn.push(`Your league gives ${sc.pass_td} points for a passing touchdown. These prices use 6, which helps quarterbacks a little.`);
  $('lg-warn').textContent=warn.join(' '); $('lg-warn').hidden=!warn.length;
  $('lg-title').textContent=LG.name; $('lg-set').textContent=`${[kind(l),stateText(lgState(l,now))].filter(Boolean).join(' \u00b7 ')}`; $('lg-fmt').textContent=`${rosters.length} teams, ${{0:'no PPR',0.5:'half PPR',1:'full PPR'}[want.ppr]}, ${+want.tep?`+${want.tep} for tight ends`:'no tight end premium'}`;
  lgSay(''); $('lg-pick').hidden=true; $('lg-form').hidden=true; $('lg-open').hidden=true; $('lg-on').hidden=false; document.querySelector('.how').hidden=true;
  if(LG.me<0) lgSay('Now choose your team, above \u201cYour players\u201d.'); else $('lg-live').textContent=`Loaded ${LG.name}.`;
  lgNoPicks();
  if(!keep) await useLeague(want);
  else {
    await READY; if(late()) return;
    if(SETS.some(k=>shown[k]!==want[k])){ $('lg-warn').textContent=`This link uses other settings than your league, so prices here follow the link. ${warn.join(' ')}`; $('lg-warn').hidden=false; }
    drawTrade();
  }
  if(!seat||seat.id!==id){ const s=document.querySelector(`[data-from="${LG.me<0?'b':'a'}"] select`); if(s&&s.offsetParent) s.focus({preventScroll:LG.me>=0}); }
}
// picks typed in before a redraft league was loaded come out of the trade
function lgNoPicks(){
  if(!noPicks()) return;
  let n=0; for(const s of ['a','b']) TRADE[s]=TRADE[s].filter(id=>!/^[pf]/.test(id)||!++n);
  if(n) lgSay(`Took ${n===1?'1 pick':n+' picks'} out of the trade, because redraft leagues don't have rookie picks.${LG.me<0?' Now choose your team, above \u201cYour players\u201d.':''}`);
}
// the other team should be the one that has the pieces "you get", for a link someone sent or a trade typed in first
function lgPartner(){
  if(!LG||WHO!==MINE||!TRADE.a.length) return;
  const has=t=>{ const ids=t.have.map(h=>h.id); return TRADE.a.filter(id=>ids.includes(id)).length; };
  let best=LG.them; LG.teams.forEach((t,i)=>{ if(i!==LG.me&&has(t)>has(LG.teams[best])) best=i; }); LG.them=best;
}
function lgKeep(){ try{ localStorage.setItem('league',JSON.stringify({id:LG.id,user:LG.user,rid:LG.me<0?null:LG.teams[LG.me].rid,them:LG.teams[LG.them].rid})); }catch(e){} }
const HAS=new Set(PRICES.players.map(p=>p[0]));
function lgOff(){
  lgAsk++; LG=null; try{ localStorage.removeItem('league'); }catch(e){}
  ['lg-on','lg-warn','lg-pick'].forEach(i=>{ $(i).hidden=true; }); lgSay(''); $('lg-open').hidden=false; $('lg-open').setAttribute('aria-expanded',false); document.querySelector('.how').hidden=false; drawTrade();
  $('lg-live').textContent='League removed.'; $('lg-open').focus();
}
/* the team menus over each side, and the table of teams. Runs with every drawTrade() */
function drawLeague(){
  const on=!!LG&&WHO===MINE;
  $('tswap').hidden=on; $('lg-more').hidden=!LG;
  for(const side of ['a','b']){
    const p=document.querySelector(`[data-from="${side}"]`), inp=document.querySelector(`.side[data-side="${side}"] input`); p.hidden=!on; inp.placeholder=on&&rosterFor(side)?(side==='a'?'Their players':'Your players'):noPicks()?'Player':'Player or pick';
    inp.setAttribute('aria-label',`${WHO[side].gets}: add a player${noPicks()?'':' or pick'}`);
    if(!on) continue;
    const key=side==='a'?'them':'me';
    // built once per league, so a keyboard can step through the teams without losing its place
    if(p.league===LG&&(key==='them'||LG.me<0||!p.unset)){ const m=p.querySelector('select'); m.value=LG[key]; if(key==='them') [...m.options].forEach(o=>{ o.disabled=+o.value===LG.me; }); continue; }
    const had=p.contains(document.activeElement), sel=document.createElement('select'); p.league=LG; p.unset=LG[key]<0;
    if(p.unset) sel.add(new Option('Choose your team',-1));
    LG.teams.forEach((t,i)=>{ const o=new Option(t.name,i); o.disabled=key==='them'&&i===LG.me; sel.add(o); }); sel.value=LG[key];
    sel.setAttribute('aria-label',side==='a'?'The team you are trading with':'Your team');
    sel.addEventListener('change',()=>lgSwitch(key,+sel.value));
    p.innerHTML=`<span>from</span>`; p.appendChild(sel); if(had) sel.focus({preventScroll:true});
  }
  if(!LG) return;
  $('lg-pknote').hidden=!LG.picks;
  { const h=$('lg-table').querySelector('thead tr'); while(h.children.length>6) h.lastChild.remove(); if(LG.picks) h.appendChild(document.createElement('th')).textContent='Picks'; }
  const cols=['QB','RB','WR','TE',...(LG.picks?['PK']:[])], sum=(t,c)=>pkg(t.have.map(h=>ASSETS[h.id]).filter(a=>a&&(!c||(a.pos||'PK')===c)).map(a=>a.v));
  const rows=LG.teams.map((t,i)=>({t,i,tot:sum(t),c:cols.map(c=>sum(t,c))})), place=(r,k)=>1+rows.filter(x=>x.c[k]>r.c[k]).length;
  const body=$('lg-table').querySelector('tbody'); body.innerHTML='';
  [...rows].sort((a,b)=>b.tot-a.tot).forEach(r=>{
    const tr=document.createElement('tr'), td=document.createElement('td'); if(r.i===LG.me) tr.className='me';
    if(r.i===LG.me) td.textContent=r.t.name; else { const b=document.createElement('button'); b.type='button'; b.textContent=r.t.name;
      b.addEventListener('click',()=>{ lgSwitch('them',r.i); document.querySelector('.side').scrollIntoView({block:'center'}); document.querySelector('[data-from="a"] select').focus({preventScroll:true}); }); td.appendChild(b); }
    tr.appendChild(td); const add=(t,c)=>{ const d=document.createElement('td'); d.className='n'+(c||''); d.textContent=t; tr.appendChild(d); };
    add(fmt(r.tot)); cols.forEach((c,k)=>{ const p=place(r,k); add(ord(p),p<=2?' top':p>rows.length-2?' low':''); });
    body.appendChild(tr);
  });
  $('lg-tip').hidden=LG.me<0; if(LG.me<0) return;
  const me=rows[LG.me], WORD=['quarterback','running back','receiver','tight end'], ps=[0,1,2,3].map(k=>place(me,k)), pk=LG.picks?` Your picks are ${ord(place(me,4))}.`:'', n=rows.length, worst=ps.indexOf(Math.max(...ps)), best=[...rows].sort((a,b)=>b.c[worst]-a.c[worst]).find(r=>r.i!==LG.me);
  const spot=ps[worst]<=n/2 ? `None of your positions is in the bottom half of the league. The lowest is ${WORD[worst]}, ${ord(ps[worst])} of ${n}.`
    : `Your weakest position is ${WORD[worst]}, ${ord(ps[worst])} of ${n}. ${best.t.name} has the most value there.`;
  $('lg-tip').textContent=`${spot}${pk}${me.t.other?` Not priced here: ${me.t.other} of your players, usually ${me.t.other===1?'a kicker or deep backup':'kickers and deep backups'}.`:''}`;
}
function lgSwitch(key,i){
  if(i<0) return;
  const other=key==='me'?'them':'me', was=LG[key];
  LG[key]=i; if(LG[other]===i) LG[other]=was>=0?was:i?0:1;
  // pieces from the old team can't be in this trade any more
  let gone=0;
  for(const s of ['a','b']){ const own=owned(s); if(own) TRADE[s]=TRADE[s].filter((id,j)=>own.got[j]||!++gone); }
  lgSay(gone?`Took ${gone===1?'1 piece':gone+' pieces'} out of the trade, because ${gone===1?"it isn't":"they aren't"} on that team.`:''); lgKeep(); drawTrade();
}
$('lg-open').addEventListener('click',()=>{ const f=$('lg-form'); f.hidden=!f.hidden; $('lg-open').setAttribute('aria-expanded',!f.hidden); if(!f.hidden) $('lg-name').focus(); else { lgAsk++; lgSay(''); $('lg-pick').hidden=true; } });
$('lg-form').addEventListener('submit',e=>{ e.preventDefault(); const t=$('lg-name').value.trim(); if(t) lgFind(t); });
$('lg-off').addEventListener('click',lgOff);
// a returning visitor's league loads by itself. A trade link, or settings in the address, keep the settings they came with
function lgReturn(){
  let seat=null; try{ seat=JSON.parse(localStorage.getItem('league')||'null'); }catch(e){}
  if(!seat||!seat.id) return;
  const q=new URLSearchParams(location.search), me=++lgAsk; $('lg-open').hidden=true; lgSay('Loading your league\u2026');
  lgLoad(seat.id,seat.user,()=>me!==lgAsk,WHO!==MINE||SETS.some(k=>q.has(k))).catch(()=>{ $('lg-open').hidden=false; lgFail(); });
}
"""
