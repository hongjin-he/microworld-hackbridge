"""Run the demo:  python run_demo.py            (add --help for options)

Prints a comparison table, writes out/results.json and out/demo.png.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from microworld_demo import make_market, rollout

SHOCKS = [-2, -4, -6, -8, -10, -12, -15]


def compare(shock, seeds, **market_args):
    """Same positions, same shock, with and without feedback, over many random markets."""
    rows = []
    for seed in range(seeds):
        market = make_market(seed=seed, **market_args)
        on = rollout(market, shock)
        off = rollout(market, shock, feedback=False)
        if not on["settled"]:
            raise RuntimeError(f"seed {seed}, shock {shock}: cascade still running, raise total_steps")
        rows.append([off["final_move_pct"], on["final_move_pct"],
                     off["liquidated_share_pct"], on["liquidated_share_pct"]])
    a = np.array(rows)
    names = ["move_replay_pct", "move_feedback_pct", "liquidated_replay_pct", "liquidated_feedback_pct"]
    out = {"shock_pct": shock}
    for i, name in enumerate(names):
        lo, mid, hi = np.percentile(a[:, i], [5, 50, 95])
        out[name] = {"median": round(mid, 2), "p5": round(lo, 2), "p95": round(hi, 2)}
    out["amplification_median"] = round(float(np.median(a[:, 1] / a[:, 0])), 2)
    return out


def draw(seed, shock, sweep, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    blue, orange, ink, muted = "#257de0", "#f47230", "#222222", "#666666"
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#cccccc", "text.color": ink,
                         "axes.labelcolor": muted, "xtick.color": muted, "ytick.color": muted,
                         "axes.spines.top": False, "axes.spines.right": False})
    market = make_market(seed=seed)
    on, off = rollout(market, shock), rollout(market, shock, feedback=False)
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.5, 4.3), constrained_layout=True)

    steps = np.arange(len(on["prices"]))[:31]
    left.plot(steps, off["prices"][:31], color=blue, lw=2, label="Replay, no feedback")
    left.plot(steps, on["prices"][:31], color=orange, lw=2, label="World with feedback")
    left.axvspan(0, 10, color="#f1f1f1", zorder=0, lw=0)
    left.text(5, left.get_ylim()[0], "outside shock", ha="center", va="bottom", color=muted, fontsize=9)
    left.set(title=f"One synthetic market, {shock:g}% shock", xlabel="Step", ylabel="Price (start = 100)")

    x = [-r["shock_pct"] for r in sweep]
    for key, color, name in [("liquidated_replay_pct", blue, "Replay, no feedback"),
                             ("liquidated_feedback_pct", orange, "World with feedback")]:
        right.fill_between(x, [r[key]["p5"] for r in sweep], [r[key]["p95"] for r in sweep],
                           color=color, alpha=0.18, lw=0)
        right.plot(x, [r[key]["median"] for r in sweep], color=color, lw=2, marker="o", ms=5, label=name)
    right.set(title="Positions liquidated by shock size (median, 5-95% band)",
              xlabel="Outside shock (% fall)", ylabel="% of open interest", ylim=(0, None))
    for ax in (left, right):
        ax.set_title(ax.get_title(), loc="left", fontsize=11, color=ink)
        ax.set_title("")
        ax.grid(axis="y", color="#e8e8e8", lw=0.8)
        ax.set_axisbelow(True)
    left.legend(frameon=False, loc="upper right")
    right.legend(frameon=False, loc="upper left")
    fig.supxlabel("Synthetic data, illustrative parameters. Not a forecast and not investment advice.",
                  fontsize=8.5, color=muted)
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shock", type=float, default=-8, help="outside move in percent (default -8)")
    ap.add_argument("--seeds", type=int, default=200, help="number of random markets (default 200)")
    ap.add_argument("--seed", type=int, default=0, help="market shown in the left panel (default 0)")
    ap.add_argument("--out", default="out", help="output folder (default out)")
    ap.add_argument("--no-plot", action="store_true", help="skip the figure")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    sweep = [compare(s, a.seeds) for s in SHOCKS]
    what_if = {
        "baseline": compare(a.shock, a.seeds),
        "depth_doubled": compare(a.shock, a.seeds, depth_pct_of_oi=4.0),
        "leverage_capped_at_10x": compare(a.shock, a.seeds, max_leverage=10),
        "leverage_capped_at_5x": compare(a.shock, a.seeds, max_leverage=5),
    }

    print(f"Synthetic markets: {a.seeds}. Medians. Negative = fall.\n")
    print("shock   price move           liquidated (% of OI)   amplification")
    print("        replay   feedback    replay   feedback")
    for r in sweep:
        print(f"{r['shock_pct']:>4}%  {r['move_replay_pct']['median']:>7.1f}% {r['move_feedback_pct']['median']:>8.1f}%"
              f"  {r['liquidated_replay_pct']['median']:>7.1f}% {r['liquidated_feedback_pct']['median']:>8.1f}%"
              f"  {r['amplification_median']:>10.2f}x")
    print(f"\nWhat if, for the same {a.shock:g}% shock (with feedback):")
    for name, r in what_if.items():
        print(f"  {name:<22} move {r['move_feedback_pct']['median']:>6.1f}%   "
              f"liquidated {r['liquidated_feedback_pct']['median']:>5.1f}% of OI")

    result = {"data": "synthetic", "seeds": a.seeds, "sweep": sweep, "what_if": what_if}
    (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"\nWrote {out / 'results.json'}")
    if not a.no_plot:
        draw(a.seed, a.shock, sweep, out / "demo.png")
        print(f"Wrote {out / 'demo.png'}")


if __name__ == "__main__":
    main()
