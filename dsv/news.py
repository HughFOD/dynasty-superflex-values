"""How news moves a player's price: new jobs, injuries, trades and how he's playing, from open data instead of anyone's rankings.

A state is what was known about every player at one moment: stats so far, his place on the team's depth chart, whether he's
on the active roster or injured reserve, the injury report, playing time over the last four weeks, and how good his
rivals for the job are. All of it comes from nflverse, and in the off-season teams come from Sleeper.

data/news/states.csv.gz has the states at five points of every season since 2012 (before week 1, after weeks 4, 8 and 12, and
at the end), with what each player went on to do. data/news/lists.csv.gz has them after every week since 2021, for the players
on FantasyPros's list that week, with their place on it.

* `worth()` learns from the states what a player in that position can be expected to bring from there on. It's like
  dsv/forecast.py, but it can be asked on any day.
* `learn()` learns from the second file how much a price usually moves when a player's state changes. FantasyPros's past lists are
  the examples to learn from. Its current list isn't used.

backtest/news.py tests it. `python -m dsv.news` rebuilds both files, once a year after the season (about 600 MB of downloads).
"""
import datetime as dt
import io
import json
import subprocess

import numpy as np
import pandas as pd

import settings
from . import data, league

POS = ["QB", "RB", "WR", "TE"]
STATES, LISTS = data.ROOT / "data" / "news" / "states.csv.gz", data.ROOT / "data" / "news" / "lists.csv.gz"
FOLDER, PAST_LISTS = data.RAW / "news", data.RAW / "dynastyprocess"      # only for build()
SINCE, LISTS_SINCE, POINTS, END = 2012, 2021, (0, 4, 8, 12), 99      # END: after the last week
FILES = {"week": "stats_player/stats_player_week", "roster": "weekly_rosters/roster_weekly", "depth": "depth_charts/depth_charts",
         "injuries": "injuries/injuries", "snaps": "snap_counts/snap_counts"}
COUNTS = ["targets", "carries", "attempts", "epa", "yards", "target_share"]
USES = ["left", "age", "exp", "logpick", "g0", "x0", "gr", "xr", "level", "best", "x1", "x2", "g1", "g2", *COUNTS, *[c + "_r" for c in COUNTS],
        "depth", "act", "res", "none", "inj", "moved", "rival", "snap"]
STEPS = (1, 2, 3, 5, 8, 12)       # how many lists apart the learning looks
KEEP = 0.25      # our own view's share of the order (forecast.MIX). When it changes, the price follows by that share


# ---- what was known at one moment ----
def kickoff(y: int) -> dt.date:
    """The Thursday after Labor Day."""
    first = dt.date(y, 9, 1)
    return first + dt.timedelta((0 - first.weekday()) % 7 + 3)


def history(until: int) -> dict:
    """Finished and current seasons, for the states."""
    s = league.add_value(data.stats().drop_duplicates(["player_id", "season"]), settings.DEFAULT_TEAMS)
    s = s[s["season"] <= until]
    full = s.groupby("season")["games"].transform("max").clip(upper=17)
    s["par17"], s["x"], s["r"] = s["par"] * 17 / full, s["pts"] / s["games"].clip(lower=1) - s["repl"] / full, s["repl"] / full
    at = {c: s.pivot_table(index="player_id", columns="season", values=c) for c in ("x", "games", "par17")}
    d = data.draft().dropna(subset=["gsis_id"]).drop_duplicates("gsis_id").set_index("gsis_id")
    return {**at, "free": s.groupby(["season", "position"])["r"].first().unstack(), "season_free": s.groupby(["season", "position"])["repl"].first().unstack(),
            "draft": d, "born": data.players().set_index("gsis_id")["birth_date"], "first": s.groupby("player_id")["season"].min()}


