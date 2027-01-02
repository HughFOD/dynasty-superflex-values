"""Automatic checks: scoring follows the league rules, lineups fill in the right order, the test classes
never feed into the pick values, and the smoothing behaves."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import settings  # noqa: E402
from dsv import evaluate, league, picks, players  # noqa: E402

ZERO = {c: 0 for c in ["passing_yards", "passing_tds", "passing_interceptions", "passing_2pt_conversions",
                       "rushing_yards", "rushing_tds", "rushing_2pt_conversions", "receptions", "receiving_yards",
                       "receiving_tds", "receiving_2pt_conversions", "sack_fumbles_lost", "rushing_fumbles_lost",
                       "receiving_fumbles_lost"]}


def row(pos, **kw):
    return {**ZERO, "position": pos, **kw}


def test_scoring_rules():
    s = pd.DataFrame([
        row("QB", passing_yards=4000, passing_tds=30, passing_interceptions=10, rushing_yards=300, rushing_tds=3),
        row("WR", receptions=100, receiving_yards=1200, receiving_tds=10),
        row("TE", receptions=100, receiving_yards=1200, receiving_tds=10),
        row("RB", rushing_yards=1000, rushing_tds=10, rushing_fumbles_lost=2, rushing_2pt_conversions=1),
    ])
    pts = league.score(s).tolist()
    assert pts[0] == 160 + 180 - 20 + 30 + 18          # 6-point passing TDs
    assert pts[1] == 100 + 120 + 60                    # full PPR
    assert pts[2] == 150 + 120 + 60                    # TE premium: 1.5 a catch
    assert pts[3] == 100 + 60 - 4 + 2
    std = league.score(s, settings.STANDARD_SCORING).tolist()
    assert std[0] == pts[0] - 60 and std[2] == pts[1]  # 4-point TDs, no TE premium


def test_lineup_fills_fixed_slots_then_flex_then_superflex():
    rng = np.random.default_rng(0)
    rows = []
    for pos, n in (("QB", 40), ("RB", 60), ("WR", 80), ("TE", 30)):
        for i in range(n):
            rows.append({"position": pos, "pts": float(rng.uniform(50, 350)), "season": 2020})
    d = league.starters(pd.DataFrame(rows), 10)
    lu = settings.LINEUP
    for pos in ("QB", "RB", "WR", "TE"):
        assert (d["slot"] == pos).sum() == lu[pos] * 10
    assert (d["slot"] == "FLEX").sum() == lu["FLEX"] * 10
    assert not d[d["slot"] == "FLEX"]["position"].eq("QB").any()
    assert (d["slot"] == "SUPERFLEX").sum() == lu["SUPERFLEX"] * 10
    # nobody on the bench outscores a starter at his own position
    for pos in ("QB", "RB", "WR", "TE"):
        st, bench = d[(d.position == pos) & (d.slot != "")], d[(d.position == pos) & (d.slot == "")]
        assert bench["pts"].max() <= st["pts"].min()


def test_points_above_replacement_never_negative():
    s = pd.DataFrame([row("WR", receptions=r, season=2020) | {"season": 2020} for r in range(0, 120, 2)])
    v = league.add_value(s, 10)
    assert (v["par"] >= 0).all()


def toy_classes(seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for y in settings.TRAIN_CLASSES + settings.TEST_CLASSES:
        for i in range(70):
            pos = ["QB", "RB", "WR", "TE"][i % 4]
            pick = int(rng.integers(1, 260))
            v = max(0.0, 300 / np.sqrt(pick) + rng.normal(0, 20))
            rows.append({"draft_year": y, "gsis_id": f"{y}-{i}", "name": f"P{y}{i}", "position": pos,
                         "nfl_pick": pick, "rookie_age": float(rng.uniform(21, 24)), "value": v, "value_tail": 0.1 * v,
                         "par3": 0.6 * v, "pts3": 100 + v, "hit": float(v > 40), "par_1": 0.2 * v})
    return pd.DataFrame(rows)


def test_test_classes_never_change_the_values():
    """Scrambling what the 2020-2023 players did must leave the chart (built on 2010-2019) unchanged."""
    c = toy_classes()
    adp = pd.DataFrame({"gsis_id": [], "adp": []})
    dp = pd.DataFrame({"pick": range(1, 49), "value_1qb": np.linspace(100, 1, 48), "value_2qb": np.linspace(100, 1, 48)})
    bw = {"bw_pick": 0.5, "bw_age": 1.5}
    settings.EARLY_CLASSES, keep = [], settings.EARLY_CLASSES
    try:
        a = evaluate.run(c, adp, dp, 10, bw)["charts"]["model"]
        c2 = c.copy()
        m = c2["draft_year"].isin(settings.TEST_CLASSES)
        c2.loc[m, ["value", "par3"]] = c2.loc[m, ["value", "par3"]].to_numpy()[::-1] * 3
        b = evaluate.run(c2, adp, dp, 10, bw)["charts"]["model"]
    finally:
        settings.EARLY_CLASSES = keep
    assert a == b


def test_board_never_sees_its_own_class():
    c = toy_classes()
    tr = c[c.draft_year.isin(settings.TRAIN_CLASSES)].reset_index(drop=True)
    e1 = picks.leave_class_out(tr, settings.TRAIN_CLASSES)
    tr2 = tr.copy()
    tr2.loc[tr2.draft_year == 2015, "value"] *= 100
    e2 = picks.leave_class_out(tr2, settings.TRAIN_CLASSES)
    same = (tr.draft_year == 2015).to_numpy()
    assert np.allclose(e1[same], e2[same])
    assert not np.allclose(e1[~same], e2[~same])


def test_curve_always_falls():
    raw = np.array([200, 150, 180, 90, 100, 60, 70, 40, 45, 30, 35, 20, 25, 10, 12, 8], float)
    fit = picks.curve_fit(raw)
    assert np.all(np.diff(fit) <= 1e-9)


@pytest.mark.parametrize("teams,label", [(10, "1.01"), (10, "2.01"), (12, "4.12"), (14, "3.07")])
def test_pick_labels(teams, label):
    r, k = label.split(".")
    slot = (int(r) - 1) * teams + int(k)
    assert picks.label(slot, teams) == label


def _fake_history(n=600, seed=0):
    """Made-up player-seasons where the future is 40 x level, minus 15 per year of age past 26."""
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({"position": "WR", "age": rng.uniform(21, 34, n), "level": rng.uniform(0, 10, n),
                      "logpick": np.log(rng.uniform(1, 250, n)), "t": rng.integers(2011, 2016, n)})
    d["fut"] = np.maximum(0, 40 * d["level"] - 15 * np.maximum(0, d["age"] - 26))
    for k in range(1, settings.PLAYER_HORIZON + 1):
        d[f"f{k}"] = d["fut"] / settings.PLAYER_HORIZON
    return d


def test_player_values_rise_with_level_and_fall_with_age():
    h = _fake_history()
    q = pd.DataFrame({"position": "WR", "age": [25, 25, 25, 31], "level": [2.0, 5.0, 8.0, 8.0],
                      "logpick": np.log(60.0)})
    v = players.predict(h, q)[:, 0]
    assert v[0] < v[1] < v[2]          # better players are worth more
    assert v[3] < v[2]                 # the same player is worth less at 31 than at 25
    assert abs(v[2] - 320) < 40        # and close to the truth at the top end (no pull to the middle)


def test_player_rows_never_peek_past_last_season():
    s = pd.DataFrame([{**ZERO, "player_id": "a", "name": "A", "position": "WR", "season": y, "games": 17,
                       "receptions": 80, "receiving_yards": 1000, "age": 20 + y - 2010} for y in range(2010, 2026)])
    others = pd.DataFrame([{**ZERO, "player_id": f"b{i}", "name": "B", "position": p, "season": y, "games": 17,
                            "age": 25} for i, p in enumerate(["QB"] * 30 + ["RB"] * 40 + ["WR"] * 60 + ["TE"] * 20)
                           for y in range(2010, 2026)])
    dr = pd.DataFrame({"gsis_id": ["a"], "nfl_pick": [10]})
    r = players.rows(pd.concat([s, others], ignore_index=True), dr, 10, last=2020)
    a = r[r["player_id"] == "a"].set_index("t")
    assert a.loc[2014, "nfut"] == 6 and a.loc[2015, "nfut"] == 5     # 2015's sixth season would be 2021
    assert a.loc[2015, ["f6"]].isna().all()
    assert set(players.known(r)["t"]) <= set(range(2011, 2015))


# ---- other scoring formats ----
import json  # noqa: E402

from dsv import forecast, formats, news, prices  # noqa: E402

ALL_FORMATS = [(p, b) for p in settings.PPR_OPTIONS for b in settings.TE_BONUS_OPTIONS]


def test_default_format_changes_nothing():
    pos = ["QB", "RB", "WR", "TE"]
    exp = formats.expected([1, 20, 60, 200])
    same = {"free": dict.fromkeys(pos, 0.0), "share": dict.fromkeys(pos, 1.0)}
    assert np.allclose(formats.moved(exp, np.array([0, 3, 6, 6]), pos, settings.DEFAULT_FORMAT, same), exp)


def test_catches_drive_the_change():
    """Without points for catches, a back who never catches passes gains on one who does, and a QB doesn't move."""
    pos = ["RB", "RB", "QB"]
    exp = np.array([60.0, 60.0, 60.0])
    market = {"free": {"QB": 0, "RB": -50, "WR": -50, "TE": -60}, "share": {"QB": 1.0, "RB": 1.1, "WR": 0.6, "TE": 0.4}}
    v = formats.moved(exp, np.array([1.0, 6.0, 0.0]), pos, (0.0, 0.0), market)
    assert v[0] > v[1] and v[2] == pytest.approx(60)


