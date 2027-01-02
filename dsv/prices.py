"""The calculator's player and pick prices, and how they refresh without a new AI review.

Every player has two prices for each scoring format, on the same scale:

* ours: an order from the AI review (data/review/2026-12-23.csv) and our own forecast (dsv/forecast.py), on 23 December. From
  there a player's price moves with the news: his job, health, team and how he plays (dsv/news.py). Only the few players we
  have no news data for move with the experts instead, and new players start at the experts' price.
* experts: FantasyPros's superflex ranking, collected by DynastyProcess every Friday, adjusted for 6-point passing TDs
  and the tight end premium.

* picks: our own, from what the rookies taken at each pick went on to score (dsv/picks.py `ahead`), on the same scale.
  Until 26 December 2026 they went by where FantasyPros ranked them.

Both orders use the same ladder of prices, built from what players at each place have gone on to score (dsv/scale.py).
So the two prices only differ when the two lists disagree about a player's place.

Until 26 December 2026 the ladder was the value KeepTradeCut's superflex list had at each place. `old_ladder()` keeps it
for two jobs only: reading prices saved before the change, and judging output/calls.json on the scale it was written in.

`setup()` needs the full stats and is run by run.py. It writes output/price_inputs.json. `refresh()` only needs small
free downloads, so it can run every day (refresh.py). It writes output/prices.json.
"""
import csv
import datetime as dt
import json
import urllib.request

import numpy as np
import pandas as pd

import settings
from . import data, forecast, formats, league, news, scale

REVIEW = data.ROOT / "data" / "review" / "2026-12-23.csv"
REVIEW_EXPERTS = data.ROOT / "data" / "review" / "2026-12-23_experts.csv"   # the expert list in force that day
REVIEW_STATE = data.ROOT / "data" / "review" / "2026-12-23_state.csv.gz"      # what was known about each player that day (dsv/news.py)
BY_HAND = data.ROOT / "data" / "review" / "set_by_hand.csv"   # players without a team, placed one by one
INPUTS = data.ROOT / "output" / "price_inputs.json"
PRICES = data.ROOT / "output" / "prices.json"
HISTORY = data.ROOT / "output" / "price_history.csv"
ARTICLES = data.ROOT / "data" / "review" / "articles.csv"     # news that only articles have, with a link and an end date
METHOD = "own3"     # goes with each saved price. Change it when the way prices are made changes
CALLS = data.ROOT / "output" / "calls.json"
FRESH = data.RAW / "fresh"
SLEEPER = "https://api.sleeper.app/v1/players/nfl"
POS = formats.POS
FORMATS = [(p, b) for p in settings.PPR_OPTIONS for b in settings.TE_BONUS_OPTIONS]
SEASON = data.LAST_STATS
MOVED = 0.10             # the experts have moved when their price changes by more than this. One place can be 7%
CHECK_ON = "2027-09-03"   # the one date the disagreements are judged on, fixed in advance: the last list before the season
CALL_GAP, CALL_MIN = 0.15, 2500   # a disagreement worth recording: 15% apart, and a price that matters
EXTRA_TO = 330.0         # players the review doesn't cover are added down to this expert rank


# ---- the part that needs every season's stats (run.py) ----
def by_rank(d: pd.DataFrame, col: str, pos: str, n: int = 60) -> np.ndarray:
    g = d[d["position"] == pos].groupby("rk")[col].mean().reindex(range(1, n + 1)).fillna(0)
    return g.rolling(3, center=True, min_periods=1).mean().to_numpy()


