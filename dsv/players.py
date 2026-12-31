"""Values for players already in the league: what players like him went on to score.

"Like him" means the same position, a similar age, a similar scoring level over the last season and a
half, and a similar NFL draft slot. Comparing on scoring level is what lets stars age differently from
average starters: an elite 29-year-old receiver is compared with other elite 29-year-olds, not with every
29-year-old. Retirements, injuries and benchings are already in the history (a player who stopped playing
counts as zero), so there's no separate age penalty on top.
"""
import numpy as np
import pandas as pd

import settings
from . import league

POS = ["QB", "RB", "WR", "TE"]
TOP = {"QB": 12, "RB": 24, "WR": 30, "TE": 10}          # "top players" in the test: weekly-starter level
TIERS = {"elite": {"QB": 2, "RB": 3, "WR": 3, "TE": 2},  # position rank whose scoring level each tier uses
         "starter": {"QB": 10, "RB": 15, "WR": 22, "TE": 8},
         "fringe": {"QB": 18, "RB": 28, "WR": 40, "TE": 14}}
AGES = {"QB": (22, 38), "RB": (22, 32), "WR": (22, 33), "TE": (22, 34)}   # ages with enough players to show
BW = {"age": 2.0, "level": 1.5, "pick": 1.2}


def rows(s: pd.DataFrame, draft: pd.DataFrame, teams: int, last: int = settings.LAST_FULL_SEASON) -> pd.DataFrame:
    """One row per player-season t: age, scoring level and draft slot, and points above replacement in each
    of the next PLAYER_HORIZON seasons (f1..fH, only seasons up to `last`; nfut says how many are known).

    level = points per game above replacement, this season plus half weight on last season, shrunk toward
    zero as if the player had also played 3 games at replacement level (so 2 good games don't make a star).
    Every season is put on a 17-game footing, since that's what future seasons will be."""
    H = settings.PLAYER_HORIZON
    s = league.add_value(s[s["position"].isin(POS)].drop_duplicates(["player_id", "season"]), teams)
    s["games"] = s["games"].clip(upper=17)
    full = s.groupby("season")["games"].transform("max").clip(lower=16)
    s["par17"] = s["par"] * 17 / full
    s["x"] = s["pts"] / s["games"].clip(lower=1) - s["repl"] / full   # per game, above a free player
    dr = draft.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id").set_index("gsis_id")
    s["logpick"] = np.log(s["player_id"].map(dr["nfl_pick"]).fillna(300).astype(float))
    par = s.pivot_table(index="player_id", columns="season", values="par17", aggfunc="sum")
    out = []
    for t in range(settings.FIRST_SEASON + 1, s["season"].max() + 1):
        a = s[s["season"] == t][["player_id", "name", "position", "age", "games", "x", "logpick"]].copy()
        prev = s[s["season"] == t - 1].set_index("player_id")
        g0 = 0.5 * a["player_id"].map(prev["games"]).fillna(0)
        x0 = a["player_id"].map(prev["x"]).fillna(0)
        a["level"] = (a["games"] * a["x"] + g0 * x0) / (a["games"] + g0 + 3)
        a["t"] = t
        a["nfut"] = 0
        for k in range(1, H + 1):
            if t + k <= last and t + k in par.columns:
                a[f"f{k}"] = a["player_id"].map(par[t + k]).fillna(0).to_numpy()
                a["nfut"] += 1
            else:
                a[f"f{k}"] = np.nan
        a["fut"] = sum(settings.DISCOUNT ** (k - 1) * a[f"f{k}"] for k in range(1, H + 1))
        out.append(a.drop(columns="x"))
    r = pd.concat(out, ignore_index=True)
    return r.dropna(subset=["age"])


def known(r: pd.DataFrame) -> pd.DataFrame:
    """Rows whose whole next PLAYER_HORIZON seasons have been played: the only ones to learn from."""
    return r[(r["nfut"] == settings.PLAYER_HORIZON) & (r["games"] >= 1)].reset_index(drop=True)


def predict(train: pd.DataFrame, query: pd.DataFrame, bw: dict = None, ridge: float = 0.05,
            recency: float = 0.85) -> np.ndarray:
    """For each query row, the weighted average future of similar training rows (columns: fut, f1..fH).

    Similar = close in age, level and log draft pick, same position. Within those, a straight-line fit on
    level corrects the pull toward the middle at the edges (the very best players would otherwise be
    compared mostly with players a bit worse than them). Each season back in time counts `recency` times as
    much as the one after it, because the game has been getting younger. A player is never compared with his own other
    seasons: their futures overlap with his, so they'd give away part of the answer. Where history is thin (fewer than about 40
    comparable player-seasons, e.g. a 40-year-old QB) the net is widened step by step."""
    bw = bw or BW
    H = settings.PLAYER_HORIZON
    cols = ["fut"] + [f"f{k}" for k in range(1, H + 1)]
    out = np.full((len(query), H + 1), np.nan)
    q = query.reset_index(drop=True)
    who = q["player_id"].tolist() if "player_id" in q else [None] * len(q)
    for pos in q["position"].unique():
        T = train[train["position"] == pos]
        ids = T["player_id"].to_numpy() if "player_id" in T else np.full(len(T), "")
        A = T[["age", "level", "logpick"]].to_numpy(float)
        Y = T[cols].to_numpy(float)
        tw = recency ** (T["t"].max() - T["t"].to_numpy(float))   # recent seasons count more
        for i in q.index[q["position"] == pos]:
            age, lvl, lp = q.at[i, "age"], q.at[i, "level"], q.at[i, "logpick"]
            others = ids != who[i]
            for sc in (1, 1.4, 2, 3, 4.5):
                bl = bw["level"] * (1 + 0.1 * abs(lvl)) * sc
                w = np.exp(-0.5 * (((A[:, 0] - age) / (bw["age"] * sc)) ** 2 + ((A[:, 1] - lvl) / bl) ** 2
                                   + ((A[:, 2] - lp) / bw["pick"]) ** 2)) * tw * others
                if w.sum() ** 2 / max((w ** 2).sum(), 1e-12) >= 40:
                    break
            Z = np.column_stack([np.ones(len(A)), A[:, 1] - lvl])
            WZ = Z * w[:, None]
            beta = np.linalg.solve(Z.T @ WZ + np.diag([1e-9, w.sum() * ridge + 1e-9]), WZ.T @ Y)
            out[i] = np.maximum(0, beta[0])
    return out


