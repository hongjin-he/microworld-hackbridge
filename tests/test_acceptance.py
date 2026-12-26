"""The team's acceptance list for the demo, T01-T08 and T10. T09, T11 and T12 are about the page
and are checked by acceptance/check_page.mjs."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "acceptance"))

from microworld_demo import make_market, rollout  # noqa: E402
from run_case import FIELDS, python_model, reference, rules  # noqa: E402

CASE = json.loads((ROOT / "acceptance" / "case_d03.json").read_text())


def play(m, shock=-8, **kw):
    return rollout(m, shock, total_steps=300, **kw)


class Acceptance(unittest.TestCase):
    def test_T01_T02_reference_reproduces_the_table_and_stops(self):
        for name, (fraction, feedback) in rules(CASE).items():
            r = reference(CASE, fraction, feedback)
            for k in FIELDS:
                self.assertAlmostEqual(r[k], CASE["reference"][name][k], places=6, msg=f"{name} {k}")

    def test_T02_model_stops_and_agrees_with_table_in_group_A(self):
        for name, (fraction, feedback) in rules(CASE).items():
            r = python_model(CASE, fraction, feedback)          # raises if it does not settle
            if name == "A":
                for k in FIELDS:
                    self.assertAlmostEqual(r[k], CASE["reference"]["A"][k], places=6, msg=k)

    def test_T03_zero_shock(self):
        for fraction, feedback in rules(CASE).values():
            for r in (reference(CASE, fraction, feedback, shock_pct=0), python_model(CASE, fraction, feedback, shock_pct=0)):
                self.assertEqual((r["accounts"], r["units"]), (0, 0))
                self.assertAlmostEqual(r["price"], 100, places=9)

    def test_T04_no_feedback_strength_equals_group_B(self):
        self.assertEqual(reference(CASE, 0.5, True, usd_per_unit=0), reference(CASE, 0.5, False))
        a = play(make_market(seed=1, depth_pct_of_oi=np.inf), close_fraction=0.25)
        b = play(make_market(seed=1), close_fraction=0.25, feedback=False)
        np.testing.assert_allclose(a["prices"], b["prices"], rtol=1e-12)
        np.testing.assert_allclose(a["liquidated_usd"], b["liquidated_usd"], rtol=1e-12)

    def test_T05_closing_100_percent_equals_group_A(self):
        full = dict(CASE, close_fraction=1.0)
        self.assertEqual(reference(full, *rules(full)["B"]), reference(full, *rules(full)["A"]))
        self.assertEqual(python_model(full, *rules(full)["B"]), python_model(full, *rules(full)["A"]))

    def test_T06_at_the_trigger_price(self):
        self.assertEqual(list(reference(CASE, 0.5, False, shock_pct=-7)["closed"]), ["S01"])
        # The model closes a position only once equity is BELOW maintenance, so step to either side.
        self.assertEqual(python_model(CASE, 1.0, False, shock_pct=-6.999)["accounts"], 0)
        self.assertEqual(python_model(CASE, 1.0, False, shock_pct=-7.001)["accounts"], 1)

    def test_T07_quantity_is_conserved(self):
        start = {a["id"]: a["qty"] for a in CASE["accounts"]}
        self.assertEqual(sum(start.values()), 60)
        for closed in (reference(CASE, *r)["closed"] for r in rules(CASE).values()):
            self.assertTrue(all(0 <= q <= start[i] for i, q in closed.items()))
        for seed in range(5):
            m = make_market(seed=seed)
            r = play(m, close_fraction=0.25)
            self.assertTrue((r["qty"] >= 0).all() and (r["qty"] <= m.qty).all() and (r["prices"] > 0).all())
            self.assertAlmostEqual((m.qty - r["qty"]).sum() * m.price / r["liquidated_usd"][-1], 1, places=10)

    def test_T08_same_input_same_output(self):
        a, b = (play(make_market(seed=3), close_fraction=0.25) for _ in range(2))
        self.assertTrue((a["prices"] == b["prices"]).all() and (a["qty"] == b["qty"]).all())

    def test_T10_bad_input_is_an_error_not_a_result(self):
        for shock in (float("nan"), float("inf"), -100, -150):
            with self.assertRaises(ValueError):
                rollout(make_market(n=50), shock)
        for depth in (0, -1, float("nan")):
            with self.assertRaises(ValueError):
                make_market(n=50, depth_pct_of_oi=depth)
        with self.assertRaises(RuntimeError):                  # too few rounds: no result at all
            reference(dict(CASE, max_rounds=2), 0.5, True)
        self.assertFalse(rollout(make_market(), -8, total_steps=10, close_fraction=0.25)["settled"])

    def test_T10_same_checks_in_the_web_model(self):
        code = """
          const { rollout } = require(process.argv[1]);
          const m = (d) => ({ price: 100, maintenance: .01, side: [1], qty: [10], entry: [100], margin: [50], openInterestUsd: 1000, depthUsd: d });
          const bad = [[m(20), NaN], [m(20), Infinity], [m(20), -100], [m(20), ""], [m(20), null], [m(0), -8], [m(-1), -8], [m(NaN), -8]];
          let accepted = 0;
          for (const [k, s] of bad) { try { rollout(k, s); accepted++; } catch (e) { if (!(e instanceof RangeError)) throw e; } }
          console.log(accepted);"""
        out = subprocess.run(["node", "-e", code, str(ROOT / "web" / "model.js")], text=True, capture_output=True, check=True)
        self.assertEqual(out.stdout.strip(), "0")


if __name__ == "__main__":
    unittest.main()
