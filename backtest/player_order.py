"""Is our own forecast (dsv/forecast.py) any good at ordering players? Checked against FantasyPros's superflex list of each
January from 2020 to 2026, on what players went on to do since (points above a free player, through the season in progress).
The forecast for a January only learns from seasons finished by then. The first five were used to make choices; the last
two (after 2024 and 2025) were looked at once, afterwards, except that the CAME_TRUE shares use all seven.

lower: the players FantasyPros had below its first 150. Points per player for the first 50 and next 70 of them, when our
    forecast counts for none (so FantasyPros's order), some or all of the order. The CAME_TRUE shares are worked out without
    that January. rank_match: how well the whole order fits what happened (1 = perfectly, 0 = not at all).
upper: the first 150. How far off prices are when our forecast counts for none, some or all of the order.
groups: some of the players our forecast moved there, and what they went on to bring.
piles: trades replayed on the same seasons: a star for 1 to 6 lesser players whose prices add up to the same. Points gained
    over three seasons by the side that gets the pile and by the side that gets the star. "best" sets every lineup knowing
    how the season went, "before" sets it on last season's points, so real managers are in between.

    python backtest/player_order.py
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import settings  # noqa: E402
from dsv import data, forecast, formats, league, prices, scale  # noqa: E402

LISTS, OUT = data.ROOT / "data" / "past_lists", data.ROOT / "backtest" / "player_order.json"
YEARS, LAST, D = range(2019, 2026), 2026, settings.DISCOUNT
MIXES = (0, 0.25, 0.35, 0.5, 0.75, 1)
ROSTER, MOST = 28, {"QB": 5, "RB": 9, "WR": 11, "TE": 4}


def january(r: pd.DataFrame, t: int) -> pd.DataFrame:
    """Everyone after season t: our forecast, his place on FantasyPros's list (in this scoring) and what he did since."""
    q = forecast.forecast(r, t)
    ids = pd.read_csv(data.RAW / "db_playerids.csv", low_memory=False).dropna(subset=["fantasypros_id", "gsis_id"])
    ids = dict(zip(ids["fantasypros_id"].astype(float), ids["gsis_id"]))
    here = set(q["player_id"])
    by_name = {(formats.norm(n), p): i for n, p, i in zip(q["name"], q["position"], q["player_id"])}
    f = pd.read_csv(LISTS / f"{t + 1}.csv")
    f["id"] = [ids.get(i) if ids.get(i) in here else by_name.get((prices.key_name(n), p)) for i, n, p in zip(f["fp_id"], f["player"], f["pos"])]
    q["rank"] = q["player_id"].map(f.dropna(subset=["id"]).drop_duplicates("id").set_index("id")["ecr_2qb"])
    on = q["rank"].notna()
    inp = json.loads(prices.INPUTS.read_text())
    q.loc[on, "place"] = prices.expert_places(q["rank"][on] + np.arange(on.sum()) * 1e-6, q["position"][on], inp, prices.ladder())
    q["real"] = sum(D ** (k - 1) * q[f"f{k}"] for k in range(1, min(forecast.AHEAD, LAST - t) + 1))
    q["stage"] = forecast.stage(q["position"], q["age"])
    return q.assign(t=t)


def lower(q: pd.DataFrame) -> dict:
    q = q[(q["place"] > forecast.TOP) & (q["place"] <= prices.EXTRA_TO + 30)]
    shares = lambda d: (d["real"].groupby(d["stage"]).sum() / d["forecast"].groupby(d["stage"]).sum()).to_dict()
    rows = []
    for t, g in q.groupby("t"):
        low = g["forecast"] * forecast.came_true(g["position"], g["age"], shares(q[(q["t"] != t) & (q["forecast"] > 8)]))
        for w in MIXES:
            n = pd.Series(forecast.order(np.full(len(g), np.nan), g["forecast"], low, g["place"], scale.points()[forecast.TOP:], w), index=g.index)
            rows.append({"january": t + 1, "ours": w, "first_50": g["real"][n <= 50].mean(), "next_70": g["real"][(n > 50) & (n <= 120)].mean(),
                         "all": g["real"][n <= 120].mean(), "rank_match": -n.corr(g["real"], method="spearman")})
    d = pd.DataFrame(rows)
    out = {"players_a_year": round(len(q) / q["t"].nunique()), "came_true": {k: round(v, 2) for k, v in shares(q[q["forecast"] > 8]).items()}, "by_share": {}, "by_year": {}}
    base = d[d["ours"] == 0].set_index("january")["all"]
    for w, g in d.groupby("ours"):
        gap = g.set_index("january")["all"] - base
        out["by_share"][f"{w:g}"] = {**g[["first_50", "next_70", "all"]].mean().round(1).to_dict(), "rank_match": round(g["rank_match"].mean(), 2),
                                   "against_none": round(gap.mean(), 1), "give_or_take": round(gap.std(ddof=1) / len(gap) ** 0.5, 1)}
    for y, g in d.groupby("january"):
        out["by_year"][str(y)] = {f"{w:g}": round(x, 1) for w, x in zip(g["ours"], g["all"])}
    return out


def upper(q: pd.DataFrame) -> dict:
    points, off = scale.points(), {}
    for t, g in q[q["place"] <= forecast.TOP].groupby("t"):
        at = lambda n: points[n.astype(int).to_numpy() - 1]
        market, ours = at(g["place"].rank(method="first")), at(g["forecast"].rank(ascending=False, method="first"))
        for w in MIXES:
            p = at(pd.Series(-((1 - w) * np.log(market + 3) + w * np.log(ours + 3))).rank(method="first"))
            off.setdefault(w, []).append(np.sqrt(np.mean((p * g["real"].sum() / p.sum() - g["real"].to_numpy()) ** 2)))
    base = np.array(off[0])
    return {f"{w:g}": {"miss": round(float(np.mean(v)), 1), "against_none": round(float(np.mean(v - base)), 1),
                     "give_or_take": round(float(np.std(v - base, ddof=1) / len(v) ** 0.5), 1)} for w, v in off.items()}