def setup():
    """What the daily refresh needs from the full analysis."""
    s = data.stats().drop_duplicates(["player_id", "season"])
    recent = s[s["season"].isin(formats.RECENT)]
    ours = league.add_value(recent, settings.DEFAULT_TEAMS)
    std = league.add_value(recent, settings.DEFAULT_TEAMS, settings.STANDARD_SCORING)
    d = ours[["player_id", "season", "position", "par"]].merge(
        std[["player_id", "season", "par"]], on=["player_id", "season"], suffixes=("", "_std"))
    d["rk"] = d.groupby(["season", "position"])["par_std"].rank(ascending=False, method="first")
    total = d["par"].sum() / d["par_std"].sum()
    ratio = {p: ((by_rank(d, "par", p) + 10) / (by_rank(d, "par_std", p) + 10) / total).round(4).tolist() for p in POS}
    d["ork"] = d.groupby("season")["par_std"].rank(ascending=False, method="first")
    overall = (d.groupby("ork")["par_std"].mean().reindex(range(1, 401)).fillna(0)
               .rolling(3, center=True, min_periods=1).mean())

    last = s[s["season"] >= s["season"].max() - 1].copy()
    last["k"] = last["name"].map(formats.norm) + "|" + last["position"]
    who = last["k"].unique().tolist()
    per_game = formats.catches(s, [k.split("|")[0] for k in who], [k.split("|")[1] for k in who])
    regular = last[last["games"] >= 8].groupby("position")
    average = (regular["receptions"].sum() / regular["games"].sum()).round(3).to_dict()

    fm = {}
    for f in FORMATS:
        key, file = settings.format_key(*f), "summary.json"
        market = {"free": dict.fromkeys(POS, 0.0), "share": dict.fromkeys(POS, 1.0)}
        if f != settings.DEFAULT_FORMAT:
            file = f"formats/{key}.json"
            market = formats.position_change(*formats.both(recent, f))
        j = json.loads((data.ROOT / "output" / file).read_text())
        j = j.get("summary", j)
        fm[key] = {"market": market, "rookies": j["rookie_points"], "first": j["first_pick_points"]}
    INPUTS.write_text(json.dumps({"ratio": ratio, "overall": overall.round(2).tolist(), "average": average, "formats": fm,
                                  "forecast": own_numbers(), "catches": dict(zip(who, per_game.round(2).tolist()))}))


def own_numbers() -> dict:
    """{name|position: [expected points, the same for a player the market has passed over]} from our own forecast, as of the
    season in progress. Ages are those on 1 September, so a birthday never moves a price."""
    q = forecast.forecast(forecast.features(), SEASON).sort_values("forecast", ascending=False)
    q["k"] = q["name"].map(key_name) + "|" + q["position"]
    q["low"] = q["forecast"] * forecast.came_true(q["position"], q["age"])
    return {k: [round(a, 2), round(b, 2)] for k, a, b in q.drop_duplicates("k")[["k", "forecast", "low"]].itertuples(index=False)}


def key_name(name: str) -> str:
    n = formats.norm(name)
    return formats.ALIAS.get(n, n)


# ---- the daily part ----
def ladder() -> np.ndarray:
    """The price at each place on the list, highest first."""
    return scale.rungs()


def old_ladder() -> np.ndarray:
    """The ladder used until 26 December 2026. Not used for any price on the page."""
    with REVIEW.open() as f:
        v = np.sort([float(r["value"]) for r in csv.DictReader(f)])[::-1]
    return v[v > 0]


def price_at(place, rungs: np.ndarray) -> np.ndarray:
    """Price at a place, which can fall between two rungs or below the last one."""
    place, n = np.asarray(place, float), len(rungs)
    drop = np.log(rungs[-21] / rungs[-1]) / 20
    return np.where(place <= n, np.interp(place, np.arange(1, n + 1), rungs), rungs[-1] * np.exp(-drop * np.maximum(place - n, 0)))


def rescale(old: np.ndarray) -> np.ndarray:
    """Prices saved on the old ladder, as the same places cost on today's."""
    old, was = np.asarray(old, float), old_ladder()
    n = len(was)
    drop = np.log(was[-21] / was[-1]) / 20
    place = np.where(old >= was[-1], np.interp(-old, -was, np.arange(1, n + 1)), n + np.log(was[-1] / np.maximum(old, 1)) / drop)
    return price_at(place, ladder())


def experts(path) -> pd.DataFrame:
    d = pd.read_csv(path)
    d = d[d["pos"].isin(POS) & d["ecr_2qb"].notna()].copy()
    d["k"] = d["player"].map(formats.norm)
    return d.drop_duplicates("k").set_index("k")