@pytest.mark.parametrize("fmt", ALL_FORMATS)
def test_every_format_prices_every_player_and_pick(fmt):
    P = json.loads(prices.PRICES.read_text())
    f = P["formats"][settings.format_key(*fmt)]
    rated = [r[7] for r in P["players"]]
    for v in (f["o"], f["e"]):
        assert len(v) == len(P["players"]) and min(v) > 0
        assert sorted(x for x, ok in zip(v, rated) if ok)[-50:] == sorted(round(x) for x in prices.ladder())[-50:]   # same prices, new order
    assert len(f["picks"]) == max(settings.TEAM_SIZES) * settings.ROOKIE_ROUNDS
    assert f["picks"] == sorted(f["picks"], reverse=True) and 0 < f["picks"][-1] < f["picks"][0] < scale.TOP


def test_a_pick_is_priced_by_the_points_its_rookies_bring():
    inp = json.loads(prices.INPUTS.read_text())
    points = np.array(inp["formats"][settings.format_key(*settings.DEFAULT_FORMAT)]["rookies"])
    price = np.array(prices.pick_prices(settings.DEFAULT_FORMAT, None, inp))
    assert np.allclose((price / scale.TOP) ** 2 * scale.points()[0], points, rtol=0.005)       # the same points as a player at that price


