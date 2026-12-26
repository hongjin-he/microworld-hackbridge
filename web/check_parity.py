"""Compare model.js with the Python model:  python web/check_parity.py   (needs node)

Runs the same cases through both and fails if the final move, the liquidated share or any
price or liquidated share along the path differs by 1e-6 percentage points or more.
"""

import itertools
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from microworld_demo import make_market, rollout  # noqa: E402

LIMIT = 1e-6
STEPS = 300
SHOCKS = (-4, -8, -12, -20, 8)
RULES = [(True, f, c) for f in (True, False) for c in (0.25, 1.0)] + [(False, False, 1.0)]
CAPS = (None, 10, 5)
DEPTHS = (2.0, 4.0)

NODE = """
const [folder, cases] = JSON.parse(require("fs").readFileSync(0, "utf8"));
const M = require(folder + "/model.js");
require(folder + "/markets.js");
const out = cases === null ? globalThis.MICROWORLD_MARKETS.map((m) => m.seed)
  : cases.map(([seed, shock, [liquidate, feedback, closeFraction], maxLeverage, depthPctOfOi, totalSteps]) => {
    const record = globalThis.MICROWORLD_MARKETS.find((m) => m.seed === seed);
    const r = M.rollout(M.makeMarket(record, { maxLeverage, depthPctOfOi }), shock,
      { liquidate, feedback, closeFraction, totalSteps });
    return [r.finalMovePct, r.liquidatedPct[totalSteps], r.settled, r.prices, r.liquidatedPct];
  });
process.stdout.write(JSON.stringify(out));
"""


def node(cases):
    done = subprocess.run(["node", "-e", NODE], input=json.dumps([str(HERE), cases]),
                          capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def main():
    seeds = node(None)
    cases = list(itertools.product(seeds, SHOCKS, RULES, CAPS, DEPTHS, [STEPS]))
    cases += [(s, -8, r, None, 2.0, 12) for s in seeds for r in RULES]   # cut off while still running
    worst = {"final move": 0.0, "liquidated share": 0.0, "price path": 0.0, "liquidated path": 0.0}
    settled_differs = unsettled = 0
    for start in range(0, len(cases), 200):
        part = cases[start:start + 200]
        for (seed, shock, (liquidate, feedback, fraction), cap, depth, steps), js in zip(part, node(part)):
            m = make_market(seed=seed, max_leverage=cap, depth_pct_of_oi=depth)
            py = rollout(m, shock, total_steps=steps, liquidate=liquidate, feedback=feedback,
                         close_fraction=fraction)
            share = 100 * py["liquidated_usd"] / m.open_interest_usd
            found = {
                "final move": abs(js[0] - py["final_move_pct"]),
                "liquidated share": abs(js[1] - py["liquidated_share_pct"]),
                # the starting price is 100, so a price difference is in percentage points
                "price path": abs(py["prices"] - js[3]).max() * 100 / m.price,
                "liquidated path": abs(share - js[4]).max(),
            }
            worst = {k: max(v, float(found[k])) for k, v in worst.items()}
            settled_differs += js[2] != bool(py["settled"])
            unsettled += not py["settled"]

    print(f"{len(cases)} cases, seeds {seeds[0]} to {seeds[-1]}, {unsettled} of them cut off while still running")
    for name, value in worst.items():
        print(f"  largest difference, {name:<17} {value:.2e} percentage points")
    print(f"  cases where 'settled' differs: {settled_differs}")
    ok = max(worst.values()) < LIMIT and settled_differs == 0
    print("PASS" if ok else "FAIL", f"(limit {LIMIT:g})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
