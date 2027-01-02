"""Builds the project page, docs/index.html, from output/page_data.json and output/summary.json.
GitHub Pages serves docs/. Every number on the page is computed by run.py; nothing here is typed in by
hand except the explanatory text."""
import hashlib
import json

import settings
from . import gaps, scale, trade
from .data import ROOT, nan_to_none

OUT = ROOT / "output"
DOCS = ROOT / "docs"
REPO = "https://github.com/HughFOD/dynasty-superflex-values"
SITE = "https://hughod.com/dynasty-superflex-values/"


def _ordinal(k):
    if not k or k == 1:
        return "best"
    return f"{k}{'th' if 10 <= k % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(k % 10, 'th')}-best"


PPR_NAME = {0.0: "None", 0.5: "Half", 1.0: "Full"}


def scoring_words(ppr: float, te_bonus: float) -> str:
    """How the text describes a scoring format."""
    base = {0.0: "no points for a catch", 0.5: "half a point a catch", 1.0: "one point a catch"}[ppr]
    return base + (f", plus {te_bonus:g} extra for tight ends" if te_bonus else ", with no tight end premium")


def page_facts(page: dict, summ: dict, fmt: tuple) -> dict:
    """The numbers the text quotes that depend on the scoring but not on league size."""
    ag, agt = page["age_summary"], summ["ages"]["train_only"]
    pc, pt = page["players"]["curves"], page["players"]["test"]
    pct = lambda x: round(abs(x - 1) * 100)
    out = {"scoring": scoring_words(*fmt),
           "agree": f"{pt['agree']:.2f}", "agree_base": f"{pt['agree_baseline']:.2f}",
           "agree_top": f"{pt['agree_top']:.2f}", "agree_top_base": f"{pt['agree_top_baseline']:.2f}",
           "old_qb": round(100 * pt["ratio_old_qb"]),
           "old_qb_off": "right on" if abs(pt["ratio_old_qb"] - 1) < 0.05 else f"{pct(pt['ratio_old_qb'])}% off",
           "miss_top": pct(pt["ratio_by_band"]["1-3"]), "miss_fringe": pct(pt["ratio_by_band"]["31+"]),
           "miss_young": pct(pt["ratio_young"]), "miss_older": pct(pt["ratio_older"])}
    for p in ("QB", "RB", "WR", "TE"):
        k = p.lower()
        out.update({f"prime_{k}": f"{ag[p]['prime'][0]} to {ag[p]['prime'][1]}", f"decline_{k}": ag[p]["decline"],
                    f"sell_{k}": ag[p]["sell_by"] or "no clear point", f"selltrain_{k}": agt[p]["sell_by"]})
        out.update({f"half_{k}_{tier}": v for tier, v in pc[p]["half"].items()})
        out[f"peak_{k}_elite"] = pc[p]["peak"]["elite"]
    return out


def payload(page: dict, summ: dict, fmt: tuple) -> dict:
    """Everything the charts and text need for one scoring format. The calculator's prices are separate (output/prices.json)."""
    pf = page_facts(page, summ, fmt)
    for t in page["teams"].values():        # players with no birthdate have no value; NaN isn't valid in a data file
        for who in t["examples"].values():
            for e in who:
                e["value"] = nan_to_none(e["value"])
    return {"data": page, "facts": {int(t): {**facts(v, int(t)), **pf} for t, v in page["teams"].items()}}


def facts(t: dict, teams: int) -> dict:
    """The numbers the text quotes, for one league size (the page swaps them when you switch)."""
    n = teams
    q = t["qb"]
    te = t["test"]
    va, vb = te["vs_adp"], te["vs_board"]
    er = te["early_read"]
    idx = t["index"]
    # round averages straight from the pick values, so the text and the test chart round the same way
    ch = te["charts"]
    avg = lambda a, r: round(sum(a[(r - 1) * n:r * n]) / n)
    return {
        "teams": teams,
        "picks": 4 * teams,
        "last_pick": t["labels"][-1], "last1_label": t["labels"][n - 1],
        "v201": round(idx[n]),
        "v301": round(idx[2 * n]),
        "v110": round(idx[n - 1]),
        "pts101": round(t["pts3"][0]), "hit101": round(100 * t["hit"][0]),
        "pts201": round(t["pts3"][n]), "hit201": round(100 * t["hit"][n]),
        "pts401": round(t["pts3"][3 * n]), "hit401": round(100 * t["hit"][3 * n]),
        "two_seconds": round(2 * idx[n]),
        "pair_pick": t["labels"][min(range(n), key=lambda k: abs(idx[k] - 2 * idx[n]))],
        "eq_201_301": t["labels"][min(range(len(idx)), key=lambda k: abs(idx[k] - idx[n] - idx[2 * n]))],
        "eq_301x2": t["labels"][min(range(len(idx)), key=lambda k: abs(idx[k] - 2 * idx[2 * n]))],
        "eq_401x3": t["labels"][min(range(len(idx)), key=lambda k: abs(idx[k] - 3 * idx[3 * n]))],
        "v401": round(idx[3 * n]),
        "qb12_yours": q["yours"]["qb_par_per_week"]["12"], "qb12_std": q["standard"]["qb_par_per_week"]["12"],
        "qb1_yours": q["yours"]["qb_par_per_week"]["1"], "qb1_std": q["standard"]["qb_par_per_week"]["1"],
        "qb6_yours": q["yours"]["qb_par_per_week"]["6"], "qb6_std": q["standard"]["qb_par_per_week"]["6"],
        "qb20_yours": q["yours"]["qb_par_per_week"]["20"],
        "qb12_wr": q["yours"]["same_as_wr"]["12"], "qb12_wr_std": q["standard"]["same_as_wr"]["12"],
        "qb6_wr": _ordinal(q["yours"]["same_as_wr"]["6"]),
        "same_round": round(100 * te["board_vs_adp"]["same_round_share"]),
        "share_yours": round(100 * q["yours"]["qb_share_of_value"]), "share_std": round(100 * q["standard"]["qb_share_of_value"]),
        "share_sf4": round(100 * q["sf_4pt"]["qb_share_of_value"]), "share_6pt": round(100 * q["1qb_6pt"]["qb_share_of_value"]),
        "repl_qb_yours": round(q["yours"]["replacement"]["QB"]), "repl_qb_std": round(q["standard"]["replacement"]["QB"]),
        "repl_qb_yours_pw": round(q["yours"]["replacement"]["QB"] / 17, 1),
        "repl_qb_std_pw": round(q["standard"]["replacement"]["QB"] / 17, 1),
        "qbs_started": round(q["yours"]["qbs_started"]),
        "qb_r1_board": round(100 * te["board_vs_adp"]["qbs_round1_board"]),
        "qb_r1_adp": round(100 * te["board_vs_adp"]["qbs_round1_adp"]),
        "mae_ours": round(va["model"]["pick_mae"]), "mae_std": round(va["standard_sf"]["pick_mae"]),
        "mae_std1": round(va["standard_1qb"]["pick_mae"]),
        "mae_ktc": round(va["ktc"]["pick_mae"]), "r1_ktc": avg(ch["ktc"], 1),
        "r3_ktc": avg(ch["ktc"], 3), "fs_ktc": round(va["ktc"]["first_vs_second_pred"], 1),
        "mae_ktc_plain": round(va["ktc_plain"]["pick_mae"]),
        "maeb_ours": round(vb["model"]["pick_mae"]), "maeb_std": round(vb["standard_sf"]["pick_mae"]),
        "fs_real": round(va["model"]["first_vs_second_real"], 1), "fs_ours": round(va["model"]["first_vs_second_pred"], 1),
        "fs_std": round(va["standard_sf"]["first_vs_second_pred"], 1),
        "r1_real": round(va["model"]["round_real"][0]), "r1_ours": avg(ch["model"], 1),
        "r1_gap": round(100 * (va["model"]["round_real"][0] / va["model"]["round_pred"][0] - 1)),
        "r3_real": round(va["model"]["round_real"][2]), "r3_ours": avg(ch["model"], 3),
        "r3_std": avg(ch["standard_sf"], 3),
        "hit_r1_train": round(100 * te["hit_rate_by_round"]["train"][0]),
        "hit_r1_test": round(100 * te["hit_rate_by_round"]["test_adp"][0]),
        "corr_chart": f"{te['players']['rank_corr_chart']:.2f}", "corr_model": f"{te['players']['rank_corr_model']:.2f}",
        "taken_board": round(te["value_taken"]["board_par3"]), "taken_adp": round(te["value_taken"]["adp_par3"]),
        "early_r1_real": round(er["rookie_year_par_real"][0]), "early_r1_exp": round(er["rookie_year_par_expected"][0]),
        "early_x": round(er["rookie_year_par_real"][0] / max(er["rookie_year_par_expected"][0], 1e-9), 1),
        "tail_qb": round(100 * t["pos_value"]["QB"]["value_tail"] / t["pos_value"]["QB"]["value"]),
        "tail_rb": round(100 * t["pos_value"]["RB"]["value_tail"] / t["pos_value"]["RB"]["value"]),
        "tail_wr": round(100 * t["pos_value"]["WR"]["value_tail"] / t["pos_value"]["WR"]["value"]),
        "tail_te": round(100 * t["pos_value"]["TE"]["value_tail"] / t["pos_value"]["TE"]["value"]),
    }


# One theme: true white, near-black ink, one pink accent. Pink means "this project" (and the football), never a control.
# The fonts are the ones hughod.com uses.
# The four position colours are checked for colour-blind separation on white, and always carry a text label too.
THEMES = {
    "white": {"page": "#ffffff", "ink": "#15161a", "muted": "#5c6068", "rule": "#e4e5e8", "soft": "#f4f4f6", "accent": "#d40c78",
              "font": "Space Grotesk", "css": "family=Space+Grotesk:wght@400..700&family=Space+Mono:wght@400;700"},
}
THEME = "white"


def theme_css(t: dict) -> str:
    return (f":root{{--page:{t['page']};--ink:{t['ink']};--muted:{t['muted']};--line:{t['rule']};--soft:{t['soft']};"
            f"--accent:{t['accent']};--pale:#a4a8b0;--font:\"{t['font']}\",system-ui,-apple-system,\"Segoe UI\",sans-serif}}")


