# MicroWorld

**杠杆加密市场的世界模型 · A world model of leveraged crypto markets**

Alpha Flow 团队 · Hackbridge 2027 · 赛道 01 World Model AI

[中文](#中文) | [English](#english)

![合成市场中有反馈与无反馈的对比 / Feedback versus no-feedback on synthetic markets](docs/demo.png)

---

## 中文

### 项目想法

2025 年 10 月 10 日前后的 24 小时里，加密市场有约 190 亿美元的杠杆仓位被强制平仓（[Yahoo Finance 报道，数据来自 CoinGlass](https://finance.yahoo.com/news/heres-investors-know-weekends-massive-170219939.html)）。价格下跌触发强平，强平单又把价格压得更低，于是下一批仓位跟着被平掉。

常见的压力测试是拿一段历史价格重放一遍，看哪些仓位会亏损。这种做法漏掉了一件事：仓位被平掉之后，市场本身也变了。重放里的价格不会因为你的强平单多跌一分钱。

MicroWorld 想做的是一个可以互动的市场世界。它的状态是当前价格、市场深度和每一个带杠杆的仓位；你给它一个冲击，它按规则推演下一步的价格和仓位，再把强平产生的卖压放回价格里，直到市场停下来。你可以在同一个市场里反复提问：跌 8% 会怎样？深度翻倍会怎样？所有人的杠杆都不超过 5 倍会怎样？

我们希望它能帮助三类人：设定保证金和清算参数的平台、想知道自己离连锁强平有多远的交易者，以及研究市场稳定性的人。后续计划让 AI 智能体扮演不同的参与者，它们会补保证金、减仓、抄底，用行为代替固定规则。

### 这里说的「世界模型」是什么意思

给定当前状态和一个动作，预测下一个状态，并且能一步步推演下去，前后保持一致。

| 世界模型的要素 | 本仓库里的对应 |
|---|---|
| 状态 | 价格、深度、每个仓位的方向、数量、开仓价、保证金 |
| 动作 | 外部冲击（例如 −8%），或改变条件（深度、杠杆上限） |
| 状态转移 | 价格变动 → 权益低于维持保证金的仓位被平掉 → 卖压进入下一步的价格 |
| 一致性 | 同一种子结果相同；未平仓位加已平仓位恒等于初始仓位；深度无穷大时退化为普通重放 |

**现在的转移规则是手写的，没有任何部分是训练出来的。** 用数据学习参与者的行为是下一阶段的工作。

### 运行

需要 Python 3.11 或更高版本。

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_demo.py              # 一分钟以内，结果写入 out/
python -m unittest              # 33 个测试
python run_demo.py --shock -5   # 换一个冲击
python run_groups.py            # 同一冲击下的三组对照，写入 out/groups.json
python plot_groups.py           # 画出三组对照图，写入 docs/
```

### 网页演示

**在线打开：<https://hongjin-he.github.io/microworld-hackbridge/web/>**，手机和电脑都可以；英文版是 <https://hongjin-he.github.io/microworld-hackbridge/web/?lang=en>。

也可以把仓库下载下来，用浏览器打开 `web/index.html`，不用安装，也不用联网。一分钟录屏：[`docs/microworld_demo_1min.mp4`](docs/microworld_demo_1min.mp4)，用 `node web/record.mjs docs` 可以重录。

1. 点「运行」：−8% 的冲击进入市场，价格最后跌到 −15.6%。
2. 关掉「强平卖单会压低价格」再运行：价格停在 −8.0%。两次的差别，就是强平卖单造成的。
3. 拖动外部冲击、市场深度、每轮平掉的比例和杠杆上限，再运行一次。

表格同时列出三种规则的结果。上面是 0 号合成市场的数字，200 个市场的中位数见下面的表。网页的计算和 Python 逐轮核对过：`python web/check_parity.py`（需要 node），差别小于 1e-6 个百分点。

### 验收

`python acceptance/run_case.py`（需要 node）用六个固定的合成账户跑三种规则，并和一张手算的参考表逐项比较。参考规则很简单：触发价固定，每个账户只平一次，每平 1 单位价格跌 0.25 美元。

| 组别 | 参考规则：平仓量 / 终止价 | 本仓库的模型：平仓量 / 终止价 |
|---|---|---|
| A 全平，价格不反应 | 18 / 90 | 18 / 90 |
| B 平一半，价格不反应 | 9 / 90 | 18 / 90 |
| C 平一半，价格有反应 | 20 / 85 | 60 / 76.9 |

B、C 不同，是因为规则不同。模型每轮按保证金重新判断；这个用例一步跌 10%，前五个账户被触发时保证金都已经亏光，所以直接全平；C 组最后一个账户先平一半，下一轮又平掉剩下的。

其余验收项（零冲击、反馈为零、100% 平仓、边界、数量守恒、复现、异常输入）在 `tests/test_acceptance.py`；网页操作用 `node acceptance/check_page.mjs` 检查（需要 Chrome 和 `npm install puppeteer-core`）。

### 用自己的合成账户

```bash
python run_accounts.py acceptance/accounts_d03.csv
python run_accounts.py 你的文件.csv --price 100 --shock -8 --fraction 0.25 --usd-per-unit 0.1
```

CSV 要有四列：账户 ID、方向（long / short 或 多 / 空）、初始仓量、触发价。列的顺序不限，表头上方的说明、多出来的列和「合计」行都不影响，从 Excel 直接导出即可。程序打印三种规则的结果，并把每个账户被平掉的数量写入 `out/accounts_result.csv`。

- 假定所有账户都在起始价开仓，保证金按触发价倒推，使账户恰好在触发价碰到维持保证金。
- `--usd-per-unit` 是每平 1 单位价格大约变动多少美元，只影响 C。默认 0.25 是按六个账户的用例定的，换了样本要一起改。
- 有问题的行会报错并指出行号，不会悄悄跳过。
- 请只用合成账户。`.gitignore` 会挡住其他 CSV，不让它们进仓库。

### 演示结果

200 个随机生成的合成市场，每个约 2,000 个仓位，取中位数：

| 外部冲击 | 最终跌幅：重放 | 最终跌幅：有反馈 | 被强平仓位：重放 | 被强平仓位：有反馈 |
|---|---|---|---|---|
| −4% | −4.0% | −7.6% | 2.7% | 8.0% |
| −8% | −8.0% | −15.3% | 9.0% | 18.2% |
| −12% | −12.0% | −23.3% | 15.7% | 31.8% |

（被强平仓位按占初始未平仓量的比例计算。）

同样是 −8% 的冲击：深度翻倍，跌幅收窄到 −11.0%；杠杆上限设为 10 倍几乎没有用（−15.1%）；上限设为 5 倍，连锁强平基本消失（−8.0%）。

上表是一次性全部平仓。`run_groups.py` 用同一批账户、同一个 −8% 冲击比较三种规则，其中部分清算是每步平掉不合格仓位的 25%（200 个市场的中位数）：

| 规则 | 最终跌幅 | 被强平仓位 |
|---|---|---|
| 1 固定仓位，不强平 | −8.0% | 0.0% |
| 2 部分清算，价格不受影响 | −8.0% | 8.1% |
| 3 部分清算，卖压影响价格 | −15.1% | 17.9% |

![同一批账户、同一个冲击，三种规则](docs/groups_zh.png)

在这组参数下，把全部平仓换成部分清算，几乎没有减轻连锁强平（−15.3% 对 −15.1%）。维持保证金只有 1%，平掉一部分之后，价格再跌一点，剩下的仓位又不合格了。每步平 10% 或 50%，结果也差不多。

### 现状与局限

- 所有数据都是程序生成的**合成数据**，没有使用任何真实账户、成交或行情。
- 参数是为了演示取的整数，**没有用真实市场校准**。上面的数字说明机制，不说明真实市场会跌多少。
- 有反馈比无反馈跌得多，这是模型假设直接带来的结果，不是对真实市场的发现。放大多少取决于假设的深度和杠杆分布。
- 只有一个资产、逐仓保证金。部分清算的比例是假设值，不对应任何交易所的规则。没有价格回弹、做市商补单、保险基金、自动减仓、资金费率，也没有参与者的主动反应。
- 本仓库的代码为本次比赛新写。团队此前做过相关研究，那些代码和数据不在这里。

### 接下来

- [x] 网页版交互演示：拖动冲击、深度、杠杆上限，逐轮看市场推演
- [ ] 加入会反应的参与者：补保证金、减仓、抄底
- [ ] 价格冲击的回弹
- [ ] 与真实事件对照，公布误差

### 团队

Alpha Flow 团队，成员名单确认后补上。

### 许可与声明

代码采用 [Apache License 2.0](LICENSE)。许可不包含 MicroWorld、Alpha Flow 的名称与标识。本项目仅供研究与教学，**不构成投资建议**，也不是对任何资产价格的预测。

---

## English

### The idea

Around 10 October 2025, roughly $19 billion of leveraged crypto positions were force-closed within 24 hours ([Yahoo Finance, citing CoinGlass](https://finance.yahoo.com/news/heres-investors-know-weekends-massive-170219939.html)). Falling prices triggered liquidations, the liquidation orders pushed prices lower, and the next group of positions went with them.

A common stress test replays a historical price path and checks which positions lose money. It misses one thing: once positions are closed, the market itself has changed. In a replay, the price never falls an extra cent because of your liquidation orders.

MicroWorld aims to be a market world you can interact with. Its state is the current price, the market depth and every leveraged position. You apply a shock, it works out the next price and the next set of positions, and it feeds the forced selling back into the price until the market comes to rest. You can keep asking questions of the same market: what if it falls 8%? What if depth doubles? What if nobody may use more than 5x leverage?

We hope to help venues that set margin and liquidation parameters, traders who want to know how close they are to a cascade, and people who study market stability. Next, we plan to let AI agents play the participants, so that adding margin, cutting positions and buying the dip replace fixed rules.

### What "world model" means here

Given the current state and an action, predict the next state, and keep doing so step by step without contradicting yourself.

| Part of a world model | In this repository |
|---|---|
| State | Price, depth, and each position's side, size, entry price and margin |
| Action | An outside shock (say −8%), or a changed condition (depth, leverage cap) |
| Transition | Price moves → positions below maintenance margin are closed → that flow enters the next price |
| Consistency | Same seed, same result; open plus liquidated always equals the start; with infinite depth it reduces to a plain replay |

**The transition rule is written by hand today. Nothing in it is learned.** Learning how participants behave from data is the next stage.

### Run it

Python 3.11 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_demo.py              # under a minute, writes to out/
python -m unittest              # 33 tests
python run_demo.py --shock -5   # try another shock
python run_groups.py            # three rules under one shock, writes out/groups.json
python plot_groups.py           # draw the three rules, writes to docs/
```

### Web demo

**Open it online: <https://hongjin-he.github.io/microworld-hackbridge/web/?lang=en>**, on a phone or a computer.

Or download the repository and open `web/index.html` in a browser. Nothing to install, and it works offline. One-minute recording with Chinese captions: [`docs/microworld_demo_1min.mp4`](docs/microworld_demo_1min.mp4). `node web/record.mjs docs` records it again.

1. Press Run: a −8% shock enters the market and the price ends at −15.6%.
2. Switch off "Forced selling lowers the price" and run again: it stops at −8.0%. The gap between the two runs is the effect of forced selling.
3. Drag the shock, the depth, the part closed per round or the leverage cap, and run it again.

The table shows all three rules side by side. These figures are for synthetic market No. 0; the tables below give medians over 200 markets. The page is checked round by round against the Python model with `python web/check_parity.py` (needs node); they agree to within 1e-6 percentage points.

### Acceptance case

`python acceptance/run_case.py` (needs node) plays the three rules on six fixed synthetic accounts and compares them with a reference table worked out by hand. The reference rule is deliberately simple: fixed trigger prices, each account closes once, and each unit closed lowers the price by $0.25.

| Group | Reference rule: units closed / final price | This model: units closed / final price |
|---|---|---|
| A close in full, price does not react | 18 / 90 | 18 / 90 |
| B close half, price does not react | 9 / 90 | 18 / 90 |
| C close half, price reacts | 20 / 85 | 60 / 76.9 |

B and C differ because the rules differ. The model checks margin again every round; here the price falls 10% in one step, and each of the first five accounts has already lost all its margin when it is triggered, so it is closed in full. In group C the sixth account is closed by half, and the rest follows one round later.

The other checks (zero shock, zero feedback, closing 100%, the boundary, conservation, repeatability, bad input) are in `tests/test_acceptance.py`. The page itself is checked with `node acceptance/check_page.mjs` (needs Chrome and `npm install puppeteer-core`).

### Use your own synthetic accounts

```bash
python run_accounts.py acceptance/accounts_d03.csv
python run_accounts.py your_file.csv --price 100 --shock -8 --fraction 0.25 --usd-per-unit 0.1
```

The CSV needs four columns: `id`, `side` (long or short), `qty` and `trigger` (the price at which the account fails). Column order does not matter, and notes above the header, extra columns and a total row are fine, so a sheet can be exported from Excel as it is. The program prints the three rules and writes the quantity closed per account to `out/accounts_result.csv`.

- Every account is taken as opened at the starting price. Its margin is worked back from the trigger price, so that it reaches maintenance margin exactly there.
- `--usd-per-unit` is roughly how many dollars the price moves per unit closed. It only matters for C. The default of 0.25 suits the six-account case; choose another value for another sample.
- A row that cannot be used is an error with its line number. Nothing is skipped silently.
- Please use synthetic accounts only. `.gitignore` keeps other CSV files out of the repository.

### What the demo shows

Medians over 200 randomly generated synthetic markets of about 2,000 positions each:

| Outside shock | Final move: replay | Final move: feedback | Liquidated: replay | Liquidated: feedback |
|---|---|---|---|---|
| −4% | −4.0% | −7.6% | 2.7% | 8.0% |
| −8% | −8.0% | −15.3% | 9.0% | 18.2% |
| −12% | −12.0% | −23.3% | 15.7% | 31.8% |

(Liquidated positions are a share of starting open interest.)

For the same −8% shock, doubling the depth limits the fall to −11.0%. Capping leverage at 10x barely helps (−15.1%). Capping it at 5x all but removes the cascade (−8.0%).

The table above closes failing positions in full. `run_groups.py` puts the same accounts through the same −8% shock under three rules, where partial liquidation closes 25% of a failing position per step (medians over 200 markets):

| Rule | Final move | Liquidated |
|---|---|---|
| 1 Positions held, no liquidation | −8.0% | 0.0% |
| 2 Partial liquidation, price does not react | −8.0% | 8.1% |
| 3 Partial liquidation, forced trades move the price | −15.1% | 17.9% |

![Same accounts, same shock, three rules](docs/groups_en.png)

With these parameters, partial instead of full liquidation hardly softens the cascade (−15.3% against −15.1%). Maintenance margin is only 1%, so after a partial close a slightly lower price puts the rest of the position below the line again. Closing 10% or 50% per step gives much the same result.

### Status and limitations

- All data are **synthetic** and generated by the program. No real account, trade or price is used.
- Parameters are round numbers chosen for illustration and are **not calibrated to any market**. The figures above explain a mechanism; they do not say how far a real market would fall.
- That feedback deepens the fall follows directly from the model's assumptions. It is not a finding about real markets, and its size depends on the assumed depth and leverage mix.
- One asset, isolated margin. The partial-liquidation fraction is an assumption, not the rule of any venue. There is no price recovery, market-maker refill, insurance fund, auto-deleveraging, funding rate or active response by participants.
- The code here was newly written for this hackathon. The team has done related research before; that code and data are not in this repository.

### Next

- [x] Interactive web demo: drag the shock, depth and leverage cap and watch the market respond round by round
- [ ] Participants that react: adding margin, cutting positions, buying the dip
- [ ] Partial recovery after price impact
- [ ] Comparison with a real event, with errors reported

### Team

Alpha Flow. Member names will be added once everyone confirms.

### Licence and disclaimer

Code is under the [Apache License 2.0](LICENSE). The licence does not cover the MicroWorld or Alpha Flow names and logos. This project is for research and education. It is **not investment advice** and does not forecast the price of any asset.
