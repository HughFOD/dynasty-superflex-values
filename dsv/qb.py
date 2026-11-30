"""The superflex QB bump: how much more a QB is worth in this league than in a normal 1QB league with
4-point passing TDs, worked out from replacement level.

Four leagues are compared, changing one thing at a time, so the bump can be split into the part that
comes from the second QB slot and the part that comes from 6-point passing TDs.
"""
import pandas as pd

import settings
from . import league

SEASONS = list(range(2015, settings.LAST_FULL_SEASON + 1))   # the modern passing era, all full seasons
WEEKS = 17


def leagues() -> dict:
    one, sf = settings.STANDARD_LINEUP, settings.LINEUP
    four, six = settings.STANDARD_SCORING, {**settings.STANDARD_SCORING, "pass_td": settings.SCORING["pass_td"]}
    return {"standard": (one, four), "1qb_6pt": (one, six), "sf_4pt": (sf, four),
            "yours": (sf, settings.SCORING)}


def bump(s: pd.DataFrame, teams: int) -> dict:
    """For each league: replacement level by position (points per season), how many QBs start, and
    points above replacement per week for the QB ranked 1, 6, 12 and 20 (averaged over seasons). Also
    which WR rank is worth the same as each of those QBs."""
    s = s[s["season"].isin(SEASONS)]
    out = {}
    for name, (lineup, rules) in leagues().items():
        v = league.add_value(s, teams, rules, lineup)
        v["rank"] = league.position_ranks(v)
        repl = v.groupby("position")["repl"].mean().round(1).to_dict()
        qbs_started = []
        for y, g in v.groupby("season"):
            st = league.starters(g, teams, lineup)
            qbs_started.append(int(((st["slot"] != "") & (st["position"] == "QB")).sum()))
        par_by = v.groupby(["position", "rank"])["par"].mean()
        qb = {r: round(float(par_by.get(("QB", r), 0)) / WEEKS, 1) for r in (1, 6, 12, 20)}
        wr = par_by.loc["WR"]
        same_wr = {}
        for r in (1, 6, 12, 20):
            target = par_by.get(("QB", r), 0)
            same_wr[r] = int((wr >= target).sum()) if target > 0 else None
        out[name] = {"replacement": repl, "qbs_started": round(sum(qbs_started) / len(qbs_started), 1),
                     "qb_par_per_week": qb, "same_as_wr": same_wr,
                     "qb_total_par": round(float(v[v["position"] == "QB"].groupby("season")["par"].sum().mean()), 0),
                     "all_total_par": round(float(v.groupby("season")["par"].sum().mean()), 0)}
    for name in out:
        out[name]["qb_share_of_value"] = round(out[name]["qb_total_par"] / out[name]["all_total_par"], 3)
    return out
