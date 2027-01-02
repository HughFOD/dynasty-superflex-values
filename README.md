# Dynasty superflex values

**Website: https://hughod.com/dynasty-superflex-values/** (switch between 10, 12 and 14 teams)

**Result:** in a 10-team superflex league (full PPR, tight ends 1.5 a catch, 6-point passing TDs), rookie picks lose value much more slowly than standard dynasty charts say. Measured on what the players taken actually scored, 2.01 is worth 36 and 3.01 is worth 19, with 1.01 at 100. A standard superflex chart has them at 13.5 and 2.6. I chose everything on the 2010-2019 draft classes and then tested it on 2020-2023, which the model never saw. These values were off by 16 points per pick (points above replacement over three seasons), against 31 for the standard chart's shape. KeepTradeCut's pick prices, read fairly, did a little better: 14. They got the gap between the first and second round about right (2.2 times, against a real 2.5, where the standard chart says 6.7). What didn't work: the test values were too low on early firsts. The 2020-2023 first round did 43% better than expected, so the published values now include those drafts. Quarterbacks are 28% of all the value in this format, against 9% in a normal 1QB, 4-point league. Most of that comes from the second QB slot, not the 6-point TDs.

![Rookie pick values, 10 teams, with the likely range](docs/img/pick_values_10_teams.png)

*Trade value by pick with 1.01 = 100, from what the players taken at each pick went on to score. The band is the middle 80% when the 14 draft classes are drawn again at random.*

The project answers three questions for one league format:

1. What is each rookie pick (1.01 to 4.10, 4.12 or 4.14) worth? That means expected points over a player's first seasons, and how often each pick and position hits.
2. When does each position peak and decline, and when should you sell? This feeds into the pick values.
3. How much more is a quarterback worth with two QB slots and 6-point passing TDs, and why does that make these values differ from standard charts?

## Trade calculator

The page opens with a trade calculator. Put players and rookie picks on each side and it shows which side gets more, on a 0-10,000 scale. When a trade is uneven it lists players and picks that would even it.