def test_points_ahead_counts_later_seasons_less_and_projects_only_what_is_missing():
    c = pd.DataFrame({"position": "WR", "rookie_age": 22.0, **{f"par_{t}": [100.0] for t in range(1, 7)}, **{f"pts_{t}": [250.0] for t in range(1, 7)}})
    assert picks.ahead(c, None, None).iloc[0] == pytest.approx(sum(100 * settings.DISCOUNT ** t for t in range(6)))
    c[["pts_3", "par_3", "pts_4", "par_4", "pts_5", "par_5", "pts_6", "par_6"]] = np.nan
    assert np.isnan(picks.ahead(c, None, None).iloc[0])                      # two seasons aren't enough


# ---- the daily refresh ----
def test_our_prices_follow_the_experts_but_wait_when_they_come_toward_us():
    k = list("abcde")
    review, was = pd.Series([9000.0, 7000, 5000, 3000, 2000], k), pd.Series([9000.0, 5000, 7000, 3000, 2000], k)
    still = pd.Series(0.0, k)
    assert prices.our_places(review, was, still).tolist() == [1, 2, 3, 4, 5]
    agree = still.copy(); agree["c"] = np.log(5000 / 7000)                   # they drop c to exactly our price
    assert prices.our_places(review, was, agree).tolist() == [1, 2, 3, 4, 5]
    past = still.copy(); past["c"] = np.log(2500 / 7000)                     # they go past it, so ours follows
    assert prices.our_places(review, was, past)["c"] == 4
    away = still.copy(); away["b"] = np.log(3000 / 5000)                     # they move further from our price
    assert prices.our_places(review, was, away)["b"] == 3


