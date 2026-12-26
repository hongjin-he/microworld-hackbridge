"""One fixed six-account case, played by three programs:  python acceptance/run_case.py   (needs node)

  reference   a deliberately simple rule: fixed trigger prices, each account closes once, and every
              unit closed lowers the price by a fixed number of dollars. The expected values in
              case_d03.json were worked out by hand for this rule.
  python      microworld_demo.rollout, the real model
  web         web/model.js, the same model as the page runs

Groups: A closes a triggered account in full, B closes half, C closes half and the price reacts.
The reference must match its table exactly. The real model follows other rules (margin is checked
again every round), so its numbers are printed next to the reference and are not expected to match
in B and C; python and web must agree with each other. Writes acceptance/result_d03.json.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from microworld_demo.world import Market, liquidation_price, rollout  # noqa: E402

STEPS = 300
FIELDS = ("accounts", "units", "notional", "price", "active_rounds")


def rules(case):
    f = case["close_fraction"]
    return {"A": (1.0, False), "B": (f, False), "C": (f, True)}


def reference(case, fraction, feedback, shock_pct=None, usd_per_unit=None):
    """The simple rule. Notional uses the price before the round's own price move."""
    k = case["usd_per_unit"] if usd_per_unit is None else usd_per_unit
    price = case["price"] * (1 + (case["shock_pct"] if shock_pct is None else shock_pct) / 100)
    done, units, notional, rounds = {}, 0.0, 0.0, []
    for _ in range(case["max_rounds"]):
        new = [a for a in case["accounts"] if a["id"] not in done and price <= a["trigger"] + 1e-9]
        if not new:
            return dict(accounts=len(done), units=units, notional=notional, price=price,
                        active_rounds=len(rounds), rounds=rounds, closed=done)
        done.update({a["id"]: a["qty"] * fraction for a in new})
        q = sum(a["qty"] * fraction for a in new)
        units, notional, before = units + q, notional + q * price, price
        price -= k * q if feedback else 0
        rounds.append(dict(before=before, triggered=[a["id"] for a in new], units=q, after=price))
    raise RuntimeError("not settled within max_rounds")


def as_market(case, maintenance=0.01):
    """The same accounts for the real model: margin is set so that each one reaches its maintenance
    margin exactly at its trigger price, and depth so that closing one unit at the shocked price
    moves the price by about the same number of dollars."""
    qty = np.array([a["qty"] for a in case["accounts"]], float)
    trigger = np.array([a["trigger"] for a in case["accounts"]], float)
    entry = np.full(len(qty), float(case["price"]))
    shocked = case["price"] * (1 + case["shock_pct"] / 100)
    m = Market(float(case["price"]), np.ones(len(qty)), qty, entry, qty * (entry - trigger * (1 - maintenance)),
               depth_usd=0.01 * shocked ** 2 / case["usd_per_unit"], maintenance=maintenance)
    assert np.allclose(liquidation_price(m), trigger)
    return m


def summary(prices, units_by_step, qty_left, qty):
    """Same five numbers from a rollout. units_by_step[t] is closed at prices[t + 1]."""
    u = np.asarray(units_by_step)
    return dict(accounts=int((np.asarray(qty) - np.asarray(qty_left) > 0).sum()), units=float(u.sum()),
                notional=float((u * np.asarray(prices)[1:]).sum()), price=float(prices[-1]),
                active_rounds=int((u > 0).sum()))


def python_model(case, fraction, feedback, shock_pct=None):
    m = as_market(case)
    r = rollout(m, case["shock_pct"] if shock_pct is None else shock_pct, shock_steps=1, total_steps=STEPS,
                feedback=feedback, close_fraction=fraction)
    if not r["settled"]:
        raise RuntimeError("the model is still closing positions after 300 steps")
    return summary(r["prices"], np.diff(r["liquidated_usd"]) / m.price, r["qty"], m.qty)


NODE = """
const [model, m, runs, steps] = JSON.parse(require("fs").readFileSync(0, "utf8"));
const { rollout } = require(model);
process.stdout.write(JSON.stringify(runs.map(([shock, closeFraction, feedback]) => {
  const r = rollout(m, shock, { shockSteps: 1, totalSteps: steps, closeFraction, feedback });
  const units = new Array(steps).fill(0), left = m.qty.slice();
  for (const [t, i, u] of r.closes) { units[t - 1] += u; left[i] -= u; }
  return [r.prices, units, left, r.settled];
})));
"""


def web_model(case, runs):
    m = as_market(case)
    market = dict(price=m.price, maintenance=m.maintenance, side=m.side.tolist(), qty=m.qty.tolist(), entry=m.entry.tolist(),
                  margin=m.margin.tolist(), openInterestUsd=m.open_interest_usd, depthUsd=m.depth_usd)
    p = subprocess.run(["node", "-e", NODE], text=True, capture_output=True, check=True,
                       input=json.dumps([str(HERE.parent / "web" / "model.js"), market, runs, STEPS]))
    out = json.loads(p.stdout)
    assert all(settled for *_, settled in out)
    return [summary(prices, units, left, m.qty) for prices, units, left, _ in out]


def main():
    case = json.loads((HERE / "case_d03.json").read_text())
    web = web_model(case, [[case["shock_pct"], f, fb] for f, fb in rules(case).values()])
    result, bad = {"case": case["id"], "data": "synthetic", "groups": {}}, 0
    print(f"{case['id']} (synthetic)\n\n{'':<18}{'table':>10}{'reference':>12}{'python':>12}{'web':>12}")
    for (name, (f, fb)), w in zip(rules(case).items(), web):
        ref, py = reference(case, f, fb), python_model(case, f, fb)
        result["groups"][name] = dict(reference=ref, python=py, web=w)
        for k in FIELDS:
            want = case["reference"][name][k]
            ok = abs(ref[k] - want) < 1e-6 and abs(py[k] - w[k]) < 1e-6
            bad += not ok
            print(f"{name} {k:<16}{want:>10g}{ref[k]:>12.6g}{py[k]:>12.6g}{w[k]:>12.6g}{'' if ok else '   MISMATCH'}")
    (HERE / "result_d03.json").write_text(json.dumps(result, indent=1) + "\n")
    print("\nPASS: reference = table, python = web" if not bad else f"\nFAIL: {bad} rows")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
