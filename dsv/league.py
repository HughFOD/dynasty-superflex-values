"""Scoring every season with the league's rules, and working out replacement level.

Replacement level, in plain terms: fill every team's starting lineup with the best players available
(QBs first into QB slots, and so on, then the flex and superflex spots from whoever is left). The best
player left over at each position is the "replacement": someone you could pick up for free. A player's
value is how many points he scores above that free option.
"""
import numpy as np
import pandas as pd

import settings

POS = ["QB", "RB", "WR", "TE"]


def score(s: pd.DataFrame, rules: dict = None) -> pd.Series:
    r = rules or settings.SCORING
    rec = np.where(s["position"] == "TE", r["rec_te"], r["rec"])
    two = s["passing_2pt_conversions"] + s["rushing_2pt_conversions"] + s["receiving_2pt_conversions"]
    fum = s["sack_fumbles_lost"] + s["rushing_fumbles_lost"] + s["receiving_fumbles_lost"]
    pts = (s["passing_yards"] * r["pass_yd"] + s["passing_tds"] * r["pass_td"]
           + s["passing_interceptions"] * r["int"]
           + s["rushing_yards"] * r["rush_yd"] + s["rushing_tds"] * r["rush_td"]
           + s["receptions"] * rec + s["receiving_yards"] * r["rec_yd"] + s["receiving_tds"] * r["rec_td"]
           + two * r["two_pt"] + fum * r["fumble_lost"])
    return pts.round(2)


def starters(season: pd.DataFrame, teams: int, lineup: dict = None) -> pd.DataFrame:
    """Marks who would start in a league of `teams` teams for one season (column `slot`), filling
    fixed slots first, then FLEX, then SUPERFLEX, always from the best remaining season totals."""
    lu = lineup or settings.LINEUP
    d = season.sort_values("pts", ascending=False).copy()
    d["slot"] = ""
    for pos in POS:
        idx = d.index[(d["position"] == pos)][: lu[pos] * teams]
        d.loc[idx, "slot"] = pos
    for slot, allowed in (("FLEX", settings.FLEX), ("SUPERFLEX", settings.SUPERFLEX)):
        n = lu.get(slot, 0) * teams
        if n:
            idx = d.index[(d["slot"] == "") & d["position"].isin(allowed)][:n]
            d.loc[idx, "slot"] = slot
    return d


def replacement(season: pd.DataFrame, teams: int, lineup: dict = None) -> dict:
    """Points of the best player not starting, by position. Averaged over the 3 players after him so a
    single fluky bench season doesn't set the bar."""
    d = starters(season, teams, lineup)
    out = {}
    for pos in POS:
        bench = d[(d["position"] == pos) & (d["slot"] == "")]["pts"].head(3)
        out[pos] = float(bench.mean()) if len(bench) else 0.0
    return out


def add_value(s: pd.DataFrame, teams: int, rules: dict = None, lineup: dict = None) -> pd.DataFrame:
    """Adds pts, repl (replacement level) and par (points above replacement, never below zero: a bench
    season is worth nothing, not less than nothing) to every player-season."""
    s = s.copy()
    s["pts"] = score(s, rules)
    s["repl"] = np.nan
    for y, g in s.groupby("season"):
        rp = replacement(g, teams, lineup)
        s.loc[g.index, "repl"] = g["position"].map(rp)
    s["par"] = (s["pts"] - s["repl"]).clip(lower=0)
    return s


def position_ranks(s: pd.DataFrame) -> pd.Series:
    """Finish at the position that season (1 = best), by season points."""
    return s.groupby(["season", "position"])["pts"].rank(ascending=False, method="first").astype(int)
