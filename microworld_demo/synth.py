"""Synthetic positions. No real account, trade or price is used anywhere."""

import numpy as np

from .world import Market, equity

LEVERAGE = np.array([2, 3, 5, 10, 20])
LEVERAGE_WEIGHTS = np.array([0.20, 0.25, 0.25, 0.20, 0.10])


def make_market(seed=0, n=2000, long_share=0.6, depth_pct_of_oi=2.0,
                max_leverage=None, price=100.0, maintenance=0.01):
    """Draw a random market.

    depth_pct_of_oi : net forced trading, as % of open interest, that moves the price 1%.
    max_leverage    : cap applied to the same drawn positions, for what-if questions.
    """
    rng = np.random.default_rng(seed)
    side = np.where(rng.random(n) < long_share, 1, -1)
    value = rng.lognormal(mean=10.0, sigma=1.0, size=n)            # USD at entry
    leverage = rng.choice(LEVERAGE, size=n, p=LEVERAGE_WEIGHTS)
    entry = price * np.exp(rng.normal(0.0, 0.03, size=n))
    qty = value / entry
    capped = leverage if max_leverage is None else np.minimum(leverage, max_leverage)
    margin = value / capped

    # Drop positions that would already be liquidated before anything happens. The filter
    # uses the uncapped leverage so that a capped market holds exactly the same positions.
    raw = Market(price, side, qty, entry, value / leverage, 1.0, maintenance)
    keep = equity(raw, price) >= maintenance * qty * price

    oi = float(qty[keep].sum() * price)
    return Market(price, side[keep], qty[keep], entry[keep], margin[keep],
                  depth_usd=oi * depth_pct_of_oi / 100, maintenance=maintenance)