def weekly(d: pd.DataFrame) -> pd.DataFrame:
    d = d[d["position"].isin(POS) & d["player_id"].notna() & (d["season_type"] == "REG")].copy()
    d = d.fillna({c: 0 for c in d.columns if d[c].dtype != object}).rename(columns={"player_display_name": "name"})
    d["pts"], d["epa"] = league.score(d), d["passing_epa"] + d["rushing_epa"] + d["receiving_epa"]
    d["yards"] = d["receiving_yards"] + d["rushing_yards"]
    return d[["player_id", "name", "position", "season", "week", "team", "pts", "epa", "yards", "targets", "carries", "attempts", "target_share"]]


def depth_chart(d: pd.DataFrame, week: int, day: str) -> pd.Series:
    """1 = starter, 2 = first backup ... Three receivers start. Files before 2025 go by week, later ones by day."""
    if "dt" not in d:
        d = d[d["position"].isin(POS) & (d["formation"] == "Offense") & (d["week"] == week)]
        return pd.to_numeric(d["depth_team"], errors="coerce").groupby(d["gsis_id"]).min()
    d = d[d["pos_abb"].isin(POS) & d["gsis_id"].notna()]
    days = d["dt"].str[:10]
    d = d[days == (days[days <= day].max() if (days <= day).any() else days.min())]
    d = d[d["dt"] == d.groupby("team")["dt"].transform("max")]
    g = d.groupby("gsis_id").agg(rank=("pos_rank", "min"), pos=("pos_abb", "first"))
    return g["rank"].astype(float).where(g["pos"] != "WR", np.ceil(g["rank"] / 3))


def state(y: int, w: int, last: int, h: dict, weeks: pd.DataFrame, roster: pd.DataFrame, depth: pd.DataFrame, injuries: pd.DataFrame,
          snaps: pd.DataFrame, day: str) -> pd.DataFrame:
    """Everyone after week w of season y. `last` is the season's number of weeks."""
    ended = w == last
    now, r = weeks[weeks["season"] == y], roster.drop_duplicates("gsis_id").set_index("gsis_id")
    past = now[now["week"] <= w]
    x, games, d = h["x"], h["games"], h["draft"]
    ids = (r.index.union(past["player_id"].unique()).union(x[y - 1].dropna().index if y - 1 in x else [])
           .union(d.index[d["draft_year"] == y]))
    known = weeks[weeks["season"] <= y].drop_duplicates("player_id", keep="last").set_index("player_id")
    a = pd.DataFrame({"y": y, "w": END if ended else w, "left": last - w}, index=ids)
    a["name"] = known["name"].reindex(ids).fillna(r["full_name"].reindex(ids)).fillna(d["name"].reindex(ids))
    a["position"] = known["position"].reindex(ids).fillna(r["position"].reindex(ids)).fillna(d["position"].reindex(ids))
    born = pd.to_datetime(h["born"].reindex(ids), errors="coerce").fillna(pd.to_datetime(r["birth_date"].reindex(ids), errors="coerce"))
    a["age"] = (pd.Timestamp(y, 9, 1) - born).dt.days / 365.25
    a["exp"] = y - d["draft_year"].reindex(ids).fillna(h["first"].reindex(ids)).fillna(y).astype(float)
    a["logpick"] = np.log(d["nfl_pick"].reindex(ids).fillna(300).astype(float))
    free = a["position"].map(h["free"].loc[y] if ended and y in h["free"].index else h["free"].loc[y - 3:y - 1].mean())

    for end, part in (("", past), ("_r", past[past["week"] > w - 4])):       # the season so far, and the last four weeks
        g = part.groupby("player_id")
        n = g["week"].nunique().reindex(ids).fillna(0)
        a["gr" if end else "g0"], played = n, n.replace(0, np.nan)
        a["xr" if end else "x0"] = g["pts"].sum().reindex(ids) / played - free
        for c in COUNTS:
            a[c + end] = (g[c].sum().reindex(ids) / played).fillna(0)
    for k in (1, 2):
        a[f"x{k}"] = x[y - k].reindex(ids) if y - k in x else np.nan
        a[f"g{k}"] = games[y - k].reindex(ids).fillna(0) if y - k in games else 0.0
    t = [a["g0"], 0.5 * a["g1"], 0.25 * a["g2"]]
    a["level"] = sum(i * a[f"x{k}"].fillna(0) for k, i in enumerate(t)) / (sum(t) + 3)
    a["best"] = a[["x0", "x1", "x2"]].max(axis=1)

    a["snap"] = snaps[(snaps["week"] <= w) & (snaps["week"] > w - 4)].groupby("id")["offense_pct"].mean().reindex(ids).fillna(0)
    a["depth"] = depth_chart(depth, min(w + 1, last), day).reindex(ids).clip(upper=4).fillna(5)
    status = r["status"].reindex(ids)
    a["act"], a["res"] = status.isin(["ACT", "INA"]).astype(int), (status == "RES").astype(int)
    a["none"] = 1 - a["act"] - a["res"]
    hurt = injuries[injuries["week"] == w].drop_duplicates("gsis_id", keep="last").set_index("gsis_id")["report_status"]
    a["inj"] = hurt.map({"Out": 3, "Doubtful": 2, "Questionable": 1}).reindex(ids).fillna(0)
    before = weeks[weeks["season"] < y].drop_duplicates("player_id", keep="last").set_index("player_id")["team"].reindex(ids)
    a["team"] = r["team"].reindex(ids)
    a["moved"] = ((a["team"] != before) & before.notna() & a["team"].notna()).astype(int)
    job, level = a["team"] + a["position"], a["level"].where(a["act"] == 1)
    top = level.groupby(job).transform("max")
    second = level.groupby(job).transform(lambda s: s.nlargest(2).iloc[-1] if s.notna().sum() > 1 else -9)
    a["rival"] = pd.Series(np.where(level == top, second, top), index=ids).fillna(-9)
    return a[a["age"].notna() & a["position"].isin(POS)].rename_axis("id").reset_index()


