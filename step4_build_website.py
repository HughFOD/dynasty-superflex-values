"""Step 4: writes the project page, docs/index.html, from the results in output/. Open it in a browser
to check it. GitHub Pages serves docs/.

In PyCharm: open this file and click the green ▶ arrow below.
"""
from _venv import run

if __name__ == "__main__":
    run("-c", "from dsv import website; print(website.build())")
    print("\n✅ Page written. Open docs/index.html in a browser.")
