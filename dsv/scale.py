"""The price scale: how much the 1st, 20th or 100th player on a list is worth, from our own history.

After each past season, every player is ranked by what players like him had gone on to score (dsv/players.py, never
using the season being ranked). Then we look at what the player at each place really scored over the next six seasons:
points above a free player, each year out counting 85% of the one before. A smooth falling curve goes through the
averages.

Points add up: two players worth 100 points each bring as much as one worth 200. The calculator adds a side up as the
square root of its squared prices, so the price is the square root of the points, with 10,000 for the first place. That
way a side's total always stands for its points added together.

`test()` is the check: a scale built on older seasons only, against what happened in newer ones.
"""
import json

import numpy as np
import pandas as pd

import settings
from . import data, players

SCALE = data.ROOT / "output" / "price_scale.json"
PLACES = 300                 # places with enough players behind them to measure
TO = 450                     # places priced
TOP = 10000.0
CHECKS = {"seasons_apart": {"horizon": 3, "built_on": (2011, 2016), "checked_on": (2019, 2022)},   # nothing overlaps
          "six_seasons": {"horizon": 6, "built_on": (2011, 2015), "checked_on": (2016, 2019)}}     # as far ahead as the real one


def by_place(r: pd.DataFrame, learn, rank, horizon: int) -> pd.DataFrame:
    """What the player at each place went on to score, one column per season in `rank`. A season is ranked from the
    seasons in `learn`, never from itself."""
    k = r[(r["nfut"] == horizon) & (r["games"] >= 1)].reset_index(drop=True)
    out = {}
    for t in rank:
        q = k[k["t"] == t].reset_index(drop=True)
        guess = pd.Series(players.predict(k[k["t"].isin([y for y in learn if y != t])], q)[:, 0])
        out[t] = q["fut"].groupby(guess.rank(ascending=False, method="first")).first().reindex(range(1, PLACES + 1))
    return pd.DataFrame(out).fillna(0.0)


def curve(raw: np.ndarray, to: int = PLACES) -> np.ndarray:
    """a * exp(-((place - 1) / s) ** k): always falls, and reaches nothing in the end. Least squares, s and k on a grid."""
    raw, x = np.asarray(raw, float), np.arange(len(raw), dtype=float)
    best = None
    for k in np.linspace(0.4, 1.3, 19):
        for s in np.geomspace(8, 150, 60):
            f = np.exp(-(x / s) ** k)
            a = max(0.0, float(f @ raw / (f @ f)))
            err = float(((a * f - raw) ** 2).sum())
            if best is None or err < best[0]:
                best = (err, a, s, k)
    _, a, s, k = best
    return a * np.exp(-(np.arange(to) / s) ** k)


def to_price(points: np.ndarray) -> np.ndarray:
    return TOP * np.sqrt(points / points[0])


def miss(shape: np.ndarray, real: np.ndarray, top: int) -> float:
    """Average miss in points per place over the first `top`. Shapes are put on the same total first, because only the
    shape matters for a trade. Real averages are smoothed over five places."""
    n = 150
    p = shape[:n] * real[:n].sum() / shape[:n].sum()
    r = pd.Series(real).rolling(5, center=True, min_periods=1).mean().to_numpy()
    return float(np.abs(p[:top] - r[:top]).mean())


def test(s: pd.DataFrame, dr: pd.DataFrame, others: dict) -> dict:
    """others: {name: points at each place} for the scales to beat."""
    out, keep = {}, settings.PLAYER_HORIZON
    pad = lambda v: np.concatenate([np.asarray(v, float), np.zeros(PLACES)])[:PLACES]
    try:
        for name, c in CHECKS.items():
            settings.PLAYER_HORIZON = c["horizon"]
            r = players.rows(s, dr, settings.DEFAULT_TEAMS)
            old, new = (list(range(a, b + 1)) for a, b in (c["built_on"], c["checked_on"]))
            ours = curve(by_place(r, old, old, c["horizon"]).mean(axis=1))
            real = by_place(r, old, new, c["horizon"])
            shapes = {"ours": ours, **{k: pad(v) for k, v in others.items()}}
            out[name] = {**c, "miss": {k: {str(top): round(miss(v, real.mean(axis=1).to_numpy(), top), 1) for top in (24, 150)}
                                       for k, v in shapes.items()},
                         "without_a_season": {str(t): {k: {str(top): round(miss(v, real.drop(columns=t).mean(axis=1).to_numpy(), top), 1)
                                                           for top in (24, 150)} for k, v in shapes.items()} for t in new}}
    finally:
        settings.PLAYER_HORIZON = keep
    return out


def build(s: pd.DataFrame, dr: pd.DataFrame) -> dict:
    r = players.rows(s, dr, settings.DEFAULT_TEAMS)
    seasons = sorted(players.known(r)["t"].unique().tolist())
    points = curve(by_place(r, seasons, seasons, settings.PLAYER_HORIZON).mean(axis=1), TO)
    return {"seasons": [int(seasons[0]), int(seasons[-1])], "points": points.round(2).tolist(),
            "price": to_price(points).round(1).tolist()}


def setup(s: pd.DataFrame, dr: pd.DataFrame, others: dict):
    SCALE.write_text(json.dumps({**build(s, dr), "test": test(s, dr, others)}, indent=1))


def rungs() -> np.ndarray:
    return np.array(json.loads(SCALE.read_text())["price"])
