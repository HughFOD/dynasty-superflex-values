"""Our own numbers for every player: the points above a free player he can be expected to bring over the next six seasons.

Each player-season since 2011 is described by what was known when it ended: position, age, years in the league, NFL draft
pick, and the last three seasons' scoring, games, targets, carries, passes and efficiency. For each of the next six seasons
a forest of decision trees learns what players like that went on to do, from seasons that had already been played. Later
seasons count 85% of the one before, as in the price scale.

How it's used (dsv/prices.py): for a quarter of the order of the first TOP players and half of it below them. backtest/player_order.py
tests it against FantasyPros's lists of each January since 2020.
"""
import numpy as np
import pandas as pd

import settings
from . import data, league

POS = ["QB", "RB", "WR", "TE"]
AHEAD = settings.PLAYER_HORIZON
RATES = ["targets", "carries", "attempts", "epa", "yards", "target_share"]
USES = ["age", "exp", "logpick", "level", "level3", "best", "x0", "x1", "x2", "games0", "games1", "games2", *RATES]
TOP = 150        # places on the list that belong to the AI review
MIX = 0.25       # our numbers' share of the order there
LOW_MIX = 0.5    # and below it. The rest is FantasyPros's order, which also brings in news
# Below TOP, how much of the forecast came true for players the market had passed over, by age (backtest/player_order.py).
# Mostly it says that an older player whom nobody rates has usually lost his job, which last season's stats don't show. The
# share changes gradually between the ages, which are three years later for quarterbacks.
CAME_TRUE = {"young": 0.58, "prime": 0.36, "old": 0.23}
AT_AGE = {"young": 23, "prime": 26.5, "old": 30}


def stage(position, age) -> np.ndarray:
    position, age = np.asarray(position), np.asarray(age, float)
    return np.where(age >= np.where(position == "QB", 31, 28), "old", np.where(age < 24.5, "young", "prime"))


def came_true(position, age, shares: dict = CAME_TRUE) -> np.ndarray:
    age = np.asarray(age, float) - np.where(np.asarray(position) == "QB", 3, 0)
    return np.interp(age, list(AT_AGE.values()), [shares[k] for k in AT_AGE])


def features(teams: int = settings.DEFAULT_TEAMS) -> pd.DataFrame:
    """One row per player and season t, with points above a free player in each season after it (f1..f6, empty if it hasn't
    been played). Players who missed season t, or were drafted and haven't played yet, are included."""
    s, d = data.stats(extra=True), data.draft()
    born = data.players().set_index("gsis_id")["birth_date"]
    s["age"] = data.age_on(s["player_id"].map(born), s["season"])
    s = league.add_value(s.drop_duplicates(["player_id", "season"]), teams)
    full, g = s.groupby("season")["games"].transform("max").clip(upper=17), s["games"].clip(lower=1)
    s["par17"], s["x"] = s["par"] * 17 / full, s["pts"] / g - s["repl"] / full
    s["yards"] = s["receiving_yards"] + s["rushing_yards"]
    for c in ("targets", "carries", "attempts", "epa", "yards"):
        s[c] = s[c] / g
    d = d.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id").set_index("gsis_id")
    who = s.sort_values("season").drop_duplicates("player_id", keep="last").set_index("player_id")
    first = s.groupby("player_id")["season"].min()
    at = {c: s.pivot_table(index="player_id", columns="season", values=c) for c in ["x", "games", "par17", "age", *RATES]}
    out = []
    for t in range(settings.FIRST_SEASON + 1, int(s["season"].max()) + 1):
        ids = at["x"][t].dropna().index.union(at["x"][t - 1].dropna().index).union(d.index[d["draft_year"].between(t - 1, t)])
        a = pd.DataFrame({"t": t, "name": who["name"].reindex(ids).fillna(d["name"].reindex(ids)),
                          "position": who["position"].reindex(ids).fillna(d["position"].reindex(ids))}, index=ids)
        a["age"] = (at["age"][t].reindex(ids).fillna(at["age"][t - 1].reindex(ids) + 1)
                    .fillna(d["rookie_age"].reindex(ids) + t - d["draft_year"].reindex(ids)))
        a["exp"] = t - d["draft_year"].reindex(ids).fillna(first.reindex(ids)).astype(float)
        a["logpick"] = np.log(d["nfl_pick"].reindex(ids).fillna(300).astype(float))
        for back in range(3):
            for c in ("x", "games"):
                a[f"{c}{back}"] = at[c][t - back].reindex(ids) if t - back in at[c] else np.nan
            a[f"games{back}"] = a[f"games{back}"].fillna(0)
        w = [a["games0"], 0.5 * a["games1"], 0.25 * a["games2"]]
        x = [a[f"x{back}"].fillna(0) for back in range(3)]
        a["level"] = (w[0] * x[0] + w[1] * x[1]) / (w[0] + w[1] + 3)
        a["level3"] = sum(i * j for i, j in zip(w, x)) / (sum(w) + 3)
        a["best"] = a[["x0", "x1", "x2"]].max(axis=1)
        for c in RATES:
            now, before = (at[c][y].reindex(ids).fillna(0) for y in (t, t - 1))
            a[c] = (w[0] * now + w[1] * before) / (w[0] + w[1] + 1)
        for k in range(1, AHEAD + 1):
            a[f"f{k}"] = at["par17"][t + k].reindex(ids).fillna(0) if t + k in at["par17"] else np.nan
        out.append(a.rename_axis("player_id").reset_index())
    r = pd.concat(out, ignore_index=True)
    return r[r["age"].notna() & r["position"].isin(POS)].reset_index(drop=True)


