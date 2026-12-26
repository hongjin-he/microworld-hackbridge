"""Draw the three rules side by side, medians over many synthetic markets:

  python plot_groups.py              writes docs/groups_en.png and docs/groups_zh.png
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from microworld_demo import make_market
from run_groups import groups, play

SHOWN = 26   # rounds on the horizontal axis; the medians have stopped moving by then
COLORS = ("#222222", "#257de0", "#e8590c")
WORDS = {
    "en": dict(rules=("1 Held, no liquidation", "2 Liquidated, price does not react", "3 Liquidated, price reacts"),
               price="Price (start = 100)", liq="Share of positions liquidated (%)", x="Round", shock="outside shock",
               both="Rules 1 and 2", third="Rule 3",
               note="Medians over {n} synthetic markets, {s:g}% shock, {f:.0%} of a failing position closed per round. Not calibrated to any real market."),
    "zh": dict(rules=("1 固定仓位，不强平", "2 部分强平，价格不反应", "3 部分强平，卖单压低价格"),
               price="价格（起点 = 100）", liq="被强平的持仓占比（%）", x="轮次", shock="外部冲击进入",
               both="规则 1 和 2", third="规则 3",
               note="{n} 个合成市场的中位数，冲击 {s:g}%，每轮平掉不合格仓位的 {f:.0%}。参数没有用真实市场校准。"),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shock", type=float, default=-8)
    ap.add_argument("--fraction", type=float, default=0.25)
    ap.add_argument("--seeds", type=int, default=200)
    ap.add_argument("--out", default="docs")
    a = ap.parse_args()

    markets = [make_market(seed=s) for s in range(a.seeds)]
    runs = [[play(m, a.shock, rule) for m in markets] for rule in groups(a.fraction).values()]
    price = [np.median([100 * np.asarray(r["prices"]) / m.price for r, m in zip(rs, markets)], axis=0) for rs in runs]
    move = [np.median([r["final_move_pct"] for r in rs]) for rs in runs]
    liq = [np.median([r["liquidated_share_pct"] for r in rs]) for rs in runs]
    assert all(abs(p[SHOWN] - p[-1]) < 0.05 for p in price), "still moving at the right edge"

    minus = lambda x: f"{x:.1f}%".replace("-", "−")
    for lang, w in WORDS.items():
        plt.rcParams.update({"font.family": ["PingFang HK", "Hiragino Sans GB", "Noto Sans CJK SC", "DejaVu Sans"] if lang == "zh" else ["DejaVu Sans"],
                             "font.size": 11, "axes.unicode_minus": False})
        fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4.4), width_ratios=(1.35, 1))
        left.axvspan(0, 10, color="#f1f1f1", lw=0)
        left.plot(price[0][:SHOWN + 1], color=COLORS[0], lw=2)
        left.plot(price[2][:SHOWN + 1], color=COLORS[2], lw=2)
        left.text(5, price[2].min() - 0.6, w["shock"], ha="center", va="top", color="#666666", fontsize=9.5)
        for p, m, name in ((price[0], move[0], w["both"]), (price[2], move[2], w["third"])):
            left.text(SHOWN + 0.6, p[SHOWN], f"{name}\n{minus(m)}", va="center", color="#222222", fontweight="bold")
        left.set(xlim=(0, SHOWN), ylim=(price[2].min() - 2, 100.8), xlabel=w["x"])
        left.set_title(w["price"], loc="left", fontsize=11.5)
        left.grid(axis="y", color="#e8e8e8", lw=0.8)
        right.barh(range(3), liq, color=COLORS, height=0.34)
        for i, v in enumerate(liq):
            right.text(0, i - 0.27, w["rules"][i], va="bottom", color="#222222")
            right.text(v + 0.4, i, f"{v:.1f}%", va="center", color="#222222", fontweight="bold")
        right.set(xlim=(0, max(liq) * 1.2), ylim=(2.4, -0.7), yticks=[], xticks=[])
        right.set_title(w["liq"], loc="left", fontsize=11.5)
        for ax in (left, right):
            ax.spines[["top", "right"]].set_visible(False)
            ax.tick_params(colors="#666666", length=0)
            for s in ax.spines.values():
                s.set_color("#cccccc")
        right.spines["bottom"].set_visible(False)
        fig.text(0.012, 0.015, w["note"].format(n=a.seeds, s=a.shock, f=a.fraction).replace("-", "−"), fontsize=9, color="#666666")
        fig.tight_layout(rect=(0, 0.05, 1, 1), w_pad=7)
        path = Path(a.out) / f"groups_{lang}.png"
        fig.savefig(path, dpi=170, facecolor="white")
        plt.close(fig)
        print("Wrote", path, [minus(m) for m in move], [f"{v:.1f}%" for v in liq])


if __name__ == "__main__":
    main()
