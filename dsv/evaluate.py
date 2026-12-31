"""The honest test. Pick values are built on the 2010-2019 classes only. Here they are checked against
what the 2020-2023 classes actually did over their first three seasons, which the model never saw.

Two ways of saying which player each pick got:
- the model's own board (built from NFL draft pick, position and age only, all known on draft day)
- real rookie drafts (MyFantasyLeague ADP: thousands of leagues, a mix of 1QB and superflex)

Two charts to beat:
- this project's chart (expected points above replacement over seasons 1-3, by pick)
- the standard chart: DynastyProcess's current 1QB pick values, and their superflex version, scaled so
  the 40 (or 48, 56) picks add up to the same total. Only the shape is compared: how much 1.01 is worth
  against 1.10, 2.05, 3.08 and so on, which is what a trade chart is for.
"""
import numpy as np
import pandas as pd

import settings
from . import picks


def dp_shape(dp: pd.DataFrame, n: int, col: str) -> np.ndarray:
    """The standard chart's value for picks 1..n (the k-th rookie taken). Their chart has 48 picks;
    past that it is extended along its own last-round slope."""
    v = dp.set_index("pick")[col].astype(float)
    if n > len(v):
        last = np.log(v.iloc[-12:])
        slope = np.polyfit(np.arange(12), last.to_numpy(), 1)[0]
        extra = [float(np.exp(last.iloc[-1] + slope * (i + 1))) for i in range(n - len(v))]
        v = pd.concat([v, pd.Series(extra, index=range(len(v) + 1, n + 1))])
    return v.loc[1:n].to_numpy()


def ktc_shape(ktc: pd.DataFrame, n: int, teams: int) -> np.ndarray:
    """KeepTradeCut's market value for picks 1..n. KTC prices picks by round and early / mid / late, not by
    slot, so each tier sits at the middle of its third of the round and the slots between are filled in
    on a straight line (picks before the first tier's middle get the early-1st value)."""
    third = teams / 3
    mid = {"early": third / 2, "mid": 1.5 * third, "late": 2.5 * third}
    x = [(r - 1) * teams + 0.5 + mid[t] for r, t in zip(ktc["round"], ktc["tier"])]
    return np.interp(np.arange(1, n + 1), x, ktc["value_sf_tep"].astype(float))


def scale_to(shape: np.ndarray, total: float) -> np.ndarray:
    return shape * total / shape.sum()


def errors(pred: np.ndarray, real: pd.DataFrame, teams: int) -> dict:
    """How far a chart is from what the picks returned: by single pick (against the average of the 5 picks around it, so
    no chart's own curve is favoured) and by round."""
    n = len(pred)
    r = real.set_index("slot")["smooth"].reindex(range(1, n + 1)).to_numpy()
    by_round_pred = pred.reshape(-1, teams).mean(1)
    by_round_real = real.set_index("slot")["raw"].reindex(range(1, n + 1)).fillna(0).to_numpy().reshape(-1, teams).mean(1)
    return {"pick_mae": float(np.mean(np.abs(pred - r))),
            "round_mae": float(np.mean(np.abs(by_round_pred - by_round_real))),
            "round_pred": by_round_pred.round(1).tolist(), "round_real": by_round_real.round(1).tolist(),
            "first_vs_second_pred": float(by_round_pred[0] / by_round_pred[1]),
            "first_vs_second_real": float(by_round_real[0] / by_round_real[1])}