CSS = r"""
:root{color-scheme:light;--qb:#1d6fd1;--rb:#ec4647;--wr:#008a17;--te:#f2a600;
--on-qb:#fff;--on-rb:var(--ink);--on-wr:#fff;--on-te:var(--ink);--on-pick:#fff;--lace:#fff;
--hover:#ececef;--other:#8c8f97;--dp:#74777f;--ktc:var(--ink);--real:#6d3fd6;--beam:var(--ink);--edge:#83868e;--raised:var(--page);--raised-line:var(--line);--tip:var(--ink);--tip-ink:#fff;--tip-key:#c9ccd2}
/* dark mode: starts on the visitor's phone or laptop setting, and the button at the top overrides it (THEME_JS). These are separate colours, not the light ones flipped:
the four positions were re-checked for colour-blind separation on the dark page, and circles switch to dark lettering */
:root[data-theme=dark]{color-scheme:dark;--page:#151515;--ink:#f2f2f3;--muted:#a9abb0;--line:#343437;--soft:#222224;--accent:#ff5cab;--pale:#7b7d84;
--qb:#4a90e2;--rb:#f0555a;--wr:#12963a;--te:#e5ac2b;
--on-qb:var(--page);--on-rb:var(--page);--on-wr:#000;--on-te:var(--page);--on-pick:var(--page);--lace:var(--page);
--hover:#36363a;--other:#6e7078;--dp:#8d9098;--ktc:#c4c6cb;--real:#b79bff;--beam:#c4c6cb;--edge:#6e7078;--raised:#262629;--raised-line:#4a4a50;--tip:#2d2d30;--tip-ink:var(--ink);--tip-key:#b9bbc0}
[data-theme=dark] .if-light,:root:not([data-theme=dark]) .if-dark{display:none}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-padding-top:72px}
body{margin:0;background:var(--page);color:var(--ink);font:400 17px/1.6 var(--font);-webkit-font-smoothing:antialiased}
button,input{font-family:inherit}
a{color:inherit;text-decoration-color:var(--pale);text-decoration-thickness:1px;text-underline-offset:3px}
a:hover{text-decoration-color:var(--ink)}
:focus-visible{outline:3px solid var(--ink);outline-offset:2px;border-radius:6px}
[hidden]{display:none!important}
.wrap{max-width:1128px;margin:0 auto;padding:0 24px}
section{padding:0;scroll-margin-top:72px}
#trade{padding:24px 0 0}
#picks{padding:88px 0 56px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
/* later sections are folded to a heading and the answer */
.sec{border-top:2px solid var(--ink)}.sec:last-of-type{border-bottom:0}
.sec>summary{align-items:flex-start;padding:26px 4px 26px 0}.sec>summary::after{margin-top:12px}
.sec>summary h2{margin:0 0 6px;font-size:clamp(1.5rem,3vw,2.1rem)}
.sec>summary .take{display:block;font-size:1.06rem;font-weight:400;letter-spacing:0;line-height:1.5;color:var(--muted);max-width:62ch;text-wrap:balance}
.sec>summary .take .num{color:var(--ink)}
.sec>div{padding:6px 0 56px}
.read{max-width:68ch}
.plain{padding:44px 0 0}.plain:last-of-type{padding-bottom:56px}
.onward{display:flex;align-items:center;justify-content:space-between;gap:16px;border-top:2px solid var(--ink);padding:26px 4px 34px 0;text-decoration:none}.onward h2{margin:0 0 6px;font-size:clamp(1.5rem,3vw,2.1rem)}.onward .take{display:block;color:var(--muted);max-width:62ch}.onward::after{content:"\2192";font-size:1.8rem;font-weight:700}.onward:hover h2{text-decoration:underline;text-underline-offset:5px;text-decoration-thickness:2px}
p{margin:0 0 1em}
.muted,.note{color:var(--muted)}
.note{font-size:.94rem}
.num{font-weight:700}
h1,h2,h3{font-weight:800;line-height:1.1;letter-spacing:-.022em;margin:0;text-wrap:balance}
h1{font-size:clamp(1.3rem,2.4vw,1.75rem);line-height:1.1;letter-spacing:-.03em;margin:0 0 4px}
h2{font-size:clamp(1.75rem,4vw,2.6rem);margin:0 0 16px}
h3{font-size:1.25rem;letter-spacing:-.015em;margin:0 0 8px}
.lede{font-size:1.06rem;line-height:1.5;color:var(--muted);margin:0 0 14px;max-width:46em}
.intro{max-width:50em;margin:6px 0 14px}.intro p{font-size:1.15rem;line-height:1.5;margin:0 0 6px}.intro .muted{font-size:1rem}
.why{font-size:1.2rem;line-height:1.5;margin:0 0 18px}
header.top{display:flex;justify-content:space-between;align-items:center;gap:16px;font-size:.88rem;padding:10px 0 2px}
header.top a{display:inline-flex;align-items:center;white-space:pre;min-height:44px;color:var(--muted);text-decoration:none}
header.top a:hover{color:var(--ink);text-decoration:underline}
header.top{font-family:"Space Mono",ui-monospace,monospace}
header.top .home{display:flex;flex-wrap:wrap;align-items:center;column-gap:14px}header.top h1{font-family:"Space Grotesk",system-ui,sans-serif;margin:0}header.top .by{font-size:.8rem}
header.top #theme{font-family:inherit;font-size:.82rem}
header.top span.right{display:flex;align-items:center;gap:20px}
#theme{display:inline-flex;align-items:center;gap:8px;min-height:44px;min-width:44px;justify-content:center;padding:0 14px;font-size:.88rem;font-weight:600;color:var(--ink);
background:var(--soft);border:0;border-radius:22px;cursor:pointer;white-space:nowrap}
#theme:hover{background:var(--hover)}
#theme svg{width:18px;height:18px;flex:none;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}

/* league settings stay in reach all the way down; the section links share its line on wide screens */
.bar{position:sticky;top:0;z-index:15;background:var(--page);display:flex;align-items:center;justify-content:space-between;gap:12px;
border-bottom:1px solid var(--line);margin:0 -24px;padding:6px 24px}
.jump{display:flex;gap:4px}
.jump a{display:flex;align-items:center;min-height:44px;padding:0 8px;white-space:nowrap;font-size:.92rem;font-weight:500;color:var(--muted);text-decoration:none}
.jump a:hover{color:var(--ink)}
.league{display:flex;gap:14px}
.league label{position:relative;display:flex;align-items:center;gap:10px;color:var(--muted);font-size:.86rem;line-height:1.2}
.league label span{max-width:8.5em}.league label .two{max-width:none;white-space:nowrap}
.league select{appearance:none;-webkit-appearance:none;font:800 1rem var(--font);color:var(--ink);background:var(--soft);border:0;border-radius:12px;
min-height:44px;padding:0 32px 0 14px;margin:0;cursor:pointer}
.league select:hover{background:var(--hover)}
.league option{color:var(--ink);background:var(--page)}
.league label::after{content:"";position:absolute;right:15px;bottom:20px;width:7px;height:7px;border:solid var(--ink);border-width:0 2px 2px 0;transform:rotate(45deg);pointer-events:none}
.league[aria-busy=true] select{opacity:.55}
.bar .fail{position:absolute;top:100%;left:24px;margin:8px 0 0;background:var(--tip);color:var(--tip-ink);border-radius:12px;padding:10px 14px;font-size:.88rem}
.switch{display:flex;align-items:baseline;gap:0;margin:0}
.switch span{color:var(--muted);font-size:.92rem;margin-right:12px;white-space:nowrap}
.switch button{font-weight:600;font-size:.95rem;color:var(--muted);background:none;border:0;padding:0 14px;min-height:44px;min-width:46px;cursor:pointer;
white-space:nowrap;box-shadow:inset 0 0 0 var(--accent);transition:color .15s}
.switch button:hover{color:var(--ink)}
.switch button[aria-pressed=true]{color:var(--ink);font-weight:800;text-decoration:underline;text-decoration-thickness:3px;text-underline-offset:7px}
.switch.inline{margin:18px 0 10px -14px}
.switch.inline span{margin:0 8px 0 14px}

/* picks as a share of the 1.01 */
.vs{margin:0;max-width:800px}
.vs>div{display:grid;grid-template-columns:172px 1fr;align-items:center;gap:0 20px;padding:14px 0}
.vs .lbl{margin:0;font-weight:600}
.vs .big{font-size:2.1rem;font-weight:800;letter-spacing:-.03em;line-height:1;color:var(--accent);
display:flex;align-items:center;gap:14px}
.vs .big>i{display:block;height:28px;width:calc(var(--w,0)*.62%);background:var(--accent);border-radius:0 14px 14px 0;transition:width .35s}
.vs .big b{white-space:nowrap}
.vs .big small{font-size:.95rem;color:var(--muted);font-weight:500;letter-spacing:0}
.vs .was{grid-column:2;color:var(--muted);font-size:.92rem;margin:6px 0 0}
.eq{display:grid;grid-template-columns:repeat(4,1fr);gap:28px 32px;margin:20px 0 0}
.eq svg{display:block;width:100%;height:auto;overflow:visible}
.eq text{font:700 12px var(--font);text-anchor:middle;dominant-baseline:central;fill:var(--on-pick)}
.eq text.out{fill:var(--ink)}
.eq p{margin:10px 0 0;text-align:center;font-weight:700;line-height:1.35}

/* charts */
figure{margin:22px 0 0;position:relative}
.chart{width:100%;height:auto;display:block;overflow:visible}
.chart text{fill:var(--muted);font:500 13px var(--font)}
.chart .grid{stroke:var(--line);stroke-width:1}
.chart .lab{fill:var(--ink);font-weight:700}
.legend{display:flex;flex-wrap:wrap;gap:6px 20px;margin:14px 0 0;font-size:.92rem;color:var(--muted)}
.legend.small{display:none}
.legend i{display:inline-block;width:22px;height:0;border-top:3px solid var(--muted);vertical-align:middle;margin-right:7px}
.legend i.dash{border-top-style:dashed}
.legend b{display:inline-block;width:12px;height:12px;border-radius:50%;vertical-align:-1px;margin-right:7px}
.legend b.real{border-radius:0;width:22px;height:4px;background:var(--real);vertical-align:4px}
.mk{width:16px;height:16px;flex:none;stroke:var(--ink);stroke-width:1}
.axis{color:var(--muted);font-size:.92rem;margin:0 0 6px}
.tip{position:absolute;pointer-events:none;background:var(--tip);color:var(--tip-ink);border-radius:12px;padding:10px 14px;font-size:.85rem;line-height:1.5;
min-width:150px;max-width:300px;opacity:0;transition:opacity .1s;z-index:10}
.tip .k{color:var(--tip-key)}
.tip .d{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px}

/* figures in a row, no boxes */
.facts{display:grid;grid-template-columns:repeat(3,1fr);gap:36px;margin:34px 0 0}
.fact .lbl{margin:0;font-size:.95rem;line-height:1.45;color:var(--muted)}
.fact{display:flex;flex-direction:column}
.fact .big{order:-1;font-size:3.1rem;line-height:1;font-weight:800;letter-spacing:-.045em;margin:0 0 12px}
.fact p:last-child{margin:8px 0 0;font-size:.95rem;font-weight:600;line-height:1.45}
.ages{display:grid;grid-template-columns:repeat(4,1fr);gap:28px;margin:34px 0 0}
.age h3{display:flex;align-items:center;gap:8px;font-size:1.05rem;margin:0 0 12px;white-space:nowrap}
.age dl{display:flex;flex-direction:column;margin:0}
.age dt{color:var(--muted);font-size:.88rem;line-height:1.35}
.age dd{margin:0 0 12px;font-weight:700;font-size:1.05rem;line-height:1.35}

/* tables */
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
table{border-collapse:collapse;width:100%;font-size:.95rem}
td,th{padding:11px 16px 11px 0;border-top:1px solid var(--line);vertical-align:top;text-align:left}
td:last-child,th:last-child{padding-right:0}
thead th{font-weight:500;color:var(--muted);font-size:.86rem;line-height:1.35;border-top:0;vertical-align:bottom}
td{color:var(--muted)}
td.n{color:var(--ink);white-space:nowrap}
td.pk{font-weight:800;color:var(--ink)}
#picktable td.n,#picktable th:nth-child(n+2):nth-child(-n+4),#finish td.n,#finish th:not(:first-child){text-align:right;font-variant-numeric:tabular-nums}
#picktable td:nth-child(5),#picktable th:nth-child(5){padding-left:28px}
.bw{display:flex;align-items:center;gap:8px;margin:0 0 5px}.bw:last-child{margin:0}.bw .tag{width:24px;height:24px;font-size:10px}.bw em{font-style:normal;width:3.2em}
#picktable:not(.all) tbody tr.later{display:none}
#picktable .pk,#picktable th:first-child{position:sticky;left:0;background:var(--page);z-index:1}
.showall{display:block;width:100%;min-height:52px;margin:14px 0 0;font:700 1rem var(--font);color:var(--ink);background:var(--soft);border:0;border-radius:14px;cursor:pointer}
.showall:hover{background:var(--hover)}
.swipe{display:none;color:var(--muted);font-size:.88rem;margin:10px 0 0}
.picks tr:first-child td{border-top:0}
.picks tr.rs td{border-top:2px solid var(--ink)}
.posbar{display:flex;height:10px;width:130px;border-radius:5px;overflow:hidden;background:var(--soft);margin-top:6px}
.posbar span{display:block;height:100%;border-right:2px solid var(--page)}
.posbar span:last-child{border-right:0}
.who{font-size:.88rem}
.grid4 td,.grid4 th{text-align:right}.grid4 td:first-child{white-space:nowrap}.grid4 th:first-child,.grid4 td:first-child{text-align:left}
.verdict{display:block;font-weight:700;color:var(--ink)}
table.tried th{font-weight:700;width:34%;color:var(--ink);line-height:1.4}
table.tried .verdict{font-size:1.3rem;line-height:1.2;letter-spacing:-.02em;margin:0 0 4px}
table.tried td,table.tried th{padding-top:18px;padding-bottom:18px}

/* longer detail, one tap away */
details{border-top:1px solid var(--line)}
details:last-of-type{border-bottom:1px solid var(--line)}
.more{margin-top:44px}
summary{list-style:none;cursor:pointer;display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:60px;padding:12px 4px 12px 0;
font-size:1.1rem;font-weight:700;letter-spacing:-.01em;line-height:1.3}
summary::-webkit-details-marker{display:none}
summary::after{content:"";flex:none;width:16px;height:16px;background:linear-gradient(var(--ink),var(--ink)) center/16px 2.5px no-repeat,
linear-gradient(var(--ink),var(--ink)) center/2.5px 16px no-repeat}
details[open]>summary::after{background-size:16px 2.5px,0 0}
summary:hover{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:4px}.sec>summary:hover{text-decoration:none}
details>div:last-child{padding-bottom:22px}
/* a quieter fold for small print: a short line with a small plus beside it, no rules */
details.tap{border:0;max-width:68ch}.tap>summary{display:inline-flex;justify-content:flex-start;gap:9px;min-height:44px;padding:0;font-size:.94rem;font-weight:500;letter-spacing:0;color:var(--muted)}
.tap>summary::after{width:11px;height:11px;background-size:11px 2px,2px 11px}.tap[open]>summary::after{background-size:11px 2px,0 0}.tap>summary:hover{color:var(--ink)}
.tap>div:last-child{padding:0 0 12px}.tap p:last-child{margin:0}
.under{margin:14px 0 0}

footer{margin:0 0 56px;padding:28px 0 0;border-top:2px solid var(--ink);color:var(--muted);font-size:.92rem}footer p{max-width:80ch}
/* small screens: the section menu sits in the bar, and the verdict hangs under it once it scrolls out of sight */
#menu{display:none;position:relative;border:0;flex:none}
#menu summary{min-height:44px;padding:0 16px;border-radius:12px;font-size:1rem;background:var(--ink);color:var(--page);justify-content:center}
#menu summary::after{display:none}#menu summary:hover{text-decoration:none}
#menu nav{position:absolute;right:0;top:calc(100% + 8px);width:210px;padding:8px;border-radius:16px;background:var(--raised);box-shadow:0 0 0 1px var(--raised-line),0 18px 44px rgba(0,0,0,.3)}
#menu nav a{display:flex;align-items:center;min-height:46px;padding:0 14px;border-radius:10px;text-decoration:none;font-weight:700}#menu nav a:hover{background:var(--hover)}
#mini{display:none;position:absolute;left:0;right:0;top:100%;min-height:44px;padding:0 16px;border:0;border-bottom:1px solid var(--line);background:var(--page);color:var(--ink);font:800 1.05rem var(--font);text-align:center;cursor:pointer}
@media (max-width:1060px){.jump{display:none}#menu{display:block}}@media (max-width:760px){#menu .wide{display:none}#menu summary svg{display:block}}
@media (max-width:900px){.eq{grid-template-columns:1fr 1fr}}
@media (max-width:640px){
.wrap{padding:0 16px}.bar{margin:0 -16px;padding:4px 16px}
#trade{padding-top:10px}#picks{padding:64px 0 44px}.sec>summary{padding:22px 0}
header.top{padding:8px 0 0;align-items:flex-start}header.top span.right{gap:10px}#theme{padding:0 14px}header.top .code,#theme .wide{display:none}
.lede{font-size:1rem;margin-bottom:8px}.intro{margin:2px 0 8px}.intro p{font-size:1rem;line-height:1.45}.intro .muted{font-size:.94rem}.why{font-size:1.1rem}
#mini:not([hidden]):not(:empty){display:block}
.bar{gap:8px;align-items:flex-end}#menu summary{padding:0 13px}#menu summary svg{display:block}#menu .wide{display:none}
.league{flex:1;min-width:0;display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.league label{flex-direction:column;align-items:stretch;justify-content:flex-end;gap:2px;font-size:.78rem;line-height:1.3}
.league select{width:100%;padding:0 20px 0 10px}.league label::after{right:10px}
.bar .fail{left:16px;right:16px}.switch button{padding:0 10px}
.switch.inline{flex-wrap:wrap;margin-left:-10px}.switch.inline span{flex:0 0 100%;margin:0 0 -4px 10px}
.vs>div{grid-template-columns:1fr;gap:6px;padding:14px 0}.vs .was{grid-column:1;margin:2px 0 0}.vs .big>i{width:calc(var(--w,0)*.55%)}
.eq{gap:22px 18px}
.facts{grid-template-columns:1fr;gap:32px}
.ages{grid-template-columns:1fr 1fr;gap:20px 24px}
td,th{padding-right:12px}.swipe{display:block}.legend.small{display:flex}
/* the pick table becomes one short block per pick, so nothing is off screen */
#picktable,#picktable tbody{display:block}#picktable thead{display:none}
#picktable tr{display:grid;grid-template-columns:3.4em repeat(3,auto);justify-content:space-between;align-items:baseline;gap:6px 8px;padding:14px 0;border-top:1px solid var(--line)}
#picktable tr:first-child{border-top:0}#picktable tr.rs{border-top:2px solid var(--ink)}
#picktable tr td{display:block;border:0;padding:0;text-align:left}
#picktable td.pk{font-size:1.2rem}#picktable td.n{font-weight:700}#picktable td[data-u]::after{content:" " attr(data-u);font-weight:400;font-size:.8rem;color:var(--muted)}
#picktable td:nth-child(n+5){grid-column:1/-1;padding:0}.posbar{width:100%}
#picktable:not(.all) tbody tr:nth-child(n+4){display:none}
#finish th{min-width:84px}#finish th:first-child{min-width:48px}
table.tried,table.tried tbody,table.tried tr,table.tried th,table.tried td{display:block;width:100%}
table.tried th{padding-bottom:4px}table.tried td{border-top:0;padding-top:0}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""

# Runs in <head>, before anything is drawn, so a dark page never flashes white first.
THEME_JS = r"""
(function(){
  const root=document.documentElement, device=matchMedia('(prefers-color-scheme:dark)');
  let saved=null; try{ saved=localStorage.getItem('theme'); }catch(e){}
  const set=t=>{
    root.dataset.theme=t; document.querySelector('meta[name=theme-color]').content=t==='dark'?'#151515':'#ffffff';
    const b=document.getElementById('theme'); if(b) b.setAttribute('aria-label',t==='dark'?'Switch to light mode':'Switch to dark mode');
  };
  const now=()=>saved==='dark'||saved==='light'?saved:device.matches?'dark':'light';
  set(now());
  device.addEventListener('change',()=>set(now()));
  document.addEventListener('DOMContentLoaded',()=>{
    set(now());
    document.getElementById('theme').addEventListener('click',()=>{
      saved=now()==='dark'?'light':'dark'; try{ localStorage.setItem('theme',saved); }catch(e){}
      set(saved);
    });
  });
})();
"""

JS = r"""
let DATA = __DATA__, FACTS = __FACTS__;   // the default scoring; useFormat() swaps in the others
const POS = ['QB','RB','WR','TE'];
const COL = {QB:'var(--qb)', RB:'var(--rb)', WR:'var(--wr)', TE:'var(--te)'};
const NAME = {QB:'quarterback', RB:'running back', WR:'receiver', TE:'tight end'};
let teams = DATA.default;
function el(tag, attrs, parent){
  const e=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const k in attrs) e.setAttribute(k, attrs[k]); if(parent) parent.appendChild(e); return e;
}
function size(svg, hDesk){
  const W=Math.max(300, Math.round(svg.parentNode.clientWidth||720));
  const H=W<560?Math.round(W*0.82):hDesk; svg.setAttribute('viewBox',`0 0 ${W} ${H}`); return [W,H];
}
function tip(fig, html, x, y){
  const t=fig.querySelector('.tip'); t.innerHTML=html; t.style.opacity=1;
  const fw=fig.clientWidth, tw=t.offsetWidth;
  t.style.left=Math.min(Math.max(0,x+14), fw-tw)+'px'; t.style.top=Math.max(0,y-10)+'px';
}
function hideTip(fig){ fig.querySelector('.tip').style.opacity=0; }
/* the same values for keyboard users: tab to a chart, then left and right arrows */
function arrows(svg, n, show, hide){
  svg.setAttribute('tabindex','0'); let k=-1;
  svg.onkeydown=e=>{
    const d={ArrowRight:1,ArrowLeft:-1}[e.key];
    if(e.key==='Escape'){ hide(); return; }
    if(!d) return; e.preventDefault(); k=Math.max(0,Math.min(n-1,k+d)); show(k);
  };
  svg.onblur=()=>{ k=-1; hide(); };
}
/* each position has its own shape as well as its own colour */
const MARK={QB:'M-5 0A5 5 0 1 0 5 0A5 5 0 1 0 -5 0Z',RB:'M-4.6-4.6H4.6V4.6H-4.6Z',WR:'M0-5.8L5.6 4.4H-5.6Z',TE:'M0-6.2L6.2 0L0 6.2L-6.2 0Z'};

