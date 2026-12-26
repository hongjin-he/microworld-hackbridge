(function () {
  "use strict";
  const { makeMarket, liquidationPrice, rollout } = globalThis.MicroWorld;
  const MARKETS = globalThis.MICROWORLD_MARKETS;
  const $ = (id) => document.getElementById(id);
  const query = new URLSearchParams(location.search);
  // Same limit as run_groups.py. ?rounds=12 lowers it, to see how an unfinished run is reported.
  const MAX_ROUNDS = Math.min(300, Math.max(10, Math.floor(Number(query.get("rounds"))) || 300));
  const SHOCK_ROUNDS = 10;
  const DEFAULTS = { react: true, shock: 8, depth: 2, part: 25, cap: null, seed: MARKETS[0].seed };

  // ---------- words ----------
  const TEXT = {
    zh: {
      htmlLang: "zh-CN", other: "English",
      tagline: "杠杆市场的世界模型",
      run: "运行", pause: "暂停", resume: "继续", again: "再运行一次", reset: "重置",
      react: "强平卖单会压低价格", on: "开", off: "关",
      shock: "外部冲击", depth: "市场深度", part: "每轮平掉的比例", cap: "杠杆上限",
      capNone: "不限", cap10: "10 倍", cap5: "5 倍", cap3: "3 倍",
      seed: "合成市场", seedName: (s) => `${s} 号`, next: "换一个",
      depthNote: (d) => `每强平 ${d}% 的初始持仓，价格约动 1%。`,
      compare: "同一批账户，同一个冲击，三种规则",
      colRule: "规则", colMove: "价格变化", colLiq: "被强平的持仓（占初始持仓）",
      rule1: "1 固定仓位，不强平",
      rule2: (f) => `2 每轮平 ${f}%，价格不反应`,
      rule3: (f) => `3 每轮平 ${f}%，价格会反应`,
      disclaimer: "数据由程序合成，参数没有用任何真实市场校准。这里展示的是模型内的机制，不是预测，也不构成投资建议。",
      openRounds: "查看每轮数字", roundsTitle: "每轮的价格与强平", close: "关闭",
      round: "轮次", priceG: (g) => `价格，规则 ${g}`, liqG: (g) => `本轮强平，规则 ${g}`,
      priceTitle: "价格（起点 = 100）", barTitle: "每轮被强平的持仓（占初始持仓的 %）", barShort: "每轮被强平的持仓（%）",
      wallTitle: "多仓的强平价", wallNote: (u) => `一点 ≈ ${u}% 的持仓，变色即平掉`, wallHow: ["横线是当前价格。价格跌到哪一行，", "那一行的多仓就开始被强平。"], wallNoteShort: (u) => `一点 ≈ ${u}%`,
      band: "外部冲击分 10 轮进入", target: (p) => `外部冲击会把价格带到 ${p}`,
      axisRound: "轮次", end12: "规则 1 和 2", end3: "规则 3",
      gapLabel: ["强平卖单", "多压低"], gapShort: "多压低", points: (x) => `${x} 个百分点`,
      tipRound: (r) => `第 ${r} 轮`, tipPrice12: "价格，规则 1 和 2", tipPrice3: "价格，规则 3", tipLiq: (g) => `本轮强平，规则 ${g}`,
      chartLabel: "价格与强平图。按左右方向键逐轮查看数字。",
      ready: (s) => (s ? `按下「运行」，看一次 ${s} 的外部冲击会不会引发连锁强平。` : "外部冲击现在是 0，请先调大它，再按「运行」。"),
      readyStatus: (m) => `${m.name}合成市场，共 ${m.n} 个杠杆仓位`,
      playing: (r, move, liq) => `第 ${r} 轮：价格变化 ${move}，这一轮${liq === "0.0" ? "几乎没有持仓" : `有 ${liq}% 的持仓`}被强平。`,
      begin: "外部冲击开始进入市场。",
      wallEmpty: ["在这个价格范围内，", "没有多仓会被强平。"], wallShort: "强平价",
      nothing: "外部冲击是 0，所以什么都没有发生。",
      noLiq: (s) => `外部冲击让价格下跌 ${s}%，没有仓位跌破维持保证金，所以没有发生强平。`,
      off1: (s, l) => `外部冲击让价格下跌 ${s}%，${l}% 的持仓被强平，但按这条规则，强平卖单不影响价格。`,
      onFlat: (s, l) => `外部冲击让价格下跌 ${s}%，${l}% 的持仓被强平，卖单太少，几乎没有再压低价格。`,
      onMore: (s, x, t, l) => `外部冲击让价格下跌 ${s}%，强平卖单又把它压低 ${x} 个百分点，最终下跌 ${t}%，${l}% 的持仓被强平。`,
      settled: (r) => `市场在第 ${r} 轮之后停了下来。`,
      unsettled: (r) => `到第 ${r} 轮的上限时，强平还没有停。以上数字截至这一轮，不是最终结果。`,
      statusRound: (r) => `正在推演第 ${r} 轮`,
      soFar: "截至轮数上限，",
    },
    en: {
      htmlLang: "en", other: "中文",
      tagline: "A world model of leveraged markets",
      run: "Run", pause: "Pause", resume: "Continue", again: "Run again", reset: "Reset",
      react: "Forced selling lowers the price", on: "On", off: "Off",
      shock: "Outside shock", depth: "Market depth", part: "Part closed per round", cap: "Leverage cap",
      capNone: "None", cap10: "10x", cap5: "5x", cap3: "3x",
      seed: "Synthetic market", seedName: (s) => `No. ${s}`, next: "Next",
      depthNote: (d) => `Closing ${d}% of starting positions moves the price about 1%.`,
      compare: "Same accounts, same shock, three rules",
      colRule: "Rule", colMove: "Price change", colLiq: "Force-closed (share of starting positions)",
      rule1: "1 Positions held, none closed",
      rule2: (f) => `2 Close ${f}% a round, price does not react`,
      rule3: (f) => `3 Close ${f}% a round, price reacts`,
      disclaimer: "The data are synthetic and not calibrated to any market. This shows a mechanism inside a model. It is not a forecast and not investment advice.",
      openRounds: "See the numbers by round", roundsTitle: "Price and forced closing by round", close: "Close",
      round: "Round", priceG: (g) => `Price, rule ${g}`, liqG: (g) => `Closed this round, rule ${g}`,
      priceTitle: "Price (start = 100)", barTitle: "Force-closed each round (% of starting positions)", barShort: "Force-closed each round (%)",
      wallTitle: "Where longs get closed", wallNote: (u) => `1 dot ≈ ${u}%. Colour = closed.`, wallNoteShort: (u) => `1 dot ≈ ${u}%`, wallHow: ["The line is the price now.", "When it reaches a row,", "those longs start to close."],
      band: "Outside shock arrives over 10 rounds", target: (p) => `The outside shock takes the price to ${p}`,
      axisRound: "Round", end12: "Rules 1 and 2", end3: "Rule 3",
      gapLabel: ["Forced selling", "took off another"], gapShort: "Extra fall", points: (x) => `${x} points`,
      tipRound: (r) => `Round ${r}`, tipPrice12: "Price, rules 1 and 2", tipPrice3: "Price, rule 3", tipLiq: (g) => `Closed this round, rule ${g}`,
      chartLabel: "Chart of price and forced closing. Use the left and right arrow keys to read each round.",
      ready: (s) => (s ? `Press Run to see whether an outside shock of ${s} sets off a chain of forced closing.` : "The outside shock is 0. Raise it, then press Run."),
      readyStatus: (m) => `Synthetic market ${m.name}, ${m.n} leveraged positions`,
      playing: (r, move, liq) => `Round ${r}: the price has changed by ${move}, and ${liq === "0.0" ? "almost no" : `${liq}% of`} positions were force-closed this round.`,
      begin: "The outside shock starts to arrive.",
      wallEmpty: ["No long would be closed", "within this price range."], wallShort: "Closed at",
      nothing: "The outside shock is 0, so nothing happened.",
      noLiq: (s) => `The outside shock lowered the price by ${s}%. No position fell below its maintenance margin, so none was force-closed.`,
      off1: (s, l) => `The outside shock lowered the price by ${s}% and ${l}% of positions were force-closed, but under this rule that selling does not move the price.`,
      onFlat: (s, l) => `The outside shock lowered the price by ${s}% and ${l}% of positions were force-closed, too few to push the price noticeably lower.`,
      onMore: (s, x, t, l) => `The outside shock lowered the price by ${s}%, forced selling took off another ${x} points, and it ended ${t}% down with ${l}% of positions force-closed.`,
      settled: (r) => `The market came to rest after round ${r}.`,
      unsettled: (r) => `Positions were still being closed at the limit of ${r} rounds. These numbers stop there and are not a final result.`,
      statusRound: (r) => `Playing round ${r}`,
      soFar: "Up to the round limit: ",
    },
  };
  let lang = query.get("lang") === "en" ? "en" : "zh";
  let T = TEXT[lang];

  const one = (x) => Math.round(Math.abs(x) * 10 + 1e-9) / 10;       // one decimal, no sign
  const f1 = (x) => one(x).toFixed(1);
  const signed = (x) => (one(x) === 0 ? "0.0%" : `${x < 0 ? "−" : "+"}${f1(x)}%`);
  const plain = (x) => String(+x.toFixed(2));

  // ---------- state ----------
  let set = { ...DEFAULTS };
  let sim = null;            // results of the three rules
  let view = null;           // drawing handles
  let mode = "ready";        // ready, playing, paused, done
  let at = 0;                // rounds shown, may be fractional while playing
  let hover = null;
  const still = matchMedia("(prefers-reduced-motion: reduce)");

  const active = () => (set.react ? 3 : 2);
  const lastClose = (r) => (r.closes.length ? r.closes[r.closes.length - 1][0] : 0);
  const endRound = (g) => {
    const r = sim.runs[g];
    if (!r.settled) return MAX_ROUNDS;
    return set.shock === 0 ? 0 : Math.min(MAX_ROUNDS, Math.max(SHOCK_ROUNDS, lastClose(r) + (g === 3 && lastClose(r) >= SHOCK_ROUNDS ? 1 : 0)));
  };

  function simulate() {
    const record = MARKETS.find((m) => m.seed === set.seed);
    const market = makeMarket(record, { depthPctOfOi: set.depth, maxLeverage: set.cap });
    const base = { totalSteps: MAX_ROUNDS, closeFraction: set.part / 100 };
    const runs = {
      1: rollout(market, -set.shock, { ...base, liquidate: false, feedback: false }),
      2: rollout(market, -set.shock, { ...base, feedback: false }),
      3: rollout(market, -set.shock, { ...base, feedback: true }),
    };
    sim = { record, market, runs };
    sim.end = Math.max(endRound(2), endRound(3));
    sim.xMax = Math.min(MAX_ROUNDS, Math.max(12, sim.end));
  }

  const perRound = (g, r) => (r > 0 ? sim.runs[g].liquidatedPct[r] - sim.runs[g].liquidatedPct[r - 1] : 0);
  const moveAt = (g, r) => 100 * (sim.runs[g].prices[r] / sim.market.price - 1);

  // ---------- drawing ----------
  const NS = "http://www.w3.org/2000/svg";
  function add(parent, tag, attrs, text) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (text !== undefined) e.textContent = text;
    parent.append(e);
    return e;
  }
  const put = (e, attrs) => { for (const k in attrs) e.setAttribute(k, attrs[k]); };
  const niceStep = (span, count) => {
    const raw = span / count, p = 10 ** Math.floor(Math.log10(raw));
    return [1, 2, 5, 10].map((k) => k * p).find((s) => s >= raw);
  };

  function draw() {
    const svg = $("svg"), W = $("chart").clientWidth, narrow = W < 560;
    if (!W) return;                    // not laid out yet; the size observer draws again
    svg.replaceChildren();
    const roomy = innerWidth > 720 ? Math.max(380, Math.min(620, innerHeight - 442)) : 470;
    const H = roomy;
    const left = narrow ? 30 : 38, wallW = narrow ? 70 : Math.min(250, W * 0.24), gutter = narrow ? 100 : 136;
    const right = W - wallW - gutter;                      // end of the time axis
    const wallX = W - wallW;
    const top = narrow ? 34 : 32, barH = narrow ? 64 : 78, axisH = 24;
    const barBase = H - axisH, barTop = barBase - barH, bottom = barTop - 38;
    put(svg, { viewBox: `0 0 ${W} ${H}`, height: H });

    // One price scale for the paths and for the wall of closing prices.
    let low = 100;
    for (const g of [1, 3]) for (const p of sim.runs[g].prices) low = Math.min(low, p);
    const span = Math.max(12, (100 - low) * 1.22);
    const step = niceStep(span, 5), yMin = Math.max(0, 100 - span), yMax = 100 + span * 0.03;
    const y = (p) => top + ((yMax - p) / (yMax - yMin)) * (bottom - top);
    const x = (r) => left + (r / sim.xMax) * (right - left);

    const back = add(svg, "g", {});
    if (set.shock) add(back, "rect", { class: "band", x: x(0), y: top, width: x(SHOCK_ROUNDS) - x(0), height: bottom - top });
    for (let p = 100; p >= yMin; p -= step) {
      add(back, "line", { class: "grid", x1: left, x2: right, y1: y(p), y2: y(p) });
      add(back, "text", { class: "tick", x: left - 8, y: y(p) + 4, "text-anchor": "end" }, plain(p));
    }
    add(back, "text", { class: "title", x: 0, y: 14 }, T.priceTitle);
    if (set.shock) {
      const t = add(back, "text", { x: x(0) + 10, y: bottom - 10 }, T.band);
      if (t.getComputedTextLength() + 16 > x(SHOCK_ROUNDS) - x(0)) t.remove();
    }

    // Bars share the round axis.
    let peak = 0;
    for (const g of [2, 3]) for (let r = 1; r <= sim.xMax; r++) peak = Math.max(peak, perRound(g, r));
    const barStep = niceStep(Math.max(peak, 0.5), 2), barMax = Math.max(barStep, Math.ceil(peak / barStep - 1e-9) * barStep);
    const by = (v) => barBase - (v / barMax) * barH;
    for (let v = 0; v <= barMax + 1e-9; v += barStep) {
      add(back, "line", { class: v ? "grid" : "base", x1: left, x2: right, y1: by(v), y2: by(v) });
      add(back, "text", { class: "tick", x: left - 8, y: by(v) + 4, "text-anchor": "end" }, plain(v));
    }
    add(back, "text", { class: "title", x: 0, y: barTop - 14 }, narrow ? T.barShort : T.barTitle);
    const xStep = Math.max(1, niceStep(sim.xMax, narrow ? 4 : 10));
    for (let r = 0; r <= sim.xMax; r += xStep) add(back, "text", { class: "tick", x: x(r), y: H - 6, "text-anchor": "middle" }, r);
    add(back, "text", { x: right + 14, y: H - 6 }, T.axisRound);

    // The wall: long positions stacked at the price where they reach maintenance margin.
    const wall = add(svg, "g", {});
    const rows = Math.floor((bottom - top) / (narrow ? 7 : 8)), rowH = (bottom - top) / rows;
    const bins = Array.from({ length: rows }, () => ({ all: 0, closed: { 2: new Map(), 3: new Map() } }));
    const oi = sim.market.openInterestUsd / sim.market.price;
    const rowOf = new Int32Array(sim.market.qty.length).fill(-1);
    sim.market.qty.forEach((q, i) => {
      if (sim.market.side[i] < 0) return;
      const row = Math.floor((y(liquidationPrice(sim.market, i)) - top) / rowH);
      if (row >= 0 && row < rows) { rowOf[i] = row; bins[row].all += (100 * q) / oi; }
    });
    for (const g of [2, 3]) for (const [t, i, units] of sim.runs[g].closes) {
      if (rowOf[i] < 0) continue;
      const c = bins[rowOf[i]].closed[g];
      c.set(t, (c.get(t) || 0) + (100 * units) / oi);
    }
    const size = Math.min(rowH - 1.5, narrow ? 5 : 6), pitch = size + 1.5;
    const most = Math.max(...bins.map((b) => b.all));
    const unit = [0.02, 0.05, 0.1, 0.2, 0.5, 1].find((u) => most / u <= Math.floor(wallW / pitch)) || 2;
    bins.forEach((b, row) => {
      b.unit = unit;
      b.shown = -1;
      b.dots = Array.from({ length: Math.round(b.all / unit) }, (_, k) =>
        add(wall, "circle", { class: "fill0", cx: wallX + pitch * k + size / 2, cy: top + (row + 0.5) * rowH, r: size / 2 }));
    });
    const wide = wallW >= 210;
    add(back, "text", { class: "title", x: wallX, y: 14 }, narrow ? T.wallShort : T.wallTitle);
    if (most > 0) add(back, "text", { x: wide ? wallX : W, y: bottom + 18, "text-anchor": wide ? "start" : "end" }, (wide ? T.wallNote : T.wallNoteShort)(unit));
    else if (wide) T.wallEmpty.forEach((t, i) => add(back, "text", { x: wallX, y: top + 20 + 19 * i }, t));

    if (wide) T.wallHow.forEach((t, i) => add(back, "text", { x: wallX, y: bottom + 48 + 19 * i }, t));

    const front = add(svg, "g", {});
    const v = { W, H, x, y, by, left, right, wallX, top, bottom, barBase, bins, narrow };
    if (mode === "ready" && set.shock) {
      const ty = y(100 - set.shock);
      add(front, "line", { class: "ref", x1: left, x2: W, y1: ty, y2: ty });
      const t = add(front, "text", { x: left + 10, y: ty - 8 }, T.target(plain(100 - set.shock)));
      if (t.getComputedTextLength() > right - left) t.textContent = plain(100 - set.shock);
    }
    v.level = add(front, "line", { class: "level" });
    v.gap = add(front, "path", { class: "gap" });
    v.p1 = add(front, "path", { class: "path g1" });
    v.p2 = add(front, "path", { class: "path g2" });
    v.p3 = add(front, "path", { class: "path g3" });
    v.bars = [];
    const bw = Math.max(1, Math.min(24, (x(1) - x(0)) - 2));
    for (let r = 1; r <= sim.xMax; r++) v.bars.push(add(front, "path", { class: `fill${active()}` }));
    v.bw = bw;
    v.link1 = add(front, "path", { class: "level", fill: "none" });
    v.link3 = add(front, "path", { class: "level", fill: "none" });
    v.d1 = add(front, "circle", { class: "dot fill1", r: 6 });
    v.d3 = add(front, "circle", { class: "dot fill3", r: 6 });
    const lx = right + 16;
    v.n1 = add(front, "text", { x: lx }, T.end12); v.v1 = add(front, "text", { x: lx, class: "big" });
    v.n3 = add(front, "text", { x: lx }, T.end3); v.v3 = add(front, "text", { x: lx, class: "big" });
    v.bracket = add(front, "path", { class: "bracket" });
    v.g1 = add(front, "text", { x: lx }, narrow ? "" : T.gapLabel[0]);
    v.g2 = add(front, "text", { x: lx }, narrow ? T.gapShort : T.gapLabel[1]);
    v.g3 = add(front, "text", { x: lx, class: "title" });
    v.cross = add(front, "line", { class: "cross", y1: top, y2: barBase });
    view = v;
    update();
  }

  function trace(prices, k) {
    const n = Math.floor(k), pts = [];
    for (let r = 0; r <= n; r++) pts.push([view.x(r), view.y(prices[r])]);
    if (k > n) pts.push([view.x(k), view.y(prices[n] + (prices[n + 1] - prices[n]) * (k - n))]);
    return pts;
  }
  const line = (pts) => (pts.length > 1 ? "M" + pts.map((p) => p.map((c) => c.toFixed(2)).join(",")).join("L") : "");
  const show = (yes, ...els) => els.forEach((e) => { e.style.display = yes ? "" : "none"; });

  // Everything that depends on the round being shown.
  function update() {
    if (!view) return;
    const v = view, g = active(), k = at, n = Math.floor(k), started = mode !== "ready", done = mode === "done";
    const a = trace(sim.runs[1].prices, k), c = trace(sim.runs[3].prices, k);
    put(v.p1, { d: line(a) }); put(v.p2, { d: line(a) });
    put(v.p3, { d: set.react ? line(c) : "" });
    put(v.gap, { d: set.react && c.length > 1 ? line(a) + "L" + c.slice().reverse().map((p) => p.join(",")).join("L") + "Z" : "" });
    const [tx, ty] = a[a.length - 1], [ux, uy] = c[c.length - 1];
    put(v.d1, { cx: tx, cy: ty }); put(v.d3, { cx: ux, cy: uy });
    show(set.react, v.d3);

    const ly = set.react ? uy : ty;
    put(v.level, { x1: v.wallX - 10, x2: v.W, y1: ly, y2: ly });
    show(started, v.level);

    // End labels sit in the gutter; short leaders keep them tied to their line.
    let y1 = ty, y3 = uy;
    const sep = 44;
    if (set.react && y3 - y1 < sep) { const mid = (y1 + y3) / 2; y1 = Math.max(v.top + 12, mid - sep / 2); y3 = y1 + sep; }
    const lx = v.right + 12;
    put(v.link1, { d: `M${tx + 8},${ty}L${v.right + 2},${ty}L${lx},${y1}` });
    put(v.link3, { d: `M${ux + 8},${uy}L${v.right + 2},${uy}L${lx},${y3}` });
    put(v.n1, { y: y1 - 8 }); put(v.v1, { y: y1 + 14 }); put(v.n3, { y: y3 - 8 }); put(v.v3, { y: y3 + 14 });
    v.v1.textContent = signed(moveAt(1, n)); v.v3.textContent = signed(moveAt(3, n));
    show(started, v.link1, v.n1, v.v1);
    show(started && set.react, v.link3, v.n3, v.v3);
    const extra = one(moveAt(3, sim.end)) - one(moveAt(1, sim.end));
    const tall = done && set.react && y3 - y1 > (v.narrow ? 92 : 104);
    if (tall) {
      const mid = (y1 + y3) / 2;
      put(v.bracket, { d: `M${lx - 2},${y1 + 24}h-5V${y3 - 24}h5` });
      put(v.g1, { y: mid - 13 }); put(v.g2, { y: mid + 4 }); put(v.g3, { y: mid + 22 });
      v.g3.textContent = T.points(f1(extra));
    }
    show(tall, v.bracket, v.g1, v.g2, v.g3);

    v.bars.forEach((bar, i) => {
      const r = i + 1, grown = Math.max(0, Math.min(1, k - i));
      const h = (v.barBase - v.by(perRound(g, r))) * grown, w = v.bw, q = Math.min(4, h, w / 2);
      const x0 = v.x(r) - w / 2, b = v.barBase;
      put(bar, { class: `fill${g}`, d: h < 0.3 ? "" : `M${x0},${b}V${b - h + q}q0,${-q} ${q},${-q}h${w - 2 * q}q${q},0 ${q},${q}V${b}Z` });
    });

    for (const b of v.bins) {
      let closed = 0;
      for (const [t, amount] of b.closed[g]) if (t <= n) closed += amount;
      const hit = Math.min(b.dots.length, Math.round(closed / b.unit)), key = hit * 10 + g;
      if (key === b.shown) continue;
      b.shown = key;
      b.dots.forEach((d, i) => d.setAttribute("class", i < hit ? `fill${g}` : "fill0"));
    }
    words(n);
    table(n);
    crosshair();
  }

  function sentence() {
    const g = active(), r = sim.end;
    if (!set.shock) return T.nothing;
    const s = f1(moveAt(1, r)), liq = f1(sim.runs[g].liquidatedPct[r]);
    const lead = sim.runs[g].settled ? "" : T.soFar;
    if (!sim.runs[g].closes.length) return T.noLiq(s);
    if (g === 2) return lead + T.off1(s, liq);
    const extra = one(moveAt(3, r)) - one(moveAt(1, r));     // from the rounded numbers on screen
    return lead + (extra < 0.05 ? T.onFlat(s, liq) : T.onMore(s, f1(extra), f1(moveAt(3, r)), liq));
  }

  let said = null;
  function words(n) {
    const g = active(), market = { name: T.seedName(set.seed), n: sim.record.n.toLocaleString("en-US") };
    let head, status, warn = false;
    if (mode === "ready") {
      head = T.ready(set.shock ? signed(-set.shock) : "");
      status = T.readyStatus(market);
    } else if (mode === "done") {
      head = sentence();
      warn = !(sim.runs[2].settled && sim.runs[3].settled);     // the table shows both
      status = warn ? T.unsettled(MAX_ROUNDS) : (set.shock ? T.settled(endRound(g)) + (lang === "en" ? " " : "") : "") + T.readyStatus(market) + (lang === "en" ? "." : "。");
    } else {
      head = n === 0 ? T.begin : T.playing(n, signed(moveAt(g, n)), f1(perRound(g, n)));
      status = T.statusRound(n);
    }
    const key = head + status;
    if (key === said) return;
    said = key;
    // In Chinese, keep a number and its unit together; lines then break at punctuation.
    $("headline").textContent = lang === "zh" ? head.replaceAll(" ", "\u00a0") : head;
    $("status").textContent = status;
    $("status").classList.toggle("warn", warn);
    if (mode === "done") $("announce").textContent = `${head} ${status}`;
    $("run").textContent = { ready: T.run, playing: T.pause, paused: T.resume, done: T.again }[mode];
  }

  let cells = [];
  function buildTable() {
    $("groups").replaceChildren();
    cells = [1, 2, 3].map((g) => {
      const tr = document.createElement("tr"), th = document.createElement("th"), key = document.createElement("span");
      th.scope = "row";
      key.className = `key g${g}`;
      th.append(key, g === 1 ? T.rule1 : T[`rule${g}`](set.part));
      tr.append(th);
      const pair = [0, 1].map(() => {
        const td = document.createElement("td"), m = document.createElement("div"), b = document.createElement("b");
        const track = document.createElement("span"), bar = document.createElement("i");
        m.className = "meter"; track.className = "track"; bar.className = `key g${g}`;
        track.append(bar); m.append(b, track); td.append(m); tr.append(td);
        return { b, bar };
      });
      $("groups").append(tr);
      return pair;
    });
  }
  function table(n) {
    const top = [Math.max(1, -moveAt(1, sim.end), -moveAt(3, sim.end)), Math.max(1, ...[2, 3].map((g) => sim.runs[g].liquidatedPct[sim.end]))];
    cells.forEach((pair, i) => {
      const g = i + 1, vals = [moveAt(g, n), sim.runs[g].liquidatedPct[n]];
      pair.forEach((c, j) => {
        c.b.textContent = mode === "ready" ? "–" : j ? `${f1(vals[1])}%` : signed(vals[0]);
        c.bar.style.width = `${(100 * Math.abs(vals[j])) / top[j]}%`;
      });
    });
  }

  // ---------- reading single rounds ----------
  function crosshair() {
    const tip = $("tip"), yes = hover !== null && mode !== "ready" && hover <= at;
    show(yes, view.cross);
    tip.hidden = !yes;
    if (!yes) return;
    const r = hover, g = active(), px = view.x(r);
    put(view.cross, { x1: px, x2: px });
    const row = (cls, value, name) => {
      const d = document.createElement("div"), k = document.createElement("i"), b = document.createElement("b"), s = document.createElement("span");
      k.className = `key ${cls}`; b.textContent = value; s.textContent = name;
      d.append(k, b, s);
      return d;
    };
    const head = document.createElement("div");
    head.textContent = T.tipRound(r);
    tip.replaceChildren(head, row("g1", sim.runs[1].prices[r].toFixed(2), T.tipPrice12),
      ...(set.react ? [row("g3", sim.runs[3].prices[r].toFixed(2), T.tipPrice3)] : []),
      row(`g${g}`, `${perRound(g, r).toFixed(2)}%`, T.tipLiq(g)));
    const w = tip.offsetWidth, x = px + 14 + w > view.W ? Math.max(0, px - 14 - w) : px + 14;
    tip.style.transform = `translate(${x}px, ${view.top + 6}px)`;
  }
  $("chart").addEventListener("pointermove", (e) => {
    const px = e.clientX - $("chart").getBoundingClientRect().left;
    const inside = px > view.left - 12 && px < view.right + 12;
    hover = inside ? Math.max(0, Math.min(Math.floor(at), Math.round(((px - view.left) / (view.right - view.left)) * sim.xMax))) : null;
    crosshair();
  });
  $("chart").addEventListener("pointerleave", () => { hover = null; crosshair(); });
  $("chart").addEventListener("blur", () => { hover = null; crosshair(); });
  $("chart").addEventListener("keydown", (e) => {
    const n = Math.floor(at), now = hover === null ? n : hover;
    const to = { ArrowLeft: now - 1, ArrowRight: now + 1, Home: 0, End: n }[e.key];
    if (e.key === "Escape") hover = null;
    else if (to === undefined) return;
    else { hover = Math.max(0, Math.min(n, to)); e.preventDefault(); }
    crosshair();
    if (hover !== null && mode !== "ready") $("announce").textContent = $("tip").innerText.replace(/\n+/g, " ");
  });

  function openRounds() {
    const g = [1, 2, 3], head = document.createElement("tr");
    const cell = (tag, text) => { const c = document.createElement(tag); c.textContent = text; return c; };
    head.append(cell("th", T.round), ...g.map((i) => cell("th", T.priceG(i))), ...[2, 3].map((i) => cell("th", T.liqG(i))));
    $("roundsHead").replaceChildren(head);
    $("roundsBody").replaceChildren(...Array.from({ length: sim.end + 1 }, (_, r) => {
      const tr = document.createElement("tr");
      tr.append(cell("td", r), ...g.map((i) => cell("td", sim.runs[i].prices[r].toFixed(2))),
        ...[2, 3].map((i) => cell("td", `${perRound(i, r).toFixed(2)}%`)));
      return tr;
    }));
    $("rounds").showModal();
  }

  // ---------- playing ----------
  let frame = 0, before = 0;
  function tick(now) {
    if (mode !== "playing") return;
    const speed = Math.max(sim.end / 7000, 1 / 280);          // rounds per millisecond
    at = Math.min(sim.end, at + Math.max(0, Math.min(100, now - before)) * speed);
    before = now;
    if (at >= sim.end) mode = "done";
    update();
    if (mode === "playing") frame = requestAnimationFrame(tick);
  }
  function play() {
    if (mode === "playing") { mode = "paused"; at = Math.floor(at); update(); return; }
    const fresh = mode !== "paused";
    if (fresh) at = 0;
    hover = null;
    mode = "playing";
    if (still.matches || sim.end === 0) { mode = "done"; at = sim.end; }
    if (fresh) draw(); else update();
    if (mode === "playing") { cancelAnimationFrame(frame); before = performance.now(); frame = requestAnimationFrame(tick); }
  }

  // Changing a setting recomputes at once. Before a run it changes the starting picture;
  // after or during a run it shows the finished result for the new setting.
  function change() {
    readControls();
    simulate();
    if (mode !== "ready") { mode = "done"; at = sim.end; }
    hover = null;
    labels();
    draw();
  }

  // ---------- controls ----------
  function readControls() {
    set = {
      react: $("react").getAttribute("aria-checked") === "true",
      shock: +$("shock").value, depth: +$("depth").value, part: +$("part").value,
      cap: +$("caps").querySelector(":checked").value || null, seed: +$("seed").value,
    };
  }
  function writeControls() {
    $("react").setAttribute("aria-checked", String(set.react));
    for (const k of ["shock", "depth", "part", "seed"]) $(k).value = set[k];
    $("caps").querySelector(`[value="${set.cap || ""}"]`).checked = true;
  }
  function labels() {
    $("reactState").textContent = set.react ? T.on : T.off;
    $("shockOut").textContent = set.shock ? signed(-set.shock) : "0%";
    $("shock").setAttribute("aria-valuetext", set.shock ? signed(-set.shock) : "0%");
    $("depthOut").textContent = `${plain(set.depth)}%`;
    $("depth").setAttribute("aria-valuetext", `${plain(set.depth)}%`);
    $("depthNote").textContent = T.depthNote(plain(set.depth));
    $("partOut").textContent = `${set.part}%`;
    $("part").setAttribute("aria-valuetext", `${set.part}%`);
    said = null;
    buildTable();
  }
  function translate() {
    T = TEXT[lang];
    document.documentElement.lang = T.htmlLang;
    document.title = `MicroWorld – ${T.tagline}`;
    for (const e of document.querySelectorAll("[data-t]")) e.textContent = T[e.dataset.t];
    $("lang").textContent = T.other;
    $("lang").lang = lang === "en" ? "zh-CN" : "en";
    $("chart").setAttribute("aria-label", T.chartLabel);
    $("seed").replaceChildren(...MARKETS.map((m) => new Option(T.seedName(m.seed), m.seed)));
    $("seed").value = set.seed;
    labels();
  }

  let waiting = 0;
  const soon = () => { cancelAnimationFrame(waiting); waiting = requestAnimationFrame(change); };
  $("controls").addEventListener("input", soon);
  $("react").addEventListener("click", () => {
    $("react").setAttribute("aria-checked", String(!set.react));
    change();
  });
  $("next").addEventListener("click", () => {
    $("seed").selectedIndex = ($("seed").selectedIndex + 1) % MARKETS.length;
    change();
  });
  $("run").addEventListener("click", play);
  $("reset").addEventListener("click", () => {
    set = { ...DEFAULTS };
    mode = "ready"; at = 0; hover = null;
    writeControls(); simulate(); labels(); draw();
    $("announce").textContent = "";
  });
  $("lang").addEventListener("click", () => { lang = lang === "en" ? "zh" : "en"; translate(); draw(); });
  $("openRounds").addEventListener("click", openRounds);
  $("closeRounds").addEventListener("click", () => $("rounds").close());
  let width = 0;
  new ResizeObserver(() => { const w = $("chart").clientWidth; if (w !== width) { width = w; draw(); } }).observe($("chart"));
  addEventListener("resize", () => draw());

  simulate();
  translate();
  writeControls();
  width = $("chart").clientWidth;
  draw();
  if (query.has("play")) play();      // ?play starts a run as soon as the page opens
})();
