# Pick value backtest

*21 Dec 2026. How well the rookie pick curve predicted what past picks actually produced, and what to tune.*

## Bottom line

- **The shape of the curve is close to as good as it gets.** On the 2020-2023 classes (each pick = the player real MFL rookie drafts took there), the curve's shape misses individual players by an RMSE of 97.8 points above replacement over 3 seasons (10 teams). A curve fitted to those same classes *after the fact* only gets to 95.2, and a flat "every pick is equal" chart is at 111.2. So the curve gets about 84% of the way from flat to the hindsight best. The DynastyProcess superflex chart scores 109.5, barely better than flat.
- **The first/second round ratio is right.** 2.5x predicted against 2.5x real at 10 teams (2.6 vs 2.7 at 12). The standard chart says 6.7x.
- **The level of round 1 is too low.** 2020-2023 first-rounders returned 154 points above replacement over 3 years against 108 predicted (-30%, about 2 standard errors, so probably real). Rounds 1 and 2 are both too low by a similar amount, so the trade index barely moves. This is an era effect, not better drafting: the model's own board would have got 148 from the same classes.
- **Rounds 3-4 look about twice too valuable next to round 1** (index 0.26 predicted against 0.13 real at 10 teams). But that's only 1 standard error, and in the 2015-2019 walk-forward round 3 came in about right. Treat this as a lean, not a finding.

## How it was tested

Walk-forward and realistic: the chart for draft year Y uses only classes that had 3 full seasons on draft day (Y-3 and earlier), with their boards built without seeing the class itself. Test years 2020-2023 use real MFL draft order. 2015-2019 are also run with the model's rebuilt board order as a second check. Errors are player by player, so every player taken in the first 4 rounds counts. "Shape" errors rescale the chart to each class's total first, since a trade chart is relative.

## Round by round, 2020-2023 real drafts (points above replacement, seasons 1-3)

| Teams | | R1 | R2 | R3 | R4 |
|---|---|---|---|---|---|
| 10 | Real | 154 | 61 | 20 | 19 |
| 10 | Predicted | 108 | 44 | 28 | 24 |
| 12 | Real | 176 | 65 | 26 | 23 |
| 12 | Predicted | 131 | 50 | 32 | 27 |
| 14 | Real | 195 | 77 | 36 | 8 |
| 14 | Predicted | 163 | 53 | 34 | 30 |

Standard error on each real number is about 20 for rounds 1-2 and 7-13 for rounds 3-4. With four classes, single picks are mostly noise.

Inside round 1 at 10 teams: picks 1-3 got 227 (predicted 155), picks 4-6 103 (107), picks 7-10 137 (74).

## What I tried, and what to change

1. **Curve form: keep it.** Power law, two exponentials and log-linear all land within 1-2 RMSE points of the current exponential-plus-floor, at every league size and both test periods. That's inside the noise. (`forms.csv`)
2. **Weighting recent classes: don't.** Half-lives of 2 to 6 years cut the round 1 shortfall by only 2-6 points and make player-level error slightly worse every time. (`recency.csv`)
3. **Board order vs real draft order for recent classes: no difference** (within 1 RMSE point).
4. **Refit the published chart on every class that has enough seasons. This is the one change worth making.** The site's chart still uses only 2010-2019, because that was the honest-test split. For the live chart, add 2020-2021 (5 seasons in, real draft order) now, and each new class as it matures. At 10 teams this moves 1.01 from 209 to 228 (absolute), 3.01 from 25 to 24 and 4.01 from 16 to 14. At 12 and 14 teams, late firsts and 2.01 rise about 3 points. The shape barely changes, which is itself a good sign. (`refit.csv`)
5. **Re-run this backtest each year.** If round 1 keeps beating the curve by 25%+ once 2024-2025 are in, that's the time to add a round-1 era bump. Four classes isn't enough to justify it yet.

## One honest caveat

Measured by *average absolute* miss per player, the DynastyProcess chart actually wins (56 vs 63 at 10 teams). That's because most rounds 3-4 picks score zero, and a chart that values them at almost nothing matches the median player. On squared error, which is what an expected-value trade chart should minimise, this model wins clearly at every size. The README's "15.7 vs 28.1" compares smoothed curves, not players, so it overstates the gap a little. It's worth saying both on the site.

The test only checks seasons 1-3. The published values also count seasons 4-10, which can't be checked on real-draft classes yet (2020-2021 have 5 seasons, too few to test on their own).

## Files

All in this folder. `prep.py` builds the data from the project code. `bt.py` has the walk-forward backtest. `run1.py`-`run4.py` make the curve-form, recency, baseline and refit tables. They live in the project folder (not this repo) and expect the code unpacked at /tmp/code.