/* 1. pick value chart: this project's values and how sure they are, 1.01 = 100 */
function drawPicks(){
  const t=DATA.teams[teams], svg=document.getElementById('pickchart'); svg.innerHTML='';
  const [W,H]=size(svg,360), L=46,R=W<560?40:112,T=12,B=40, n=t.labels.length;
  const x=k=>L+(W-L-R)*k/(n-1), y=v=>T+(H-T-B)*(1-v/100);
  for(const v of [0,25,50,75,100]){ el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:'grid'},svg);
    el('text',{x:L-8,y:y(v)+4,'text-anchor':'end'},svg).textContent=v+'%'; }
  for(let r=0;r<4;r++){ const k=r*teams; el('text',{x:x(k),y:H-B+20,'text-anchor':'start'},svg).textContent=`Round ${r+1}`;
    if(r) el('line',{x1:x(k),x2:x(k),y1:T,y2:H-B,class:'grid','stroke-dasharray':'2 4'},svg); }
  const path=a=>a.map((v,i)=>(i?'L':'M')+x(i).toFixed(1)+','+y(v).toFixed(1)).join('');
  const [low,high]=t.range[mode];
  el('path',{d:path(high)+low.map((v,i)=>[v,i]).reverse().map(([v,i])=>'L'+x(i).toFixed(1)+','+y(v).toFixed(1)).join('')+'Z',fill:'var(--accent)','fill-opacity':.16},svg);
  el('path',{d:path(t[mode]),fill:'none',stroke:'var(--accent)','stroke-width':4,'stroke-linecap':'round','stroke-linejoin':'round'},svg);
  if(W>=560){
    el('text',{x:W-R+8,y:y(t[mode][n-1])+4,class:'lab',style:'fill:var(--accent)'},svg).textContent='Pick value';
  }
  const dot=el('circle',{r:7,fill:'var(--accent)',stroke:'var(--page)','stroke-width':2,opacity:0},svg);
  const fig=svg.parentNode;
  const move=ev=>{
    const b=svg.getBoundingClientRect(), px=(ev.touches?ev.touches[0].clientX:ev.clientX)-b.left;
    show(Math.max(0,Math.min(n-1,Math.round((px*W/b.width-L)/(W-L-R)*(n-1)))));
  }, hide=()=>{hideTip(fig); dot.setAttribute('opacity',0);};
  const show=k=>{ const b=svg.getBoundingClientRect();
    dot.setAttribute('cx',x(k)); dot.setAttribute('cy',y(t[mode][k])); dot.setAttribute('opacity',1);
    tip(fig, `<b>Pick ${t.labels[k]}</b><br><span class="k">Value${MODES[mode][1]}:</span> ${t[mode][k].toFixed(0)}% of a 1.01<br>
      ${k?`<span class="k">Likely range:</span> ${low[k].toFixed(0)}% to ${high[k].toFixed(0)}%<br>`:''}
      <span class="k">Points a season, years 1-3:</span> ${t.pts3[k].toFixed(0)}`, x(k)*b.width/W, y(t[mode][k])*b.height/H);
  };
  svg.onmousemove=move; svg.ontouchstart=move; svg.ontouchmove=move;
  svg.onmouseleave=hide; arrows(svg,n,show,hide);
}