def expert_places(rank: pd.Series, position: pd.Series, inp: dict, rungs: np.ndarray) -> pd.Series:
    """Places 1..n in the experts' order, after pricing in 6-point passing TDs and the tight end premium.

    Their list is made for a standard superflex league. A player keeps the points above a free player his place would
    have there, scaled by how much his position and rank gain in this scoring, and moves to where that belongs."""
    o = rank.rank(method="first")
    pr = rank.groupby(position).rank(method="first")
    overall = np.array(inp["overall"])
    par = overall[np.minimum(o.to_numpy().astype(int), 400) - 1]
    up = np.array([inp["ratio"][p][min(int(r), 60) - 1] for p, r in zip(position, pr)])
    at = np.interp(-par * up, -overall, np.arange(1, 401))
    price = np.where(par > 1, price_at(at, rungs), price_at(o, rungs))
    return pd.Series(price, index=rank.index).rank(ascending=False, method="first")


def steps(then: pd.Series, now: pd.Series, rungs: np.ndarray) -> pd.Series:
    """How far the experts moved each player, as a change in log price. Uses their average rank, not the place on the
    list, because a tenth of a rank can be worth three places."""
    known = pd.Series(np.sort(then.to_numpy())).rolling(9, center=True, min_periods=1).mean().to_numpy()   # evens out bunched ranks
    price = lambda e: price_at(np.interp(e, known, np.arange(1, len(known) + 1)), rungs)
    return pd.Series(np.log(price(now)) - np.log(price(then)), index=then.index)


def follow(ours: np.ndarray, was: np.ndarray, step: np.ndarray) -> np.ndarray:
    """Our log prices after the experts moved theirs (`was`) by `step`.

    A player moves as much as they moved him. The exception is when they come toward our price: ours stays until they
    reach it and only moves by what they go past it, or we would run away from people who now agree."""
    gap = ours - was
    toward = np.sign(gap) == np.sign(step)
    return ours + np.where(toward, np.sign(step) * np.maximum(np.abs(step) - np.abs(gap), 0), step)


def our_places(review: pd.Series, was: pd.Series, step: pd.Series) -> pd.Series:
    """Our order if it follows the experts. `review` and `was` are our price and theirs at the review, `step` how far they've moved."""
    return in_order(pd.Series(follow(np.log(review), np.log(was), step), index=review.index))


def in_order(log_price: pd.Series) -> pd.Series:
    """Places 1..n, highest price first. Ties keep the order they came in."""
    n = np.argsort(-log_price.to_numpy(), kind="stable")
    return pd.Series(np.argsort(n, kind="stable") + 1, index=log_price.index)


def believable(o: pd.DataFrame, then: pd.DataFrame, now: pd.DataFrame, playing: set) -> pd.Series:
    """The experts' rank for each reviewed player today, or the old one where today's can't be trusted: a big move that
    their own ranking inside his position contradicts, or a player missing from the list who is still on a team."""
    last = now["ecr_2qb"].max() + 50
    e, was = o.index.to_series().map(now["ecr_2qb"]), o.index.to_series().map(then["ecr_2qb"]).fillna(last)
    inside = np.log(o.index.to_series().map(now["ecr_pos"])) - np.log(o.index.to_series().map(then["ecr_pos"]))
    jump = np.log(e) - np.log(was)
    clash = (jump.abs() > 0.25) & (jump * inside <= 0)
    lost = e.isna() & (o.index.to_series() + "|" + o["position"]).isin(playing)
    return e.where(~(clash | lost), was).fillna(last)


