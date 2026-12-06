"""League settings. Everything the analysis scores or counts comes from here, so change it here.

The page has a 10 / 12 / 14 team switch; the analysis is run for every size in TEAM_SIZES.
"""

# Your league
TEAM_SIZES = [10, 12, 14]
DEFAULT_TEAMS = 10
ROOKIE_ROUNDS = 4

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

# How a rookie pick is valued
SEASONS_TESTED = 3     # seasons 1-3: what the honest test checks
SEASONS_VALUED = 5     # seasons 1-5 for the pick values themselves (observed for the older classes)
LONG_RUN_TO = 10       # seasons 6-10 projected from the age curves
RECENCY = 0.85         # each draft class back from the newest counts 0.85x as much (rookies now score sooner)
DISCOUNT = 0.85        # a season n years out counts 0.85^n as much (later seasons are less certain)

# Honest test: everything is chosen on the older classes; the newer ones are only used to check.
TRAIN_CLASSES = list(range(2010, 2020))   # 2010-2019
TEST_CLASSES = list(range(2020, 2024))    # 2020-2023: three full seasons each by 2025
EARLY_CLASSES = [2024, 2025]              # too new for a full test; shown as an early read
FIRST_SEASON, LAST_FULL_SEASON = 2010, 2025

# Player values (players already in the NFL): what similar players went on to score over the next
# PLAYER_HORIZON seasons. Fitted on seasons up to PLAYER_TRAIN_TO, tested on PLAYER_TEST.
PLAYER_HORIZON = 6
PLAYER_TRAIN_TO = 2015
PLAYER_TEST = list(range(2016, 2020))     # their next six seasons run to 2025 at the latest