/* pick table */
function posbar(t,k){
  const w=document.createElement('div'); w.className='posbar';
  for(const p of POS){ const v=t.share[p][k]; if(v<=0) continue;
    const s=document.createElement('span'); s.style.width=(100*v)+'%'; s.style.background=COL[p];
    s.title=`${p} ${Math.round(100*v)}%`; w.appendChild(s); }
  return w;
}
function topPos(t,k){
  const s=POS.map(p=>[p,t.share[p][k]]).sort((a,b)=>b[1]-a[1]);
  return s.filter(a=>a[1]>=0.2).map(a=>`${a[0]} ${Math.round(100*a[1])}%`).join(', ');
}
function drawTable(){
  const t=DATA.teams[teams], body=document.querySelector('#picktable tbody'); body.innerHTML='';
  t.labels.forEach((lab,k)=>{
    const ex=t.examples[k+1]||[];
    const best=ex[0], worst=ex[ex.length-1];
    const tr=document.createElement('tr'); tr.className=(k&&k%teams===0?'rs ':'')+(k>=teams?'later':'');
    const one=(w,e)=>`<span class="bw"><em>${w}</em>${tagHTML(e)}<span>${e.name} (${e.year})</span></span>`;
    tr.innerHTML=`<td class="pk">${lab}</td><td class="n" data-u="of a 1.01">${t.index[k].toFixed(0)}%</td>
      <td class="n" data-u="pts">${t.pts3[k].toFixed(0)}</td><td class="n" data-u="start">${Math.round(100*t.hit[k])}%</td>
      <td><span class="who">${topPos(t,k)}</span></td>
      <td class="who">${best?one('Best',best):''}${worst&&worst!==best?one('Worst',worst):''}</td>`;
    tr.children[4].appendChild(posbar(t,k));
    body.appendChild(tr);
  });
  showAll();
}
function showAll(){
  const all=document.getElementById('picktable').classList.contains('all'), b=document.getElementById('showall');
  b.textContent=all?'Show fewer picks':`Show all ${DATA.teams[teams].labels.length} picks`; b.setAttribute('aria-expanded',all);
}
document.getElementById('showall')?.addEventListener('click',()=>{ document.getElementById('picktable').classList.toggle('all'); showAll(); });
function drawHits(){
  const t=DATA.teams[teams], body=document.querySelector('#hits tbody'); body.innerHTML='';
  for(let r=1;r<=4;r++){
    const tr=document.createElement('tr'); tr.innerHTML=`<td>Round ${r}</td>`;
    for(const p of POS){ const h=t.hits_pos.find(o=>o.round===r&&o.position===p);
      tr.innerHTML+= h&&h.size>=5 ? `<td class="n">${Math.round(100*h.mean)}% <span class="muted">(${h.size})</span></td>` : `<td class="muted">${h?h.size+' picks':'none'}</td>`; }
    body.appendChild(tr);
  }
}