def snap_ids(snaps: pd.DataFrame, ids: pd.DataFrame) -> pd.DataFrame:
    to = ids.dropna(subset=["pfr_id", "gsis_id"]).drop_duplicates("pfr_id").set_index("pfr_id")["gsis_id"]
    return snaps.assign(id=snaps["pfr_player_id"].map(to))


# ---- today ----
def download(folder, y: int):
    """This season's files, last season's weekly stats, and from March the next season's depth charts."""
    for k, f in FILES.items():
        data._get(f"{data.NFLVERSE}/{f}_{y}.csv", folder / f"{k}.csv", refresh=True)
    data._get(f"{data.NFLVERSE}/{FILES['week']}_{y - 1}.csv", folder / "before.csv")
    if dt.date.today() >= dt.date(y + 1, 3, 25):
        data._get(f"{data.NFLVERSE}/{FILES['depth']}_{y + 1}.csv", folder / "depth.csv", refresh=True)


def today_state(folder, day: str, sleeper: dict, ids: pd.DataFrame) -> pd.DataFrame:
    """Everyone as of `day`, from the files in `folder`. From March a new season starts: nobody has played yet, and teams come
    from Sleeper."""
    y = data.LAST_STATS
    read = {k: pd.read_csv(folder / f"{k}.csv", low_memory=False, usecols=(lambda c: c in {"dt", "team", "gsis_id", "pos_abb", "pos_rank"}) if k == "depth" else None)
            for k in FILES}
    weeks = weekly(pd.concat([pd.read_csv(folder / "before.csv", low_memory=False), read["week"]]))
    snaps, last = snap_ids(read["snaps"], ids), 18
    done = sum(str(kickoff(y) + dt.timedelta(7 * k + 5)) <= day for k in range(last))         # a week ends on its Tuesday
    w = min(done, int(weeks.loc[weeks["season"] == y, "week"].max()))
    if day >= f"{y + 1}-03-01":
        return state(y + 1, 0, last, history(y), weeks, sleeper_roster(sleeper, ids), read["depth"], read["injuries"].head(0), snaps.head(0), day)
    r = read["roster"]
    r = r[(r["week"] == min(w + 1, r["week"].max())) & r["position"].isin(POS) & r["gsis_id"].notna()]
    return state(y, w, last, history(y), weeks, r, read["depth"], read["injuries"], snaps, day)


