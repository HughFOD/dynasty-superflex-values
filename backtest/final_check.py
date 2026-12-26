"""The one-time check of the price scale and the pick curve on seasons that were never used to choose anything.

Written down before it was run (26 December 2026):

Picks. The 2024 and 2025 drafts, in real rookie-draft order, through this season so far (three and two seasons). The new
curve (dsv/scale.py's shape) passes if it misses by less than the curve it replaces and by no more than KeepTradeCut's
prices read fairly (squared). 10 teams.

Players. Everyone ranked after the 2023, 2024 and 2025 seasons, over the seasons since (three, two and one). The scale
is built only from seasons whose results were in by 2023. It passes if, averaged over the three, it misses by less than
KeepTradeCut's scale (squared) and DynastyProcess's values, for the top 24 and the top 150.

Every shape is put on the same total as what really happened, so only the shape counts. The 2026 season has about 15 of
17 games in. It's one season short of a full test, and three rankings and two drafts are few.

    python backtest/final_check.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import settings  # noqa: E402
from dsv import ages, data, evaluate, league, picks, players, prices, scale  # noqa: E402

LAST, TEAMS = 2026, settings.DEFAULT_TEAMS
OUT = data.ROOT / "backtest" / "final_check.json"


def shape_miss(shape, real, top, n):
    p, real = np.asarray(shape, float)[:n], np.asarray(real, float)[:n]
    p = p * real.sum() / p.sum()
    r = pd.Series(real).rolling(5, center=True, min_periods=1).mean().to_numpy()
    return round(float(np.abs(p - r)[:top].mean()), 1)


def seasons():
    s = data.stats()
    s["age"] = data.age_on(s["player_id"].map(data.players().set_index("gsis_id")["birth_date"]), s["season"])
    return s[s["season"] <= LAST]


def pick_check(s, dr):
    n = TEAMS * settings.ROOKIE_ROUNDS
    sv = league.add_value(s, TEAMS)
    c = picks.career(dr, sv, LAST)
    past = sv[sv["season"] <= max(settings.TRAIN_CLASSES)]
    c = picks.add_values(c, ages.curves(sv, max(settings.TRAIN_CLASSES)), past.groupby("position")["repl"].mean().to_dict())
    bw = {k: v for k, v in json.loads((data.ROOT / "output" / "summary.json").read_text())["tuning"][str(TEAMS)]["chosen"].items()}
    known = c[c["draft_year"].isin(settings.CHART_CLASSES)].reset_index(drop=True)
    o = picks.chart_order(known, data.mfl_adp(), settings.CHART_CLASSES, **bw)
    out = {}
    for year in settings.EARLY_CLASSES:
        k = LAST - year + 1
        points = lambda d: d[[f"par_{t}" for t in range(1, k + 1)]].sum(axis=1)
        raw = lambda d: points(d).groupby(d["slot"]).mean().reindex(range(1, n + 1)).fillna(0).to_numpy()
        new = c[c["draft_year"] == year].reset_index(drop=True)
        real = raw(picks.adp_order(new, data.mfl_adp(), picks.Board(**bw).fit(known).predict(new)))
        built = raw(o)
        ktc = evaluate.ktc_shape(data.ktc_pick_values(), n, TEAMS)
        shapes = {"new_curve": scale.curve(built, n), "old_curve": picks.curve_fit(built), "ktc": ktc ** 2,
                  "dynastyprocess": evaluate.dp_shape(data.dp_pick_values(), n, "value_2qb")}
        out[str(year)] = {"seasons": k, "round_averages": real.reshape(-1, TEAMS).mean(axis=1).round(0).tolist(),
                          "miss": {a: shape_miss(b, real, n, n) for a, b in shapes.items()}}
    return out


def player_check(s, dr):
    old, keep, out = prices.old_ladder(), settings.PLAYER_HORIZON, {}
    dp = np.sort(pd.read_csv(prices.REVIEW_EXPERTS)["value_2qb"].dropna().to_numpy(float))[::-1]
    for t in (2023, 2024, 2025):
        h = settings.PLAYER_HORIZON = LAST - t
        r = players.rows(s, dr, TEAMS, last=LAST)
        learn = list(range(2011, 2023 - h + 1))
        real = scale.by_place(r, learn, [t], h)[t].to_numpy()
        shapes = {"ours": scale.curve(scale.by_place(r, learn, learn, h).mean(axis=1)), "ktc": old ** 2, "dynastyprocess": dp}
        out[str(t)] = {"seasons": h, "miss": {a: {str(m): shape_miss(b, real, m, 150) for m in (24, 150)} for a, b in shapes.items()}}
    settings.PLAYER_HORIZON = keep
    return out


if __name__ == "__main__":
    s, dr = seasons(), data.draft()
    OUT.write_text(json.dumps({"picks": pick_check(s, dr), "players": player_check(s, dr)}, indent=1))
    print(OUT.read_text())
