"""Synthetic parser and safety fixtures; run with python tests/test_cybersecurity.py."""
import sys, unittest
from pathlib import Path
from datetime import date
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import cybersecurity as c
D=date(2026,12,24)
def table(rows):
    return "<table>"+"".join("<tr>"+"".join(f"<td>{cell}</td>" for cell in row)+"</tr>" for row in rows)+"</table>"
def value(x):
    if isinstance(x,dict):return {"mapValue":{"fields":{k:value(v) for k,v in x.items()}}}
    if isinstance(x,list):return {"arrayValue":{"values":[value(v) for v in x]}}
    if isinstance(x,int):return {"integerValue":str(x)}
    if isinstance(x,float):return {"doubleValue":x}
    return {"stringValue":x}
def doc(collection,day,fields):
    return {"name":"projects/amplify-etfs-data-feed/databases/(default)/documents/funds/HACK/"+collection+"/"+day,
            "fields":{k:value(v) for k,v in fields.items()}}
def positions():
    return [{"StockTicker":f"T{i}","SecurityName":f"Test holding {i}","CUSIP":f"TEST{i}",
             "Shares":1000+i,"Weightings":"5.00%","MarketValue":12000+i,"holding_type":"equity"} for i in range(20)]
class TestCybersecurity(unittest.TestCase):
    def test_cibr(self):
        header=["Security Name","Identifier","CUSIP","Classification","Shares / Quantity","Market Value","Weighting"]
        rows=[[f"Test Co {i}",f"T{i}",f"TEST{i}","Software","1,234","$8,000","5.00%"] for i in range(20)]
        h=c.parse_cibr_holdings("<div>Holdings of the Fund as of 12/23/2026 Total Number of Holdings (excluding cash): 20</div>"+table([header]+rows),D)
        self.assertEqual(len(h),20);self.assertEqual(h.weight_pct.sum(),100);self.assertEqual(h.holding_asof.iloc[0],"2026/12/23")
        m=c.parse_cibr_meta("<div>Current Fund Data (as of 12/23/2026)</div>"+table([["Closing NAV1","$20"],["Total Net Assets","$100,000,000"],["Outstanding Shares","5,000,000"]]),D)
        self.assertEqual(m.shares_outstanding.iloc[0],5_000_000)
        with self.assertRaises(ValueError):
            c.parse_cibr_holdings("<div>Holdings of the Fund as of 12/23/2026 Total Number of Holdings (excluding cash): 20</div>"+table([header]+rows[:10]),D)
    def test_hack(self):
        h=c.parse_hack_holdings(doc("holdings","2026-12-23",{"asOfDate":"2026-12-23","holdings":positions()}),D)
        self.assertEqual(len(h),20);self.assertEqual(h.weight_pct.sum(),100)
        m=c.parse_hack_daily(doc("daily","2026-12-23",{"NAV":20.1234,"SharesOutstanding":5_000_000,"NetAssets":100_617_000}),D)
        self.assertEqual(m.nav.iloc[0],20.1234);self.assertEqual(m.shares_outstanding.iloc[0],5_000_000)
        with self.assertRaises(ValueError):c.parse_hack_holdings(doc("holdings","2026-12-25",{"asOfDate":"2026-12-25","holdings":positions()}),D)
        with self.assertRaises(ValueError):c.parse_hack_holdings(doc("holdings","2026-12-23",{"asOfDate":"2026-12-22","holdings":positions()}),D)
    def test_bug_csv(self):
        csv="Global X Cybersecurity ETF\nFund Holdings Data as of 12/23/2026\n% of Net Assets,Ticker,Name,SEDOL,Market Price ($),Shares Held,Market Value ($)\n"
        csv+="\n".join(f"5,T{i},Test {i},SED{i},20,1000,20000" for i in range(20))
        csv+='\n"Disclaimer"'
        h=c.parse_bug_csv(csv,c.BUG_CSV.format(date="20261223"),date(2026,12,23),D)
        self.assertEqual(len(h),20);self.assertEqual(h.shares_held.iloc[0],1000)
        with self.assertRaises(ValueError):c.parse_bug_csv(csv,c.BUG_CSV.format(date="20261224"),date(2026,12,24),D)
    def test_bug_meta_dates(self):
        us="<h3>Fund Details</h3><p>As of Dec 23, 2026</p><p>Ticker BUG</p><p>Net Assets $1.25 billion</p><p>Shares Outstanding 50,000,000</p><p>Number of Holdings 20</p><h3>ETF Prices</h3><p>As of Dec 23, 2026 NAV $25.00</p>"
        m=c.parse_bug_us_meta(us,D)
        self.assertEqual(m.shares_outstanding.iloc[0],50_000_000)
        self.assertEqual(m.aum_usd.iloc[0],1_250_000_000);self.assertEqual(m.nav.iloc[0],25)
        mismatch=c.parse_bug_us_meta(us.replace("Dec 23, 2026 NAV","Dec 24, 2026 NAV"),D)
        self.assertTrue(mismatch.nav.isna().all())
        br="<div><h3>Key Information As of 12/23/26</h3>"+table([["Inception Date","10/25/19"],["Net Assets","$1.25 billion"],["NAV","$25.00"]])+"</div>"+table([["Ticker","BUG"],["Number of Holdings","20"]])
        m=c.parse_bug_br_meta(br,D)
        self.assertTrue(m.shares_outstanding.isna().all());self.assertEqual(m.aum_usd.iloc[0],1_250_000_000)
    def test_numeric_fallback(self):
        self.assertEqual(c.number("1.25 billion"),1_250_000_000)
        self.assertEqual(c.number("0.012%"),0.012)
        self.assertEqual(c.number("1e-5"),0.00001)
        self.assertIsNone(c.number("--"))
if __name__=="__main__":unittest.main()