def sleeper_roster(sleeper: dict, ids: pd.DataFrame) -> pd.DataFrame:
    to = ids.dropna(subset=["sleeper_id", "gsis_id"]).assign(s=lambda d: d["sleeper_id"].astype(float).astype(int).astype(str)).drop_duplicates("s").set_index("s")["gsis_id"]
    rows = [{"gsis_id": to[i], "full_name": p.get("full_name"), "position": p["position"], "birth_date": p.get("birth_date"), "team": p["team"],
             "status": "RES" if p.get("injury_status") in ("IR", "PUP", "NFI", "Sus") else "ACT"}
            for i, p in sleeper.items() if i in to.index and p.get("position") in POS and p.get("team")]
    return pd.DataFrame(rows)


# ---- what it's worth ----
def worth(past: pd.DataFrame, until: int, *ask: pd.DataFrame) -> list:
    """What each player in the states `ask` can be expected to bring from there on, learned from seasons before `until`."""
    from sklearn.ensemble import ExtraTreesRegressor
    table = lambda d: np.column_stack([d[USES].fillna(-3).to_numpy(float), *[d["position"] == p for p in POS]])
    total = [np.zeros(len(q)) for q in ask]
    for k in range(7):          # the rest of this season, then the next six
        h = past[(past["y"] + k < until) & past[f"f{k}"].notna()]
        h = h[h["left"] > 0] if k == 0 else h
        trees = ExtraTreesRegressor(80, min_samples_leaf=8, max_features=0.5, random_state=0, n_jobs=-1)
        trees.fit(table(h), h[f"f{k}"], sample_weight=0.9 ** (until - 1 - k - h["y"]))
        for i, q in enumerate(ask):
            p = np.maximum(0, trees.predict(table(q)))
            total[i] += np.where(q["left"] > 0, p, 0) if k == 0 else settings.DISCOUNT ** (k - 1) * p
    return total


def log_points(place, points: np.ndarray) -> np.ndarray:
    return np.log(np.interp(place, np.arange(1, len(points) + 1), points) + 3)


def change(was: pd.DataFrame, now: pd.DataFrame, price: np.ndarray, points: np.ndarray) -> pd.DataFrame:
    """What changed between two states of the same players (same index, with `own` = their rank by worth()). price: log
    points at the experts' place at the first."""
    f = pd.DataFrame({"price": price}, index=now.index)
    for p in POS:
        f[p] = (now["position"] == p).astype(float)
    f["own_was"], f["own_now"] = log_points(was["own"], points), log_points(now["own"], points)
    f["own_moved"], f["own_gap"] = f["own_now"] - f["own_was"], f["own_now"] - f["price"]
    for c in ("depth", "act", "res", "none", "inj", "snap", "rival"):
        f[c + "_was"], f[c + "_now"], f[c + "_moved"] = was[c], now[c], now[c] - was[c]
    same = (was["y"] == now["y"]).to_numpy()
    old = was["x0"].fillna(was["x1"]).fillna(0)
    f["better"] = now["x0"].fillna(0) - np.where(same, was["x0"].fillna(0), old)
    f["lately"], f["better_lately"], f["games_lately"], f["games"] = now["xr"].fillna(-3), now["xr"].fillna(-3) - old, now["gr"], now["g0"]
    f["team"] = ((was["team"] != now["team"]) & was["team"].notna() & now["team"].notna()).astype(float)
    f["age"], f["exp"], f["logpick"] = now["age"], now["exp"], now["logpick"]
    when = lambda s: np.where(s["left"] == 0, 5, s["w"] / 4 + 1)
    f["from"], f["to"] = np.where(same, when(was), 0), when(now)
    f["weeks"] = np.maximum(slot(now) - slot(was), 1)
    return f


def slot(s: pd.DataFrame) -> np.ndarray:
    """A number for each week, 20 a year, so that the season's end is two before the next season's start."""
    return (20 * s["y"] + np.where((s["left"] == 0) | (s["w"] == END), 18, s["w"])).to_numpy()


