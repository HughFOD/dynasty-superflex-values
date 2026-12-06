"""Runs everything: download, score every season with the league's rules, age curves, the superflex QB
bump, rookie pick values for 10/12/14 teams, and the honest test. Results go to output/.

    python run.py            (first run downloads ~20 MB from nflverse and DynastyProcess)
"""
import json
import time

import numpy as np
import pandas as pd

import settings
from dsv import ages, data, evaluate, league, picks, players, qb

GRID = [{"bw_pick": p, "bw_age": a} for p in (0.25, 0.35, 0.5, 0.7) for a in (0.75, 1.5, 99.0)]
SCORE_TO = settings.LAST_FULL_SEASON


def examples(o: pd.DataFrame, n: int) -> dict:
    """For each pick, the players the board took there in the older classes (best and worst)."""
    out = {}
    for slot, g in o[o["slot"] <= n].groupby("slot"):
        g = g.sort_values("value", ascending=False)
        out[int(slot)] = [{"name": r["name"], "pos": r["position"], "year": int(r["draft_year"]),
                           "value": round(float(r["value"]), 0)} for _, r in g.iterrows()]
    return out


def rolling_share(o: pd.DataFrame, n: int) -> dict:
    """Share of each position at each pick, over picks within 2 of it (single picks are too few)."""
    o = o[o["slot"] <= n]
    out = {}
    for pos in settings.SUPERFLEX:
        s = (o["position"] == pos).groupby(o["slot"]).mean().reindex(range(1, n + 1)).fillna(0)
        out[pos] = s.rolling(5, center=True, min_periods=1).mean().round(3).tolist()
    return out