def tier_levels(r: pd.DataFrame, seasons=range(2021, 2026)) -> dict:
    """Typical scoring level of each tier, from recent seasons (median of the 3 players around the rank)."""
    rec = r[r["t"].isin(list(seasons))].copy()
    rec["rk"] = rec.groupby(["t", "position"])["level"].rank(ascending=False)
    return {tier: {p: float(rec[(rec["position"] == p) & rec["rk"].between(k - 1, k + 1)]["level"].median())
                   for p, k in ranks.items()} for tier, ranks in TIERS.items()}


def curves(r: pd.DataFrame) -> dict:
    """Value over the next six seasons by age, for an elite, an average starting and a fringe player at
    each position. The draft slot is held at pick 60 so only age and level change."""
    lv = tier_levels(r)
    q = pd.DataFrame([{"tier": tier, "position": p, "age": a, "level": lv[tier][p], "logpick": np.log(60.0)}
                      for tier in TIERS for p in POS for a in range(AGES[p][0], AGES[p][1] + 1)])
    q["value"] = predict(known(r), q)[:, 0]
    out = {}
    for p in POS:
        out[p] = {"age": list(range(AGES[p][0], AGES[p][1] + 1)), "level": {}, "value": {}, "half": {}, "peak": {}}
        for tier in TIERS:
            v = q[(q["position"] == p) & (q["tier"] == tier)]["value"].to_numpy().copy()
            ages = np.array(out[p]["age"])
            k = int(np.argmax(v))
            v[k:] = np.minimum.accumulate(v[k:])   # past his peak a player doesn't gain value by aging
                                                    # (late upticks are a few long-lasting players)
            after = np.where((ages > ages[k]) & (v < 0.5 * v[k]))[0]
            out[p]["value"][tier] = np.round(v, 1).tolist()
            out[p]["level"][tier] = round(lv[tier][p] * 17, 0)
            out[p]["peak"][tier] = int(ages[k])
            out[p]["half"][tier] = int(ages[after[0]]) if len(after) else None
    return out


def test(r: pd.DataFrame) -> dict:
    """Fit on seasons up to PLAYER_TRAIN_TO, predict PLAYER_TEST, compare with what happened next.

    Baseline: rank players on current scoring level alone (no age, no history of similar players).
    Calibration: actual / predicted totals, by how good the player was that season."""
    k = known(r)
    train = k[k["t"] <= settings.PLAYER_TRAIN_TO]
    te = k[k["t"].isin(settings.PLAYER_TEST) & (k["level"] > 0)].reset_index(drop=True)
    p = predict(train, te)
    te["pred"] = p[:, 0]
    rank = te.groupby(["t", "position"])["level"].rank(ascending=False)
    te["top"] = rank <= te["position"].map(TOP)
    te["band"] = pd.cut(rank, [0, 3, 8, 15, 30, 999], labels=["1-3", "4-8", "9-15", "16-30", "31+"])
    agree = lambda a, b: float(pd.Series(a).rank().corr(pd.Series(b).rank()))
    old = (te["position"] == "QB") & (te["age"] >= 33) & (te["level"] >= 3)
    young = te["age"] <= 24
    older = te["age"] >= 29
    return {
        "n": int(len(te)), "n_train": int(len(train)),
        "agree": round(agree(te["pred"], te["fut"]), 3),
        "agree_baseline": round(agree(te["level"], te["fut"]), 3),
        "agree_top": round(agree(te[te["top"]]["pred"], te[te["top"]]["fut"]), 3),
        "agree_top_baseline": round(agree(te[te["top"]]["level"], te[te["top"]]["fut"]), 3),
        "agree_year1": round(agree(p[:, 1], te["f1"]), 3),
        "ratio_by_band": {str(b): round(float(g["fut"].sum() / g["pred"].sum()), 2)
                          for b, g in te.groupby("band", observed=True)},
        "ratio_top": round(float(te[te["top"]]["fut"].sum() / te[te["top"]]["pred"].sum()), 2),
        "ratio_old_qb": round(float(te[old]["fut"].sum() / te[old]["pred"].sum()), 2), "n_old_qb": int(old.sum()),
        "ratio_young": round(float(te[young]["fut"].sum() / te[young]["pred"].sum()), 2),
        "ratio_older": round(float(te[older]["fut"].sum() / te[older]["pred"].sum()), 2),
    }
