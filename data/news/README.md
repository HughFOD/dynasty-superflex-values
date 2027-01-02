Used by `dsv/news.py` and tested by `backtest/news.py`.

- `states.csv.gz`: what was known about every player at five points of each season since 2012, and the points he went on to bring. Made by `python -m dsv.news` from [nflverse](https://github.com/nflverse/nflverse-data)'s open data: weekly stats, rosters, depth charts, injury reports and snap counts.
- `lists.csv.gz`: the same after every week since 2021, for the players on FantasyPros's superflex list that week, with their place in this page's scoring. Weeks without a fresh list are left out. Collected by [DynastyProcess](https://github.com/dynastyprocess/data), from the history of its `files/values-players.csv`.