def groups(q: pd.DataFrame) -> dict:
    """Players in the first 150 whom our quarter moved: the points FantasyPros's order implied, the mix implied, and they brought."""
    points, parts = scale.points(), []
    for t, g in q[q["place"] <= forecast.TOP].groupby("t"):
        theirs = g["place"].rank(method="first").to_numpy()
        mixed = forecast.mix(theirs, g["forecast"].rank(ascending=False, method="first").to_numpy(), forecast.MIX, points)
        w = g["real"].sum() / points[:len(g)].sum()
        parts.append(g.assign(fantasypros=points[theirs.astype(int) - 1] * w, mix=points[mixed - 1] * w))
    d = pd.concat(parts)
    older, up, down = d["age"] >= np.where(d["position"] == "QB", 33, 29), d["mix"] > d["fantasypros"], d["mix"] < d["fantasypros"]
    which = {"played 8 games or fewer, lowered": (d["games0"] <= 8) & down, "29 or older (QB 33), raised": older & up,
             "running back 28 or older, raised": (d["position"] == "RB") & (d["age"] >= 28) & up}
    return {k: {"players": int(m.sum()), **d[m][["fantasypros", "mix", "real"]].mean().round(0).astype(int).to_dict()} for k, m in which.items()}


def season_points(pos: np.ndarray, real: np.ndarray, chosen_by: np.ndarray) -> float:
    """What a roster's lineups score over the seasons (columns), when the players with the highest `chosen_by` start."""
    total = 0.0
    for j in range(real.shape[1]):
        left = list(np.argsort(-chosen_by[:, j], kind="stable"))
        for allowed, n in ((["QB"], 1), (["RB"], 2), (["WR"], 3), (["TE"], 1), (settings.FLEX, 2), (settings.SUPERFLEX, 1)):
            start = [k for k in left if pos[k] in allowed][:n]
            left = [k for k in left if k not in start]
            total += D ** j * real[start, j].sum()
    return total


def replay(args: tuple) -> list:
    q, pts, t, seasons, rounds, trades = *args, 3, 8, 150
    rng, value = np.random.default_rng(t), scale.points()
    q = q[q["place"].notna()].sort_values("place").head(420).reset_index(drop=True)
    pos, value = q["position"].to_numpy(), value[:len(q)]
    real = pts.reindex(q["player_id"])[[t + k for k in range(1, seasons + 1)]].fillna(0).to_numpy()
    before = np.column_stack([np.zeros(len(q)), real[:, :-1]])
    for p in forecast.POS:      # the first season's lineup goes by the list
        before[pos == p, 0] = np.sort(real[pos == p, 0])[::-1]
    out = []
    for _ in range(rounds):
        order, teams, taken = np.argsort(np.arange(len(q)) + rng.normal(0, 8, len(q))), [[] for _ in range(10)], set()
        for i in range(ROSTER * 10):
            team = teams[i % 10 if i // 10 % 2 == 0 else 9 - i % 10]
            k = next(k for k in order if k not in taken and sum(pos[x] == pos[k] for x in team) < MOST[pos[k]])
            team.append(k), taken.add(k)
        free = [k for k in range(len(q)) if k not in taken]
        lineups = lambda ids: np.array([season_points(pos[ids], real[ids], how[ids]) for how in (real, before)])
        was = [lineups(team) for team in teams]
        for _ in range(trades):
            a, b = rng.choice(10, 2, replace=False)
            stars, n = [k for k in teams[a] if k < 40], int(rng.integers(1, 7))
            star = rng.choice(stars) if stars else None
            pile = [k for k in teams[b] if star is not None and k > star]
            if len(pile) < n:
                continue
            tries = [rng.choice(pile, n, replace=False) for _ in range(60)]
            pile = min(tries, key=lambda c: abs(value[c].sum() / value[star] - 1))
            if abs(value[pile].sum() / value[star] - 1) > 0.08:
                continue
            gets_pile = sorted([k for k in teams[a] if k != star] + list(pile))[:ROSTER]
            gets_star = [k for k in teams[b] if k not in pile] + [star] + free[:n - 1]
            out.append((n, *(lineups(gets_pile) - was[a]), *(lineups(gets_star) - was[b])))
    return out


def piles(q: pd.DataFrame) -> dict:
    s = data.stats()
    s["pts"] = league.score(s) * 17 / s.groupby("season")["games"].transform("max").clip(lower=16, upper=17)
    pts = s.pivot_table(index="player_id", columns="season", values="pts")
    with ProcessPoolExecutor() as pool:
        rows = [x for r in pool.map(replay, [(g, pts, t) for t, g in q.groupby("t") if t + 3 <= LAST]) for x in r]
    d = pd.DataFrame(rows, columns=["n", "pile_best", "pile_before", "star_best", "star_before"])
    return {"trades": len(d), "by_size": {str(n): g.drop(columns="n").mean().round(0).astype(int).to_dict() for n, g in d.groupby("n")}}


if __name__ == "__main__":
    r = forecast.features()
    with ProcessPoolExecutor() as pool:
        q = pd.concat(pool.map(january, [r] * len(YEARS), YEARS), ignore_index=True)
    OUT.write_text(json.dumps({"lower": lower(q), "upper": upper(q), "groups": groups(q), "piles": piles(q)}, indent=1))
    print(OUT.read_text())