def pool(now: pd.DataFrame, then: pd.DataFrame, ids: dict, inp: dict, playing: set, states: tuple = None) -> pd.DataFrame:
    """Every priced player with his place on our list and the experts'.

    Our order is made once, from the review, our forecast and the experts' list of that time. Since then every player moves
    with the news (states: what was known about everyone then and now, and {expert ID: stats ID}), so anyone can climb or
    fall past anyone. Without states, or for a player who isn't in them, it follows the experts. A player who joined their
    list later starts at their price."""
    rungs = ladder()
    o = pd.read_csv(REVIEW).query("value > 0").reset_index(drop=True)
    o["place"] = o["value"].rank(ascending=False, method="first")
    o["k"] = o["name"].map(key_name)
    o = o.set_index("k")
    more = now[~now.index.isin(o.index) & (now["ecr_2qb"] <= EXTRA_TO)]
    p = pd.concat([o[["name", "position", "place"]], pd.DataFrame({"name": more["player"], "position": more["pos"], "place": np.nan})])
    joined = ~p.index.isin(o.index) & ~p.index.isin(then.index)

    last = now["ecr_2qb"].max() + 50
    e_now = believable(p, then, now, playing)
    e_then = p.index.to_series().map(then["ecr_2qb"]).where(~joined, e_now).fillna(last)
    places = lambda e: expert_places(e + np.arange(len(e)) * 1e-6, p["position"], inp, rungs)
    p["experts"], was = places(e_now), places(e_then)
    p["id"] = [ids.get(int(now["fp_id"].get(k, 0))) if k in now.index else None for k in p.index]
    p["team"] = p.index.to_series().map(now["team"])
    p["age"] = p.index.to_series().map(now["age"]).fillna(pd.Series(o["age"]).reindex(p.index))

    points, low = np.array([inp["forecast"].get(stats_key(k, pos), [np.nan] * 2) for k, pos in zip(p.index, p["position"])]).T
    p["looked_at"] = (p["place"] <= forecast.TOP).astype(int)
    mine = forecast.order(p["place"].where(p["looked_at"] == 1), points, low, was, scale.points())
    points, log = scale.points(), lambda place: pd.Series(np.log(price_at(place, rungs)), index=p.index)
    ours, theirs = log(mine), log(was)
    move = pd.Series(follow(ours, theirs, steps(e_then, e_now, rungs)), index=p.index) - ours
    p["news"] = np.nan
    if states:
        before, today, stats_id = states
        by_name = before.assign(k=before["name"].map(formats.norm) + "|" + before["position"]).drop_duplicates("k").set_index("k")["id"]
        who = pd.Series([stats_id.get(int(now["fp_id"].get(k, 0) if k in now.index else 0)) or by_name.get(stats_key(k, pos))
                         for k, pos in zip(p.index, p["position"])], index=p.index)
        place = pd.Series(was.to_numpy(), index=who.to_numpy())[lambda s: s.index.notna() & ~s.index.duplicated()]
        # dsv/news.py works in points. A price is their square root, so it moves by about half as much
        up = news.moves(before, today, place, points)
        target = np.exp(news.log_points(mine, points) + who.map(up).to_numpy()) - 3
        p["news"] = np.log(scale.TOP * np.sqrt(np.maximum(target, 1e-6) / points[0])) - ours
        move = p["news"].fillna(move)
    p["ours"] = in_order((ours + move).where(~joined, log(p["experts"])))
    return p


def stats_key(k: str, position: str) -> str:
    """How the stats spell a player whom the experts' list calls by another name."""
    return f"{formats.STATS_NAMES.get(k, k)}|{position}"


def set_by_hand(sleeper: dict) -> dict:
    """{Sleeper ID: price} for the players in set_by_hand.csv. The AI review never looked at them, only at where
    FantasyPros had them. The price is set directly, so a new price scale doesn't change it. Nobody else's price moves. It stops applying once a player has a team."""
    with BY_HAND.open() as f:
        return {r["sleeper_id"]: float(r["price"]) for r in csv.DictReader(f)
                if not sleeper.get(r["sleeper_id"], {}).get("team")}


def from_articles(today: str) -> dict:
    """{Sleeper ID: share his price changes by} for news the open data doesn't have, such as a player who may retire. Each line ends
    on its `until` date, when someone should look again."""
    with ARTICLES.open() as f:
        return {r["sleeper_id"]: float(r["change"]) for r in csv.DictReader(f) if r["date"] <= today < r["until"]}