def forecast(r: pd.DataFrame, t: int) -> pd.DataFrame:
    """Everyone's expected points as things stood after season t, learned only from what had happened by then."""
    from sklearn.ensemble import ExtraTreesRegressor     # only needed here, not for the daily refresh
    table = lambda d: np.column_stack([d[USES].fillna(-3).to_numpy(float), *[d["position"] == p for p in POS]])
    q = r[r["t"] == t].reset_index(drop=True)
    total = np.zeros(len(q))
    for k in range(1, AHEAD + 1):
        past = r[r["t"] <= t - k]
        trees = ExtraTreesRegressor(150, min_samples_leaf=6, max_features=0.5, random_state=0, n_jobs=1)
        trees.fit(table(past), past[f"f{k}"], sample_weight=0.9 ** (t - k - past["t"]))
        total += settings.DISCOUNT ** (k - 1) * np.maximum(0, trees.predict(table(q)))
    return q.assign(forecast=total)


def order(place: np.ndarray, points: np.ndarray, low: np.ndarray, experts: np.ndarray, rungs_points: np.ndarray, share: float = LOW_MIX) -> np.ndarray:
    """Our order. place: where the AI review has each player (empty if it didn't look at him one by one). points: our
    forecast, and low: the same after CAME_TRUE (both empty if we have none). experts: FantasyPros's place. Returns places 1..n.

    The review's players keep places 1 to TOP between them, by a mix of the review and our forecast. The rest follow, by a mix
    of our forecast (share) and FantasyPros's order."""
    place, points, low, experts = (np.asarray(v, float) for v in (place, points, low, experts))
    top = place <= TOP
    out = np.empty(len(place))
    out[top] = mix(place[top], pd.Series(points).rank(ascending=False, method="first").to_numpy()[top], MIX, rungs_points)
    rank = lambda v: pd.Series(v).rank(method="first").to_numpy() + top.sum()
    out[~top] = mix(rank(experts[~top]), rank(-low[~top]), share, rungs_points) + top.sum()
    return out


def mix(theirs: np.ndarray, ours: np.ndarray, share: float, rungs_points: np.ndarray) -> np.ndarray:
    """One order from two, by the points at each place, on a log scale. Where we have no place for a player, theirs decides."""
    log = lambda p: np.log(np.interp(p, np.arange(1, len(rungs_points) + 1), rungs_points) + 3)
    both = np.where(np.isnan(ours), log(theirs), (1 - share) * log(theirs) + share * log(ours))
    return pd.DataFrame({"s": -both, "t": theirs}).sort_values(["s", "t"]).assign(n=lambda d: np.arange(1, len(d) + 1))["n"].sort_index().to_numpy()