def test_a_tiny_change_in_average_rank_is_a_tiny_move():
    then = pd.Series([1.0, 3, 5, 7, 9, 11, 12.4, 12.5, 12.6, 12.7, 15, 17, 19, 21, 23], list("abcdefghijklmno"))
    now = then.copy(); now["j"] = 12.4                                       # three places up the list, but only 0.3 of a rank
    step = prices.steps(then, now, prices.ladder())
    assert 0 < step["j"] < 0.03 and (step.drop("j") == 0).all()


def test_a_day_with_bad_data_is_refused():
    old = json.loads(prices.PRICES.read_text())
    then = prices.experts(prices.REVIEW_EXPERTS)
    prices.check(old, old, then, then)
    late, bare, mixed = (json.loads(json.dumps(old)) for _ in range(3))
    late["listed"] = "2026-11-01"
    for r in bare["players"]:
        r[5] = ""
    mixed["formats"][settings.format_key(*settings.DEFAULT_FORMAT)]["e"].reverse()
    for bad in (late, bare, mixed):
        with pytest.raises(ValueError):
            prices.check(bad, old, then, then)
    with pytest.raises(ValueError):
        prices.check(old, old, then[then["ecr_2qb"].rank() > 30], then)


def test_a_price_set_by_hand_only_counts_while_the_player_has_no_team():
    got = prices.set_by_hand({"3321": {"team": None}, "6768": {"team": "KC"}, "7049": {"team": "KC"}})
    assert list(got) == ["3321"] and round(got["3321"]) == 614


def test_calls_count_which_way_the_experts_moved():
    calls = {"up": [8000, 5000], "down": [3000, 5000], "same": [8000, 5000], "gone": [3000, 5000]}
    assert prices.verdicts(calls, {"up": 6000, "down": 6000, "same": 5100}) == {"toward": 2, "away": 1, "flat": 1}


def test_player_ids_are_unique_and_old_links_still_work():
    P = json.loads(prices.PRICES.read_text())
    ids = [r[0] for r in P["players"]]
    assert len(set(ids)) == len(ids)
    old = json.loads((prices.REVIEW.parent / "old_link_ids.json").read_text())
    name = {r[0]: r[1] for r in P["players"]}
    assert name[old[6]] == "Bijan Robinson"                                  # x6 in links made before 26 December 2026


# ---- our own price scale ----
from dsv import scale  # noqa: E402


def test_scale_always_falls_from_10000():
    v = scale.rungs()
    assert v[0] == 10000 and (np.diff(v) < 0).all() and v[-1] > 0


def test_curve_finds_the_shape_behind_noisy_results():
    true = 400 * np.exp(-(np.arange(scale.PLACES) / 40) ** 0.8)
    got = scale.curve(true + np.random.default_rng(0).normal(0, 20, scale.PLACES))
    assert np.abs(got - true).max() < 25


def test_adding_prices_up_is_adding_points_up():
    j = json.loads(scale.SCALE.read_text())
    p, v = np.array(j["points"]), np.array(j["price"])
    assert (v[10] ** 2 + v[30] ** 2) / v[5] ** 2 == pytest.approx((p[10] + p[30]) / p[5], rel=0.01)


def test_a_player_is_never_compared_with_his_own_other_seasons():
    d = pd.DataFrame({"player_id": ["a"] * 30 + ["b"] * 60, "position": "WR", "age": 25.0, "level": 5.0, "logpick": 1.0, "t": 2015,
                      **{c: [900.0] * 30 + [100.0] * 60 for c in ["fut"] + [f"f{k}" for k in range(1, settings.PLAYER_HORIZON + 1)]}})
    guess = players.predict(d, d.iloc[[0, 89]])[:, 0]
    assert guess[0] == pytest.approx(100, rel=0.02) and guess[1] == pytest.approx(900, rel=0.02)


