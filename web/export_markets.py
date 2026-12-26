"""Export synthetic starting positions for the web page:  python web/export_markets.py

Writes web/markets.js. The page cannot reproduce numpy's random generator, so it loads the
positions that make_market() draws for a few seeds. Values are stored as 64-bit floats, so
nothing is rounded. Leverage is stored too: a leverage cap changes the margin and nothing else.
"""

import argparse
import base64
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from microworld_demo import make_market  # noqa: E402
from microworld_demo.synth import LEVERAGE  # noqa: E402

CAPS = (None, 10, 5, 3)


def pack(values, dtype):
    return base64.b64encode(np.asarray(values).astype(dtype).tobytes()).decode()


def export(seed):
    m = make_market(seed=seed)
    # make_market() returns margin = value / leverage. Entry value is qty * entry, so the
    # ratio is the leverage up to rounding; snap it to the listed level.
    ratio = m.qty * m.entry / m.margin
    leverage = LEVERAGE[np.abs(ratio[:, None] - LEVERAGE).argmin(axis=1)]
    if not np.allclose(ratio, leverage, rtol=1e-9):
        raise RuntimeError(f"seed {seed}: leverage could not be recovered")
    for cap in CAPS:   # the rule used by model.js must give the margins of make_market()
        capped = leverage if cap is None else np.minimum(leverage, cap)
        want = make_market(seed=seed, max_leverage=cap)
        if not (np.array_equal(want.qty, m.qty)
                and np.allclose(m.margin * leverage / capped, want.margin, rtol=1e-14)):
            raise RuntimeError(f"seed {seed}, cap {cap}: margins differ")
    return {
        "seed": seed, "n": len(m.qty), "price": m.price, "maintenance": m.maintenance,
        "sideLeverage": pack(m.side * leverage, "<i1"),   # sign = side, size = leverage
        "qty": pack(m.qty, "<f8"), "entry": pack(m.entry, "<f8"), "margin": pack(m.margin, "<f8"),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, default=10, help="export seeds 0 to N-1 (default 10)")
    a = ap.parse_args()
    body = ",\n".join(json.dumps(export(s), separators=(",", ":")) for s in range(a.seeds))
    path = HERE / "markets.js"
    path.write_text(
        "// Synthetic positions, written by export_markets.py. No real account or price is used.\n"
        f"globalThis.MICROWORLD_MARKETS = [\n{body}\n];\n")
    print(f"Wrote {path.name}: {a.seeds} markets, {path.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