def in_format(place: np.ndarray, per_game: np.ndarray, position: list, fmt: tuple, inp: dict) -> tuple:
    """Prices for one list of places in one scoring format, and the expected points behind them (for the picks)."""
    rungs = ladder()
    if fmt == settings.DEFAULT_FORMAT:
        return price_at(place, rungs), None
    new = formats.moved(formats.expected(place), per_game, position, fmt, inp["formats"][settings.format_key(*fmt)]["market"])
    mine = np.sort(new)[::-1]
    spot = np.empty(len(new))
    spot[np.argsort(-new, kind="stable")] = np.arange(1, len(new) + 1)
    return price_at(spot, rungs), mine


def pick_prices(fmt: tuple, mine, inp: dict) -> list:
    """What the 1st, 2nd, 3rd ... rookie of the next draft costs: the points he's expected to bring, on the scale the
    players are priced on. A rookie costs the same in any league size, like a player. In other scoring he moves with what
    that scoring does to rookies taken there, against the players around him."""
    f = inp["formats"]
    base = np.array(f[settings.format_key(*settings.DEFAULT_FORMAT)]["rookies"])
    v = scale.TOP * np.sqrt(base / scale.points()[0])
    if mine is not None:
        rungs = ladder()
        place = np.interp(-v, -rungs, np.arange(1, len(rungs) + 1))
        change = np.array(f[settings.format_key(*fmt)]["rookies"]) / base
        v = np.interp(formats.expected(place) * change, mine[::-1], rungs[:len(mine)][::-1])
    return [round(float(x)) for x in np.minimum.accumulate(v)]


def this_season(ids: dict) -> dict:
    """{name|position: [points a game without catches, catches a game, games]} for the season in progress."""
    f = FRESH / "season.csv"
    s = pd.read_csv(f, low_memory=False)
    s = s[s["position"].isin(POS) & s["player_id"].notna()].rename(columns={"player_display_name": "name"})
    s = s.fillna({c: 0 for c in s.columns if s[c].dtype != object})
    s = s[s["games"] > 0]
    dry = league.score(s, {**settings.SCORING, "rec": 0, "rec_te": 0}) / s["games"]
    k = s["name"].map(formats.norm) + "|" + s["position"]
    return {a: [round(b, 2), round(c, 2), int(g)] for a, b, c, g in zip(k, dry, s["receptions"] / s["games"], s["games"])}


def download():
    """Today's files (about 150 MB, most of it depth charts, and 30 MB more the first time). Raises if one is missing, so a bad
    day keeps yesterday's prices."""
    get = lambda url, name: data._get(url, FRESH / name, refresh=True)
    get(f"{data.DP}/values-players.csv", "experts.csv")
    get(f"{data.DP}/db_playerids.csv", "ids.csv")
    get(f"{data.NFLVERSE}/stats_player/stats_player_reg_{SEASON}.csv", "season.csv")
    data.download()
    (data.RAW / f"stats_player_reg_{SEASON}.csv").write_bytes((FRESH / "season.csv").read_bytes())
    get(f"{data.NFLVERSE}/draft_picks/draft_picks.csv", "draft.csv")
    (data.RAW / "draft_picks.csv").write_bytes((FRESH / "draft.csv").read_bytes())
    news.download(FRESH, SEASON)
    req = urllib.request.Request(SLEEPER, headers={"User-Agent": "dynasty-superflex-values"})
    with urllib.request.urlopen(req, timeout=120) as r:      # Sleeper asks for at most one of these a day
        (FRESH / "sleeper.json").write_bytes(r.read())