def test_our_order_starts_from_the_review_and_waits_for_news():
    o = pd.read_csv(prices.REVIEW).query("value > 0").reset_index(drop=True)
    o["place"] = o["value"].rank(ascending=False, method="first")
    then = prices.experts(prices.REVIEW_EXPERTS)
    e = o["name"].map(formats.norm).map(lambda n: formats.ALIAS.get(n, n)).map(then["ecr_2qb"]).fillna(600)
    review = pd.Series(prices.price_at(o["place"], prices.ladder()))
    assert prices.our_places(review, review * 0.8, prices.steps(e, e, prices.ladder())).tolist() == o["place"].tolist()
    assert prices.set_by_hand({}) == {"3321": 614, "6768": 618, "7049": 1109}


def test_old_prices_convert_to_the_same_place():
    at = [1, 30, 150, 272]
    assert np.allclose(prices.rescale(prices.old_ladder()[[i - 1 for i in at]]), prices.price_at(at, prices.ladder()), rtol=0.02)


def test_disagreements_are_judged_on_the_scale_they_were_written_in():
    P = json.loads(prices.PRICES.read_text())
    calls = json.loads(prices.CALLS.read_text())["players"]
    if P["listed"] == P["calls"]["date"]:
        assert all(P["calls"]["now"][i] == was for i, (_, was) in calls.items())


def test_likely_range_holds_the_pick_values():
    t = json.loads((prices.data.ROOT / "output" / "page_data.json").read_text())["teams"]["10"]
    low, high = np.array(t["range"]["index"])
    v = np.array(t["index"])
    assert ((low <= v + 1) & (v <= high + 1)).all()


def test_value_curve_falls_and_finds_the_shape():
    true = 200 * np.exp(-(np.arange(40) / 12) ** 0.9)
    got = picks.falling_fit(true + np.random.default_rng(1).normal(0, 5, 40))
    assert np.all(np.diff(got) < 0) and np.abs(got - true).max() < 10


def test_example_trade_is_priced_in_every_format():
    from dsv import trade
    P = trade.prices()
    ids = {f"s{p[0]}": i for i, p in enumerate(P["players"])}
    for f in P["formats"].values():
        for a in trade.EXAMPLE["a"] + trade.EXAMPLE["b"]:
            assert a[0] == "f" or f["o"][ids[a]] > 0
    assert trade.EXAMPLE["a"] and trade.EXAMPLE["b"]


def test_example_trade_is_fair():
    from dsv import trade
    P = trade.prices()
    ids, v = {f"s{p[0]}": i for i, p in enumerate(P["players"])}, P["formats"]["ppr1-tep0.5"]["o"]
    a, b = v[ids[trade.EXAMPLE["a"][0]]], v[ids[trade.EXAMPLE["b"][0]]]
    assert a > b    # the pick makes up the rest


def test_order_keeps_the_review_on_top_and_mixes_below():
    n, rungs = 200, np.linspace(300, 1, 200)
    place = np.r_[np.arange(1, 151), np.full(50, np.nan)]
    points = np.linspace(1, 60, n)          # our forecast likes the last ones best
    experts = np.arange(1, n + 1.0)
    run = lambda e, share: forecast.order(place, points, points, e, rungs, share)
    for share in (0, 0.5, 1):
        out = run(experts, share)
        assert sorted(out) == list(range(1, n + 1)) and out[:150].max() == 150
    assert (np.diff(run(experts, 0)[150:]) > 0).all() and (np.diff(run(experts, 1)[150:]) < 0).all()
    news = experts.copy()
    news[170] = 120                         # FantasyPros moves someone up: so do we
    assert run(news, 0.5)[170] < run(experts, 0.5)[170]


def _pool_after(change):
    then = prices.experts(prices.REVIEW_EXPERTS)
    now = then.copy()
    now = change(now)
    run = lambda e: prices.pool(e, then, {}, json.loads(prices.INPUTS.read_text()), set())["ours"]
    return run(then), run(now)


