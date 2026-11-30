"""Step 2: download the data (first run ~20 MB), score every season with the league settings in
settings.py, then build the age curves, the superflex QB bump, the pick values for 10/12/14 teams and the
honest test. Results go to output/. Under a minute.

In PyCharm: open this file and click the green ▶ arrow next to `if __name__ == "__main__":`.
"""
from _venv import run

if __name__ == "__main__":
    run("run.py")
    print("\n✅ Done. Read output/summary.json, then run step4_build_website.py")
