"""Read a synthetic account sample from a CSV file.

One row per account, four columns, in any order (Chinese or English names, units in brackets ignored):

  账户 ID / id    方向 / side (long, short, 多, 空)    初始仓量 / qty    触发价 / trigger

Other columns are ignored, and so is anything above the header, so a sheet exported as it is can be
read. A 合计 / total row ends the table and must match the sum of the quantities.
A row that cannot be used is an error with its line number; no row is skipped silently.
"""

import csv
import io
import re
from pathlib import Path

import numpy as np

from .world import Market

COLUMNS = {
    "id": {"账户id", "账户", "编号", "id", "account", "accountid"},
    "side": {"方向", "side", "direction"},
    "qty": {"初始仓量", "仓量", "qty", "quantity"},
    "trigger": {"触发价", "trigger", "triggerprice"},
}
SIDES = {"long": 1, "多": 1, "多头": 1, "short": -1, "空": -1, "空头": -1}
TOTAL = {"合计", "总计", "total"}


def _name(cell):
    """'初始仓量（单位）' -> '初始仓量', 'Trigger price (USD)' -> 'triggerprice'"""
    return re.sub(r"[（(].*?[）)]|[\s_]", "", cell).lower()


def _positive(text, what, line):
    try:
        x = float(text.replace(",", ""))
    except ValueError:
        x = float("nan")
    if not 0 < x < np.inf:
        raise ValueError(f"line {line}: {what} must be a positive number, got {text!r}")
    return x


def read_accounts(path):
    """Return [{"id", "side", "qty", "trigger"}, ...] in file order."""
    raw = Path(path).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("gb18030")          # what a Chinese Excel writes by default

    where, accounts, seen = None, [], set()
    reader = csv.reader(io.StringIO(text, newline=""))
    for row in reader:
        line, row = reader.line_num, [c.strip() for c in row]
        if where is None:
            names = [_name(c) for c in row]
            found = {k: [i for i, n in enumerate(names) if n in v] for k, v in COLUMNS.items()}
            if all(found.values()):
                twice = [k for k, i in found.items() if len(i) > 1]
                if twice:
                    raise ValueError(f"line {line}: more than one column for {', '.join(twice)}")
                where = {k: i[0] for k, i in found.items()}
            continue
        if not any(row):
            continue
        cell = {k: row[i] if i < len(row) else "" for k, i in where.items()}
        if any(_name(c) in TOTAL for c in row):
            total = sum(a["qty"] for a in accounts)
            if cell["qty"] and not np.isclose(_positive(cell["qty"], "total", line), total):
                raise ValueError(f"line {line}: the total is {cell['qty']} but the accounts add up to {total:g}")
            break
        if not cell["id"] or cell["id"] in seen:
            raise ValueError(f"line {line}: account id is {'used twice: ' + cell['id'] if cell['id'] else 'missing'}")
        if cell["side"].lower() not in SIDES:
            raise ValueError(f"line {line}: side must be long or short (多 or 空), got {cell['side']!r}")
        seen.add(cell["id"])
        accounts.append(dict(id=cell["id"], side=SIDES[cell["side"].lower()],
                             qty=_positive(cell["qty"], "quantity", line),
                             trigger=_positive(cell["trigger"], "trigger price", line)))
    if where is None:
        raise ValueError("no header row with the columns 账户 ID, 方向, 初始仓量, 触发价 (id, side, qty, trigger)")
    if not accounts:
        raise ValueError("no accounts below the header")
    return accounts


def market_from_accounts(accounts, price, depth_usd, maintenance=0.01):
    """Build a Market in which every account reaches its maintenance margin at its trigger price.

    The sample gives trigger prices, the model needs margins. Every position is taken as opened at
    `price`; its margin then follows from the trigger price.
    """
    for a in accounts:
        if a["side"] * (price - a["trigger"]) <= 0:
            raise ValueError(f"account {a['id']}: the trigger price {a['trigger']:g} of a "
                             f"{'long' if a['side'] > 0 else 'short'} must be "
                             f"{'below' if a['side'] > 0 else 'above'} the starting price {price:g}")
    side = np.array([a["side"] for a in accounts])
    qty = np.array([a["qty"] for a in accounts], float)
    trigger = np.array([a["trigger"] for a in accounts], float)
    margin = qty * side * (price - trigger * (1 - side * maintenance))
    return Market(float(price), side, qty, np.full(len(qty), float(price)), margin, depth_usd, maintenance)