def pairs(lists: pd.DataFrame, years, steps=STEPS):
    """Every two lists that are `steps` lists apart, from last season's end to this season's end: (first, second), for the players
    FantasyPros had in its first 400 at the first. (Adding low players who later climbed would teach that low players climb.)"""
    s = {k: g.drop_duplicates("id").set_index("id") for k, g in lists.groupby(slot(lists))}
    for y in years:
        at = [t for t in (20 * y - 2, *range(20 * y, 20 * y + 19)) if t in s]
        for i, a in enumerate(at):
            for k in steps:
                if i + k < len(at):
                    was, now = s[a], s[at[i + k]]
                    both = now.index[now.index.isin(was.index)]
                    was, now = was.loc[both], now.loc[both]
                    near = was["place"] <= 400
                    yield was[near], now[near]


def learn(lists: pd.DataFrame, points: np.ndarray, years):
    """How a price usually moves when a player's state changes (log points), from FantasyPros's past lists."""
    from sklearn.ensemble import ExtraTreesRegressor
    x, t = [], []
    for was, now in pairs(lists, years):
        b = log_points(was["place"], points)
        x.append(change(was, now, b, points))
        t.append(log_points(now["place"], points) - b)
    return ExtraTreesRegressor(100, min_samples_leaf=15, max_features=0.5, random_state=0, n_jobs=-1).fit(pd.concat(x).astype("float32"), np.concatenate(t))


def moves(was: pd.DataFrame, now: pd.DataFrame, place: pd.Series, points: np.ndarray) -> pd.Series:
    """How much each player's price should move since the review, in log points. place: the experts' place at the review.
    was, now: states from then and today."""
    states, lists = pd.read_csv(STATES), pd.read_csv(LISTS)
    was, now = was.set_index("id"), now.set_index("id")
    was["own"], now["own"] = (pd.Series(v, index=q.index).rank(ascending=False, method="first") for q, v in
                              zip((was, now), worth(states, int(now["y"].max()), was, now)))
    both = place.index[place.index.isin(was.index) & place.index.isin(now.index)]
    was, now = was.loc[both], now.loc[both]
    f = change(was, now, log_points(place[both], points), points)
    model = learn(lists, points, range(LISTS_SINCE, int(lists["y"].max()) + 1))
    return pd.Series(model.predict(f), index=both) + KEEP * f["own_moved"]


# ---- once a year ----
def read(k: str, y: int) -> pd.DataFrame:
    return pd.read_csv(FOLDER / f"{k}_{y}.csv", low_memory=False)


def season(y: int, points=POINTS) -> pd.DataFrame:
    """Everyone after each week in `points` and after the last week, with what he brought from there: f0 in the rest of that
    season, f1 to f6 in the next six (empty where they haven't been played)."""
    weeks, h = weekly(pd.concat([read("week", t) for t in range(SINCE, y + 1)])), history(data.LAST_STATS)
    now, ids = weeks[weeks["season"] == y], pd.read_csv(data.RAW / "db_playerids.csv", low_memory=False)
    last, out = int(now["week"].max()), []
    roster, depth, injuries, snaps = read("roster", y), read("depth", y), read("injuries", y), snap_ids(read("snaps", y), ids)
    roster = roster[roster["gsis_id"].notna() & roster["position"].isin(POS)]
    for w in sorted({w for w in points if w < last} | {last}):
        a = state(y, w, last, h, weeks, roster[roster["week"] == min(w + 1, last)], depth, injuries, snaps, str(kickoff(y) + dt.timedelta(7 * w)))
        rest = now[now["week"] > w].groupby("player_id")["pts"].sum().reindex(a["id"]).fillna(0).to_numpy()
        a["f0"] = (rest - a["position"].map(h["season_free"].loc[y]) * (last - w) / last).clip(lower=0) * 17 / last if w < last else 0.0
        for k in range(1, 7):
            a[f"f{k}"] = h["par17"][y + k].reindex(a["id"]).fillna(0).to_numpy() if y + k in h["par17"] else np.nan
        out.append(a)
    return pd.concat(out, ignore_index=True)