def run(c: pd.DataFrame, adp: pd.DataFrame, dp: pd.DataFrame, teams: int, bw: dict, ktc: pd.DataFrame = None,
        recency: float = 1.0) -> dict:
    n = teams * settings.ROOKIE_ROUNDS
    train = c[c["draft_year"].isin(settings.TRAIN_CLASSES)].reset_index(drop=True)
    test = c[c["draft_year"].isin(settings.TEST_CLASSES)].reset_index(drop=True)

    # The chart, from the older classes only (each built on a board that never saw its own class)
    e_tr = picks.leave_class_out(train, settings.TRAIN_CLASSES, **bw)
    o_tr = picks.board_order(train, e_tr)
    chart = picks.chart(o_tr, teams, "par3", recency)["smooth"].to_numpy()
    total = chart.sum()

    # The test classes, in the order the model's board would take them, and in real ADP order
    board = picks.Board(**bw).fit(train)
    e_te = board.predict(test)
    o_board = picks.board_order(test, e_te)
    o_adp = picks.adp_order(test, adp, e_te)
    real_board = picks.chart(o_board, teams, "par3")
    real_adp = picks.chart(o_adp, teams, "par3")
    for real in (real_board, real_adp):
        real["smooth"] = real["raw"].fillna(0).rolling(5, center=True, min_periods=1).mean()

    charts = {"model": chart,
              "standard_1qb": scale_to(dp_shape(dp, n, "value_1qb"), total),
              "standard_sf": scale_to(dp_shape(dp, n, "value_2qb"), total)}
    if ktc is not None:
        plain = ktc_shape(ktc, n, teams)
        charts["ktc"] = scale_to(plain ** 2, total)     # read like the calculator's own prices: the square root of points
        charts["ktc_plain"] = scale_to(plain, total)    # at face value, though its prices aren't meant to be added up
    res = {"charts": {k: v.round(1).tolist() for k, v in charts.items()},
           "real_board": real_board["smooth"].round(1).tolist(), "real_adp": real_adp["smooth"].round(1).tolist(),
           "real_adp_raw": real_adp["raw"].round(1).tolist(),
           "vs_board": {k: errors(v, real_board, teams) for k, v in charts.items()},
           "vs_adp": {k: errors(v, real_adp, teams) for k, v in charts.items()}}

    # Same thing, player by player: does knowing position, draft pick and age beat the pick alone?
    by_slot = dict(zip(range(1, n + 1), chart))
    o = o_adp[o_adp["slot"] <= n].copy()
    p3 = picks.Board(target="par3", **bw).fit(train)
    o["pred_chart"] = o["slot"].map(by_slot)
    o["pred_model"] = p3.predict(o)
    y = o["par3"]
    res["players"] = {
        "n": int(len(o)),
        "mae_chart": float((o["pred_chart"] - y).abs().mean()),
        "mae_model": float((o["pred_model"] - y).abs().mean()),
        "rank_corr_chart": float(o["pred_chart"].rank().corr(y.rank())),
        "rank_corr_model": float(o["pred_model"].rank().corr(y.rank())),
    }

    # Positions in the test: share of each position's picks that became a starter at least once
    o["round"] = (o["slot"] - 1) // teams + 1
    tr = o_tr[o_tr["slot"] <= n].copy()
    tr["round"] = (tr["slot"] - 1) // teams + 1
    res["hits_test"] = o.groupby(["round", "position"])["hit"].agg(["mean", "size"]).reset_index().to_dict("records")
    res["hits_train"] = tr.groupby(["round", "position"])["hit"].agg(["mean", "size"]).reset_index().to_dict("records")
    res["hit_rate_by_round"] = {"train": tr.groupby("round")["hit"].mean().round(3).tolist(),
                                "test_adp": o.groupby("round")["hit"].mean().round(3).tolist()}

    # How the model's board compares with how people really draft (all of 2020-2025)
    allc = c[c["draft_year"].isin(settings.TEST_CLASSES + settings.EARLY_CLASSES)].reset_index(drop=True)
    e_all = board.predict(allc)
    ob = picks.board_order(allc, e_all)
    oa = picks.adp_order(allc, adp, e_all)
    m = ob[["gsis_id", "slot", "position"]].merge(oa[["gsis_id", "slot"]], on="gsis_id", suffixes=("_board", "_adp"))
    top = m[(m["slot_board"] <= n) | (m["slot_adp"] <= n)]
    res["board_vs_adp"] = {
        "rank_corr": float(top["slot_board"].corr(top["slot_adp"])),
        "same_round_share": float((((top["slot_board"] - 1) // teams) == ((top["slot_adp"] - 1) // teams)).mean()),
        "qbs_round1_board": float((ob[ob["slot"] <= teams]["position"] == "QB").mean()),
        "qbs_round1_adp": float((oa[oa["slot"] <= teams]["position"] == "QB").mean()),
    }

    # Where real drafts reached or waited, compared with the board: average value lost per pick
    o_tr_real = o_adp[o_adp["slot"] <= n]
    o_b = o_board[o_board["slot"] <= n]
    res["value_taken"] = {"board_par3": float(o_b["par3"].mean()), "adp_par3": float(o_tr_real["par3"].mean())}
    # Early read: the 2024 and 2025 classes have only played one or two full seasons. Rookie-year
    # points above replacement by round, against what the older classes did in their rookie year.
    early = c[c["draft_year"].isin(settings.EARLY_CLASSES)].reset_index(drop=True)
    oe = picks.adp_order(early, adp, board.predict(early))
    oe = oe[oe["slot"] <= n].copy()
    oe["round"] = (oe["slot"] - 1) // teams + 1
    res["early_read"] = {"rookie_year_par_real": oe.groupby("round")["par_1"].mean().round(1).tolist(),
                         "rookie_year_par_expected": tr.groupby("round")["par_1"].mean().round(1).tolist(),
                         "classes": settings.EARLY_CLASSES}
    res["test_rows"] = o[["draft_year", "slot", "name", "position", "nfl_pick", "adp", "par3", "pts3",
                          "pred_chart", "pred_model"]].round(1).to_dict("records")
    return res


def tune(c: pd.DataFrame, teams: int, grid) -> tuple:
    """Chooses the board's settings on the older classes only: the setting whose leave-one-class-out
    boards would have drafted the most value over the first 4 rounds."""
    train = c[c["draft_year"].isin(settings.TRAIN_CLASSES)].reset_index(drop=True)
    n = teams * settings.ROOKIE_ROUNDS
    scores = []
    for bw in grid:
        e = picks.leave_class_out(train, settings.TRAIN_CLASSES, **bw)
        o = picks.board_order(train, e)
        scores.append((float(o[o["slot"] <= n]["value"].mean()), bw))
    best = max(scores, key=lambda x: x[0])
    return best[1], scores
