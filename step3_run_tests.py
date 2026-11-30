"""Step 3: the automatic checks (scoring matches the rules, the test classes are never used to build the
values, lineups fill the right way).

In PyCharm: open this file and click the green ▶ arrow below.
"""
from _venv import run

if __name__ == "__main__":
    run("-m", "pytest", "-q", "tests")