def refresh(today: str = None) -> dict:
    """Prices, teams and injuries from the files in data/raw/fresh/. Writes prices.json, and adds to the price history
    once a week at most."""
    today = today or dt.datetime.now(dt.timezone.utc).date().isoformat()
    inp = json.loads(INPUTS.read_text())
    now, then = experts(FRESH / "experts.csv"), experts(REVIEW_EXPERTS)
    if len(now) < 350:
        raise ValueError(f"only {len(now)} players in the expert list")
    listed = str(now["scrape_date"].max())
    every = pd.read_csv(FRESH / "ids.csv", low_memory=False)
    i = every.dropna(subset=["sleeper_id", "fantasypros_id"])
    ids = {int(a): str(int(b)) for a, b in zip(i["fantasypros_id"], i["sleeper_id"])}
    sleeper = json.loads((FRESH / "sleeper.json").read_text())
    by_name = {}
    for sid, x in sleeper.items():
        if x.get("position") in POS and x.get("full_name"):
            by_name.setdefault(formats.norm(x["full_name"]) + "|" + x["position"], []).append((not x.get("active"), sid))

    playing = {k for k, found in by_name.items() if any(not off and sleeper[sid].get("team") for off, sid in found)}
    stats_id = every.dropna(subset=["fantasypros_id", "gsis_id"])
    stats_id = {int(a): b for a, b in zip(stats_id["fantasypros_id"], stats_id["gsis_id"])}
    states = (pd.read_csv(REVIEW_STATE), news.today_state(FRESH, today, sleeper, every), stats_id)

    def priced(experts_now, states=None):
        p = pool(experts_now, then, ids, inp, playing, states)
        keys = [f"{k}|{pos}" for k, pos in zip(p.index, p["position"])]
        p["id"] = [a if isinstance(a, str) else (min(by_name[k])[1] if k in by_name else None) for a, k in zip(p["id"], keys)]
        p, keys = p[p["id"].notna().to_numpy()], [k for k, ok in zip(keys, p["id"].notna()) if ok]
        if p["id"].duplicated().any():
            raise ValueError(f"two players share an ID: {p[p['id'].duplicated(keep=False)]['name'].tolist()}")
        written = from_articles(today) if states else {}
        p["ours"] = in_order(pd.Series(np.log(price_at(p["ours"], ladder())) + np.log1p(p["id"].map(written).fillna(0).to_numpy(float)), index=p.index))
        by_hand = {i: x for i, x in set_by_hand(sleeper).items() if i in set(p["id"])}
        season, per_game = this_season(ids), np.array([inp["catches"].get(k, inp["average"][k.split('|')[1]]) for k in keys])
        rows = []
        for k, r in zip(keys, p.itertuples()):
            s = sleeper.get(r.id, {})
            born = s.get("birth_date")
            rows.append([r.id, r.name, r.position, born or None, round(float(r.age), 1) if pd.notna(r.age) else None,
                         s.get("team") or "", s.get("injury_status") or "", int(r.looked_at), season.get(stats_key(*k.split("|")), [0, 0, 0])])

        pos = p["position"].tolist()
        v = {}
        for f in FORMATS:
            o, mine = in_format(p["ours"].to_numpy(float), per_game, pos, f, inp)
            for i, x in by_hand.items():       # other scoring changes a price by the same share it would have
                at = p["id"].tolist().index(i)
                o[at] *= x / float(price_at(p["ours"].iloc[at], ladder()))
            e, _ = in_format(p["experts"].to_numpy(float), per_game, pos, f, inp)
            v[settings.format_key(*f)] = {"o": [round(x) for x in o], "e": [round(x) for x in e],
                                          "picks": pick_prices(f, mine, inp)}
        return p, rows, v, by_hand

    p, rows, v, by_hand = priced(now, states)
    out = {"scale": "own", "checked": today, "listed": listed, "review": REVIEW.stem, "by_hand": list(by_hand),
           "articles": [i for i in from_articles(today) if i in set(p["id"])], "players": rows, "formats": v}
    main = v[settings.format_key(*settings.DEFAULT_FORMAT)]
    none = [n for k, n, pos in zip(p.index, p["name"], p["position"]) if stats_key(k, pos) not in inp["forecast"]]
    print(f"Without our own forecast, so at the experts' place: {', '.join(none) or 'nobody'}")
    if PRICES.exists():
        check(out, json.loads(PRICES.read_text()), now, then)
    unmoved = p["name"][p["news"].isna()].tolist()
    print(f"Without news data, so moving with the experts: {', '.join(unmoved) or 'nobody'}")
    _, r, x, _ = priced(then)        # the prices on the day of the review, so there's always something to compare with
    keep_history(REVIEW.stem, r, x[settings.format_key(*settings.DEFAULT_FORMAT)])
    keep_history(today, rows, main)
    out["before"] = week_before(today)
    out["calls"] = score_calls(listed, rows, [round(x) for x in price_at(p["experts"].to_numpy(float), old_ladder())])
    PRICES.write_text(json.dumps(out, separators=(",", ":"), allow_nan=False))
    return out


