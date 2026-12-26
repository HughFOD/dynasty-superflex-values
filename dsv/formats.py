"""Trade calculator values for the other scoring formats (points per catch, extra per tight end catch).

The player list is ranked for the default scoring. For another format each player is moved by what the scoring
change does to him:

1. His place on the list says how many points a season above a free player he can be expected to score (START and
   FADE, from where players with that many points above replacement ended up the season after).
2. The scoring change adds or removes points for his own catches (this season and last, pulled toward his position's
   average when he hasn't played much). It also moves the free player at his position, who catches passes too, so
   only the difference counts.
3. The lower a player is on the list, the less certain it is that his catches will count in anyone's lineup, so the
   more he's moved by his position's average change instead of his own (HALF).
4. The list is sorted again and each place keeps its price, as in the default format (dsv/prices.py).

`test()` checks steps 1-3 on past seasons. Picks move by how much the pick values themselves change between formats.
"""
import json
import re
import unicodedata

import numpy as np
import pandas as pd

import settings
from . import data, league

POS = ["QB", "RB", "WR", "TE"]
RECENT = list(range(2021, settings.LAST_FULL_SEASON + 1))
GAMES = 15.5             # games a regular plays in a season
START, FADE = 108.0, 56.0   # expected points above a free player: START for the 1st on the list, down to 37% every FADE places
HALF = 25.0              # a player expected to score this many above a free player: a quarter own change, the rest his position's
SHRINK = 6               # as if everyone had also played this many games at his position's average


def rules(ppr: float, te_bonus: float) -> dict:
    return {**settings.SCORING, "rec": ppr, "rec_te": ppr + te_bonus}


def expected(place) -> np.ndarray:
    return START * np.exp(-(np.asarray(place, float) - 1) / FADE)


def norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", re.sub(r"[.'’]", "", s))
    return re.sub(r"\s+", " ", s).strip()


ALIAS = {"chigoziem okonkwo": "chig okonkwo"}


def catches(s: pd.DataFrame, names: list, positions: list) -> np.ndarray:
    """Catches a game over the last two seasons for each player on the list."""
    r = s[s["season"] >= s["season"].max() - 1].copy()
    r["k"] = r["name"].map(norm) + "|" + r["position"]
    g = r.groupby("k")[["receptions", "games"]].sum()
    regular = r[r["games"] >= 8]
    avg = (regular.groupby("position")["receptions"].sum() / regular.groupby("position")["games"].sum()).to_dict()
    out = []
    for n, p in zip(names, positions):
        n = ALIAS.get(norm(n), norm(n))
        rec, gm = g.loc[f"{n}|{p}"] if f"{n}|{p}" in g.index else (0, 0)
        out.append((rec + SHRINK * avg[p]) / (gm + SHRINK))
    return np.array(out)


def moved(exp, per_game, positions, fmt: tuple, market: dict) -> np.ndarray:
    """Expected points above a free player in format `fmt`. market: what the format does to each position."""
    base, new = rules(*settings.DEFAULT_FORMAT), rules(*fmt)
    w = {"QB": 0.0, "RB": new["rec"] - base["rec"], "WR": new["rec"] - base["rec"], "TE": new["rec_te"] - base["rec_te"]}
    own = np.array([per_game[i] * GAMES * w[p] - market["free"][p] for i, p in enumerate(positions)])
    typical = exp * np.array([market["share"][p] - 1 for p in positions])
    sure = (exp / (exp + HALF)) ** 2
    return exp + sure * own + (1 - sure) * typical


def position_change(d: pd.DataFrame, f: pd.DataFrame) -> dict:
    """From the same seasons scored both ways (d default, f new): how many points the free player at each position
    gains, and each position's points above him as a share of the default's."""
    free = (f["repl"] - d["repl"]).groupby(d["position"]).mean()
    share = f.groupby("position")["par"].sum() / d.groupby("position")["par"].sum()
    return {"free": free.reindex(POS).fillna(0).to_dict(), "share": share.reindex(POS).fillna(1).to_dict()}


def both(s: pd.DataFrame, fmt: tuple) -> tuple:
    """The same seasons with the default scoring and with `fmt`."""
    return tuple(league.add_value(s, settings.DEFAULT_TEAMS, rules(*x)) for x in (settings.DEFAULT_FORMAT, fmt))


def pick_ratio(pick_default: list, pick_new: list) -> dict:
    """{round: [early, mid, late]}: how much more a pick is worth in the new format, in the default league size."""
    n = settings.DEFAULT_TEAMS
    cut = [round(n * k / 3) for k in range(4)]
    third = lambda v, r, j: sum(v[r * n + cut[j]:r * n + cut[j + 1]])
    return {str(r + 1): [round(third(pick_new, r, j) / third(pick_default, r, j), 4) for j in range(3)]
            for r in range(settings.ROOKIE_ROUNDS)}


def test(s: pd.DataFrame, fmt: tuple, seasons=range(2019, settings.LAST_FULL_SEASON)) -> dict:
    """From one season's ranks and catches, predict how many points above a free player the format change adds or
    removes the season after. HALF was chosen on earlier seasons. Typical miss in points (root mean square), against
    ignoring the scoring change ("none") and moving everyone by his position's average ("position"). `abs` has the
    plain average miss, where most fringe players' true change is zero, so guessing zero does well."""
    s = s[s["season"] <= settings.LAST_FULL_SEASON].drop_duplicates(["player_id", "season"]).copy()
    d, f = both(s, fmt)
    d["diff"] = f["par"] - d["par"]
    d["place"] = (d["pts"] - d["repl"]).groupby(d["season"]).rank(ascending=False, method="first")
    nxt = d.set_index(["player_id", "season"])["diff"]
    before = d["season"] < min(seasons)
    market = position_change(d[before], f[before])
    avg = d[before].groupby("position")["receptions"].sum() / d[before].groupby("position")["games"].sum()
    q = d[d["season"].isin(list(seasons)) & (d["place"] <= 270)]
    real = nxt.reindex(pd.MultiIndex.from_arrays([q["player_id"], q["season"] + 1])).fillna(0).to_numpy()
    own = ((q["receptions"] + SHRINK * q["position"].map(avg)) / (q["games"] + SHRINK)).to_numpy()
    e = expected(q["place"])
    guess = {"none": 0 * e, "position": e * (q["position"].map(market["share"]).to_numpy() - 1),
             "own": moved(e, own, q["position"].tolist(), fmt, market) - e}
    rms = {k: round(float(np.sqrt(np.mean((real - g) ** 2))), 1) for k, g in guess.items()}
    return {"n": int(len(q)), **rms, "abs": {k: round(float(np.mean(np.abs(real - g))), 1) for k, g in guess.items()}}


def add_tests():
    """Adds the check of steps 1-3 to every file in output/formats/ (run after the analysis)."""
    s = data.stats().drop_duplicates(["player_id", "season"])
    for ppr in settings.PPR_OPTIONS:
        for te in settings.TE_BONUS_OPTIONS:
            if (ppr, te) == settings.DEFAULT_FORMAT:
                continue
            path = data.ROOT / "output" / "formats" / f"{settings.format_key(ppr, te)}.json"
            j = json.loads(path.read_text())
            j["test"] = test(s, (ppr, te))
            path.write_text(json.dumps(j))
