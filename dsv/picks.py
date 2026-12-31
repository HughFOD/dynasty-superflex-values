"""Rookie pick values.

1. Every drafted QB/RB/WR/TE gets a value from what he actually did: points above replacement in each
   of his first seasons (a bench season counts as zero), seasons 1-5 observed, seasons 6-10 projected
   from the age curves. Later seasons count a bit less (settings.DISCOUNT).
2. Before a rookie plays, the only things known are his position, where the NFL drafted him and his
   age. `Board` learns, from older classes only, what players with that profile went on to be worth,
   and ranks each class the way a sharp drafter in this league would: that ranking is the rookie draft.
3. Pick 1.01 is the first player off that board, 1.02 the second, and so on. Averaging over the
   classes gives the value of each pick.
"""
import numpy as np
import pandas as pd

import settings
from . import ages

POS = ["QB", "RB", "WR", "TE"]


def career(draft: pd.DataFrame, s: pd.DataFrame, last_full: int = settings.LAST_FULL_SEASON) -> pd.DataFrame:
    """One row per drafted player: points (pts_1..) and points above replacement (par_1..) for seasons
    1-10 after the draft. A season the player didn't play counts 0; a season that hasn't happened yet
    is left empty."""
    d = draft.copy()
    by = s.set_index(["player_id", "season"])
    for t in range(1, settings.LONG_RUN_TO + 1):
        yr = d["draft_year"] + t - 1
        key = list(zip(d["gsis_id"], yr))
        for col in ("pts", "par"):
            v = by[col].reindex(key).to_numpy()
            v = np.where(np.isnan(v), 0.0, v)
            d[f"{col}_{t}"] = np.where(yr <= last_full, v, np.nan)
    return d


def add_values(c: pd.DataFrame, curves: dict, repl_avg: dict) -> pd.DataFrame:
    """par3: points above replacement over seasons 1-3 (what the test checks).
    pts3: average fantasy points per season over seasons 1-3.
    value: discounted points above replacement, seasons 1-5 as played plus 6-10 projected from the
    player's level in seasons 4-5 and the age curve for his position. A class with only 3 or 4 seasons in
    is projected from there instead. Empty if 3 seasons aren't in."""
    c = c.copy()
    n3 = settings.SEASONS_TESTED
    c["par3"] = c[[f"par_{t}" for t in range(1, n3 + 1)]].sum(axis=1, min_count=n3)
    c["pts3"] = c[[f"pts_{t}" for t in range(1, n3 + 1)]].mean(axis=1)
    c.loc[c[f"pts_{n3}"].isna(), "pts3"] = np.nan
    d = settings.DISCOUNT
    n5 = settings.SEASONS_VALUED
    obs, tail = [], []
    for _, r in c.iterrows():
        k = sum(not np.isnan(r[f"pts_{t}"]) for t in range(1, n5 + 1))     # seasons in so far, 5 at most
        if k < n3 or np.isnan(r["rookie_age"]):
            obs.append(np.nan)
            tail.append(np.nan)
            continue
        level = (r[f"pts_{k - 1}"] + r[f"pts_{k}"]) / 2
        proj = ages.project(level, r["rookie_age"] + k - 1, r["position"], settings.LONG_RUN_TO - k, curves)
        later = [max(0.0, p - repl_avg[r["position"]]) * d ** (k + i) for i, p in enumerate(proj)]
        obs.append(sum(r[f"par_{t}"] * d ** (t - 1) for t in range(1, k + 1)) + sum(later[:n5 - k]))
        tail.append(sum(later[n5 - k:]))
    c["value_tail"] = tail
    c["value"] = np.array(obs) + c["value_tail"]
    c["hit"] = (c[[f"par_{t}" for t in range(1, n3 + 1)]] > 0).any(axis=1).astype(float)
    c.loc[c[f"par_{n3}"].isna(), "hit"] = np.nan
    return c


def on_17_games(sv: pd.DataFrame) -> pd.DataFrame:
    """Seasons scaled to 17 games, as the players behind the price scale are (dsv/players.py)."""
    full = sv.groupby("season")["games"].transform("max").clip(lower=16, upper=17)
    return sv.assign(**{k: sv[k] * 17 / full for k in ("pts", "par", "repl")})


