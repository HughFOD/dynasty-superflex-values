"""The daily refresh: today's expert ranks, NFL teams, injuries and points a game, then the page. Takes under a minute.
GitHub can run it too, when started by hand (.github/workflows/refresh.yml). If a download fails it stops before changing anything.

    python refresh.py
"""
from dsv import prices, website

if __name__ == "__main__":
    prices.download()
    out = prices.refresh()
    website.build()
    print(f"{len(out['players'])} players. Expert list from {out['listed']}, teams and injuries from {out['checked']}.")
