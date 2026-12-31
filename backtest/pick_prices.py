"""The check of the calculator's pick prices against the FantasyPros-based prices they replace, and KeepTradeCut's.

Two questions, both over a rookie's first three seasons, 10 teams, default scoring:

shape: how much is each pick worth next to the others? Each of the 14 drafts from 2010 to 2023 is left out in turn, and the
    curve built from the other 13 is compared with what that draft returned. Every shape is put on that draft's total first.
level: how much is a pick worth next to a player? For the 12 drafts from 2012 to 2023, each price is turned into the points
    a player at that price went on to score in the other years, and compared with what the pick really returned.

These drafts were also used to choose the curve, so it's a fair comparison of three price lists but not a fresh test. The 2024
and 2025 drafts were already spent on backtest/final_check.py. The other two are today's prices, applied to every draft.

    python backtest/pick_prices.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import settings  # noqa: E402
from dsv import ages, data, evaluate, league, picks, players, prices, scale  # noqa: E402

TEAMS, SEASONS = settings.DEFAULT_TEAMS, settings.SEASONS_TESTED
N = TEAMS * settings.ROOKIE_ROUNDS
OUT = data.ROOT / "backtest" / "pick_prices.json"
# Where FantasyPros's ranks of 18 December 2026 put the 2027 picks among the players (early, mid and late in each round). The
# calculator priced picks at these places until our own prices.
BEFORE = [[26.0, 63.7, 89.3], [122.0, 148.7, 173.9], [199.1, 218.4, 235.8], [241.9, 251.2, 255.4]]


def by_slot(tiers) -> np.ndarray:
    """Early, mid and late prices spread over the slots of a round, the way the calculator did it."""
    x, f = np.array([1 / 6, 1 / 2, 5 / 6]), (np.arange(TEAMS) + 0.5) / TEAMS
    out = []
    for t in np.log(np.array(tiers, float)):
        steps = np.diff(t) / np.diff(x)
        out.append(np.where(f <= 0.5, t[0] + (f - x[0]) * steps[0], t[1] + (f - x[1]) * steps[1]))
    return np.minimum.accumulate(np.exp(np.concatenate(out)))


def smooth(v) -> np.ndarray:
    return pd.Series(v).rolling(5, center=True, min_periods=1).mean().to_numpy()


def drafts(s, dr) -> pd.DataFrame:
    """What the player at each pick (columns) of each draft (rows) returned."""
    sv = league.add_value(s, TEAMS)
    curves = ages.curves(sv, max(settings.TRAIN_CLASSES))
    repl = sv[sv["season"] <= max(settings.TRAIN_CLASSES)].groupby("position")["repl"].mean().to_dict()
    c = picks.add_values(picks.career(dr, sv), curves, repl)
    c["got"] = picks.ahead(picks.career(dr, picks.on_17_games(sv)), curves, repl, SEASONS)
    bw = json.loads((data.ROOT / "output" / "summary.json").read_text())["tuning"][str(TEAMS)]["chosen"]
    o = picks.chart_order(c, data.mfl_adp(), settings.CHART_CLASSES, **bw)
    return o[o["slot"] <= N].pivot_table(index="draft_year", columns="slot", values="got").reindex(columns=range(1, N + 1)).fillna(0)


def verdict(miss: dict) -> dict:
    """Average miss, and each rival's extra miss against ours with its standard error over the drafts."""
    m = {k: np.array(v) for k, v in miss.items()}
    return {k: {"miss": round(v.mean(), 1), "more_than_ours": round((v - m["ours"]).mean(), 1),
                "give_or_take": round((v - m["ours"]).std(ddof=1) / len(v) ** 0.5, 1),
                "ours_closer": int((v > m["ours"]).sum()), "drafts": len(v)} for k, v in m.items()}


def shape(real: pd.DataFrame, rivals: dict) -> dict:
    miss = {k: [] for k in ("ours", *rivals)}
    for y in real.index:
        got = smooth(real.loc[y])
        for k, v in {"ours": scale.curve(real.drop(index=y).mean()), **{k: v ** 2 for k, v in rivals.items()}}.items():
            miss[k].append(np.abs(v * real.loc[y].sum() / v.sum() - got).mean())
    return verdict(miss)


def level(real: pd.DataFrame, rivals: dict, s, dr) -> dict:
    keep, settings.PLAYER_HORIZON = settings.PLAYER_HORIZON, SEASONS
    years = [y for y in real.index if y >= 2012]
    before = [y - 1 for y in years]                       # players ranked after the season before the draft
    ladder = scale.by_place(players.rows(s, dr, TEAMS), before, before, SEASONS)
    settings.PLAYER_HORIZON = keep
    miss, rounds = {k: [] for k in ("ours", *rivals)}, {k: [] for k in ("real", "ours", *rivals)}
    for y in years:
        points = scale.curve(ladder.drop(columns=y - 1).mean(axis=1))
        n = np.arange(1, len(points) + 1)
        cost = {"ours": scale.curve(real.drop(index=y).mean())}
        for k, v in rivals.items():
            rungs = prices.old_ladder() if k == "ktc" else prices.ladder()
            cost[k] = np.interp(np.interp(-v, -rungs, np.arange(1, len(rungs) + 1)), n, points)
        for k, v in cost.items():
            miss[k].append(np.abs(v - smooth(real.loc[y])).mean())
        for k, v in {"real": real.loc[y].to_numpy(), **cost}.items():
            rounds[k].append(v.reshape(-1, TEAMS).mean(axis=1))
    r = {k: np.array(v) for k, v in rounds.items()}
    off = {k: r[k] - r["real"] for k in miss}
    return {**verdict(miss), "rounds": {k: v.mean(axis=0).round(1).tolist() for k, v in r.items()},
            "too_high": {k: v.mean(axis=0).round(1).tolist() for k, v in off.items()},
            "too_high_give_or_take": {k: (v.std(axis=0, ddof=1) / len(years) ** 0.5).round(1).tolist() for k, v in off.items()}}


if __name__ == "__main__":
    s, dr = data.stats(), data.draft()
    s["age"] = data.age_on(s["player_id"].map(data.players().set_index("gsis_id")["birth_date"]), s["season"])
    s = s[s["season"] <= settings.LAST_FULL_SEASON]
    got = drafts(s, dr)
    rivals = {"fantasypros": by_slot(prices.price_at(np.array(BEFORE), prices.ladder())), "ktc": evaluate.ktc_shape(data.ktc_pick_values(), N, TEAMS)}
    OUT.write_text(json.dumps({"shape": shape(got, rivals), "level": level(got, rivals, s, dr)}, indent=1))
    print(OUT.read_text())
