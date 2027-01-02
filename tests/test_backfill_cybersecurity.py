"""Synthetic tests: strict history identities, dates and non-estimation."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backfill_cybersecurity as b

D = date(2026, 12, 31)


class TestHistory(unittest.TestCase):
    def test_cibr_nav_only(self):
        page = """<h1>First Trust Nasdaq Cybersecurity ETF (CIBR)</h1><table>
        <tr><th>Date</th><th>Market Price<sup>1</sup></th><th>Net Asset Value<sup>2</sup></th>
        <th>Bid/Ask Midpoint</th><th>Volume<sup>1</sup></th><th>Net Assets<sup>2</sup></th></tr>
        <tr><td>12/1/2026</td><td>$20.01</td><td>$20.00</td><td>$20.03</td><td>500</td><td>$123,456,789</td></tr>
        <tr><td>12/2/2026</td><td>$21.01</td><td>$21.00</td><td>$21.03</td><td>500</td><td>$125,456,789</td></tr></table>"""
        df = b.cibr_history(page, "official", ["20261201"], D)
        self.assertEqual(list(df.meta_asof), ["2026/12/01"])
        self.assertEqual(df.nav.iloc[0], 20)
        self.assertEqual(df.aum_usd.iloc[0], 123456789)
        self.assertTrue(df.shares_outstanding.isna().all())
        with self.assertRaises(ValueError):
            b.cibr_history(page.replace("(CIBR)", "(FAKE)"), "official", ["20261201"], D)

    def test_bug_history(self):
        content = ("date,ticker,nav,net_assets,shares_outstanding,volume\n"
                   "2026-12-24,BUG,20.00,100000000,5000000,1000\n"
                   "2026-12-25,BUG,20.00,100000000,5000000,\n"
                   "2026-12-28,BUG,21.00,107100000,5100000,2000\n")
        df = b.bug_history(content, ["20261224", "20261228"], D)
        self.assertEqual(list(df.meta_asof), ["2026/12/24", "2026/12/28"])
        self.assertEqual(list(df.shares_outstanding), [5000000, 5100000])
        with self.assertRaises(ValueError):
            b.bug_history(content.replace("5100000,", ","), ["20261224", "20261228"], D)
        with self.assertRaises(ValueError):
            b.bug_history(content.replace("BUG", "FAKE"), ["20261224"], D)
        with self.assertRaises(ValueError):
            b.bug_history(content + "2026-12-24,BUG,20,100000000,5000000,1000\n", ["20261224"], D)


    def test_bug_issuer_duplicate_and_currency_contract(self):
        header=("Global X Cybersecurity ETF\nFund Holdings Data as of 12/24/2026\n"
                "% of Net Assets,Ticker,Name,SEDOL,Market Price ($),Shares Held,Market Value ($)\n")
        records=[f"5,T{i},Test {i},SED{i},20,1000,20000" for i in range(20)]
        expected=date(2026,12,24)
        url="https://assets.globalxetfs.com/funds/holdings/bug_full-holdings_20261224.csv"
        duplicates=header+"\n".join([r for row in records for r in (row,row)])
        df=b.parse_bug_history_holdings(duplicates,url,expected,D)
        self.assertEqual(len(df),20)
        self.assertEqual(df.weight_pct.sum(),100)
        self.assertTrue((df.holding_data_status=="issuer_duplicate_rows_removed").all())
        contracts=header+"\n".join(records+[",,CURRENCY CONTRACT - USD,,,12345,"])
        df=b.parse_bug_history_holdings(contracts,url,expected,D)
        self.assertEqual(len(df),21)
        self.assertTrue(df.iloc[-1:][["weight_pct","market_value_usd"]].isna().all(axis=None))
        self.assertEqual(df.iloc[-1].shares_held,12345)
        self.assertEqual(df.iloc[-1].holding_data_status,"issuer_missing_currency_contract_valuation")
        with self.assertRaises(ValueError):
            b.parse_bug_history_holdings(contracts.replace("CURRENCY CONTRACT - USD","OTHER"),url,expected,D)


if __name__ == "__main__":
    unittest.main()
