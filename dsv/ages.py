"""Age curves: how a player's scoring changes from one season to the next at each age, by position.

Two parts, both in plain terms:
- Change in points per game for players who played both seasons (at least 4 games in each) and were
  fantasy-relevant in at least one of them, comparing each player with himself. This shows the shape:
  when players are still improving and when they slide. (Requiring relevance in either season, not
  just the first, avoids counting the normal fall-back after a career year as ageing.)
- Drop-out: of the players who were fantasy-relevant at an age, how many weren't the next season
  (released, retired, buried on the depth chart, or hurt for most of it). Looking only at players who
  stayed would make old players look better than they are, because the ones who fell off aren't counted.

Combining the two gives "what a relevant player at this age keeps next season", which is what the
pick values use to project seasons 6 to 10.
"""
import numpy as np
import pandas as pd

import settings

POS = ["QB", "RB", "WR", "TE"]
AGES = np.arange(21, 39)
RELEVANT = {"QB": 24, "RB": 36, "WR": 48, "TE": 18}   # top-N at the position counts as fantasy-relevant
MIN_GAMES = 4


def pairs(s: pd.DataFrame, max_season: int) -> pd.DataFrame:
    """Season t joined to season t+1 for the same player (t+1 <= max_season). Missing next season = 0."""
    s = s[s["season"] <= max_season].copy()
    nxt = s[["player_id", "season", "pts", "games"]].copy()
    nxt["season"] -= 1
    p = s.merge(nxt, on=["player_id", "season"], how="left", suffixes=("", "_next"))
    p = p[p["season"] + 1 <= max_season]
    p[["pts_next", "games_next"]] = p[["pts_next", "games_next"]].fillna(0)
    return p


def _smooth(age_vals: pd.Series, weights: pd.Series, span: int = 1) -> pd.Series:
    """Weighted average over neighbouring ages (age-1, age, age+1), so one odd age doesn't create a bump."""
    out = {}
    for a in AGES:
        m = (age_vals.index >= a - span) & (age_vals.index <= a + span)
        w = weights[m]
        out[a] = float((age_vals[m] * w).sum() / w.sum()) if w.sum() > 0 else np.nan
    return pd.Series(out)


def curves(s: pd.DataFrame, max_season: int) -> dict:
    """s needs player_id, season, position, age, games, pts. Returns per position a table by age:
    change (next-season points per game vs this season, players who stayed), drop (share of relevant
    players who weren't next season), keep (expected share of this season's points kept next season,
    drop-outs included), level (cumulative shape, peak = 1) and n (player-seasons behind it)."""
    p = pairs(s, max_season)
    p["age_i"] = np.floor(p["age"]).astype("Int64")
    p["rank"] = p.groupby(["season", "position"])["pts"].rank(ascending=False, method="first")
    r = s[s["season"] <= max_season][["player_id", "season", "position", "pts"]].copy()
    r["rank_next"] = r.groupby(["season", "position"])["pts"].rank(ascending=False, method="first")
    r["season"] -= 1
    p = p.merge(r[["player_id", "season", "rank_next"]], on=["player_id", "season"], how="left")
    out = {}
    for pos in POS:
        q = p[(p["position"] == pos) & p["age_i"].between(AGES[0], AGES[-1])]
        either = (q["rank"] <= 1.5 * RELEVANT[pos]) | (q["rank_next"] <= 1.5 * RELEVANT[pos])
        both = q[(q["games"] >= MIN_GAMES) & (q["games_next"] >= MIN_GAMES) & either].copy()
        both["ppg"], both["ppg_next"] = both["pts"] / both["games"], both["pts_next"] / both["games_next"]
        both["w"] = 2 / (1 / both["games"] + 1 / both["games_next"])
        g = both.groupby("age_i")
        ratio = (g.apply(lambda x: (x["ppg_next"] * x["w"]).sum() / (x["ppg"] * x["w"]).sum(),
                         include_groups=False))
        wsum = g["w"].sum()
        ratio = ratio.reindex(AGES)
        wsum = wsum.reindex(AGES).fillna(0)
        ratio_s = _smooth(ratio.fillna(1.0), wsum).ffill().fillna(1.0)

        rel = q[q["rank"] <= RELEVANT[pos]]
        gone = (rel["games_next"] < MIN_GAMES).groupby(rel["age_i"]).mean().reindex(AGES)
        nrel = rel.groupby("age_i").size().reindex(AGES).fillna(0)
        drop_s = _smooth(gone.fillna(gone.mean()), nrel).ffill()
        # Even young starters miss seasons (injury) and come back; that part isn't about age, so the
        # drop-out that counts against a player is the extra above the position's lowest point.
        base = float(drop_s[(drop_s.index <= 27)].min())
        keep = ratio_s * (1 - (drop_s - base).clip(lower=0))

        lvl = np.cumprod(np.r_[1.0, ratio_s.values[:-1]])
        lvl = pd.Series(lvl / lvl.max(), index=AGES)
        out[pos] = pd.DataFrame({"change": ratio_s, "drop": drop_s, "keep": keep, "level": lvl,
                                 "n": wsum.astype(int), "n_relevant": nrel.astype(int)})
    return out


def summary(c: dict) -> dict:
    """Peak, prime, the age decline starts, and a sell-by age, per position, in plain numbers.
    - peak: the age with the highest level on the curve
    - prime: the ages within 5% of the peak
    - decline: first age after the peak where a player who stays loses 5%+ of his points per game
      next season
    - sell_by: the first age (at or after the peak) where holding a relevant player two more seasons is
      expected to cost more than 20% of his scoring, drop-out risk included. None if that never
      happens within the ages with enough data."""
    out = {}
    for pos, t in c.items():
        t = t[t["n"] >= 15]
        peak = int(t["level"].idxmax())
        prime = t.index[t["level"] >= 0.95]
        after = t[t.index > peak]
        decline = int(after.index[after["change"] < 0.95][0]) if (after["change"] < 0.95).any() else None
        sell = None
        for a in t.index[t.index >= peak]:
            if a + 1 in t.index and t.loc[a, "keep"] * t.loc[a + 1, "keep"] < 0.80:
                sell = int(a)
                break
        out[pos] = {"peak": peak, "prime": [int(prime.min()), int(prime.max())], "decline": decline,
                    "sell_by": sell, "oldest_with_data": int(t.index.max())}
    return out


def project(level_pts: float, age: float, pos: str, years: int, c: dict) -> list:
    """Expected points for the next `years` seasons for a player who scored level_pts at `age`."""
    keep = c[pos]["keep"]
    out, pts, a = [], level_pts, int(np.floor(age))
    for _ in range(years):
        k = keep.get(min(max(a, AGES[0]), AGES[-1]), keep.iloc[-1])
        pts = pts * float(k)
        out.append(pts)
        a += 1
    return out
