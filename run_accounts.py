"""Put your own synthetic accounts through one shock:  python run_accounts.py acceptance/accounts_d03.csv

The CSV needs four columns: 账户 ID, 方向, 初始仓量, 触发价 (or id, side, qty, trigger).
Use synthetic accounts only. Three rules are compared on the same accounts:

  A  a failing account is closed in full, the price does not react
  B  a part of it is closed per step, the price does not react
  C  same as B, and the forced trades move the next price

Prints a table and writes one row per account to out/accounts_result.csv.
"""

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

from microworld_demo import rollout
from microworld_demo.accounts import market_from_accounts, read_accounts

STEPS = 300


def play(accounts, price=100.0, shock_pct=-10.0, fraction=0.5, usd_per_unit=0.25):
    """Return {rule: rollout result plus units closed per account}."""
    if not -100 < shock_pct < np.inf:
        raise ValueError("the shock must be a finite number above -100")
    if not (0 < price < np.inf and 0 < usd_per_unit < np.inf):
        raise ValueError("the price and usd-per-unit must be positive numbers")
    # depth at which closing one unit at the shocked price moves the price by about usd_per_unit
    depth = 0.01 * (price * (1 + shock_pct / 100)) ** 2 / usd_per_unit
    market = market_from_accounts(accounts, price, depth)
    out = {}
    for name, (f, feedback) in {"A": (1.0, False), "B": (fraction, False), "C": (fraction, True)}.items():
        r = rollout(market, shock_pct, shock_steps=1, total_steps=STEPS, close_fraction=f, feedback=feedback)
        if not r["settled"]:
            raise RuntimeError(f"rule {name} is still closing positions after {STEPS} steps")
        out[name] = dict(r, closed=market.qty - r["qty"])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", help="synthetic accounts")
    ap.add_argument("--price", type=float, default=100, help="starting price (default 100)")
    ap.add_argument("--shock", type=float, default=-10, help="outside move in percent, in one step (default -10)")
    ap.add_argument("--fraction", type=float, default=0.5, help="part closed per step in B and C (default 0.5)")
    ap.add_argument("--usd-per-unit", type=float, default=0.25,
                    help="price move in USD per unit closed in C (default 0.25; choose it for the size of your sample)")
    ap.add_argument("--out", default="out", help="output folder (default out)")
    a = ap.parse_args()
    try:
        accounts = read_accounts(a.csv)
        result = play(accounts, a.price, a.shock, a.fraction, a.usd_per_unit)
    except (ValueError, RuntimeError, OSError) as e:
        sys.exit(f"error: {e}")

    total = sum(x["qty"] for x in accounts)
    print(f"{len(accounts)} accounts, {total:g} units, {a.shock:g}% shock\n")
    print(f"{'rule':<6}{'accounts hit':>14}{'units closed':>14}{'share':>9}{'final price':>13}")
    for name, r in result.items():
        units = r["closed"].sum()
        print(f"{name:<6}{(r['closed'] > 0).sum():>14}{units:>14.6g}{units / total:>9.1%}{r['prices'][-1]:>13.6g}")

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "accounts_result.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "side", "qty", "trigger", *(f"closed_{n}" for n in result)])
        for i, x in enumerate(accounts):
            w.writerow([x["id"], "long" if x["side"] > 0 else "short", x["qty"], x["trigger"],
                        *(round(float(r["closed"][i]), 9) for r in result.values())])
    print(f"\nWrote {out / 'accounts_result.csv'}")


if __name__ == "__main__":
    main()