def main():
    t0 = time.time()
    out = data.ROOT / "output"
    out.mkdir(exist_ok=True)

    print("1/5 Data ...")
    data.download()
    s = data.stats()
    birth = data.players().set_index("gsis_id")["birth_date"]
    s["age"] = data.age_on(s["player_id"].map(birth), s["season"])
    s = s[s["season"] <= SCORE_TO]
    dr = data.draft()
    adp = data.mfl_adp()
    dp = data.dp_pick_values()
    ktc = data.ktc_pick_values()
    print(f"   {len(s):,} player-seasons {s['season'].min()}-{s['season'].max()}, "
          f"{len(dr):,} drafted QB/RB/WR/TE, {adp['season'].nunique()} years of rookie ADP")

    summary = {"settings": {"scoring": settings.SCORING, "lineup": settings.LINEUP,
                            "train": settings.TRAIN_CLASSES, "test": settings.TEST_CLASSES},
               "counts": {"player_seasons": int(len(s)), "drafted": int(len(dr)),
                          "drafted_train": int(dr["draft_year"].isin(settings.TRAIN_CLASSES).sum()),
                          "drafted_test": int(dr["draft_year"].isin(settings.TEST_CLASSES).sum()),
                          "adp_years": sorted(adp["season"].unique().tolist()),
                          "never_scored": float((~dr["gsis_id"].isin(s["player_id"])).mean())}}
    page = {"teams": {}, "default": settings.DEFAULT_TEAMS}

    print("2/5 Age curves ...")
    sv10 = league.add_value(s, settings.DEFAULT_TEAMS)
    curves_all = ages.curves(sv10, SCORE_TO)
    curves_train = ages.curves(sv10, max(settings.TRAIN_CLASSES))
    summary["ages"] = {"all": ages.summary(curves_all), "train_only": ages.summary(curves_train)}
    page["ages"] = {pos: {"age": t.index.tolist(), "level": t["level"].round(3).tolist(),
                          "keep": t["keep"].round(3).tolist(), "drop": t["drop"].round(3).tolist(),
                          "n": t["n"].tolist()}
                    for pos, t in curves_all.items()}
    page["age_summary"] = summary["ages"]["all"]

    print("   Player values by tier ...")
    pr = players.rows(s, dr, settings.DEFAULT_TEAMS)
    summary["players"] = players.test(pr)
    page["players"] = {"curves": players.curves(pr), "test": summary["players"]}

    print("3/5 Superflex QB bump ...")
    summary["qb_bump"] = {t: qb.bump(s, t) for t in settings.TEAM_SIZES}

    print("4/5 Pick values and the test ...")
    sc = s[s["position"].isin(settings.SUPERFLEX)].drop_duplicates(["player_id", "season"]).copy()
    sc["pts"] = league.score(sc)
    ranks = pd.Series(league.position_ranks(sc).to_numpy(), index=pd.MultiIndex.from_arrays([sc["player_id"], sc["season"]]))
    summary["tuning"], summary["test"] = {}, {}
    for teams in settings.TEAM_SIZES:
        n = teams * settings.ROOKIE_ROUNDS
        sv = league.add_value(s, teams)
        repl = sv[sv["season"] <= max(settings.TRAIN_CLASSES)].groupby("position")["repl"].mean().to_dict()
        c = picks.add_values(picks.career(dr, sv), curves_train, repl)
        bw, scores = evaluate.tune(c, teams, GRID)
        bw = {**bw, "recency": settings.RECENCY}     # board settings chosen as before; then newer classes count more
        summary["tuning"][teams] = {"chosen": bw, "grid": [{"score": round(a, 1), **b} for a, b in scores]}

        train = c[c["draft_year"].isin(settings.TRAIN_CLASSES)].reset_index(drop=True)
        o = picks.board_order(train, picks.leave_class_out(train, settings.TRAIN_CLASSES, **bw))
        o["round"] = (o["slot"] - 1) // teams + 1
        o["value_now"] = o["par_1"] + settings.DISCOUNT * o["par_2"]       # contender: the next two seasons
        o["value_later"] = o["value"] - o["value_now"]                       # rebuilder: year 3 on
        val = picks.chart(o, teams, "value", settings.RECENCY)
        now = picks.chart(o, teams, "value_now", settings.RECENCY)["smooth"].to_numpy()
        later = picks.chart(o, teams, "value_later", settings.RECENCY)["smooth"].to_numpy()
        tail = picks.chart(o, teams, "value_tail", settings.RECENCY)
        pts3 = picks.chart(o, teams, "pts3", settings.RECENCY)
        par3 = picks.chart(o, teams, "par3", settings.RECENCY)
        hit = picks.chart(o, teams, "hit", settings.RECENCY)
        hit_roll = hit["smooth"]
        top = o[o["slot"] <= n]
        hits_pos = top.groupby(["round", "position"])["hit"].agg(["mean", "size"]).reset_index()
        fin = picks.finishes(o, ranks, n)

        test = evaluate.run(c, adp, dp, teams, bw, ktc, settings.RECENCY)
        summary["test"][teams] = {k: v for k, v in test.items() if k not in ("test_rows",)}
        pd.DataFrame(test["test_rows"]).to_csv(out / f"test_players_{teams}.csv", index=False)
        o.to_csv(out / f"train_board_{teams}.csv", index=False)

        std1 = evaluate.dp_shape(dp, n, "value_1qb")
        std2 = evaluate.dp_shape(dp, n, "value_2qb")
        v = val["smooth"].to_numpy()
        page["teams"][teams] = {
            "labels": [picks.label(k, teams) for k in range(1, n + 1)],
            "value": v.round(1).tolist(),
            "index": (100 * v / v[0]).round(1).tolist(),
            "index_now": (100 * now / now[0]).round(1).tolist(),
            "index_later": (100 * later / later[0]).round(1).tolist(),
            "now_share": (now / np.maximum(v, 1e-9)).round(3).tolist(),
            "tail_share": (tail["smooth"].to_numpy() / np.maximum(v, 1e-9)).round(3).tolist(),
            "pts3": pts3["smooth"].round(1).tolist(),
            "par3": par3["smooth"].round(1).tolist(),
            "hit": hit_roll.round(3).tolist(),
            "share": rolling_share(o, n),
            "std_1qb": (100 * std1 / std1[0]).round(1).tolist(),
            "std_sf": (100 * std2 / std2[0]).round(1).tolist(),
            "ktc": (100 * (kv := evaluate.ktc_shape(ktc, n, teams)) / kv[0]).round(1).tolist(),
            "hits_pos": hits_pos.round(3).to_dict("records"),
            "finishes": fin,
            "examples": examples(o, n),
            "test": {k: test[k] for k in ("charts", "real_board", "real_adp", "real_adp_raw", "vs_board",
                                          "vs_adp", "players", "hit_rate_by_round", "board_vs_adp",
                                          "value_taken", "hits_test", "early_read")},
            "pos_value": o[o["slot"] <= 2 * teams].groupby("position")[["value", "value_tail"]].mean().round(1)
                          .to_dict("index"),
            "qb": summary["qb_bump"][teams],
            "replacement": {p: round(float(x), 1) for p, x in
                            sv[sv["season"] >= 2015].groupby("position")["repl"].mean().items()},
        }
        print(f"   {teams} teams: board settings {bw}; 1.01 worth {v[0]:.0f}, 2.01 {v[teams]:.0f}, "
              f"3.01 {v[2 * teams]:.0f} (discounted points above replacement)")

    print("5/5 Writing output/ ...")
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    (out / "page_data.json").write_text(json.dumps(page, default=float))
    print(f"Done in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
