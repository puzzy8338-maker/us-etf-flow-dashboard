import unittest,sys,io,csv
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from openpyxl import Workbook
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import four_etfs as f
import ssga_xl as ss

NOW=datetime(2027,1,2,12,tzinfo=ZoneInfo('Asia/Taipei'))

def book(title,rows):
    w=Workbook();s=w.active;s.title=title
    for r in rows:s.append(r)
    b=io.BytesIO();w.save(b);return b.getvalue()

class TestFourEtfs(unittest.TestCase):
    def test_gld_nav_registered_mark(self):
        b=book('navhist',[['Fund Name:','SPDR Gold Shares'],['Ticker Symbol:','GLD®'],[],['Date','NAV','Shares Outstanding','Total Net Assets'],
                         ['31-Dec-2026',30,100,3000],['01-Jan-2027',30,100,3000]])
        self.assertEqual(ss.parse_nav_history(b,'GLD',NOW)['meta_asof'],'2026/12/31')
        self.assertEqual(len(ss.parse_nav_history_rows(b,'GLD',NOW,start='20261201',end='20261231')),1)
    def test_gold_is_ounces_and_no_holiday(self):
        b=book('US GLD Historical Archive',[['Date','Total Ounces of Gold in the Trust'],['31-Dec-2026',4532.25],['01-Jan-2027',4532.25]])
        r=f.parse_gld_gold(b,NOW,'20261201','20261231').iloc[0]
        self.assertEqual(r.holding_quantity_unit,'troy_oz');self.assertEqual(r.shares_held,4532.25)
        self.assertIsNone(r.market_value_usd);self.assertIsNone(r.weight_pct)
    def test_botz_exact_date(self):
        rows=[[f.NAME['BOTZ']],['Fund Holdings Data as of 12/31/2026'],['% of Net Assets','Ticker','Name','SEDOL','Market Price ($)','Shares Held','Market Value ($)']]
        rows.extend([[2.5,f'T{i}','Holding '+str(i),str(i),10,30,300] for i in range(40)])
        out=io.StringIO();csv.writer(out).writerows(rows);b=out.getvalue().encode()
        self.assertEqual(len(f.parse_botz_csv(b,'20261231',NOW)),40)
        with self.assertRaises(ValueError):f.parse_botz_csv(b,'20261230',NOW)
    def test_ppa_business_date(self):
        x={'cusip':'46137V100','effectiveDate':'2027-01-01','effectiveBusinessDate':'2026-12-31','totalNumberOfHoldings':40,
           'holdings':[{'ticker':f'T{i}','issuerName':f'Holding {i}','units':100,'percentageOfTotalNetAssets':2.5,'marketValueBase':1000} for i in range(40)]}
        self.assertEqual(set(f.parse_ppa_hold(x,NOW).holding_asof),{'2026/12/31'})
        with self.assertRaises(ValueError):f.parse_ppa_hold(x,NOW,'20261230')
    def test_ppa_nav_only(self):
        x={'cusip':'46137V100','currency':'USD','lineChartData':[{'type':'NAV','data':[{'date':'12/31/2026','value':10},{'date':'01/01/2027','value':10}]}]}
        df=f.parse_ppa_nav(x,NOW,'20261201','20270101');self.assertEqual(len(df),1)
        self.assertTrue(df.shares_outstanding.isna().all());self.assertTrue(df.aum_usd.isna().all())
    def test_ppa_latest_price(self):
        x={'cusip':'46137V100','effectiveDate':'2026-12-31','currency':'USD','nav':10,'sharesOutstanding':100,'marketValue':1000}
        self.assertEqual(f.parse_ppa_price(x,NOW).shares_outstanding.iloc[0],100)
        with self.assertRaises(ValueError):f.parse_ppa_price(x,NOW,'20261230')
if __name__=='__main__':unittest.main()
