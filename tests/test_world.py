"""python -m unittest"""

import unittest

import numpy as np

from microworld_demo import Market, liquidation_price, make_market, rollout


def one(side, leverage=10, depth_usd=1e6, value=1000.0):
    return Market(100.0, np.array([side]), np.array([value / 100]), np.array([100.0]),
                  np.array([value / leverage]), depth_usd, 0.01)


class HandChecked(unittest.TestCase):
    def test_liquidation_price_by_hand(self):
        # Long 10x from 100: (100 - 10) / 0.99. Short 10x: (100 + 10) / 1.01.
        self.assertAlmostEqual(liquidation_price(one(+1))[0], 90 / 0.99)
        self.assertAlmostEqual(liquidation_price(one(-1))[0], 110 / 1.01)

    def test_liquidation_happens_only_past_that_price(self):
        level = 100 * (90 / 0.99 / 100 - 1)
        self.assertTrue(rollout(one(+1), level + 0.01)["alive"][0])
        self.assertFalse(rollout(one(+1), level - 0.01)["alive"][0])

    def test_feedback_size_by_hand(self):
        # 10 units sold at 90 = 900 USD; depth 900 USD per 1% -> one extra 1% log move.
        r = rollout(one(+1, depth_usd=900), -10, shock_steps=1)
        self.assertAlmostEqual(r["prices"][1], 90.0)
        self.assertAlmostEqual(r["prices"][-1], 90 * np.exp(-0.01))

    def test_short_squeeze_pushes_price_up(self):
        r = rollout(one(-1, depth_usd=1000), 10)
        self.assertFalse(r["alive"][0])
        self.assertGreater(r["final_move_pct"], 10)


class PartialLiquidation(unittest.TestCase):
    def test_one_partial_close_by_hand(self):
        # Long 10 units from 100, margin 100. At 90.5: equity 100 - 95 = 5, below 1% of 905.
        # Closing half leaves 5 units worth 452.5, which need 4.525. Equity 5 is enough.
        r = rollout(one(+1), -9.5, shock_steps=1, feedback=False, close_fraction=0.5)
        self.assertAlmostEqual(r["qty"][0], 5)
        self.assertAlmostEqual(r["liquidated_usd"][-1], 500)
        self.assertTrue(r["settled"])

    def test_nothing_left_to_save_closes_in_full(self):
        # At 89 the 100 margin is gone (loss 110), so the fraction no longer applies.
        r = rollout(one(+1), -11, shock_steps=1, feedback=False, close_fraction=0.5)
        self.assertEqual(r["qty"][0], 0)

    def test_holding_positions_ignores_margin(self):
        r = rollout(make_market(seed=7), -30, liquidate=False)
        self.assertEqual(r["liquidated_usd"][-1], 0)
        self.assertAlmostEqual(r["final_move_pct"], -30)

    def test_open_plus_liquidated_equals_start_when_partial(self):
        m = make_market(seed=8)
        r = rollout(m, -10, total_steps=300, close_fraction=0.25)
        self.assertTrue(r["settled"])
        self.assertAlmostEqual(r["qty"].sum() * m.price + r["liquidated_usd"][-1],
                               m.open_interest_usd, places=3)

    def test_fraction_outside_range_is_rejected(self):
        for bad in (0, 1.1):
            with self.assertRaises(ValueError):
                rollout(make_market(), -8, close_fraction=bad)


class Invariants(unittest.TestCase):
    def test_no_shock_nothing_happens(self):
        r = rollout(make_market(seed=1), 0)
        self.assertTrue(r["alive"].all())
        self.assertAlmostEqual(r["final_move_pct"], 0)

    def test_replay_follows_the_outside_shock_exactly(self):
        r = rollout(make_market(seed=2), -8, feedback=False)
        self.assertAlmostEqual(r["final_move_pct"], -8)

    def test_infinite_depth_equals_replay(self):
        m = make_market(seed=3, depth_pct_of_oi=1e12)
        a, b = rollout(m, -8), rollout(m, -8, feedback=False)
        np.testing.assert_allclose(a["prices"], b["prices"], rtol=1e-9)
        np.testing.assert_array_equal(a["alive"], b["alive"])

    def test_open_plus_liquidated_equals_start(self):
        m = make_market(seed=4)
        r = rollout(m, -10)
        still_open = m.qty[r["alive"]].sum() * m.price
        self.assertAlmostEqual(still_open + r["liquidated_usd"][-1], m.open_interest_usd, places=3)

    def test_same_seed_same_world(self):
        a, b = rollout(make_market(seed=5), -8), rollout(make_market(seed=5), -8)
        np.testing.assert_array_equal(a["prices"], b["prices"])

    def test_leverage_cap_keeps_the_same_positions(self):
        a, b = make_market(seed=6), make_market(seed=6, max_leverage=5)
        np.testing.assert_array_equal(a.qty, b.qty)
        self.assertTrue((b.margin >= a.margin).all())

    def test_bad_input_is_rejected(self):
        with self.assertRaises(ValueError):
            rollout(make_market(), -100)
        with self.assertRaises(ValueError):
            one(+1, depth_usd=0)


if __name__ == "__main__":
    unittest.main()
