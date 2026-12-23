"""One shock, one set of accounts, three rules:  python run_groups.py

  1 held      positions are held, nothing is liquidated
  2 partial   failing positions are closed 25% at a time, the price does not react
  3 feedback  same as 2, and the forced trades move the next price

Writes out/groups.json: the step-by-step path of one market and medians over many.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from microworld_demo import make_market, rollout

STEPS = 300   # partial closing takes more steps to come to rest than closing in full


def groups(fraction):
    return {
        "1_held": dict(liquidate=False, feedback=False),
        "2_partial": dict(feedback=False, close_fraction=fraction),
        "3_partial_feedback": dict(feedback=True, close_fraction=fraction),
    }


def play(market, shock, rule):
    r = rollout(market, shock, total_steps=STEPS, **rule)
    if not r["settled"]:
        raise RuntimeError(f"shock {shock}, {rule}: still running after {STEPS} steps")
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shock", type=float, default=-8, help="outside move in percent (default -8)")
    ap.add_argument("--fraction", type=float, default=0.25, help="part closed per step (default 0.25)")
    ap.add_argument("--seed", type=int, default=0, help="market whose path is written out (default 0)")
    ap.add_argument("--seeds", type=int, default=200, help="markets behind the medians (default 200)")
    ap.add_argument("--out", default="out", help="output folder (default out)")
    a = ap.parse_args()

    markets = [make_market(seed=s) for s in range(a.seeds)]
    shown = make_market(seed=a.seed)
    result = {"data": "synthetic", "shock_pct": a.shock, "close_fraction": a.fraction,
              "seed": a.seed, "seeds": a.seeds, "groups": {}}
    print(f"{a.shock:g}% shock, synthetic markets\n")
    print(f"{'':<20}  market {a.seed:<4}            median of {a.seeds}")
    print(f"{'':<20}  move     liquidated    move     liquidated")
    for name, rule in groups(a.fraction).items():
        one = play(shown, a.shock, rule)
        many = np.median([[r["final_move_pct"], r["liquidated_share_pct"]]
                          for r in (play(m, a.shock, rule) for m in markets)], axis=0)
        moving = (np.diff(one["prices"]) != 0) | (np.diff(one["liquidated_usd"]) != 0)
        last = int(np.flatnonzero(moving)[-1]) + 2 if moving.any() else 1   # drop the idle tail
        share = 100 * one["liquidated_usd"] / shown.open_interest_usd
        result["groups"][name] = {
            "final_move_pct": round(one["final_move_pct"], 4),
            "liquidated_pct": round(one["liquidated_share_pct"], 4),
            "median_move_pct": round(float(many[0]), 2),
            "median_liquidated_pct": round(float(many[1]), 2),
            "price_by_step": [round(float(x), 4) for x in one["prices"][:last]],
            "liquidated_pct_by_step": [round(float(x), 4) for x in share[:last]],
        }
        print(f"{name:<20}  {one['final_move_pct']:>6.1f}%  {one['liquidated_share_pct']:>8.1f}%"
              f"    {many[0]:>6.1f}%  {many[1]:>8.1f}%")

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "groups.json").write_text(json.dumps(result, indent=1) + "\n")
    print(f"\nWrote {out / 'groups.json'}")


if __name__ == "__main__":
    main()