def listed(y: int) -> pd.DataFrame:
    """season() after every week, for the players on FantasyPros's list of that moment, with their `place` in this page's scoring."""
    from . import prices
    log = subprocess.check_output(["git", "-C", str(PAST_LISTS), "log", "--format=%cs %h", "--", "files/values-players.csv"], text=True)
    commits = [x.split() for x in log.splitlines()][::-1]
    i = pd.read_csv(data.RAW / "db_playerids.csv", low_memory=False).dropna(subset=["fantasypros_id", "gsis_id"])
    to, inp, rungs = dict(zip(i["fantasypros_id"].astype(float), i["gsis_id"])), json.loads(prices.INPUTS.read_text()), prices.ladder()
    out = []
    for left, a in season(y, range(19)).groupby("left", sort=False):
        w = a["w"].iloc[0]
        day = kickoff(y) + dt.timedelta(7 * int(w) + 1 if w else 0) if left else dt.date(y + 1, 1, 14)
        when, commit = [c for c in commits if c[0] <= str(day)][-1]
        if left and (day - dt.date.fromisoformat(when)).days > 6:
            continue
        text = subprocess.check_output(["git", "-C", str(PAST_LISTS), "show", f"{commit}:files/values-players.csv"], text=True)
        f = pd.read_csv(io.StringIO(text), encoding="utf-8-sig").query("pos in @POS and ecr_2qb.notna()").sort_values("ecr_2qb").drop_duplicates(["player", "pos"])
        a = a.set_index("id")
        by_name = {(prices.key_name(str(n)), p): i for i, n, p in zip(a.index, a["name"], a["position"])}
        known = [to.get(x) for x in pd.to_numeric(f["fp_id"], errors="coerce")]
        f["id"] = [x if x in a.index else by_name.get((prices.key_name(n), p)) for x, n, p in zip(known, f["player"], f["pos"])]
        rank = f.dropna(subset=["id"]).drop_duplicates("id").set_index("id")["ecr_2qb"]
        rank = rank.reindex(a.index).dropna()
        a["place"] = prices.expert_places(rank + np.arange(len(rank)) * 1e-6, a.loc[rank.index, "position"], inp, rungs).round()
        out.append(a[a["place"].notna()].reset_index())
    return pd.concat(out, ignore_index=True)


def own_rank(past: pd.DataFrame, d: pd.DataFrame) -> pd.Series:
    """Each player's rank by worth() at each moment, learned only from the seasons before."""
    out = pd.Series(np.nan, index=d.index)
    for y, q in d.groupby("y"):
        v = pd.Series(worth(past, y, q)[0], index=q.index)
        out[q.index] = v.groupby(q["w"]).rank(ascending=False, method="first")
    return out


def build():
    """states.csv.gz and lists.csv.gz. About three minutes, after the downloads."""
    from concurrent.futures import ProcessPoolExecutor
    FOLDER.mkdir(parents=True, exist_ok=True)
    for y in range(SINCE, data.LAST_STATS + 1):
        for k, f in FILES.items():
            data._get(f"{data.NFLVERSE}/{f}_{y}.csv", FOLDER / f"{k}_{y}.csv")
    if not PAST_LISTS.exists():
        subprocess.check_call(["git", "clone", "-q", "https://github.com/dynastyprocess/data", str(PAST_LISTS)])
    with ProcessPoolExecutor(4) as pool:
        s = pd.concat(pool.map(season, range(SINCE, data.LAST_STATS + 1)), ignore_index=True)
        x = pd.concat(pool.map(listed, range(LISTS_SINCE, data.LAST_STATS + 1)), ignore_index=True)
    s.round(2).to_csv(STATES, index=False)
    first = pd.read_csv(LISTS).query("y == 2020")      # January 2021, from data/past_lists. That year's weekly lists weren't kept up
    x["own"] = own_rank(s, x)
    x = pd.concat([first, x], ignore_index=True)
    x.round(2).to_csv(LISTS, index=False)


if __name__ == "__main__":
    build()