def ahead(c: pd.DataFrame, curves: dict, repl_avg: dict, seasons: int = settings.PLAYER_HORIZON) -> pd.Series:
    """Points above a free player over each rookie's first `seasons` seasons, each one counting 85% of the one before: the
    same measure as the price scale, so a pick and a player can share it. Seasons still to come are projected from his last
    two and the age curves. Empty if his first three aren't in."""
    def one(r):
        k = sum(not np.isnan(r[f"pts_{t}"]) for t in range(1, seasons + 1))
        if k < min(settings.SEASONS_TESTED, seasons) or np.isnan(r["rookie_age"]):
            return np.nan
        got = sum(r[f"par_{t}"] * settings.DISCOUNT ** (t - 1) for t in range(1, k + 1))
        if k == seasons:
            return got
        proj = ages.project((r[f"pts_{k - 1}"] + r[f"pts_{k}"]) / 2, r["rookie_age"] + k - 1, r["position"], seasons - k, curves)
        return got + sum(max(0.0, p - repl_avg[r["position"]]) * settings.DISCOUNT ** (k + i) for i, p in enumerate(proj))
    return c.apply(one, axis=1)


def class_weights(years, recency: float = 1.0) -> np.ndarray:
    """Recent draft classes count more: each year back from the newest class multiplies a player's
    weight by `recency` (1.0 = every class counts the same). Rookies score sooner than they did ten
    years ago, so the newest classes say the most about the next one."""
    y = np.asarray(years, dtype=float)
    return recency ** (np.nanmax(y) - y) if len(y) else y


class Board:
    """Expected value of a rookie from his position, NFL draft pick and age, learned from earlier
    classes: a weighted average over past players at the same position, weighting players drafted
    near the same pick and at a similar age most. `bw_pick` is in log-pick units (0.35 is roughly
    'within 40% of the same pick number'), `bw_age` in years."""

    def __init__(self, bw_pick: float = 0.35, bw_age: float = 1.0, target: str = "value", recency: float = 1.0):
        self.bw_pick, self.bw_age, self.target, self.recency = bw_pick, bw_age, target, recency

    def fit(self, c: pd.DataFrame):
        self.train = c.dropna(subset=[self.target, "rookie_age"])
        return self

    def predict(self, c: pd.DataFrame) -> np.ndarray:
        out = np.full(len(c), np.nan)
        for pos in POS:
            tr = self.train[self.train["position"] == pos]
            m = (c["position"] == pos).to_numpy()
            if not m.any() or tr.empty:
                continue
            lp = np.log(c.loc[m, "nfl_pick"].to_numpy())[:, None]
            age = c.loc[m, "rookie_age"].fillna(tr["rookie_age"].median()).to_numpy()[:, None]
            w = np.exp(-0.5 * ((lp - np.log(tr["nfl_pick"].to_numpy())) / self.bw_pick) ** 2
                       - 0.5 * ((age - tr["rookie_age"].to_numpy()) / self.bw_age) ** 2)
            w = w * class_weights(tr["draft_year"], self.recency)[None, :]
            out[m] = (w * tr[self.target].to_numpy()).sum(1) / np.maximum(w.sum(1), 1e-12)
        return out


def board_order(c: pd.DataFrame, expected: np.ndarray) -> pd.DataFrame:
    """Each class ranked by expected value: slot 1 = pick 1.01."""
    c = c.assign(expected=expected)
    c = c.sort_values(["draft_year", "expected"], ascending=[True, False])
    c["slot"] = c.groupby("draft_year").cumcount() + 1
    return c


def adp_order(c: pd.DataFrame, adp: pd.DataFrame, expected: np.ndarray) -> pd.DataFrame:
    """Each class in the order real rookie drafts took them (MyFantasyLeague ADP). Anyone without an
    ADP goes after, in board order."""
    c = c.assign(expected=expected)
    a = adp.drop_duplicates("gsis_id").set_index("gsis_id")["adp"]
    c["adp"] = c["gsis_id"].map(a)
    c["_k"] = c["adp"].fillna(1000 - c["expected"].fillna(0) / 1e6)
    c = c.sort_values(["draft_year", "_k"])
    c["slot"] = c.groupby("draft_year").cumcount() + 1
    return c.drop(columns="_k")