def check(new: dict, old: dict, now: pd.DataFrame, then: pd.DataFrame):
    """Stop before anything is saved if today's files look wrong. A person can look at it, and yesterday's page stays up."""
    if new["listed"] < old["listed"]:
        raise ValueError(f"the expert list is from {new['listed']}, older than the last one ({old['listed']})")
    top = then["ecr_2qb"].nsmallest(50).index
    if (gone := [k for k in top if k not in now.index]) and len(gone) > 2:
        raise ValueError(f"{len(gone)} of the top 50 players are missing from the expert list")
    key = settings.format_key(*settings.DEFAULT_FORMAT)
    for k, who in (("o", "this page's"), ("e", "the experts'")):
        before = old["formats"][key][k] if "scale" in old else rescale(old["formats"][key][k])
        was = {r[0]: x for r, x in zip(old["players"], before)}
        pairs = [(x, was[r[0]]) for r, x in zip(new["players"], new["formats"][key][k]) if was.get(r[0], 0) >= CALL_MIN]
        far = sum(abs(x / y - 1) > 0.25 for x, y in pairs)
        if far > 0.1 * len(pairs):
            raise ValueError(f"{far} of {len(pairs)} of {who} main prices moved more than 25%")
    none = sum(not r[5] for r in new["players"])
    if none > 0.25 * len(new["players"]):
        raise ValueError(f"{none} of {len(new['players'])} players have no team")


# ---- the record ----
def keep_history(day: str, rows: list, v: dict):
    """One line per player for each METHOD, once a week at most: date, Sleeper ID, our price, the experts' price, and the method
    (empty = the scale before ours, see old_ladder)."""
    old = pd.read_csv(HISTORY, dtype={"id": str}) if HISTORY.exists() else pd.DataFrame(columns=["date", "id", "ours", "experts"])
    same = old["date"][old["scale"] == METHOD] if "scale" in old else old["date"].head(0)
    if (same > week_earlier(day)).any():
        return
    new = pd.DataFrame({"date": day, "id": [r[0] for r in rows], "ours": v["o"], "experts": v["e"], "scale": METHOD})
    (pd.concat([old, new], ignore_index=True) if len(old) else new).to_csv(HISTORY, index=False)


def week_earlier(day: str) -> str:
    return (dt.date.fromisoformat(day) - dt.timedelta(6)).isoformat()


def week_before(day: str) -> dict:
    """Our prices and the experts' from about a week ago or longer, for "biggest moves"."""
    h = pd.read_csv(HISTORY, dtype={"id": str}).query("scale == @METHOD")      # only prices made the same way compare
    dates = sorted(d for d in h["date"].unique() if d <= week_earlier(day))
    if not dates:
        return {}
    h = h[h["date"] == dates[-1]]
    return {"date": dates[-1], "prices": {a: [int(b), int(c)] for a, b, c in zip(h["id"], h["ours"], h["experts"])}}


def score_calls(listed: str, rows: list, experts_then_scale: list) -> dict:
    """Every big disagreement, written down on 25 December 2026 and never changed. Counted as the experts moving toward
    us, away from us, or not much either way since then, on the price scale the list was written in."""
    calls = json.loads(CALLS.read_text())
    now = {r[0]: e for r, e in zip(rows, experts_then_scale) if r[0] in calls["players"]}
    return {"date": calls["date"], "check": calls["check"], "n": len(calls["players"]), "now": now, **verdicts(calls["players"], now)}


def verdicts(calls: dict, now: dict) -> dict:
    out = {"toward": 0, "away": 0, "flat": 0}
    for i, (ours, was) in calls.items():
        step = (now.get(i, 0) - was) / was * (1 if ours > was else -1)
        out["toward" if step > MOVED else "away" if step < -MOVED else "flat"] += 1
    return out
