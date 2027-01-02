import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import apply_cybersecurity_delta as d

DAY = "20260625"

class DeltaTests(unittest.TestCase):
    def test_cibr_nav_only(self):
        row={"etf":"CIBR","meta_asof":"2026/06/25","nav":"25","aum_usd":"1000000","shares_outstanding":"",
             "meta_source":"firsttrust_official_price_history",
             "source_url":d.CIBR_HISTORY.format(month=6,year=2026)}
        group={"etf":"CIBR","kind":"meta","date":DAY,"rows":[row]}
        self.assertEqual(d.check_group(group,[DAY]),("meta",DAY,"CIBR"))
        row["shares_outstanding"]="40000"
        with self.assertRaises(ValueError):d.check_group(group,[DAY])
    def test_source_and_date(self):
        row={"etf":"HACK","meta_asof":"2026/06/25","nav":"25","aum_usd":"1000000","shares_outstanding":"40000",
             "meta_source":"amplify_official_firestore_daily","source_url":d.HACK_DOC+"/daily/2026-06-25"}
        g={"etf":"HACK","kind":"meta","date":DAY,"rows":[row]}
        self.assertEqual(d.check_group(g,[DAY]),("meta",DAY,"HACK"))
        row["source_url"]=d.HACK_DOC+"/daily/2026-06-26"
        with self.assertRaises(ValueError):d.check_group(g,[DAY])
        with self.assertRaises(ValueError):d.check_group(g,["20260626"])
    def test_full_holdings(self):
        rows=[{"etf":"BUG","holding_asof":"2026/06/25","ticker":f"T{i}","shares_held":"2","market_value_usd":"10",
               "weight_pct":"5","holding_source":"globalx_official_full_csv",
               "source_url":"https://assets.globalxetfs.com/funds/holdings/bug_full-holdings_20260625.csv"} for i in range(20)]
        g={"etf":"BUG","kind":"holdings","date":DAY,"rows":rows}
        self.assertEqual(d.check_group(g,[DAY]),("holdings",DAY,"BUG"))
        rows[0]["weight_pct"]="0";rows[1]["weight_pct"]="0"
        with self.assertRaises(ValueError):d.check_group(g,[DAY])

if __name__=="__main__":unittest.main()