def chart_order(c: pd.DataFrame, adp: pd.DataFrame, years, **kw) -> pd.DataFrame:
    """The classes behind the published chart. Classes before settings.ADP_FROM are in the model's board
    order (each built without seeing itself); later ones in the order real rookie drafts took them."""
    c = c[c["draft_year"].isin(years)].reset_index(drop=True)
    e = leave_class_out(c, years, **kw)
    ob, oa = board_order(c, e), adp_order(c, adp, e)
    return pd.concat([ob[ob["draft_year"] < settings.ADP_FROM], oa[oa["draft_year"] >= settings.ADP_FROM]],
                     ignore_index=True)


def leave_class_out(c: pd.DataFrame, years, **kw) -> np.ndarray:
    """Expected values where each class is predicted only from the other classes (for building the
    older classes' boards without a class seeing itself)."""
    out = np.full(len(c), np.nan)
    for y in years:
        m = (c["draft_year"] == y).to_numpy()
        b = Board(**kw).fit(c[(c["draft_year"] != y) & c["draft_year"].isin(years)])
        out[m] = b.predict(c[m])
    return out


def falling_fits(raws: np.ndarray, to: int = None) -> np.ndarray:
    """a * exp(-((place - 1) / s) ** k) through each row of averages: always falls, and reaches nothing in the end. Least
    squares, s and k on a grid. Used for value: picks here, and the price scale (dsv/scale.py)."""
    raws = np.nan_to_num(np.atleast_2d(np.asarray(raws, float)))
    s, k = (g.ravel() for g in np.meshgrid(np.geomspace(8, 150, 60), np.linspace(0.4, 1.3, 19)))
    shape = lambda n: np.exp(-(np.arange(n)[None, :] / s[:, None]) ** k[:, None])
    F = shape(raws.shape[1])
    size = (F ** 2).sum(axis=1)
    a = np.maximum(raws @ F.T / size, 0)
    best = (a ** 2 * size - 2 * a * (raws @ F.T)).argmin(axis=1)      # least squares, leaving out what's the same for all
    return a[np.arange(len(raws)), best][:, None] * shape(to or raws.shape[1])[best]


def falling_fit(raw: np.ndarray, to: int = None) -> np.ndarray:
    return falling_fits(raw, to)[0]


def curve_fits(raws: np.ndarray) -> np.ndarray:
    """Fits value = a * exp(-b * (pick - 1)) + c to each row of per-pick averages: a smooth line that always
    falls, quickly at the top of the draft and slowly later, with a floor. b is searched on a grid,
    a and c by least squares; a and c are kept at or above zero. Picks nobody has are skipped (the same ones in every row).
    Used for points a season and hit rates, which don't fall to nothing. Value does (backtest/final_check.py)."""
    raws = np.atleast_2d(raws)
    k = np.arange(raws.shape[1], dtype=float)
    ok = ~np.isnan(raws[0])
    err, out = np.full(len(raws), np.inf), np.empty_like(raws)
    for b in np.linspace(0.005, 0.5, 200):
        X = np.c_[np.exp(-b * k), np.ones_like(k)]
        fit = np.maximum(raws[:, ok] @ np.linalg.pinv(X[ok]).T, 0) @ X.T
        e = ((fit[:, ok] - raws[:, ok]) ** 2).sum(axis=1)
        better = e < err
        err[better], out[better] = e[better], fit[better]
    return out


def curve_fit(raw: np.ndarray) -> np.ndarray:
    return curve_fits(raw)[0]


def chart(ordered: pd.DataFrame, teams: int, col: str = "value", recency: float = 1.0) -> pd.DataFrame:
    """Average of `col` at each slot over the classes ("raw"), and a smooth falling curve through them
    ("smooth"). With ~10 classes single picks are noisy: one star at 2.07 shouldn't make 2.07 worth more
    than 2.01."""
    n = teams * settings.ROOKIE_ROUNDS
    o = ordered[ordered["slot"] <= n]
    o = o[o[col].notna()].assign(_w=class_weights(o.loc[o[col].notna(), "draft_year"], recency))
    raw = ((o[col] * o["_w"]).groupby(o["slot"]).sum() / o.groupby("slot")["_w"].sum()).reindex(range(1, n + 1)).to_numpy()
    return pd.DataFrame({"slot": range(1, n + 1), "raw": raw, "smooth": (falling_fit if col.startswith(("value", "par")) else curve_fit)(raw)})