def test_anyone_can_climb_when_the_experts_move_him_up():
    def up(d):
        d.loc[["mason taylor", "elic ayomanor", "dylan sampson"], "ecr_2qb"] = [30.0, 60.0, 31.0]
        d.loc[["mason taylor", "elic ayomanor", "dylan sampson"], "ecr_pos"] = 3.0
        return d
    before, after = _pool_after(up)
    for who, near in (("mason taylor", 30), ("elic ayomanor", 60), ("dylan sampson", 31)):
        assert before[who] > 140 and after[who] < near * 1.6
    others = before.index.difference(["mason taylor", "elic ayomanor", "dylan sampson"])
    assert (after[others] - before[others]).between(-1, 4).mean() > 0.9         # nobody else jumps


def test_a_new_player_starts_at_the_experts_price():
    def rookie(d):
        new = d.loc[["josh allen"]].rename(index={"josh allen": "new rookie"}).assign(player="New Rookie", pos="RB", ecr_2qb=8.2, fp_id=0)
        return pd.concat([d, new])
    _, after = _pool_after(rookie)
    assert after["new rookie"] <= 14


def test_a_birthday_hardly_moves_a_price():
    for pos in ("QB", "WR"):
        ages = np.arange(21, 40, 0.1)
        share = forecast.came_true([pos] * len(ages), ages)
        assert (np.diff(share) <= 0).all() and np.abs(np.diff(share)).max() < 0.01


def test_biggest_moves_compare_prices_made_the_same_way():
    P, h = json.loads(prices.PRICES.read_text()), pd.read_csv(prices.HISTORY, dtype={"id": str})
    h = h[h["scale"] == prices.METHOD]
    for date, now in ((P["checked"], {p[0]: v for p, v in zip(P["players"], P["formats"]["ppr1-tep0.5"]["o"])}),
                      (P["before"]["date"], {i: v[0] for i, v in P["before"]["prices"].items()})):
        was = h[h["date"] == date].set_index("id")["ours"]
        assert len(was) > 300 and all(abs(was[i] - v) <= 1 for i, v in now.items() if i in was)


def test_forecast_only_learns_from_finished_seasons():
    rng, rows = np.random.default_rng(0), []
    for t in range(2012, 2020):
        rows.append(pd.DataFrame({**{c: rng.normal(size=60) for c in forecast.USES}, "t": t, "position": "WR",
                                  **{f"f{k}": rng.uniform(0, 50, 60) for k in range(1, 7)}}))
    r = pd.concat(rows, ignore_index=True)
    later = r.copy()
    for k in range(1, 7):                   # whatever happens after 2018 can't matter
        later.loc[later["t"] + k > 2018, f"f{k}"] = 9999.0
    assert np.allclose(forecast.forecast(r, 2018)["forecast"], forecast.forecast(later, 2018)["forecast"])


def test_news_moves_the_player_it_is_about():
    then, inp = prices.experts(prices.REVIEW_EXPERTS), json.loads(prices.INPUTS.read_text())
    before = pd.read_csv(prices.REVIEW_STATE)
    today = before.copy()
    today.loc[today["name"] == "Brock Bowers", ["team", "depth", "act", "res", "none"]] = [None, 5, 0, 0, 1]      # released
    start = prices.pool(then, then, {}, inp, set())["ours"]
    after = prices.pool(then, then, {}, inp, set(), (before, today, {}))["ours"]
    assert after["brock bowers"] > start["brock bowers"] + 3
    assert (after - start).drop("brock bowers").abs().median() <= 5            # everyone else stays about where they were


def test_learning_sees_low_players_who_stayed_low():
    both = [(w["place"], n["place"]) for w, n in news.pairs(pd.read_csv(news.LISTS), [2025], (4,))]
    was, now = (pd.concat(x) for x in zip(*both))
    low = was > 300
    assert low.sum() > 300 and (now[low] > 260).mean() > 0.5


def test_weeks_are_counted_across_the_offseason():
    d = pd.DataFrame({"y": [2026, 2026, 2027], "w": [16, 18, 0], "left": [2, 0, 18]})
    assert news.slot(d).tolist() == [40536, 40538, 40540]


def test_article_news_ends_on_its_date():
    assert prices.from_articles("2027-01-02") == {"11584": -0.2}
    assert prices.from_articles("2027-03-15") == {} == prices.from_articles("2026-12-23")