- **The first 150 players** start from an AI review of role, efficiency, age, health, trade market and this scoring (23 December 2026, [`data/review/`](data/review)). It's a judgment, so it can't be tested on past seasons. Our own forecast ([`dsv/forecast.py`](dsv/forecast.py)) counts for a quarter of their order. Each place on the list has a price from the price scale below.
- **Everyone below that** starts from an order that is half our own forecast and half FantasyPros's list from the time of the review. A player who joins FantasyPros's list later starts at its price. The forecast is made when `run.py` runs: age on 1 September, position, draft pick, and the last three seasons' games, usage and efficiency, compared with what similar players since 2012 went on to score. FantasyPros's list also decides who is included. Players without a team are priced by hand, with the reasons, in [`data/review/set_by_hand.csv`](data/review/set_by_hand.csv).
- **News** moves everyone's price from there ([`dsv/news.py`](dsv/news.py)), and anyone can climb or fall past anyone. It compares what nflverse's open data said about a player on the day of the review with what it says today: depth chart, roster status, injury report, playing time, points, team and rivals for the job. How much a change is worth is learned from how FantasyPros's past lists moved after similar changes since 2021. Its current list isn't used, except for a player nflverse doesn't have. News that only articles have goes in [`data/review/articles.csv`](data/review/articles.csv) by hand, with a link and an end date. Until this version, prices moved with FantasyPros's. [How it tested](#moving-prices-with-the-news).
- **Picks** have our own prices since 26 December 2026: what the rookies taken at each pick in the 2010-2023 drafts brought over their first six seasons, on the same scale as the players ([`dsv/picks.py`](dsv/picks.py), `ahead`). Seasons not played yet are projected. The 15th rookie costs the same in any league size, like a player. A pick a year later is worth 85% of the points, the same rate as for players' later seasons, so about 8% less in price. They assume a normal class. The pick values below come from the same drafts but count a whole career, so they differ a little. [How they tested](#pick-prices-against-players).
- **Packages:** a side counts as the square root of the sum of squared values, so several average players don't add up to a star. A price is the square root of the points it stands for, so this is the same as adding up points.
- **Price scale** ([`dsv/scale.py`](dsv/scale.py)): our own since 26 December 2026. After each season from 2011 to 2019, every player is ranked by what similar players had gone on to score, never using that season itself. What the player at each place really scored over his next six seasons is averaged, a smooth curve goes through it, and the first place is set to 10,000. Before that date the scale was the price KeepTradeCut's list had at each place. It's kept only to read old saved prices and to judge `output/calls.json` on the scale it was written in.

**Your own league:** type a Sleeper username or league ID and the calculator lists each team's players and picks (players only for a redraft league). The visitor's browser reads it straight from Sleeper's public API ([`dsv/myleague.py`](dsv/myleague.py)); nothing is stored except the league's ID, on that device.

**Ranking your leagues:** a username with more than one league gets a list with the league where their team places best first. Dynasty and keeper leagues go by the value of each team's players and picks. Redraft leagues go by the points a game each team's best lineup has scored this season, because next year doesn't count there. In four real redraft leagues on 31 December 2026 that order agreed with the points teams had actually scored better than dynasty prices did (rank correlation 0.76 on average, against 0.59). That's a small check, and both sides use the same season. Kickers, defenses and players on injured reserve are left out, and one-quarterback dynasty leagues are marked as a rough place.

**Disagreements:** the page lists 16 players it ranks very differently from KeepTradeCut, by place because the two price scales differ, cited from a 30 November 2026 copy. KeepTradeCut forbids scraping and reusing its full list, so only those are stored. Separately, on 25 December 2026 the 29 biggest differences from FantasyPros were written to `output/calls.json`, which isn't edited, and each new FantasyPros list counts how many have moved toward this page or away from it.

A trade is saved in the page link, with players by Sleeper ID. The code is in [`dsv/trade.py`](dsv/trade.py) and [`dsv/prices.py`](dsv/prices.py).

## Daily refresh

`python refresh.py` downloads today's FantasyPros ranks, depth charts, rosters, NFL teams, injuries and points a game, and rebuilds the page in about a minute, after about 150 MB of downloads. It runs when started by hand, here or [on GitHub](.github/workflows/refresh.yml). Teams and injuries can change daily; the FantasyPros list changes on Fridays. If a download or a test fails, the last version stays up.

## Scoring switches

The page has switches for league size (10, 12, 14), points per catch (none, half, full) and the extra a tight end gets per catch (none, +0.5, +1). The whole analysis is run for all nine scoring combinations (`output/formats/`). The default one is built into the page; the others are in `docs/data/` and load when picked. How wide "similar" is when rebuilding the old drafts is tuned on the default scoring only and then kept, so differences between formats come from the scoring.

Player values in the calculator are ranked for the default scoring. For another format ([`dsv/formats.py`](dsv/formats.py)) each player gains or loses points for his own catches over the last two seasons, minus what a free player at his position gains or loses. The lower he is on the list, the more he's moved by his position's average instead. Then the list is sorted again and each place keeps its price. Picks move by what the format does to the rookies taken there.

I checked this on 2019-2024, predicting how much each format change was worth the season after (typical miss in points, root mean square, 1,620 player-seasons):

| Change from full PPR, +0.5 for tight ends | Ignore it | Position average only | This method |
|---|---|---|---|
| No PPR, no premium | 17.3 | 13.9 | 13.5 |
| Half PPR, no premium | 10.4 | 8.5 | 8.4 |
| Full PPR, no premium | 5.3 | 4.4 | 4.4 |
| Full PPR, +1 | 8.6 | 7.1 | 6.9 |

**What didn't work so well:** a player's own catches add little on top of his position. On the plain average miss, ignoring the change does as well or better (7.1 against 7.4 for no PPR), because most players on the list are fringe ones whose true change is zero. The size of the moves hasn't been checked against real trades in those formats.

## League settings

Everything is in [`settings.py`](settings.py): scoring, lineup, league sizes, how many seasons count and how much later seasons are discounted. Change it and re-run.

- Full PPR, tight ends 1.5 per catch, 6-point passing TDs, 4 per 25 passing yards, -2 per interception and fumble lost
- Lineup: QB, 2 RB, 3 WR, TE, 2 flex (RB/WR/TE), 1 superflex (QB/RB/WR/TE)
- 10 teams by default; 12 and 14 are also run, and the website switches between them
- 4 rookie rounds

## The data

All free:

- **[nflverse](https://github.com/nflverse/nflverse-data):** every NFL draft pick, birthdates, and regular-season stats for every player from 2010 to 2025 (2026 is in progress and isn't scored). That's 9,120 QB/RB/WR/TE seasons and 1,351 drafted QB/RB/WR/TE. 16% of drafted players never recorded a stat; they count as zero, not as missing.
- **[MyFantasyLeague](https://api.myfantasyleague.com/2024/export?TYPE=adp&IS_KEEPER=R&JSON=1):** rookie-only draft ADP, 2020-2025, about 3,400-3,900 real drafts a year ([`data/mfl_rookie_adp.csv`](data/mfl_rookie_adp.csv)). Before 2020 MFL has 25 or fewer rookie drafts a year, too few to use. It doesn't split superflex from 1QB leagues, so it's a mix of both.
- **[DynastyProcess](https://github.com/dynastyprocess/data):** an ID table linking MFL players to NFL IDs, and their current trade value for every 2026 rookie pick, 1QB and superflex ([`data/dp_pick_values_2026-11-27.csv`](data/dp_pick_values_2026-11-27.csv)). This is the "standard chart".

- **KeepTradeCut:** superflex, tight end premium prices for 2027 picks, copied by hand on 30 November 2026 ([`data/ktc_pick_values_2026-11-30.csv`](data/ktc_pick_values_2026-11-30.csv)). Used as a comparison in the test.

I looked at FantasyFootballCalculator's rookie ADP (about 14 drafts a year, 1QB only). It isn't used.

## How it works

**Scoring and replacement.** Every season is scored with the settings above. For each season, every team's lineup is filled with the best players: the fixed slots first, then flex, then superflex. The best player left over at each position is the replacement, someone you could pick up for free (the average of the next three, so one fluky bench season doesn't set the bar). A player's value in a season is his points above that, and a bench season counts as zero, not negative.

**A player's value.** For each drafted player: points above replacement in seasons 1 to 5 as played, then seasons 6 to 10 projected from his level in seasons 4-5, his age and the age curve for his position. Each later season counts 85% of the one before.

**Rebuilding the rookie drafts.** There's no usable rookie ADP before 2020, so each 2010-2019 class is ranked by what earlier players with the same position, a similar NFL draft pick and a similar age went on to be worth in this league. That's a weighted average over past players, learned from the other nine classes and never the class itself. Because value is measured in this league's format, quarterbacks rank high: about a third of the first round. How wide "similar" is was chosen on 2010-2019 only, as the setting whose boards would have drafted the most value.

**Pick values.** Pick 1.01 is the first player off each class's board, and so on. The published chart uses every class with three seasons played (2010-2023, `settings.CHART_CLASSES`): 2010-2019 in the rebuilt board order, 2020 on in real rookie-draft order (MFL ADP). A new class joins each year once it has three seasons in; seasons it hasn't played yet, up to the fifth, are projected the same way as seasons 6 to 10. Cutting the 2010-2021 classes off after three seasons and projecting the rest came out within 1 to 3% of the real first-round value (correlation about 0.9 player by player; later rounds came out up to 24% low). Adding 2022 and 2023 raised the 1.01 by 10 to 18% and made the chart a little better at predicting 2024 and 2025 rookie seasons, which it has never seen (player error down 1 to 2%). The honest test below still uses a chart built on 2010-2019 only. A walk-forward backtest ([`backtest/pick_value_backtest.md`](backtest/pick_value_backtest.md)) found the shape barely changed when 2020 and 2021 were added. The average at each pick is noisy with 14 classes, so a smooth falling curve (value = a·e^(−(pick/s)^k)) is fitted through the averages. It's the same kind of curve as the price scale. The page shows the value (1.01 = 100), average fantasy points per season in years 1-3, the chance of at least one starter-level season in years 1-3, and which positions usually go there.

**Age curves.** For players who were fantasy-relevant in at least one of two straight seasons, I compare points per game with the same player the year before. Separately I count how many relevant players at each age weren't relevant the next season. Leaving those out would make old players look better than they are. The two combine into "what a relevant player at this age keeps next season". Sell-by is the first age where holding two more seasons is expected to cost more than a fifth of his scoring.

**Players already in the league.** For a current player, value = what similar players went on to score over their next six seasons (points above replacement, 85% per year out). Similar means same position, close in age, close in scoring level (points per game above a free pickup, this season plus half of last, shrunk toward zero for short samples) and a similar NFL draft slot. Comparing on scoring level is what lets an elite receiver age differently from an average one. Retirements and injuries are in the history as zeros, so there's no extra age penalty. Recent seasons count a bit more (each season back counts 85%), because the game has been getting younger. Seasons are put on a 17-game footing.

**The QB bump.** The same replacement-level sum is run in four leagues, changing one thing at a time: normal (1 QB, 4-point TDs), 1 QB with 6-point TDs, superflex with 4-point TDs, and this league. It covers 2015-2025 seasons.

## Results (10 teams; the website has 12 and 14)

**Pick values.** 1.01 averages 215 fantasy points a season over its first three years, and 86% of those players had at least one starter-level season. 2.01 averages 132 points (56%) and 4.01 65 points (24%). On trade value, 1.10 = 39, 2.01 = 36, 3.01 = 19 and 4.01 = 11, so two 2.01s are worth about a 1.03. The standard chart has 1.10 at 16 and 2.01 at 13.5.

**Age curves.**

| | Best years | Drops 5%+ a year from | Sell by |
|---|---|---|---|
| QB | 23-28 | 34 | 36 |
| RB | 23-25 | 25 | 26 |
| WR | 24-26 | 26 | 27 |
| TE | 25-27 | 28 | 29 |

Quarterbacks lose a few percent a year from their late twenties but hold most of their value into their thirties. Fitted only on seasons up to 2019, the sell-by ages come out at 36, 25, 28 and 27: almost the same. For first and second-round picks, the projected seasons 6-10 are 12% of a running back's value, 12% of a quarterback's, 19% of a receiver's and 28% of a tight end's.

**Players already in the league.** For a current player, value = what similar players went on to score over their next six seasons (points above replacement, 85% per year out). Similar means same position, close in age, close in scoring level (points per game above a free pickup, this season plus half of last, shrunk toward zero for short samples) and a similar NFL draft slot. Comparing on scoring level is what lets an elite receiver age differently from an average one. Retirements and injuries are in the history as zeros, so there's no extra age penalty. Recent seasons count a bit more (each season back counts 85%), because the game has been getting younger. Seasons are put on a 17-game footing.

**The QB bump.**

| League (10 teams) | QBs started | Free QB, points a season | QB1 / QB6 / QB12 over a free QB, points a week | QB share of all value |
|---|---|---|---|---|
| 1 QB, 4-pt TDs | 10 | 271 | 7.4 / 2.2 / 0.1 | 9% |
| 1 QB, 6-pt TDs | 10 | 322 | 8.9 / 2.8 / 0.2 | 11% |
| Superflex, 4-pt TDs | 20 | 197 | 11.6 / 6.5 / 4.3 | 24% |
| **This league** | 20 | 233 | 14.0 / 8.0 / 5.2 | **28%** |

In a normal league the 12th quarterback is barely better than the free one. Here he's worth 5 points a week, about the same as the 11th-best receiver. The second QB slot does most of the work. Six-point TDs on their own barely move it, because they lift the free quarterback almost as much as the starters.

## The honest test

Everything above (age curves used in the values, how wide "similar" is, the smoothing) was chosen on the 2010-2019 classes. The check is on the 2020-2023 classes over their first three seasons (through 2025), with each pick going to the player real rookie drafts took there (MFL ADP). The standard chart is scaled to the same total, so only its shape is compared.

| 10 teams | This project | Standard chart (SF) | Standard chart (1QB) |
|---|---|---|---|
| Average miss per pick, points above replacement over 3 seasons | **16.3** | 31.3 | 30.0 |
| First round vs second round (real: 2.5×) | 2.2× | 6.7× | 6.3× |

At 12 and 14 teams: 18.7 against 41.8, and 19.2 against 50.3. The real results are averaged over the five picks around each one, so no chart's own curve is favoured.

**What didn't work, or didn't help:**

- **Early firsts came out too low in the test.** The 2020-2023 first round returned 154 points above replacement per pick over three years. These values expected 107. Two reasons I can see. Rookie receivers now produce sooner: 2020-2023 first-round receivers did nearly twice as well as 2010-2019 ones, and 85% of 2020-2023 first-rounders had a starter-level season, against 65% before. Real drafters also pick better than my rebuilt boards. An early read on the 2024 and 2025 classes points the same way (57 points above replacement as rookies for first-rounders, against 24 before).
- **The rebuilt draft order is the weakest part.** Against real 2020-2025 drafts it puts players in the same round only about half the time. Players taken by real drafts scored 64 points above replacement per pick over three seasons, against 60 for the model's own board. Drafters know things the NFL pick doesn't: landing spot, college production, the depth chart.
- **Adding position and age to the pick didn't help for single players.** The pick slot alone ranked 2020-2023 outcomes better (rank agreement 0.50) than a guess from position, NFL pick and age (0.43).
- **Rookie age barely matters.** Tuned on 2010-2019, age only helped rank players at 10 teams, and only slightly.

### Current players

Fitted on seasons up to 2015 and checked on 2016-2019 against the next six seasons: rank agreement 0.64 against 0.56 for current scoring alone (0.57 against 0.45 among weekly starters). Misses: the top three at each position did 25% better than expected and fringe players 27% worse; players 29 and over fell 21% short. QBs 33 and over came in at 106% of expected (26 seasons), so there's no extra cut for old QBs.

### The price scale

The final check ([`backtest/final_check.py`](backtest/final_check.py)) was written down and committed before it was run, on seasons never used to choose anything: players ranked after 2023, 2024 and 2025, over the seasons since (2026 has about 15 games in). The scale was built from results up to 2023. Average miss in points per place, all on the same total:

| Scale | Top 24 players | Top 150 |
|---|---|---|
| **This project** | 38 | 27 |
| KeepTradeCut, squared (how the calculator used it before) | 51 | 29 |
| DynastyProcess | 54 | 32 |

It won in each of the three. Those are few, though, and the other two are today's prices.

**A mistake, fixed on 31 December 2026.** The first version left out only the season being ranked, not the same player's other seasons, whose futures overlap with it. So the ranking knew part of the answer, and the first few places came out too far ahead: the 24th place cost 6,915 instead of 7,894. Two of ten AI reviewers found it independently. Now a player is never compared with himself (`predict` in `dsv/players.py`). The check above was run again after the fix, so it's no longer a one-time look at untouched seasons.

Earlier checks were mixed. Checked on 2019-2022 only, DynastyProcess did as well or better (33 to 33 and 17 to 21). Leaving each of the 12 seasons from 2011 to 2022 out in turn, this scale beat it for the top 24 (47 to 57), and KeepTradeCut's was about as close (49). A simpler curve and an average of the two curves were no better.

### The pick curve

The old curve had a minimum that kept late picks too high. The new one falls all the way, like the price scale. It was chosen because it fitted the 2010-2019 drafts better when each was left out in turn. In the final check on the 2024 and 2025 drafts it missed by 22.2 and 13.7 points a pick, against 23.0 and 14.5 for the old curve and 20.4 and 13.1 for KeepTradeCut. So it improved, but didn't meet the mark of matching KeepTradeCut. Using the few real rookie drafts MyFantasyLeague has from before 2020 didn't help.

### Pick prices against players

[`backtest/pick_prices.py`](backtest/pick_prices.py) compares the calculator's pick prices with the FantasyPros-based ones it used until 26 December 2026 and with KeepTradeCut's. Each draft is left out in turn. Points are above a free player, over a rookie's first three seasons.

| | This project | FantasyPros | KeepTradeCut | What really happened |
|---|---|---|---|---|
| Picks next to each other: average miss, 14 drafts | 23.9 | 27.9 | 23.9 | |
| Picks next to players: average miss, 12 drafts | 26.1 | 25.9 | 26.7 | |
| Round 1, points per pick | 105 | 105 | 128 | 106 |
| Round 2 | 45 | 26 | 45 | 52 |
| Round 3 | 25 | 10 | 15 | 24 |
| Round 4 | 15 | 6 | 7 | 12 |

By round, the FantasyPros prices undersold round 2 by 26 points a pick (give or take 7) and round 3 by 14 (give or take 5). Ours come out close in every round, but that's partly built in, because they're the average of the other drafts. Pick by pick the three miss by about the same, and next to each other we only tie KeepTradeCut. These drafts also helped choose the curve, and the 2024 and 2025 drafts were already used for the check above, so there's no untouched draft left to test on. The next one is 2027.

### Against the market

KeepTradeCut's pick prices, scored on the same 2020-2023 classes and scaled to the same total, were off by 14 points per pick, against 16 for this project and 31 for DynastyProcess. At 12 teams it was 18 against 19, and at 14 teams 20 against 19. That reads them the way this calculator reads its own prices, where 5,000 stands for a quarter of the points of 10,000, because KeepTradeCut's prices aren't meant to be added up. At face value they miss by 25, and earlier versions of this page used that number and called them too flat. That wasn't fair. These are today's prices judged on older classes, so they may already know how those drafts turned out, and KeepTradeCut only prices picks as early, mid or late. Judged player by player on average miss, the DynastyProcess chart does slightly better than this project, because most late picks score nothing ([backtest](backtest/pick_value_backtest.md)).

Counting recent drafts more was tried too (`RECENCY` in `settings.py`). It made the player-by-player test slightly worse, so every draft counts the same.

### Our own player order

[`backtest/player_order.py`](backtest/player_order.py) compares our forecast with FantasyPros's superflex list from each January from 2020 to 2026, on what players have done since. Points are above a free player. The forecast only learns from seasons finished by each date.

The 210 players a year that FantasyPros had below 150th, in points per player:

| | FantasyPros | Half and half (used) | Ours alone |
|---|---:|---:|---:|
| First 50 | 12.9 | 14.1 | 13.2 |
| Next 70 | 5.1 | 5.5 | 6.1 |
| All 120 | 8.4 | 9.1 | 9.0 |
| Fit of the whole order (1 is perfect) | 0.26 | 0.3 | 0.3 |

All 120, for each January:

| January | FantasyPros | Half and half | Ours alone |
|---|---:|---:|---:|
| 2020 | 6.2 | 6.1 | 6.1 |
| 2021 | 5.2 | 8.8 | 9.0 |
| 2022 | 7.6 | 7.3 | 6.9 |
| 2023 | 16.0 | 17.4 | 16.8 |
| 2024 | 11.4 | 11.9 | 12.0 |
| 2025 | 7.4 | 7.4 | 7.5 |
| 2026 | 4.8 | 4.8 | 4.8 |

Half and half is 0.7 better, give or take 0.5. That isn't a clear gain: most of it is 2021, and the last two years are level. The seasons overlap, so the real uncertainty is larger. In the first 150 our forecast alone is worse: prices miss by 118 points a player, against 112 for FantasyPros's order. Counting ours for a quarter gives 111, an improvement of 0.9, give or take 0.4. The page mixes that quarter with the AI review, which can't be tested on past seasons.

All seven Januaries have helped make choices, so none is a fresh test. The half-and-half order was tried after five AI reviewers, on 1 January 2027, voted 3 to 2 against using our forecast alone below 150th. They also found that ages were taken on a different day than in the test, and that a birthday could cut a price by a quarter. Ages are now from 1 September and the effect of age is gradual.

A second vote, on 2 January 2027, was 3 to 2 for publishing, one short of the four needed. Both who voted no had found that a player outside the first 150 could never climb into it. That's fixed, with tests. Their other complaints were checked on the same past seasons:

| Group in FantasyPros's first 150 | Players | FantasyPros's order implied | This mix implied | They brought |
|---|---:|---:|---:|---:|
| Played 8 games or fewer, and we lowered them | 81 | 100 | 87 | 76 |
| 29 or older (quarterbacks 33), and we raised them | 77 | 92 | 106 | 117 |
| Running backs 28 or older, and we raised them | 12 | 69 | 76 | 124 |

So lower prices after a missed season and higher ones for some older players both stay. The running backs are too few to settle it, and several are the same player in different years. Below 150th, giving our forecast a smaller share for running backs or tight ends made no clear difference, so the shares are the same for every position.

The lowest prices fell, because each of about 360 players now has his own place. Before, 86 of them were squeezed in between the others. The last place costs about 610, and it used to be about 1,130. Tyreek Hill, Tua Tagovailoa and Jauan Jennings, who are priced by hand, keep the places they had, so their prices fell too.

A third vote, on 2 January 2027, was 5 to 0 for publishing. The reviewers asked for these to be known:

- Most of the gain below 150th comes from one player, Jordan Love in 2021.
- Backup tight ends such as Nate Boerkircher and Greg Dulcich are probably priced too high.
- When many rookies join FantasyPros's list after the NFL draft, everyone below them slides, so the starting order should be redone then.
- This version should be scored on 2027 as its first fresh test.

The same script replays trades of a star for one to six lesser players at the same total price. With lineups set by last season's points, the side that got four or more players did worse. With the best possible lineups it didn't. That's too unclear to add a charge for roster spots.

### Moving prices with the news

[`backtest/news.py`](backtest/news.py) starts from FantasyPros's order on one list, with a quarter of ours, and moves it to a later list three ways. Then it checks what players went on to score. The numbers are how many points a player the prices of the first 150 missed by, so smaller is better.

Since 2021:

| Time between lists | No moves | FantasyPros's moves | Our moves | Ours minus FantasyPros's |
|---|---:|---:|---:|---:|
| One week | 99.4 | 99.4 | 99.0 | -0.4 ± 0.1 |
| One month | 97.2 | 96.3 | 96.3 | +0.0 ± 0.8 |
| January to the next season | 111.4 | 110.3 | 109.1 | -1.2 ± 0.8 |

2023 to 2026, when ours learned only from earlier years:

| Time between lists | No moves | FantasyPros's moves | Our moves | Ours minus FantasyPros's |
|---|---:|---:|---:|---:|
| One week | 83.9 | 84.0 | 83.5 | -0.5 ± 0.2 |
| One month | 81.6 | 81.3 | 80.4 | -0.8 ± 0.4 |
| January to the next season | 94.9 | 94.5 | 94.3 | -0.2 ± 0.7 |

So ours are as good, not clearly better. All these years helped make choices, and they overlap, so the real uncertainty is larger than shown. What to know:

- For rookies before week 1, FantasyPros's order is better: its first 24 brought 87.1 points each, ours 78.0. During the season it's 87.6 against 83.2. So new players still start at FantasyPros's price.
- At first, low-priced players jumped far too much, because the learning only saw the ones who had climbed. It now sees everyone in the first 400.
- It can't tell a real starter from one filling in for a hurt player. Telling it about the hurt teammate didn't help.
- February to August can't be tested in between, because there are no old depth charts for those months.
- The examples are FantasyPros's past moves, so it may share FantasyPros's habits.

## Run it yourself

Needs Python 3.10+. In PyCharm, open each step file and click the green ▶ next to `if __name__ == "__main__":`.

1. `step1_setup.py`: creates `.venv` and installs numpy, pandas, scikit-learn and pytest
2. `step2_run_analysis.py`: downloads the data (about 20 MB the first time) and writes `output/`
3. `step3_run_tests.py`: the automatic checks, such as scoring following the rules and the test classes never feeding into the values
4. `step4_build_website.py`: writes `docs/index.html`

Or from a terminal: `python run.py`, `python -m pytest -q tests`, `python -c "from dsv import website; website.build()"`.

To refresh the rookie ADP from MyFantasyLeague: `python -c "from dsv import data; data.fetch_mfl_adp()"`.

## Files

- `settings.py`: league settings
- `dsv/data.py`: downloads and loads everything
- `dsv/forecast.py`: our own forecast for each player, and how it's used in the order
- `dsv/league.py`: scoring, lineups, replacement level
- `dsv/ages.py`: age curves and sell-by ages
- `dsv/qb.py`: the superflex QB bump
- `dsv/picks.py`: player values, the rebuilt rookie drafts, pick values
- `dsv/players.py`: values for players already in the league, by age and scoring level
- `dsv/evaluate.py`: the honest test
- `dsv/scale.py`: the price scale and its test
- `dsv/prices.py`: the calculator's prices and the daily refresh
- `dsv/trade.py`, `dsv/myleague.py`, `dsv/gaps.py`: the calculator, loading a Sleeper league, and the disagreements
- `dsv/website.py`: the project page and the testing page
- `output/summary.json`: every number above; `output/page_data.json`: what the page draws

This is an unofficial project, not associated with the NFL, MyFantasyLeague, DynastyProcess or nflverse.
