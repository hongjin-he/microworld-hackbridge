import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from microworld_demo.accounts import market_from_accounts, read_accounts
from microworld_demo.world import liquidation_price
from run_accounts import play

ROOT = Path(__file__).resolve().parent.parent
HEAD = "id,side,qty,trigger\n"


def read(text, encoding="utf-8"):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "a.csv"
        p.write_bytes(text.encode(encoding))
        return read_accounts(p)


class Accounts(unittest.TestCase):
    def test_the_csv_holds_the_accounts_of_the_acceptance_case(self):
        case = json.loads((ROOT / "acceptance" / "case_d03.json").read_text())
        got = read_accounts(ROOT / "acceptance" / "accounts_d03.csv")
        self.assertEqual(got, [dict(a, side=1) for a in case["accounts"]])

    def test_same_result_as_the_acceptance_case(self):
        want = json.loads((ROOT / "acceptance" / "result_d03.json").read_text())["groups"]
        for name, r in play(read_accounts(ROOT / "acceptance" / "accounts_d03.csv")).items():
            self.assertEqual(int((r["closed"] > 0).sum()), want[name]["python"]["accounts"])
            self.assertAlmostEqual(r["closed"].sum(), want[name]["python"]["units"], places=9)
            self.assertAlmostEqual(r["prices"][-1], want[name]["python"]["price"], places=9)

    def test_a_whole_exported_sheet_in_either_encoding(self):
        sheet = (",合成账户与固定测试条件,,,,\n,,,,,\n,初始价,100,USD,,\n,账户 ID,方向,初始仓量（单位）,触发价（USD）,原始名义额（USD）\n"
                 ',S01,多,"1,000",93,100000\n,S02,空,5,108,500\n,合计,,"1,005",,100500\n,,,,,\n,限制,说明文字,,,\n')
        want = [dict(id="S01", side=1, qty=1000, trigger=93), dict(id="S02", side=-1, qty=5, trigger=108)]
        for encoding in ("utf-8", "utf-8-sig", "gb18030"):
            self.assertEqual(read(sheet, encoding), want)

    def test_trigger_prices_survive_the_conversion_to_margins(self):
        a = read(HEAD + "L1,long,3,92.5\nL2,long,1,40\nS1,short,7,104\nS2,short,2,180\n")
        m = market_from_accounts(a, 100, depth_usd=1e6)
        np.testing.assert_allclose(liquidation_price(m), [x["trigger"] for x in a], rtol=1e-12)
        self.assertTrue((m.margin > 0).all())

    def test_longs_close_in_a_fall_and_shorts_in_a_rise(self):
        a = read(HEAD + "L,long,10,95\nS,short,10,105\n")
        self.assertEqual(play(a, shock_pct=-6)["A"]["closed"].tolist(), [10, 0])
        self.assertEqual(play(a, shock_pct=6)["A"]["closed"].tolist(), [0, 10])
        self.assertLess(play(a, shock_pct=-6)["C"]["prices"][-1], 94)
        self.assertGreater(play(a, shock_pct=6)["C"]["prices"][-1], 106)

    def test_a_bad_file_is_an_error_that_names_the_line(self):
        for body, message in {
            "S1,long,ten,90\n": "line 2: quantity", "S1,long,-1,90\n": "line 2: quantity", "S1,long,nan,90\n": "line 2: quantity",
            "S1,long,1,\n": "line 2: trigger price", "S1,long,1\n": "line 2: trigger price", "S1,up,1,90\n": "line 2: side",
            "S1,long,1,90\n\nS1,long,1,90\n": "line 4: account id is used twice", ",long,1,90\n": "line 2: account id is missing",
            "S1,long,1,90\ntotal,,2,\n": "line 3: the total", "": "no accounts",
        }.items():
            with self.subTest(body), self.assertRaisesRegex(ValueError, message):
                read(HEAD + body)
        with self.assertRaisesRegex(ValueError, "no header row"):
            read("id,side,qty\nS1,long,1\n")
        with self.assertRaisesRegex(ValueError, "more than one column for qty"):
            read("id,side,qty,quantity,trigger\nS1,long,1,2,90\n")

    def test_an_account_already_past_its_trigger_is_an_error(self):
        for row in ("X,long,1,100", "X,long,1,120", "X,short,1,100", "X,short,1,90"):
            with self.subTest(row), self.assertRaisesRegex(ValueError, "account X"):
                play(read(HEAD + row + "\n"))


if __name__ == "__main__":
    unittest.main()