/* contender / rebuilder view of the pick values */
let mode='index';
const MODES={index:['Whole career',''],index_now:['Contender',' (next 2 seasons)'],index_later:['Rebuilder',' (year 3 on)']};
// a small copy of the calculator's seesaw. Ball size and balance follow the same rule as there
function seesaw(box,left,right){
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg'); svg.setAttribute('aria-hidden','true'); box.appendChild(svg);
  const W=Math.max(140,box.clientWidth||240), c=Math.min(4.2,W/56), top=c*10*2+4, by=top+3, fx=15, fy=8, H=by+3+2*fy+4, half=W/2-3, cx=W/2;
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`); football(svg,cx,by+3+fy,fx,fy);
  const A=pkg(left.map(x=>x[1])), B=pkg(right.map(x=>x[1])), g=el('g',{},svg);
  g.setAttribute('transform',`rotate(${((B-A)/Math.max(A,B)*Math.asin(2*fy/half)*180/Math.PI).toFixed(2)} ${cx} ${by})`);
  el('line',{x1:cx-half,x2:cx+half,y1:by,y2:by,stroke:'var(--beam)','stroke-width':4,'stroke-linecap':'round'},g);
  for(const [side,a] of [[-1,left],[1,right]]){
    const rs=a.map(x=>c*x[1]*.125), w=rs.reduce((s,r)=>s+2*r,0)+3*(rs.length-1); let x=Math.max(0,cx+side*half*.54-w/2);
    a.forEach(([lab],i)=>{ const r=rs[i], y=by-2-r, fits=rs.every(q=>2*q>34); el('circle',{cx:x+r,cy:y,r,fill:'var(--ink)'},g);
      // small balls in a row share one label, so the labels can't run into each other
      if(fits||a.length<2) el('text',{x:x+r,y:fits?y:y-r-9,class:fits?'':'out'},g).textContent=lab;
      else if(!i) el('text',{x:x+w/2,y:by-2-2*Math.max(...rs)-9,class:'out'},g).textContent=a.map(q=>q[0]).join(', ');
      x+=2*r+3; });
  }
}
function drawMode(){
  const t=DATA.teams[teams], v=t[mode], n=teams, L=t.labels;
  const at={first:0,last1:n-1,first2:n,first3:2*n,first4:3*n};
  document.querySelectorAll('[data-m]').forEach(e=>{e.textContent=Math.round(v[at[e.dataset.m]]);});
  document.querySelectorAll('[data-w]').forEach(e=>{e.style.setProperty('--w',v[at[e.dataset.w]]);});
  document.querySelectorAll('[data-k]').forEach(e=>{const k=at[e.dataset.k]; e.textContent=`${Math.round(t.range[mode][0][k])}% to ${Math.round(t.range[mode][1][k])}%`;});
  const box=document.getElementById('eq'); box.innerHTML='';
  // these are points, which add up. The calculator's prices are their square root, and so is the size of a ball
  const cost=k=>10*Math.sqrt(v[k]);
  for(const left of [[n,n+1],[n,2*n],[2*n,2*n+1],[3*n,3*n+1,3*n+2]]){
    const sum=left.reduce((s,k)=>s+v[k],0), right=v.reduce((b,y,i)=>!left.includes(i)&&Math.abs(y-sum)<Math.abs(v[b]-sum)?i:b,0);
    const d=document.createElement('div'); box.appendChild(d);
    seesaw(d,left.map(k=>[L[k],cost(k)]),[[L[right],cost(right)]]);
    const p=document.createElement('p'); p.textContent=left.map(k=>L[k]).join(' + ')+' \u2248 '+L[right]; d.appendChild(p);
  }
  document.querySelectorAll('.modetip').forEach(e=>e.hidden=e.dataset.mode!==mode);
  document.querySelectorAll('#mode button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
}
document.querySelectorAll('#mode button').forEach(b=>b.addEventListener('click',()=>{mode=b.dataset.mode; drawPicks(); drawMode();}));

/* 1b. the same picks as positional finishes */
const ord=k=>k+(k%100>=11&&k%100<=13?'th':{1:'st',2:'nd',3:'rd'}[k%10]||'th');
function drawFinishes(){
  const t=DATA.teams[teams], f=t.finishes.per_pick, n=teams, body=document.querySelector('#finish tbody'); body.innerHTML='';
  const pc=v=>Math.round(100*v)+'%';
  for(const k of [0,2,4,n-1,n,n+4,2*n,3*n]){
    const tr=document.createElement('tr');
    const b=f.best_median[k];
    tr.innerHTML=`<td class="pk">${t.labels[k]}</td><td class="n">${t.index[k].toFixed(0)}%</td><td class="n">${pc(f.start_rookie[k])}</td><td class="n">${pc(f.start_3[k])}</td><td class="n">${pc(f.top12[k])}</td><td class="n">${pc(f.top5[k])}</td><td class="n">${b>60?'outside top 60':ord(Math.round(b))}</td><td class="n">${f.start_seasons[k].toFixed(1)}</td>`;
    body.appendChild(tr);
  }
  const pb=document.querySelector('#develop tbody'); pb.innerHTML='';
  const fr=r=>r>60?'60+':Math.round(r);
  for(const r of [1,2]) for(const p of POS){
    const o=t.finishes.by_pos.find(x=>x.round===r&&x.position===p); if(!o||o.n<5) continue;
    const tr=document.createElement('tr');
    tr.innerHTML=`<td>Round ${r} ${p} <span class="muted">(${o.n})</span></td><td class="n">${p}${fr(o.rookie)}</td><td class="n">${p}${fr(o.best3)}</td><td class="n">${p}${fr(o.best)}</td><td class="n">${pc(o.top5)}</td>`;
    pb.appendChild(tr);
  }
}

/* 2. age curves (same for every league size) */
function drawAges(){
  const svg=document.getElementById('agechart'); svg.innerHTML='';
  const [W,H]=size(svg,380), L=44,R=40,T=14,B=40, A0=21, A1=36;
  const x=a=>L+(W-L-R)*(a-A0)/(A1-A0), y=v=>T+(H-T-B)*(1-v/1.05);
  for(const v of [0,0.25,0.5,0.75,1]){ el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:'grid'},svg);
    el('text',{x:L-8,y:y(v)+4,'text-anchor':'end'},svg).textContent=Math.round(v*100)+'%'; }
  for(let a=22;a<=34;a+=2) el('text',{x:x(a),y:H-B+20,'text-anchor':'middle'},svg).textContent=a;
  el('text',{x:(L+W-R)/2,y:H-4,'text-anchor':'middle'},svg).textContent='Age';
  const pts={}, labs=[];
  for(const p of POS){
    const c=DATA.ages[p]; const keep=c.age.map((a,i)=>[a,c.level[i],c.n[i]]).filter(o=>o[0]>=A0&&o[0]<=A1&&o[2]>=15);
    pts[p]=keep;
    el('path',{d:keep.map((o,i)=>(i?'L':'M')+x(o[0]).toFixed(1)+','+y(o[1]).toFixed(1)).join(''),fill:'none',stroke:COL[p],'stroke-width':3.5,'stroke-linecap':'round','stroke-linejoin':'round'},svg);
    keep.filter(o=>o[0]%2===0).forEach(o=>el('path',{d:MARK[p],transform:`translate(${x(o[0]).toFixed(1)} ${y(o[1]).toFixed(1)})`,fill:COL[p],stroke:'var(--ink)','stroke-width':1},svg));
    const last=keep[keep.length-1];
    labs.push([p,x(last[0])+11,y(last[1])+4]);
  }
  labs.sort((a,b)=>a[2]-b[2]); for(let i=1;i<labs.length;i++) if(labs[i][2]-labs[i-1][2]<14) labs[i][2]=labs[i-1][2]+14;
  for(const [p,lx,ly] of labs) el('text',{x:lx,y:ly,class:'lab'},svg).textContent=p;
  const fig=svg.parentNode, cross=el('line',{y1:T,y2:H-B,stroke:'var(--muted)','stroke-width':1,opacity:0},svg);
  const move=ev=>{
    const b=svg.getBoundingClientRect(), px=(ev.touches?ev.touches[0].clientX:ev.clientX)-b.left;
    show(Math.max(0,Math.min(A1-A0,Math.round((px*W/b.width-L)/(W-L-R)*(A1-A0)))));
  }, hide=()=>{hideTip(fig); cross.setAttribute('opacity',0);};
  const show=k=>{ const a=A0+k, b=svg.getBoundingClientRect();
    cross.setAttribute('x1',x(a)); cross.setAttribute('x2',x(a)); cross.setAttribute('opacity',0.6);
    const rows=POS.map(p=>{const o=pts[p].find(q=>q[0]===a); return o?`<span class="d" style="background:${COL[p]}"></span>${p}: ${Math.round(100*o[1])}% of peak`:''}).filter(Boolean).join('<br>');
    tip(fig, `<b>Age ${a}</b><br>${rows||'too few players'}`, x(a)*b.width/W, 20);
  };
  svg.onmousemove=move; svg.ontouchstart=move; svg.ontouchmove=move;
  svg.onmouseleave=hide; arrows(svg,A1-A0+1,show,hide);
}

/* 2b. player value by age, elite / starter / fringe (same for every league size: 10 teams) */
let ppos='WR';
const TIER=[['elite','Elite',''],['starter','Average starter','7 5'],['fringe','Fringe','2 4']];
function drawPlayers(){
  const c=DATA.players.curves[ppos], svg=document.getElementById('playerchart'); svg.innerHTML='';
  const [W,H]=size(svg,340), L=44,R=118,T=14,B=40, A0=22, A1=c.age[c.age.length-1];
  const all=TIER.flatMap(([k])=>c.value[k]); const mx=Math.ceil(Math.max(...all)/100)*100;
  const x=a=>L+(W-L-R)*(a-A0)/(A1-A0), y=v=>T+(H-T-B)*(1-v/mx);
  for(let v=0;v<=mx;v+=100){ el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:'grid'},svg);
    el('text',{x:L-8,y:y(v)+4,'text-anchor':'end'},svg).textContent=v; }
  for(let a=22;a<=A1;a+=2) el('text',{x:x(a),y:H-B+20,'text-anchor':'middle'},svg).textContent=a;
  el('text',{x:(L+W-R)/2,y:H-4,'text-anchor':'middle'},svg).textContent='Age';
  const labs=[];
  for(const [k,name,dash] of TIER){
    const v=c.value[k];
    el('path',{d:c.age.map((a,i)=>(i?'L':'M')+x(a).toFixed(1)+','+y(v[i]).toFixed(1)).join(''),fill:'none',stroke:COL[ppos],'stroke-width':3.5,'stroke-dasharray':dash},svg);
    labs.push([name,x(c.age[c.age.length-1])+6,y(v[v.length-1])+4]);
  }
  labs.sort((a,b)=>a[2]-b[2]); for(let i=1;i<labs.length;i++) if(labs[i][2]-labs[i-1][2]<14) labs[i][2]=labs[i-1][2]+14;
  for(const [n,lx,ly] of labs) el('text',{x:lx,y:ly,class:'lab'},svg).textContent=n;
  const fig=svg.parentNode, cross=el('line',{y1:T,y2:H-B,stroke:'var(--muted)','stroke-width':1,opacity:0},svg);
  const move=ev=>{
    const b=svg.getBoundingClientRect(), px=(ev.touches?ev.touches[0].clientX:ev.clientX)-b.left;
    show(c.age.indexOf(Math.max(c.age[0],Math.min(c.age[c.age.length-1],Math.round(A0+(px*W/b.width-L)/(W-L-R)*(A1-A0))))));
  }, hide=()=>{hideTip(fig); cross.setAttribute('opacity',0);};
  const show=i=>{ const a=c.age[i], b=svg.getBoundingClientRect();
    cross.setAttribute('x1',x(a)); cross.setAttribute('x2',x(a)); cross.setAttribute('opacity',0.6);
    tip(fig, `<b>${ppos}, age ${a}</b><br>`+TIER.map(([k,n])=>`<span class="k">${n}:</span> ${Math.round(c.value[k][i])}`).join('<br>'), x(a)*b.width/W, 20);
  };
  svg.onmousemove=move; svg.ontouchstart=move; svg.ontouchmove=move;
  svg.onmouseleave=hide; arrows(svg,c.age.length,show,hide);
  document.querySelectorAll('#ppos button').forEach(b=>b.setAttribute('aria-pressed', b.dataset.p===ppos));
}
document.querySelectorAll('#ppos button').forEach(b=>b.addEventListener('click',()=>{ppos=b.dataset.p; drawPlayers();}));

/* 3. QB share of all value, four leagues */
function drawQB(){
  const q=DATA.teams[teams].qb, svg=document.getElementById('qbchart'); svg.innerHTML='';
  const rows=[['Normal: 1 QB, 4-pt TDs','standard'],['1 QB, 6-pt TDs','1qb_6pt'],['Superflex, 4-pt TDs','sf_4pt'],['Superflex, 6-pt TDs (this page)','yours']];
  const W=Math.max(300, Math.round(svg.parentNode.clientWidth||720)), narrow=W<560;
  const L=narrow?0:250, rowh=narrow?56:44, H=rows.length*rowh+6; svg.setAttribute('viewBox',`0 0 ${W} ${H}`);
  const xs=v=>L+(W-L-60)*v/0.4;
  rows.forEach(([lab,k],i)=>{
    const v=q[k].qb_share_of_value, yy=i*rowh+(narrow?20:6);
    el('text',{x:0,y:narrow?yy-6:yy+18,class:k==='yours'?'lab':''},svg).textContent=lab;
    el('rect',{x:L,y:yy+2,width:Math.max(4,xs(v)-L),height:22,rx:11,fill:k==='yours'?'var(--accent)':'var(--other)'},svg);
    el('text',{x:xs(v)+8,y:yy+19,class:'lab'},svg).textContent=Math.round(100*v)+'%';
  });
}

/* 4. the test: value by round, predicted vs what 2020-2023 returned */
function drawTest(){
  const t=DATA.teams[teams].test, svg=document.getElementById('testchart'); svg.innerHTML='';
  const [W,H]=size(svg,320), L=44,R=10,T=12,B=40;
  const rd=a=>[0,1,2,3].map(r=>a.slice(r*teams,(r+1)*teams).reduce((s,v)=>s+v,0)/teams);
  const rounds=[], real=['What the 2020-2023 picks returned',t.vs_adp.model.round_real];
  const series=[['This project\'s values',rd(t.charts.model),'var(--accent)'],['KeepTradeCut',rd(t.charts.ktc),'var(--ktc)'],['DynastyProcess',rd(t.charts.standard_sf),'var(--dp)']];
  const mx=Math.ceil(Math.max(...[real,...series].flatMap(s=>s[1]))/50)*50;
  const y=v=>T+(H-T-B)*(1-v/mx), gw=(W-L-R)/4, bw=Math.min(34,(gw-24)/3), pad=Math.min(12,(gw-3*bw-4)/2-3);
  for(let v=0;v<=mx;v+=50){ el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:'grid'},svg);
    el('text',{x:L-8,y:y(v)+4,'text-anchor':'end'},svg).textContent=v; }
  const fig=svg.parentNode;
  for(let r=0;r<4;r++){
    const tw=3*bw+4, gx=L+gw*r+(gw-tw)/2, ry=y(real[1][r]);
    el('text',{x:L+gw*r+gw/2,y:H-B+20,'text-anchor':'middle'},svg).textContent=`Round ${r+1}`;
    series.forEach((s,i)=>el('rect',{x:gx+i*(bw+2),y:y(s[1][r]),width:bw,height:Math.max(1,y(0)-y(s[1][r])),rx:3,fill:s[2]},svg));
    if(bw>=30) series.forEach((s,i)=>{ const v=s[1][r], near=Math.abs(y(v)-9-ry)<11; el('text',{x:gx+i*(bw+2)+bw/2,y:near?ry-9:y(v)-6,'text-anchor':'middle'},svg).textContent=v.toFixed(0); });
    el('rect',{x:gx-pad,y:ry-3.5,width:tw+2*pad,height:7,fill:'var(--page)'},svg);
    el('rect',{x:gx-pad,y:ry-2,width:tw+2*pad,height:4,fill:'var(--real)'},svg);
    const hit=el('rect',{x:L+gw*r,y:T,width:gw,height:H-B-T,fill:'transparent'},svg);
    const show=()=>{const b=svg.getBoundingClientRect(); tip(fig,`<b>Round ${r+1}</b><br>`+[real,...series].map(s=>`<span class="k">${s[0]}:</span> ${s[1][r].toFixed(0)}`).join('<br>'), Math.min((gx+tw)*b.width/W,b.width-230), T);};
    rounds.push(show); hit.addEventListener('mouseenter',show); hit.addEventListener('touchstart',show,{passive:true});
    hit.addEventListener('mouseleave',()=>hideTip(fig));
  }
  arrows(svg,4,k=>rounds[k](),()=>hideTip(fig));
}

function fill(){
  const f=FACTS[teams];
  document.querySelectorAll('[data-f]').forEach(e=>{ e.textContent=f[e.dataset.f]; });
}
const CALC=!!document.getElementById('trade');   // the calculator's page, or the one about testing
function render(){
  fill(); if(!CALC){ drawTest(); return; }
  drawTrade(); drawGaps(); drawPicks(); drawMode(); drawFinishes(); drawTable(); drawHits(); drawAges(); drawPlayers(); drawQB();
}
__TRADE_JS__
/* league settings. Each scoring format is its own file, loaded the first time it's picked */
const HOME = __FORMAT__, SETS = ['teams','ppr','tep'], PICK = {}, LOADED = {};
SETS.forEach(k=>{ PICK[k]=document.getElementById('set-'+k); });
LOADED[HOME.ppr+'|'+HOME.tep] = {data:DATA, facts:FACTS};
if(CALC) usePrices(HOME.ppr,HOME.tep);   // so there are prices even if another scoring fails to load
let shown = {...HOME}, asked = 0, READY;   // READY: the page's first drawing, which a returning league waits for
function saveLeague(u){
  for(const k of SETS) if(shown[k]!==HOME[k]) u.searchParams.set(k,shown[k]); else u.searchParams.delete(k);
}
const PAGES=document.querySelectorAll('a[href^="testing.html"],a[href^="./"]');
async function useLeague(want){
  const me=++asked, key=want.ppr+'|'+want.tep, box=document.querySelector('.league'), fail=document.querySelector('.bar .fail');
  fail.hidden=true;
  try{
    if(!LOADED[key]){
      box.setAttribute('aria-busy','true');
      const res=await fetch(`data/ppr${want.ppr}-tep${want.tep}.json?v=__VERSION__`); if(!res.ok) throw new Error(res.status);
      LOADED[key]=await res.json();
    }
    if(me!==asked) return;
    ({data:DATA, facts:FACTS}=LOADED[key]); if(CALC) usePrices(want.ppr,want.tep);
    shown=want; teams=+want.teams;
  }catch(e){ if(me!==asked) return; fail.hidden=false; }
  box.removeAttribute('aria-busy');
  SETS.forEach(k=>{ PICK[k].value=shown[k]; });
  if(!CALC){ const u=new URL(location.href); saveLeague(u); history.replaceState(null,'',u); }
  // the two pages keep the same settings
  PAGES.forEach(a=>{ const u=new URL(a.href); saveLeague(u); a.href=u; });
  render();
}
SETS.forEach(k=>PICK[k].addEventListener('change',()=>useLeague(Object.fromEntries(SETS.map(j=>[j,PICK[j].value])))));
{ const q=new URLSearchParams(location.search), ok=k=>[...PICK[k].options].some(o=>o.value===q.get(k));
  READY=useLeague(Object.fromEntries(SETS.map(k=>[k, ok(k)?q.get(k):HOME[k]]))); if(CALC) lgReturn(); }
/* folded sections: a chart can only be sized once its section is open, and a link to a section opens it */
document.querySelectorAll('.sec').forEach(d=>d.addEventListener('toggle',()=>{ if(d.open) render(); }));
function openAt(hash){
  if(CALC&&/^#(test|method)$/.test(hash)){ location.replace('testing.html'+hash); return; }   // these moved there in December 2026
  const s=hash&&hash.length>1&&document.getElementById(hash.slice(1)), d=s&&s.querySelector('.sec');
  if(d) d.open=true; if(s) requestAnimationFrame(()=>s.scrollIntoView());
}
document.querySelectorAll('.jump a[href^="#"],#menu a[href^="#"]').forEach(a=>a.addEventListener('click',e=>{ e.preventDefault(); history.replaceState(null,'',a.hash); document.getElementById('menu').open=false; openAt(a.hash); }));
document.addEventListener('click',e=>{ if(!e.target.closest('#menu')) document.getElementById('menu').open=false; });
if(location.hash) openAt(location.hash);
/* the verdict stays on screen while you edit a trade on a phone */
if(CALC){ const mini=document.getElementById('mini'), seen={}, io=new IntersectionObserver(es=>{ es.forEach(e=>{seen[e.target.id]=e.isIntersecting;}); mini.hidden=!(seen.trade&&!seen.tsay); });
  io.observe(document.getElementById('trade')); io.observe(document.getElementById('tsay'));
  mini.addEventListener('click',()=>document.querySelector('.beam').scrollIntoView({block:'center'})); }
let rt; window.addEventListener('resize',()=>{clearTimeout(rt); rt=setTimeout(render,150);});
"""


# the same shapes as MARK in the page script
MARKS = {"QB": "M-5 0A5 5 0 1 0 5 0A5 5 0 1 0 -5 0Z", "RB": "M-4.6-4.6H4.6V4.6H-4.6Z",
         "WR": "M0-5.8L5.6 4.4H-5.6Z", "TE": "M0-6.2L6.2 0L0 6.2L-6.2 0Z"}


def F(k: str) -> str:
    return f'<span class="num" data-f="{k}"></span>'


def build(theme: str = None) -> str:
    th = THEMES[theme or THEME]
    page = json.loads((OUT / "page_data.json").read_text())
    summ = json.loads((OUT / "summary.json").read_text())
    base = payload(page, summ, settings.DEFAULT_FORMAT)
    cnt = summ["counts"]

    ppr0, tep0 = settings.DEFAULT_FORMAT
    options = lambda items, chosen: "".join(
        f'<option value="{v}"{" selected" if v == chosen else ""}>{name}</option>' for v, name in items)

    def fold(sid, title, take):
        """The start of a folded section: heading and one-line answer showing, the rest a tap away."""
        return (f'<section id="{sid}"><details class="sec"><summary><span><h2>{title}</h2><span class="take">{take}</span></span></summary><div>')

    def age_card(p, name):
        k = p.lower()
        return (f'<div class="age"><h3><svg class="mk" viewBox="-8 -8 16 16" aria-hidden="true"><path d="{MARKS[p]}" fill="var(--{k})"/></svg>{name}</h3><dl>'
                f'<dt>Best years</dt><dd data-f="prime_{k}"></dd>'
                f'<dt>Drops 5%+ a year from</dt><dd data-f="decline_{k}"></dd>'
                f'<dt>Sell by</dt><dd data-f="sell_{k}"></dd></dl></div>')

    pp = json.loads((ROOT / "backtest" / "pick_prices.json").read_text())
    rd = lambda who: round(pp["level"]["rounds"][who][1])
    po = json.loads((ROOT / "backtest" / "player_order.json").read_text())
    nw = json.loads((ROOT / "backtest" / "news.json").read_text())
    nm = lambda span, way: f"{nw['all years'][span][way]['miss']:.0f}"
    offseason = "from January to the next season's first lists"
    tried = [
        ("Pick values built from actual results", "Worked",
         f"Off by {F('mae_ours')} points above replacement (over three seasons) per pick, on average, against what the 2020-2023 picks returned, against "
         f"{F('mae_std')} for DynastyProcess's superflex chart. KeepTradeCut did about as well or a little better (next row)."),
        ("Beating KeepTradeCut's pick values", "Not yet",
         f"KeepTradeCut missed by {F('mae_ktc')} when its prices are read the way this calculator reads prices, where 5,000 stands for a quarter of 10,000. "
         f"An earlier version of this page took its prices at face value, where it misses by {F('mae_ktc_plain')}, and called it too flat. That wasn't a fair reading."),
        ("A price scale built from past seasons", "Worked",
         f"On seasons that weren't used to build it, it missed by less than KeepTradeCut's scale and DynastyProcess's values."),
        ("Our own pick prices in the calculator", "Better, not settled",
         f"The calculator used to price picks by where FantasyPros ranks them. Over the 2012-2023 drafts that undersold second-rounders: they brought {rd('real')} points above a free player "
         f"over three seasons, and players at the same price brought {rd('fantasypros')}. Our own prices came to {rd('ours')}. Pick by pick, though, these two and KeepTradeCut all miss by about {pp["level"]["ours"]["miss"]:.0f} points, "
         "because a single pick is mostly luck. These drafts also helped build our prices, so it isn't a fresh test."),
        ("Our own order for players", "No clear gain below 150th, worse at the top",
         f"We ranked players by age, position, draft pick, usage and efficiency, and compared that with FantasyPros's list from each January from 2020 to 2026. "
         f"Of the players FantasyPros had below 150th, its next 120 went on to bring {po['lower']['by_share']['0']['all']:.1f} points each above a free player. With our numbers as half of the order it was {po['lower']['by_share']['0.5']['all']:.1f}. "
         "Most of that gain is from one year, 2021, and the last two years were level. "
         f"In the first 150 our numbers alone missed by {po['upper']['1']['miss']:.0f} points a player and FantasyPros by {po['upper']['0']['miss']:.0f}. Counting ours for a quarter brought it to {po['upper']['0.25']['miss']:.0f}, a small gain. "
         "These seasons also helped set the details, so it isn't a fresh test. On this page that quarter is mixed with the AI review, and that exact mix can't be tested."),
        ("Moving prices with the news ourselves", "As good as FantasyPros, not better",
         f"Prices used to move whenever FantasyPros's rankings did. Now we read jobs, injuries, playing time and points ourselves. On FantasyPros's lists since 2021 we moved prices both ways, then looked at what players went on to score. "
         f"From one month to the next, both missed by {nm('a month apart', 'news')} points a player. From January to the next season's first lists ours missed by {nm(offseason, 'news')} and FantasyPros by {nm(offseason, 'fantasypros')}, which is too close to call. "
         f"For rookies before their first game FantasyPros did better: its top 24 brought {nw['rookies']['before week 1']['fantasypros']:.0f} points each and ours {nw['rookies']['before week 1']['ours']:.0f}. So new players still start at its price. "
         "We learned how much news matters from FantasyPros's old lists, so we may share its habits."),
        ("Charging extra for a pile of players", "Not clear enough",
         f"We replayed {po['piles']['trades']:,} made-up trades of a star for one to six lesser players at the same total price. When lineups went by last year's points, the side with four or more extra players did worse. "
         "When every lineup was the best possible, it didn't. Real managers are somewhere between, so the calculator adds no extra charge."),
        ("A minimum value for late picks", "Dropped",
         "The old curve levelled off, which made late picks look better than they were. The new one keeps falling. It fitted the older drafts better, and then the 2024 and 2025 drafts too."),
        ("Real rookie drafts from before 2020", "Didn't help",
         "MyFantasyLeague has a few real drafts a year for some older classes. Using their order instead of the rebuilt one made the values no better."),
        ("DynastyProcess's shape", "Too steep",
         f"It makes a first worth about {F('fs_std')} seconds. Mid and late picks are worth much more than that."),
        ("Early firsts", "Were too low",
         f"The 2020-2023 first-rounders did {F('r1_gap')}% better than this project's values expected. "
         "Rookie receivers now score sooner than they did in the 2010s, and real drafters pick better than the "
         "rebuilt draft order. The values now include the 2022 and 2023 drafts, which moves more value to the top few "
         "picks. They may still be a little low."),
        ("Ranking rookies from NFL draft pick, position and age", "A little worse than real drafters",
         f"Players taken by real rookie drafts scored {F('taken_adp')} points above replacement per pick over three "
         f"years, against {F('taken_board')} for the model's own board. Drafters know things the NFL pick doesn't: "
         "landing spot, college production, the depth chart."),
        ("Adding position and age to the pick number", "Didn't help",
         f"For single players, the pick slot alone ranked outcomes better (agreement {F('corr_chart')} out of 1) "
         f"than a guess from position, NFL pick and age ({F('corr_model')}). The pick already carries that information."),
        ("Age curves", "Held up",
         "Fitted on seasons up to 2019 they give almost the same peak and sell-by ages as with every season to 2025, "
         "so they aren't a quirk of one era."),
        ("Valuing current players on similar players' history", "Worked, with gaps",
         f"Ranked the next six seasons better than current scoring alone ({F('agree')} against "
         f"{F('agree_base')}). It still undersells the very best and the youngest players, and oversells fringe ones."),
        ("An extra age penalty for old quarterbacks", "Not needed",
         f"Quarterbacks 33 and over in 2016-2019 scored {F('old_qb')}% of what the history said."),
        ("Rookie age as a tiebreaker", "Barely matters",
         "Tuned on 2010-2019 with the default scoring, a rookie's age only helped rank players at 10 teams, and only slightly. At 12 and 14 teams "
         "the board ignores it."),
    ]
    tried_rows = "".join(f'<tr><th scope="row">{a}</th><td><span class="verdict">{b}.</span>{c}</td></tr>'
                         for a, b, c in tried)

    fc = json.loads((ROOT / "backtest" / "final_check.json").read_text())
    m = lambda who, top: round(sum(c["miss"][who][top] for c in fc["players"].values()) / len(fc["players"]))
    scale_rows = "".join(f'<tr><th scope="row">{name}</th><td class="n">{m(who, "24")}</td><td class="n">{m(who, "150")}</td></tr>' for name, who in (
        ("This page's scale", "ours"), ("KeepTradeCut's scale", "ktc"), ("DynastyProcess's values", "dynastyprocess")))
    pk = lambda who: " and ".join(f'{c["miss"][who]:.1f}' for c in fc["picks"].values())
    scale_test = f"""<section id="scale-test" class="plain"><h2>Did the price scale hold up?</h2>
<p class="why">A price scale says how much more the best player is worth than the 24th or the 100th. On seasons that weren't used to build it, this page's scale missed by less than KeepTradeCut's and DynastyProcess's.</p>
<div class="read"><p>These seasons were set aside until every choice was made, and the check was written down first. The scale was built only from results up to 2023. Then it was checked on players ranked after the 2023, 2024 and 2025 seasons, over the seasons since, with 2026 nearly finished.
The numbers are the average miss in points above a free player, so lower is better. All three are put on the same total first, so only their shape is compared. KeepTradeCut's prices are squared, as explained above.</p>
<p>One correction. The first version of this scale, live from 30 December 2026, had a mistake: when it ranked a player's season, it could see that same player's other seasons, which gave away part of his future. That made the very best players look too far ahead of everyone else. It's fixed here, and this check was run again after the fix.</p></div>
<div class="scroll"><table style="max-width:680px"><thead><tr><th>Scale</th><th class="n">Top 24 players</th><th class="n">Top 150</th></tr></thead><tbody>{scale_rows}</tbody></table></div>
<div class="read" style="margin-top:18px"><p>It isn't settled. This rests on three rankings, and the other sites' prices are today's, not what they said back then. Across the 12 seasons from 2011 to 2022, it beat DynastyProcess for the top 24, but KeepTradeCut was about as close.</p>
<p>The pick values had their own final check, on the 2024 and 2025 drafts with 10 teams and full PPR. They missed by {pk("new_curve")} points a pick, against {pk("old_curve")} for this page's earlier curve and {pk("ktc")} for KeepTradeCut. That's better than before, but KeepTradeCut is still slightly ahead.</p></div></section>"""

    link = lambda items: "".join(f'<a href="{h}">{t}</a>' for h, t in items)
    menu = lambda items: ('<details id="menu"><summary aria-label="Sections"><svg viewBox="0 0 18 18" width="18" height="18" aria-hidden="true">'
        '<path d="M1 3.5h16M1 9h16M1 14.5h16" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/></svg><span class="wide">Sections</span></summary>'
        f'<nav aria-label="Sections">{link(items)}</nav></details>')
    main_nav = [("#picks", "Picks"), ("#gaps", "KeepTradeCut"), ("#ages", "Ages"), ("#players", "Stars"), ("#qb", "Quarterbacks"), ("testing.html", "Testing")]
    test_nav = [("./", "Calculator"), ("#test", "Picks"), ("#scale-test", "Price scale"), ("#players-test", "Ageing"), ("#score", "Keeping score"), ("#method", "Scoring")]
    header = f"""<div class="wrap">
<header class="top"><div class="home"><h1>Superflex dynasty trades and rookie picks</h1><a class="by" href="https://hughod.com/">by Hugh O'Donnell</a></div><span class="right"><a class="code" href="{REPO}">code on GitHub</a>
<button type="button" id="theme"><svg class="if-light" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z"/></svg><svg class="if-dark" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg><span class="txt"><span class="if-light">Dark</span><span class="if-dark">Light</span><span class="wide"> mode</span></span></button></span></header>
"""
    bar = f"""<div class="bar"><div class="league" role="group" aria-label="Your league">
<label><span>League size</span><select id="set-teams">{options([(t, t) for t in settings.TEAM_SIZES], settings.DEFAULT_TEAMS)}</select></label>
<label><span>Points per catch (PPR)</span><select id="set-ppr">{options([(f"{x:g}", PPR_NAME[x]) for x in settings.PPR_OPTIONS], f"{ppr0:g}")}</select></label>
<label><span class="two">Tight end bonus<br>(TE premium)</span><select id="set-tep">{options([(f"{x:g}", f"+{x:g}" if x else "None") for x in settings.TE_BONUS_OPTIONS], f"{tep0:g}")}</select></label>
</div><p class="fail" role="alert" hidden>That scoring didn't load. Check your connection and try again.</p>
"""
    footer = f"""<footer><details class="tap"><summary>Where the data comes from</summary><div><p>Stats, draft picks and birthdates come from <a href="https://github.com/nflverse/nflverse-data">nflverse</a>
({cnt['player_seasons']:,} QB/RB/WR/TE seasons, {cnt['drafted']:,} drafted players 2010-2026). Rookie draft ADP comes from
<a href="https://api.myfantasyleague.com/2024/export?TYPE=adp&amp;IS_KEEPER=R&amp;JSON=1">MyFantasyLeague</a>. Player ID links and
DynastyProcess's pick chart come from <a href="https://github.com/dynastyprocess/data">DynastyProcess</a>. KeepTradeCut's values
are only shown for comparison. They were copied by hand from <a href="https://keeptradecut.com/dynasty-rankings">keeptradecut.com</a> on 30 November 2026.</p></div></details>
<p>The code, the data and the full write-up are <a href="{REPO}">on GitHub</a>. More of my projects are at <a href="https://hughod.com/">hughod.com</a>.</p></footer>
"""

    main = f"""{header}<div class="intro"><p>This is about dynasty fantasy football, where you keep players for years and can trade future draft picks. This page checks if a trade is fair. <a href="https://hughod.com/notes/dynasty.html">What is this?</a></p>
<p class="muted">In superflex you can start two quarterbacks, so they're worth more.</p></div>
{bar}<nav class="jump" aria-label="Sections">{link(main_nav)}</nav>
{menu([("#trade", "Trade")] + main_nav)}
<button type="button" id="mini" hidden></button></div>

{trade.html()}
<section id="picks">
<div class="read">
<h2>What each rookie pick is worth</h2>
<p class="why">Each year, dynasty leagues draft the new NFL players (rookies). The 1.01 (round 1, pick 1) is worth the most, so every other pick is shown as a percentage of it. Going by what the players taken there scored, a 2.01 is worth {F('v201')}% and a 3.01 is worth {F('v301')}%.</p>
</div>
<div class="switch inline" id="mode" role="group" aria-label="Whose point of view"><span>View as</span>
<button type="button" data-mode="index" aria-pressed="true">Whole career</button>
<button type="button" data-mode="index_now" aria-pressed="false">Contender</button>
<button type="button" data-mode="index_later" aria-pressed="false">Rebuilder</button></div>
<div class="read">
<p class="modetip note" data-mode="index">Every season of the player's career counts, later ones a bit less.</p>
<p class="modetip note" data-mode="index_now" hidden><b>Contender:</b> only the rookie's first two seasons count, since that's
the window you're trying to win in. Rookies rarely help straight away outside the top few picks, so mid and late picks are
worth more to you as trade chips for proven players than as picks.</p>
<p class="modetip note" data-mode="index_later" hidden><b>Rebuilder:</b> only year 3 onward counts, when most rookies have
grown into their roles. Value falls off more gently, so a pile of second and third-rounders is worth more to you than one late first.</p>
</div>
<figure><svg id="pickchart" class="chart" viewBox="0 0 720 360" role="img" aria-label="Rookie pick value by pick as a share of a 1.01, with the likely range"></svg><div class="tip" aria-live="polite"></div>
<div class="legend small"><span><i style="border-color:var(--accent)"></i>Pick value</span><span><i style="border-color:var(--accent);border-width:12px;opacity:.2"></i>Likely range</span></div></figure>
<p class="note under">The shaded band is the likely range. It's wide because it rests on only 14 drafts. Tap or hover for any pick.</p>
<details class="tap"><summary>How the range is worked out</summary><div><p class="note">The line is built from what the players taken at each pick went on to score. For the band, the 14 drafts were drawn again at random 200 times, and it covers the middle 80% of the results. One or two stars can move a pick a lot, and the band can't cover the game itself changing. You can also step through the chart with the arrow keys.</p></div></details>
<h3 style="margin:38px 0 0">The same values as trades</h3>
<p class="note" style="margin:4px 0 0">Each seesaw is roughly an even swap on past results.</p>
<div class="eq" id="eq"></div>
<details class="tap"><summary>Why the calculator can differ a little</summary><div><p class="note">Both use the same drafts, and both add up points. But the calculator counts a rookie's first six seasons and this counts whole careers, so it can land a pick or two away.</p></div></details>
<h3 style="margin:44px 0 6px">Every pick</h3>
<p class="note"><b>Points</b> are the average per season in years 1 to 3. <b>Starter season</b> is the chance of at least one season good enough to start in those years. The bar shows which positions usually go at that pick.</p>
<div class="picks"><table id="picktable"><thead><tr><th>Pick</th><th>% of a 1.01</th><th>Points a season</th><th>Starter season</th><th>Usually</th><th>Best and worst taken here</th></tr></thead><tbody></tbody></table></div>
<button type="button" class="showall" id="showall" aria-controls="picktable" aria-expanded="false"></button>
<details class="tap"><summary>More about this table</summary><div><p class="note">The averages include players who never made it. Best and worst are from the 2010-2023 drafts. The draft order before 2020 is rebuilt, because there are too few real rookie drafts from then. From 2020 it's real.</p></div></details>
<div class="more">
<details><summary>The first pick of each round, and how sure it is</summary><div>
<div class="vs">
<div><p class="lbl">The <span data-f="last1_label"></span> is worth</p><div class="big"><i data-w="last1" aria-hidden="true"></i><b><span data-m="last1"></span>%<small> of a 1.01</small></b></div><p class="was">Likely <span data-k="last1"></span></p></div>
<div><p class="lbl">The 2.01 is worth</p><div class="big"><i data-w="first2" aria-hidden="true"></i><b><span data-m="first2"></span>%<small> of a 1.01</small></b></div><p class="was">Likely <span data-k="first2"></span></p></div>
<div><p class="lbl">The 3.01 is worth</p><div class="big"><i data-w="first3" aria-hidden="true"></i><b><span data-m="first3"></span>%<small> of a 1.01</small></b></div><p class="was">Likely <span data-k="first3"></span></p></div>
<div><p class="lbl">The 4.01 is worth</p><div class="big"><i data-w="first4" aria-hidden="true"></i><b><span data-m="first4"></span>%<small> of a 1.01</small></b></div><p class="was">Likely <span data-k="first4"></span></p></div>
</div>
<div class="read">
<p><b>Where the numbers come from.</b> Players taken at 1.01 averaged {F('pts101')} fantasy points a season in their first
three years, and {F('hit101')}% had at least one season good enough to start every week in a <span data-f="teams"></span>-team
league. At 2.01 it was {F('pts201')} points and {F('hit201')}%, and at 4.01 {F('pts401')} points and {F('hit401')}%. Value
counts each player's whole career, with later seasons counting a bit less.</p>
</div>
</div></details>
<details><summary>The same picks as positional finishes</summary><div>
<div class="read"><p class="note">Points can feel abstract, so here is the same thing as where the players finished at their position
each season (QB1, RB8, WR24 and so on). A <b>starter finish</b> means top 12 for quarterbacks and tight ends, top 24 for running
backs and receivers. Players who never played count as unranked. This table uses the 2010-2021 drafts, so every player has had at least five seasons.</p></div>
<p class="swipe">Swipe the table sideways for more columns.</p>
<div class="scroll"><table id="finish" class="grid4"><thead><tr><th>Pick</th><th>% of a 1.01</th><th>Starter finish as a rookie</th><th>Starter finish in years 1-3</th><th>Ever top 12 at his position</th><th>Ever top 5</th><th>Typical best finish at his position</th><th>Starter seasons, first 10 years</th></tr></thead><tbody></tbody></table></div>
<div class="read" style="margin-top:18px"><p>This tells much the same story as the points values. The biggest drop is inside the first round, and it's gentle after that.
Neighbouring picks can swap places, because each one rests on only 12 drafts.</p></div>
</div></details>
<details><summary>How each position develops</summary><div>
<p class="note">Typical (median) finish at the position for first and second-round picks: as a rookie, best season in years 1 to 3,
and best season ever. Number of players in brackets.</p>
<div class="scroll"><table id="develop" class="grid4" style="max-width:720px"><thead><tr><th></th><th>Rookie year</th><th>Best in years 1-3</th><th>Best ever</th><th>Ever top 5</th></tr></thead><tbody></tbody></table></div>
</div></details>
<details><summary>Hit rate by round and position</summary><div>
<p class="note">Share of picks with at least one starter-level season in years 1 to 3, 2010-2023 drafts. Number of picks in brackets.</p>
<div class="scroll"><table id="hits" class="grid4" style="max-width:640px"><thead><tr><th></th><th>QB</th><th>RB</th><th>WR</th><th>TE</th></tr></thead><tbody></tbody></table></div>
</div></details>
</div>
</section>
{gaps.html()}
{fold("ages", "When positions peak, and when to sell", f"Sell running backs by {F('sell_rb')}, receivers by {F('sell_wr')}, tight ends by {F('sell_te')} and quarterbacks by {F('sell_qb')}.")}
<div class="read">
<p>Each line shows how a player's scoring changes with age, compared with his own best. It's built from every
QB, RB, WR and TE season from 2010 to 2025. Players who drop out of the league count too. If only the
players who lasted were counted, old players would look better than they are.</p>
</div>
<figure><svg id="agechart" class="chart" viewBox="0 0 720 340" role="img" aria-label="Scoring by age as a share of peak, by position"></svg><div class="tip" aria-live="polite"></div>
</figure>
<div class="ages">{age_card("QB", "Quarterbacks")}{age_card("RB", "Running backs")}{age_card("WR", "Receivers")}{age_card("TE", "Tight ends")}</div>
<div class="read" style="margin-top:26px">
<p><b>Sell by</b> is the first age where keeping a fantasy-relevant player two more seasons is expected to cost more than a
fifth of his scoring, with the chance he falls out of the league included. Running backs reach it at {F('sell_rb')},
receivers at {F('sell_wr')}, tight ends at {F('sell_te')}. Quarterbacks lose a few percent a year through their early
thirties and don't hit it until {F('sell_qb')}. Fitted only on seasons up to 2019, the sell-by ages come out as
{F('selltrain_rb')}, {F('selltrain_wr')}, {F('selltrain_te')} and {F('selltrain_qb')}, so the pattern isn't new.</p>
</div>
<div class="more"><details><summary>How age feeds into the pick values</summary><div class="read">
<p>This feeds into the pick values. Each player's value counts his first five seasons as played, then projects seasons
six to ten from his age and these curves. For first and second-rounders, that later stretch is {F('tail_rb')}% of a
running back's value, {F('tail_qb')}% of a quarterback's, {F('tail_wr')}% of a receiver's and {F('tail_te')}% of a tight end's.
Tight ends start slowly and last, while running backs give most of what they'll give early. Later seasons
count for less (each year out is worth 85% of the one before), because a lot changes in five years.</p>
</div></details></div>
</div></details></section>

{fold("players", "Stars age differently", f"An elite receiver keeps at least half his value until {F('half_wr_elite')}. An elite running back is down to half by {F('half_rb_elite')}.")}
<div class="read">
<p>The age curves above follow the typical player. A player already in the league is valued here on what similar
players went on to score. "Similar" means the same position, close in age, close in how much he's scoring above a free
pickup (this season, plus half of last season), and a similar NFL draft slot. Comparing on scoring level is what lets
an elite receiver age differently from an average one. Injuries, benchings and retirements are already in that history,
so there's no separate age penalty on top.</p>
<p>The chart shows a player's value over his next six seasons (points above replacement, later seasons counting less), at
each age, for three kinds of player: one scoring like the 2nd or 3rd-best at his position in recent seasons (elite), one
like a middle-of-the-pack starter, and one like the last few starters (fringe). It uses the default 10 teams.</p>
</div>
<div class="switch inline" id="ppos" role="group" aria-label="Position">{''.join(f'<button type="button" data-p="{p}" aria-pressed="false">{p}</button>' for p in ("QB", "RB", "WR", "TE"))}</div>
<figure><svg id="playerchart" class="chart" viewBox="0 0 720 340" role="img" aria-label="Value over the next six seasons by age, for elite, average and fringe players at one position"></svg><div class="tip" aria-live="polite"></div>
</figure>
<div class="read" style="margin-top:22px">
<p><b>Receivers</b> are where talent changes the curve most. An elite receiver keeps at least half his value until
{F('half_wr_elite')}, while an average starter is down to half by {F('half_wr_starter')}.
<b>Running backs</b> don't get that: elite or not, value halves somewhere between {F('half_rb_fringe')} and {F('half_rb_elite')}.
The good ones just start higher. <b>Tight ends</b> are the odd ones out. The elite ones peak around
{F('peak_te_elite')} and hold most of their value into their early thirties, while an average starter
halves by {F('half_te_starter')}. Only a handful of elite tight ends exist, so this one leans on few players.
<b>Quarterbacks</b> hold their value longest, well into their thirties. Very few have started past 36, so the far end of that line
leans on a handful of names like Brady and Brees.</p>
</div>
</div></details></section>

{fold("qb", "The superflex QB bump", f"Quarterbacks hold {F('share_yours')}% of all the value in superflex, against {F('share_std')}% in a normal league.")}
<div class="read">
<p>A player's value is how much he outscores the best player nobody started: the one you could pick up for free.
In a normal <span data-f="teams"></span>-team league (1 QB, 4-point passing TDs) only <span data-f="teams"></span>
quarterbacks start, so the free one is decent: about {F('repl_qb_std_pw')} points a week. In superflex the extra spot always
goes to a quarterback, so <span data-f="qbs_started"></span> start, and the best free one scores about {F('repl_qb_yours_pw')} a week,
even with 6-point TDs.</p>
</div>
<div class="facts">
  <div class="fact"><p class="lbl">The 12th-best QB scores this many more points a week than a free one</p><div class="big">+<span data-f="qb12_yours"></span></div><p>In a normal league: +<span data-f="qb12_std"></span>.</p></div>
  <div class="fact"><p class="lbl">The 6th-best QB, points a week over a free one</p><div class="big">+<span data-f="qb6_yours"></span></div><p>Normally +<span data-f="qb6_std"></span>. Here that's as much as the <span data-f="qb6_wr"></span> receiver.</p></div>
  <div class="fact"><p class="lbl">Share of all the league's value that belongs to quarterbacks</p><div class="big"><span data-f="share_yours"></span>%</div><p>In a normal league: <span data-f="share_std"></span>%.</p></div>
</div>
<h3 style="margin:40px 0 10px">Share of all value that belongs to quarterbacks</h3>
<figure><svg id="qbchart" class="chart" viewBox="0 0 720 180" role="img" aria-label="Quarterbacks' share of all points above replacement in four league types"></svg></figure>
<div class="read" style="margin-top:18px">
<p>Most of the bump comes from the second QB slot (<span data-f="share_std"></span>% to <span data-f="share_sf4"></span>%).
Six-point passing TDs add a bit more on their own (to <span data-f="share_6pt"></span>%), and the two together reach
<span data-f="share_yours"></span>%. That's why quarterbacks fill about <span data-f="qb_r1_board"></span>% of the first round
in these pick values. In real rookie drafts, a mix of 1QB and superflex leagues, it's <span data-f="qb_r1_adp"></span>%.
Charts built for one-QB leagues miss most of this.</p>
<p>Superflex quarterbacks are a long-term asset too. They hold value into their thirties, which is the gap between the
QB line and the others on the age chart.</p>
</div>
</div></details></section>

<section id="testing"><a class="onward" href="testing.html"><span><h2>How this was tested, and what didn't work</h2>
<span class="take">On drafts it had never seen, the pick values were off by {F('mae_ours')} points a pick. Early firsts came out too low, and KeepTradeCut, read fairly, was off by {F('mae_ktc')}.</span></span></a></section>
{footer}</div>"""

    testing = f"""{header}<p class="lede">How the values were tested, and what didn't work.</p>
{bar}<nav class="jump" aria-label="Sections">{link(test_nav)}</nav>
{menu(test_nav)}</div>
<section id="test" class="plain"><h2>Did the pick values hold up?</h2><p class="why">On drafts it had never seen, the pick values missed by {F('mae_ours')} points a pick on average over three seasons. KeepTradeCut missed by {F('mae_ktc')} and DynastyProcess by {F('mae_std')}. Early firsts came out too low.</p>
<div class="read">
<p>The pick values use the 2010-2023 drafts. For this test they were rebuilt from the 2010-2019 drafts only, then checked on
the 2020-2023 drafts, which they had never seen, over those players' first three seasons. Each test pick went to the player real rookie drafts took there
(MyFantasyLeague ADP, thousands of leagues a year). KeepTradeCut's and DynastyProcess's values are scaled to the same total, so
only their shape is compared: how much a 3rd is worth next to a 1st. One caveat: their values are today's prices, used here
to judge older classes, so they may already know how those drafts turned out.</p>
<p>KeepTradeCut's prices aren't meant to be added up, because its calculator gives the best piece in a trade a bonus. So they're read here the way this calculator reads its own prices: 5,000 stands for a quarter of 10,000, not half.
At face value it would miss by {F('mae_ktc_plain')}. An earlier version of this page used that number and called KeepTradeCut too flat, which wasn't fair to it.</p>
</div>
<p class="axis">Points above replacement per pick, first three seasons. The purple line is what really happened, and the bars are what each source expected.</p>
<figure><svg id="testchart" class="chart" viewBox="0 0 720 320" role="img" aria-label="Average value per pick by round: what 2020-2023 returned, this project's values, KeepTradeCut and DynastyProcess"></svg><div class="tip" aria-live="polite"></div>
<div class="legend"><span><b class="real"></b>What the 2020-2023 picks returned</span><span><b style="background:var(--accent)"></b>This project's values</span><span><b style="background:var(--ktc)"></b>KeepTradeCut</span><span><b style="background:var(--dp)"></b>DynastyProcess</span></div></figure>
<div class="read" style="margin-top:22px">
<p class="note">That result rests on four draft classes, so treat it as encouraging, not settled. The test looks at three seasons, while the other two price whole careers.</p>
<p>DynastyProcess's chart puts almost all the value in the first round and third and fourth-rounders near zero. The 2020-2023 third round returned {F('r3_real')} points above replacement per pick. This project expected
{F('r3_ours')}, KeepTradeCut {F('r3_ktc')} and DynastyProcess {F('r3_std')}. In the first round the real number was {F('r1_real')}, this project expected {F('r1_ours')}
and KeepTradeCut {F('r1_ktc')}. The first round did {F('r1_gap')}% better than expected. That's why the pick values now include the 2022 and 2023 drafts too.</p>
<p>An early read on the 2024 and 2025 classes points the same way. Their first-rounders were {F('early_r1_real')} points above
replacement as rookies, against {F('early_r1_exp')} for 2010-2019 first-rounders.</p>
</div>
<h3 style="margin:40px 0 10px">What worked and what didn't</h3>
<div class="scroll" id="tried"><table class="tried">{tried_rows}</table></div>
<div class="more"><details><summary>How the older classes' rookie drafts were rebuilt</summary><div class="read">
<p class="note">There's no usable rookie ADP before 2020, so each class was
ranked by what earlier players with the same position, NFL draft pick and age went on to be worth in this format. The ranking
is learned from the other classes, never the class itself. This order agrees with real 2020-2025 drafts on the same round
only {F('same_round')}% of the time. It is the weakest part of the project, and part of why early firsts come out low.</p>
</div></details></div>
</section>
{scale_test}
<section id="players-test" class="plain"><h2>Did the player ageing hold up?</h2><div class="read">
<p>Fitted on seasons up to 2015 and checked on 2016-2019, against what players actually scored in the
six seasons after. It ranked players better than going on current scoring alone (agreement {F('agree')} against
{F('agree_base')}, out of 1). Among weekly starters, it scored {F('agree_top')} against {F('agree_top_base')}.
It missed in three places. The three best at each position did {F('miss_top')}% better than it
expected, and the fringe players {F('miss_fringe')}% worse. Players aged 24 and under beat it by
{F('miss_young')}%, and players 29 and over fell {F('miss_older')}% short. The game has got younger since
2010-2015, so lean younger than these numbers. Quarterbacks aged 33 and over came in {F('old_qb_off')}
what it expected ({page['players']['test']['n_old_qb']} seasons), so the history doesn't support marking old quarterbacks down further.</p>
</div></section>
{gaps.score()}
<section id="method" class="plain"><h2>How it's scored</h2><p class="why">The scoring rules behind every number here.</p>
<div class="read">
<p>Every season is scored with the settings at the top of the page (now {F('scoring')}) and 6-point passing TDs, in a superflex
lineup (QB, 2 RB, 3 WR, TE, 2 flex, superflex). A player's value is points above the best player nobody started, so a bench season
counts as zero. The pick values use the 2010-2023 drafts, and every draft counts the same. For 2022 and 2023, seasons that haven't
been played yet are estimated from how similar players aged. Counting recent drafts more was tried, and
it made the player-by-player test slightly worse. Most findings don't depend on those details: with 4-point passing TDs, quarterbacks' share of value only drops from
<span data-f="share_yours"></span>% to <span data-f="share_sf4"></span>%. The code has the rest of the settings in one file, so any other format means changing that file and re-running.</p>
</div></section>
{footer}</div>"""


    home = {"teams": str(settings.DEFAULT_TEAMS), "ppr": f"{ppr0:g}", "tep": f"{tep0:g}"}
    folder = DOCS / "data"
    folder.mkdir(parents=True, exist_ok=True)
    version = hashlib.md5()
    for f in sorted((OUT / "formats").glob("*.json")):
        j = json.loads(f.read_text())
        fmt = tuple(float(x) for x in f.stem.replace("ppr", "").replace("tep", "").split("-"))
        text = json.dumps(payload(j["page"], j["summary"], fmt), separators=(",", ":"), allow_nan=False)
        (folder / f.name).write_text(text)
        version.update(text.encode())
    js = lambda parts: (JS.replace("__TRADE_JS__", parts).replace("__FORMAT__", json.dumps(home))
          .replace("__VERSION__", version.hexdigest()[:8])     # so browsers don't mix an old file with a new page
          .replace("__DATA__", json.dumps(base["data"])).replace("__FACTS__", json.dumps(base["facts"])))

    def write(name, body, script, title, about):
        url = SITE + ("" if name == "index.html" else name)
        (DOCS / name).write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#ffffff">
<script>{THEME_JS}</script>
<title>{title} | Hugh O'Donnell</title>
<meta property="og:title" content="{title}"><meta property="og:description" content="{about}"><meta property="og:image" content="{SITE}og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:url" content="{url}"><meta property="og:type" content="website"><meta name="twitter:card" content="summary_large_image">
<meta name="description" content="{about}">
<link rel="canonical" href="{url}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?{th['css']}&display=swap">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Cellipse cx='16' cy='16' rx='13' ry='8' fill='%23d40c78' transform='rotate(-35 16 16)'/%3E%3C/svg%3E">
<style>{theme_css(th)}
{CSS}{trade.CSS}{gaps.CSS}</style></head><body>{body}
<script>{script}</script></body></html>""")

    DOCS.mkdir(exist_ok=True)
    write("index.html", main, js(trade.js() + gaps.js()), "Superflex dynasty trades and rookie picks",
          "Superflex dynasty trade calculator. Load your Sleeper league, and see what every rookie pick has actually returned.")
    write("testing.html", testing, js(""), "How the dynasty values were tested",
          "How the rookie pick values and age curves were tested on seasons they never saw, and what didn't work.")
    return str(DOCS / "index.html")
