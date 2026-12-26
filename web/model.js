// Browser port of microworld_demo/world.py. Same state, same step, same order of operations.
// check_parity.py compares the two. Works as a plain script and with require() in node.
(function (root) {
  "use strict";

  function unpack(text, Type) {
    const raw = atob(text);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return new Type(bytes.buffer);
  }

  const cache = new Map();
  function load(record) {
    if (!cache.has(record.seed)) {
      const code = unpack(record.sideLeverage, Int8Array);
      cache.set(record.seed, {
        side: Float64Array.from(code, Math.sign),
        leverage: Float64Array.from(code, Math.abs),
        qty: unpack(record.qty, Float64Array),
        entry: unpack(record.entry, Float64Array),
        margin: unpack(record.margin, Float64Array),
      });
    }
    return cache.get(record.seed);
  }

  // Matches make_market(seed, depth_pct_of_oi=..., max_leverage=...) for an exported seed.
  function makeMarket(record, options) {
    const { depthPctOfOi = 2, maxLeverage = null } = options || {};
    const p = load(record);
    let units = 0;
    for (const q of p.qty) units += q;
    const openInterestUsd = units * record.price;
    return {
      price: record.price,
      maintenance: record.maintenance,
      side: p.side,
      qty: p.qty,
      entry: p.entry,
      margin: maxLeverage === null ? p.margin
        : p.margin.map((m, i) => (m * p.leverage[i]) / Math.min(p.leverage[i], maxLeverage)),
      openInterestUsd,
      depthUsd: (openInterestUsd * depthPctOfOi) / 100,
    };
  }

  // Price at which a position reaches its maintenance margin.
  function liquidationPrice(market, i) {
    const s = market.side[i];
    return (market.entry[i] - (s * market.margin[i]) / market.qty[i]) / (1 - s * market.maintenance);
  }

  function rollout(market, shockPct, options) {
    const { shockSteps = 10, totalSteps = 60, feedback = true, liquidate = true,
      closeFraction = 1 } = options || {};
    if (!(Number.isFinite(shockPct) && shockPct > -100)) throw new RangeError("shockPct must be a finite number above -100");
    if (!(market.depthUsd > 0)) throw new RangeError("depth must be positive");
    if (!(shockSteps >= 1 && shockSteps <= totalSteps)) throw new RangeError("need 1 <= shockSteps <= totalSteps");
    if (!(closeFraction > 0 && closeFraction <= 1)) throw new RangeError("closeFraction must be above 0 and at most 1");

    const { side, entry, maintenance } = market;
    const qty = market.qty.slice(), margin = market.margin.slice();
    const outside = Math.log1p(shockPct / 100) / shockSteps;
    let logPrice = Math.log(market.price);
    let pressure = 0;                      // log-price move caused by the last forced trades
    const prices = [market.price], liquidatedUsd = [0];
    const closes = [];                     // [step, position, units], for drawing

    for (let t = 0; t < totalSteps; t++) {
      logPrice += (t < shockSteps ? outside : 0) + (feedback ? pressure : 0);
      const price = Math.exp(logPrice);
      let net = 0, units = 0;
      if (liquidate) {
        for (let i = 0; i < qty.length; i++) {
          if (!(qty[i] > 0)) continue;
          const gain = side[i] * (price - entry[i]);         // profit per unit
          const value = margin[i] + qty[i] * gain;           // equity
          if (!(value < maintenance * qty[i] * price)) continue;
          const closed = (value > 0 ? closeFraction : 1) * qty[i];
          net += side[i] * closed;
          units += closed;
          margin[i] += closed * gain;                        // realised loss leaves the margin
          qty[i] -= closed;
          closes.push([t + 1, i, closed]);
        }
      }
      pressure = (0.01 * (-net * price)) / market.depthUsd;
      prices.push(price);
      liquidatedUsd.push(liquidatedUsd[t] + units * market.price);
    }

    return {
      prices,
      closes,
      liquidatedPct: liquidatedUsd.map((x) => (100 * x) / market.openInterestUsd),
      finalMovePct: 100 * (prices[totalSteps] / market.price - 1),
      settled: pressure === 0,
    };
  }

  const api = { makeMarket, liquidationPrice, rollout };
  root.MicroWorld = api;
  if (typeof module === "object" && module.exports) module.exports = api;
})(globalThis);
