"""Market state and its transition rule.

State   : one price plus every open position (side, quantity, entry price, margin).
Action  : an outside return applied to the price in one step (the shock).
Step    : 1. move the price by the shock and by last step's forced trades;
          2. close every position whose equity is below its maintenance margin,
             in full or a fixed fraction at a time (close_fraction);
          3. the forced trades from (2) become price pressure in the next step.

With feedback=False, rule 3 is switched off: positions still get liquidated, but
the price never hears about it. That is the "no-feedback replay" we compare with.
With liquidate=False, rule 2 is switched off as well: positions are simply held.

All parameters are round illustrative numbers. Nothing here is fitted to a market.
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Market:
    """A snapshot. Arrays have one entry per position."""

    price: float
    side: np.ndarray      # +1 long, -1 short
    qty: np.ndarray       # units of the asset, always positive
    entry: np.ndarray     # entry price
    margin: np.ndarray    # isolated margin in USD
    depth_usd: float      # USD of net forced trading that moves the price by 1%
    maintenance: float    # maintenance margin as a fraction of position value

    def __post_init__(self):
        n = len(self.side)
        if not (len(self.qty) == len(self.entry) == len(self.margin) == n):
            raise ValueError("position arrays must have the same length")
        if not (0 < self.price < np.inf and self.depth_usd > 0):       # infinite depth is allowed; nan is not
            raise ValueError("price and depth_usd must be positive")
        if not 0 < self.maintenance < 1:
            raise ValueError("maintenance must be between 0 and 1")

    @property
    def open_interest_usd(self):
        return float(self.qty.sum() * self.price)


def equity(market, price):
    """Margin plus unrealised profit of every position at a given price."""
    return market.margin + market.side * market.qty * (price - market.entry)


def liquidation_price(market):
    """Price at which equity equals maintenance margin, solved per position."""
    m = market.maintenance
    return (market.entry - market.side * market.margin / market.qty) / (1 - market.side * m)


def rollout(market, shock_pct, shock_steps=10, total_steps=60, feedback=True,
            liquidate=True, close_fraction=1.0):
    """Play one shock forward and return the whole path.

    shock_pct is the total outside move in percent (-8 means an 8% fall),
    spread evenly in log terms over the first `shock_steps` steps.

    close_fraction is the part of a failing position closed in each step. Closing at
    the current price leaves equity unchanged and shrinks the position, so a smaller
    position may pass the margin test again. Once equity is gone, all of it is closed.
    """
    if not -100 < shock_pct < np.inf:
        raise ValueError("shock_pct must be a finite number above -100")
    if not 1 <= shock_steps <= total_steps:
        raise ValueError("need 1 <= shock_steps <= total_steps")
    if not 0 < close_fraction <= 1:
        raise ValueError("close_fraction must be above 0 and at most 1")

    outside = np.zeros(total_steps)
    outside[:shock_steps] = np.log1p(shock_pct / 100) / shock_steps

    log_price = np.log(market.price)
    qty, margin = market.qty.copy(), market.margin.copy()
    pressure = 0.0                       # log-price move caused by the last forced trades
    prices, liquidated = [market.price], [0.0]

    for t in range(total_steps):
        log_price += outside[t] + (pressure if feedback else 0.0)
        price = float(np.exp(log_price))

        gain = market.side * (price - market.entry)          # profit per unit
        value = margin + qty * gain                          # equity
        hit = (qty > 0) & (value < market.maintenance * qty * price) & liquidate
        closed = np.where(value > 0, close_fraction, 1.0)[hit] * qty[hit]
        # Closing a long is a sale (negative), closing a short is a purchase (positive).
        net_usd = float(-(market.side[hit] * closed).sum() * price)
        pressure = 0.01 * net_usd / market.depth_usd
        margin[hit] += closed * gain[hit]                    # realised loss leaves the margin
        qty[hit] -= closed

        prices.append(price)
        liquidated.append(liquidated[-1] + float(closed.sum() * market.price))

    move = 100 * (prices[-1] / market.price - 1)
    return {
        "prices": np.array(prices),
        "liquidated_usd": np.array(liquidated),   # valued at the starting price
        "qty": qty,                               # what is still open
        "alive": qty > 0,
        "final_move_pct": move,
        "liquidated_share_pct": 100 * liquidated[-1] / market.open_interest_usd,
        "settled": pressure == 0.0,
    }
