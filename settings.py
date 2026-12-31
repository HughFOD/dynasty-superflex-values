"""League settings. Everything the analysis scores or counts comes from here, so change it here.

The page has a 10 / 12 / 14 team switch; the analysis is run for every size in TEAM_SIZES.
"""

# Your league
TEAM_SIZES = [10, 12, 14]
DEFAULT_TEAMS = 10
ROOKIE_ROUNDS = 4
PICK_YEARS = (2027, 2028, 2029)   # the rookie drafts the calculator prices: the first by slot, the others early, mid or late

# Starting lineup. FLEX takes RB/WR/TE, SUPERFLEX takes QB/RB/WR/TE.
LINEUP = {"QB": 1, "RB": 2, "WR": 3, "TE": 1, "FLEX": 2, "SUPERFLEX": 1}
FLEX = ["RB", "WR", "TE"]
SUPERFLEX = ["QB", "RB", "WR", "TE"]

# Scoring (points per unit)
SCORING = {
    "pass_yd": 0.04,       # 1 point per 25 yards
    "pass_td": 6,
    "int": -2,
    "rush_yd": 0.1,
    "rush_td": 6,
    "rec": 1.0,            # full PPR
    "rec_te": 1.5,         # TE premium: tight ends get 1.5 per catch instead
    "rec_yd": 0.1,
    "rec_td": 6,
    "two_pt": 2,
    "fumble_lost": -2,
}

# The "normal" league the superflex bump is compared against: 1 QB, 4-point passing TDs, no TE premium,
# same everything else.
STANDARD_LINEUP = {"QB": 1, "RB": 2, "WR": 3, "TE": 1, "FLEX": 2, "SUPERFLEX": 0}
STANDARD_SCORING = {**SCORING, "pass_td": 4, "rec_te": 1.0}

# The page also has switches for points per catch and the extra points tight ends get per catch. The whole
# analysis is run for every combination; SCORING above is the default one.
PPR_OPTIONS = [0.0, 0.5, 1.0]
TE_BONUS_OPTIONS = [0.0, 0.5, 1.0]
DEFAULT_FORMAT = (SCORING["rec"], SCORING["rec_te"] - SCORING["rec"])


def format_key(ppr: float, te_bonus: float) -> str:
    """Name of a scoring format, used in file names and page links: ppr1-tep0.5"""
    return f"ppr{ppr:g}-tep{te_bonus:g}"


def use_format(ppr: float, te_bonus: float):
    """Switch every later calculation to this scoring. The "normal" league keeps the same points per catch
    and has no tight end premium."""
    SCORING.update(rec=ppr, rec_te=ppr + te_bonus)
    STANDARD_SCORING.update(rec=ppr, rec_te=ppr)


# How a rookie pick is valued
SEASONS_TESTED = 3     # seasons 1-3: what the honest test checks
SEASONS_VALUED = 5     # seasons 1-5 for the pick values themselves (observed for the older classes)
LONG_RUN_TO = 10       # seasons 6-10 projected from the age curves
RECENCY = 1.0          # 1.0 = every draft class counts the same. Below 1, older classes count less (tried: backtest/ found it didn't help)
DISCOUNT = 0.85        # a season n years out counts 0.85^n as much (later seasons are less certain). Next year's picks cost that much less too

# Honest test: everything is chosen on the older classes; the newer ones are only used to check.
TRAIN_CLASSES = list(range(2010, 2020))   # 2010-2019
TEST_CLASSES = list(range(2020, 2024))    # 2020-2023: three full seasons each by 2025
EARLY_CLASSES = [2024, 2025]              # too new for a full test; shown as an early read
# The published chart uses every class with SEASONS_VALUED full seasons played, not just the training
# classes: 2010-2019 in the model's board order, 2020 on in real rookie-draft order (MFL ADP). The honest
# test above still uses TRAIN_CLASSES only. A backtest (backtest/pick_value_backtest.md) found the shape
# holds when the newer classes are added; it adds a class each year as one reaches five seasons.
FIRST_SEASON, LAST_FULL_SEASON = 2010, 2025
CHART_CLASSES = list(range(2010, LAST_FULL_SEASON - SEASONS_TESTED + 2))   # 2010-2023
CAREER_CLASSES = list(range(2010, LAST_FULL_SEASON - SEASONS_VALUED + 2))  # 2010-2021: old enough for "best finish ever"
ADP_FROM = 2020                           # first class with usable rookie ADP

# Player values (players already in the NFL): what similar players went on to score over the next
# PLAYER_HORIZON seasons. Fitted on seasons up to PLAYER_TRAIN_TO, tested on PLAYER_TEST.
PLAYER_HORIZON = 6
PLAYER_TRAIN_TO = 2015
PLAYER_TEST = list(range(2016, 2020))     # their next six seasons run to 2025 at the latest