def redraw(ordered: pd.DataFrame, teams: int, col: str, draws: int = 200) -> np.ndarray:
    """The whole curve refitted on draft classes drawn again at random, one row per draw. It shows the luck in which
    classes we happen to have, not a change in the game."""
    n = teams * settings.ROOKIE_ROUNDS
    m = ordered[ordered["slot"] <= n].pivot_table(index="draft_year", columns="slot", values=col).reindex(columns=range(1, n + 1)).to_numpy()
    rng = np.random.default_rng(0)
    return falling_fits(np.array([np.nanmean(m[rng.integers(0, len(m), len(m))], axis=0) for _ in range(draws)]))


def likely(ordered: pd.DataFrame, teams: int, col: str) -> list:
    """How sure each pick's share of a 1.01 is: [low, high], the middle 80% of the redrawn curves."""
    v = redraw(ordered, teams, col)
    return np.percentile(100 * v / v[:, :1], [10, 90], axis=0).round(1).tolist()


def label(slot: int, teams: int) -> str:
    r, k = divmod(slot - 1, teams)
    return f"{r + 1}.{k + 1:02d}"


STARTER_RANK = {"QB": 12, "RB": 24, "WR": 24, "TE": 12}   # "a starter season": QB1/TE1, top-24 RB/WR
KEY_PICKS = [1, 3, 5, "last1", "first2", "mid2", "first3", "first4"]


def finishes(o: pd.DataFrame, ranks: pd.Series, n: int, last_full: int = settings.LAST_FULL_SEASON) -> dict:
    """The same board described by where players finished at their position each season, not points.

    ranks: finish at the position (1 = best), indexed by (player_id, season). A season he didn't play
    counts as unranked. For each pick (smoothed over the 5 picks around it, like the position shares):
    share who were a starter as a rookie, share with a starter season in years 1-3, share who ever
    finished top 12 / top 5 at the position, the typical (median) best finish, and starter seasons so far.
    Also, by round and position: median rookie finish, best finish in years 1-3, and best finish ever."""
    o = o[o["slot"] <= n].copy()
    for t in range(1, settings.LONG_RUN_TO + 1):
        yr = o["draft_year"] + t - 1
        o[f"rk_{t}"] = [ranks.get((g, y), 999.0) if y <= last_full else np.nan for g, y in zip(o["gsis_id"], yr)]
    allr = o[[f"rk_{t}" for t in range(1, settings.LONG_RUN_TO + 1)]]
    o["rookie"] = o["rk_1"]
    o["best3"] = o[["rk_1", "rk_2", "rk_3"]].min(axis=1)
    o["best"] = allr.min(axis=1)
    cut = o["position"].map(STARTER_RANK)
    o["start_rookie"] = (o["rookie"] <= cut).astype(float)
    o["start_3"] = (o["best3"] <= cut).astype(float)
    o["top12"] = (o["best"] <= 12).astype(float)
    o["top5"] = (o["best"] <= 5).astype(float)
    o["start_seasons"] = allr.le(cut, axis=0).sum(axis=1)
    g = o.groupby("slot")
    roll = lambda x: x.reindex(range(1, n + 1)).rolling(5, center=True, min_periods=1).mean().round(3).tolist()
    per_pick = {k: roll(g[k].mean()) for k in ("start_rookie", "start_3", "top12", "top5", "start_seasons")}
    per_pick["best_median"] = roll(g["best"].median())
    o["round"] = (o["slot"] - 1) // (n // settings.ROOKIE_ROUNDS) + 1
    by_pos = (o.groupby(["round", "position"])
               .agg(n=("slot", "size"), rookie=("rookie", "median"), best3=("best3", "median"),
                    best=("best", "median"), start_rookie=("start_rookie", "mean"), start_3=("start_3", "mean"),
                    top5=("top5", "mean"))
               .reset_index().round(3).to_dict("records"))
    return {"per_pick": per_pick, "by_pos": by_pos}
