"""Downloads and tidies the data. Big raw files go to data/raw/ (not in git); small hand-checked files
live in data/.

Sources (all free):
- nflverse: NFL draft picks, player birthdates, regular-season stats for every player and season
- DynastyProcess: an ID table linking MyFantasyLeague IDs to NFL IDs, and today's dynasty pick values
- MyFantasyLeague: rookie-only draft ADP for 2020-2025 (data/mfl_rookie_adp.csv)
"""
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

import settings

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
NFLVERSE = "https://github.com/nflverse/nflverse-data/releases/download"
DP = "https://raw.githubusercontent.com/dynastyprocess/data/master/files"
POS = ["QB", "RB", "WR", "TE"]
LAST_STATS = 2026  # the season in progress; only ever used for "games so far", never scored as a full season


def _get(url: str, path: Path, refresh: bool = False):
    if path.exists() and not refresh:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"  downloading {url.rsplit('/', 1)[-1]}")
    req = urllib.request.Request(url, headers={"User-Agent": "dynasty-superflex-values"})
    with urllib.request.urlopen(req, timeout=120) as r:
        path.write_bytes(r.read())


def download(refresh: bool = False):
    _get(f"{NFLVERSE}/draft_picks/draft_picks.csv", RAW / "draft_picks.csv", refresh)
    _get(f"{NFLVERSE}/players/players.csv", RAW / "players.csv", refresh)
    for y in range(settings.FIRST_SEASON, LAST_STATS + 1):
        _get(f"{NFLVERSE}/stats_player/stats_player_reg_{y}.csv", RAW / f"stats_player_reg_{y}.csv",
             refresh and y >= settings.LAST_FULL_SEASON)
    _get(f"{DP}/db_playerids.csv", RAW / "db_playerids.csv", refresh)


def fetch_mfl_adp(years=range(2020, 2026), top: int = 90) -> pd.DataFrame:
    """Refreshes data/mfl_rookie_adp.csv from MyFantasyLeague (rookie-only drafts, all league types).
    Players picked in under 25% of drafts are IDP-only picks and are left out; so is the tail of each
    board below 50%, where too few leagues still draft for the order to mean much."""
    rows = []
    for y in years:
        url = f"https://api.myfantasyleague.com/{y}/export?TYPE=adp&IS_KEEPER=R&JSON=1"
        req = urllib.request.Request(url, headers={"User-Agent": "dynasty-superflex-values"})
        j = json.loads(urllib.request.urlopen(req, timeout=60).read())
        players = [p for p in j["adp"]["player"] if float(p["draftSelPct"]) >= 25][:top]
        for i, p in enumerate(players):
            if i >= 70 and float(p["draftSelPct"]) < 50:
                continue
            rows.append({"season": y, "mfl_id": int(p["id"]), "adp": float(p["averagePick"]),
                         "draft_sel_pct": int(float(p["draftSelPct"]))})
    d = pd.DataFrame(rows).sort_values(["season", "adp"])
    d.to_csv(ROOT / "data" / "mfl_rookie_adp.csv", index=False)
    return d


def stats(extra: bool = False) -> pd.DataFrame:
    """One row per player-season (regular season), QB/RB/WR/TE, with the raw counting stats. extra: also how much each player
    was used and how efficient he was (epa, points added to his team's expected score), for dsv/forecast.py."""
    keep = ["player_id", "player_display_name", "position", "season", "games", "passing_yards",
            "passing_tds", "passing_interceptions", "passing_2pt_conversions", "rushing_yards", "rushing_tds",
            "rushing_2pt_conversions", "receptions", "receiving_yards", "receiving_tds",
            "receiving_2pt_conversions", "sack_fumbles_lost", "rushing_fumbles_lost", "receiving_fumbles_lost"]
    if extra:
        keep += ["targets", "carries", "attempts", "target_share", "passing_epa", "rushing_epa", "receiving_epa"]
    frames = []
    for y in range(settings.FIRST_SEASON, LAST_STATS + 1):
        s = pd.read_csv(RAW / f"stats_player_reg_{y}.csv", low_memory=False)
        s = s[s["position"].isin(POS) & s["player_id"].notna()]
        frames.append(s[keep])
    s = pd.concat(frames, ignore_index=True).fillna(0)
    if extra:
        s["epa"] = s.pop("passing_epa") + s.pop("rushing_epa") + s.pop("receiving_epa")
    return s.rename(columns={"player_display_name": "name"})


def players() -> pd.DataFrame:
    p = pd.read_csv(RAW / "players.csv", low_memory=False)
    p = p[p["gsis_id"].notna()][["gsis_id", "display_name", "birth_date", "position"]]
    p["birth_date"] = pd.to_datetime(p["birth_date"], errors="coerce")
    return p.drop_duplicates("gsis_id")


def draft() -> pd.DataFrame:
    """Every QB/RB/WR/TE drafted into the NFL, 2010 on, with age on 1 September of the rookie season."""
    d = pd.read_csv(RAW / "draft_picks.csv", low_memory=False)
    d = d[(d["season"] >= settings.FIRST_SEASON) & d["position"].isin(POS)]
    d = d[["season", "round", "pick", "team", "gsis_id", "pfr_player_name", "position", "college"]]
    d = d.rename(columns={"season": "draft_year", "pick": "nfl_pick", "round": "nfl_round",
                          "pfr_player_name": "name"})
    p = players().set_index("gsis_id")["birth_date"]
    bd = d["gsis_id"].map(p)
    sep1 = pd.to_datetime(d["draft_year"].astype(str) + "-09-01")
    d["rookie_age"] = ((sep1 - bd).dt.days / 365.25).round(2)
    return d.reset_index(drop=True)


def mfl_adp() -> pd.DataFrame:
    """Real rookie-draft ADP (2020-2025), linked to NFL IDs, QB/RB/WR/TE only."""
    a = pd.read_csv(ROOT / "data" / "mfl_rookie_adp.csv")
    ids = pd.read_csv(RAW / "db_playerids.csv", low_memory=False)[["mfl_id", "gsis_id", "position"]]
    ids = ids.dropna(subset=["mfl_id"]).astype({"mfl_id": int}).drop_duplicates("mfl_id")
    a = a.merge(ids, on="mfl_id", how="left")
    return a[a["position"].isin(POS)].reset_index(drop=True)


def dp_pick_values() -> pd.DataFrame:
    """DynastyProcess's current trade value for each 2026 rookie pick, 1QB and superflex, 12 teams
    (the 'standard chart' to compare against). Copied from their values.csv; the date is in the name."""
    f = sorted((ROOT / "data").glob("dp_pick_values_*.csv"))[-1]
    return pd.read_csv(f)[["pick", "value_1qb", "value_2qb"]]


def age_on(birth: pd.Series, season: pd.Series) -> pd.Series:
    sep1 = pd.to_datetime(season.astype(int).astype(str) + "-09-01")
    return ((sep1 - birth).dt.days / 365.25).astype(float)


def nan_to_none(x):
    if isinstance(x, float) and np.isnan(x):
        return None
    return x


def ktc_pick_values() -> pd.DataFrame:
    """KeepTradeCut's superflex, TE-premium value for 2027 rookie picks by round and early / mid / late
    (the market price). Copied by hand from keeptradecut.com on the date in the file name."""
    return pd.read_csv(ROOT / "data" / "ktc_pick_values_2026-11-30.csv")
