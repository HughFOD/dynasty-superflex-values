"""Can our own reading of the news (dsv/news.py) replace FantasyPros's weekly moves? Checked on its lists from January 2021 on.

Prices start the way the page's do: FantasyPros's order on one list with a quarter of our own (it stands in for the AI review,
which can't be tested). Then they move to a later list in one of these ways:

none: not at all. fantasypros: as the page did until now, with FantasyPros. news: with dsv/news.py, which learned only from earlier
years (for 2021 and 2022, which have too few before them, from the other years).

miss: how far prices were from the points players brought after the later list, for the first 150. Smaller is better.
rank_match: how well the whole order fits (1 = perfectly).

rookies: the same for the order of players in their first season, by FantasyPros and by our own numbers.

    python backtest/news.py
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import settings  # noqa: E402
from dsv import data, news, prices, scale  # noqa: E402

OUT, YEARS, FAIR = data.ROOT / "backtest" / "news.json", range(2021, 2027), 2023
WAYS = ("none", "fantasypros", "news")


def real(d: pd.DataFrame) -> pd.Series:
    return d["f0"] + sum(settings.DISCOUNT ** (k - 1) * d[f"f{k}"].fillna(0) for k in range(1, 7))


def judge(log_price: np.ndarray, came: pd.Series, points: np.ndarray) -> tuple:
    n = pd.Series(log_price, index=came.index).rank(ascending=False, method="first").astype(int)
    p = points[np.minimum(n, len(points)) - 1]
    top = (n <= 150).to_numpy()
    return float(np.sqrt(np.mean((p * came.sum() / p.sum() - came)[top] ** 2))), float(-n.corr(came, method="spearman"))


def year(y: int) -> list:
    lists, points = pd.read_csv(news.LISTS), scale.points()
    model = news.learn(lists, points, [t for t in YEARS if (t < y if y >= FAIR else t != y)])
    rows = []
    for k in (1, 4):
        for was, now in news.pairs(lists, [y], (k,)):
            if y == YEARS[-1] and (now["left"] < 6).any():        # too little of the season left to judge by
                continue
            a, b = news.log_points(was["place"], points), news.log_points(now["place"], points)
            f = news.change(was, now, a, points)
            start = (1 - news.KEEP) * a + news.KEEP * f["own_was"].to_numpy()
            learned = model.predict(f.astype("float32"))
            span = "from January to the next season's first lists" if (was["left"] == 0).all() else "a week apart" if k == 1 else "a month apart"
            near = ((was["place"] <= 220) | (now["place"] <= 220)).to_numpy()
            for way, x in zip(WAYS, (start, prices.follow(start, a, b - a), start + learned + news.KEEP * f["own_moved"].to_numpy())):
                rows.append((y, span, way, *judge(x[near], real(now)[near], points)))
            rows.append((y, span, "agree", float(np.corrcoef(learned, b - a)[0, 1]), np.nan))
    return rows


def rookies() -> dict:
    d = pd.read_csv(news.LISTS)
    d = d[(d["exp"] == 0) & (d["left"] > 0) & d["y"].isin(YEARS) & ~((d["y"] == YEARS[-1]) & (d["left"] < 6))]
    d = d.assign(came=real(d))
    out = {}
    for name, g in (("before week 1", d[d["w"] == 0]), ("during the season", d[d["w"] > 0])):
        top = lambda c: np.mean([x.nsmallest(24, c)["came"].mean() for _, x in g.groupby(["y", "w"])])
        out[name] = {"fantasypros": round(top("place"), 1), "ours": round(top("own"), 1)}
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        d = pd.DataFrame([r for x in pool.map(year, reversed(YEARS)) for r in x], columns=["y", "span", "way", "miss", "rank"])
    agree, d = d[d["way"] == "agree"], d[d["way"] != "agree"]
    out = {"agrees_with_fantasypros": agree.groupby("span")["miss"].mean().round(2).to_dict(), "rookies": rookies()}
    for who, years in (("all years", YEARS), ("learned from earlier years only", range(FAIR, YEARS[-1] + 1))):
        out[who] = {}
        for span in d["span"].unique():
            g = d[(d["span"] == span) & d["y"].isin(years)].groupby(["y", "way"])[["miss", "rank"]].mean().unstack("way")
            out[who][span] = {w: {"miss": round(g["miss"][w].mean(), 1), "rank_match": round(g["rank"][w].mean(), 3)} for w in WAYS}
            gap = g["miss"]["news"] - g["miss"]["fantasypros"]
            out[who][span]["news_minus_fantasypros"] = {"miss": round(gap.mean(), 1), "give_or_take": round(gap.std(ddof=1) / len(gap) ** 0.5, 1),
                                                        "by_year": {str(y): round(v, 1) for y, v in gap.items()}}
    OUT.write_text(json.dumps(out, indent=1))
    print(json.dumps(out))
