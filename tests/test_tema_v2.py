"""Test the redesigned Tema dated sources without network."""
from datetime import datetime
from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
from openpyxl import Workbook
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import tema_v2 as t
NOW=datetime.fromisoformat('2026-12-30T09:00:00+08:00')
DAY='20261229'
FMT='2026/12/29'
CSV=b'''holdings_date,ticker,cusip,proper_name,shares,market_value,percent_of_nav,is_cash,country,sector
2026-12-29,000660 KS,,KOREAN COMPANY,120,9000,0.9,0,South Korea,IT
2026-12-29,SPV,000123456,PRIVATE EXPOSURE,12.25,900,0.09,0,,IT
2026-12-29,,,CASH & CASH EQUIVALENTS,,100,0.01,1,,
'''


def page(ticker='DISK',meta_date='Dec 29, 2026',hold_date='Dec 29, 2026',link_key='12292026',count=3):
    labels={'Ticker':ticker,'CUSIP':'87975E750','AUM':'$57,886,748','Shares Outstanding':'2,650,000',
            'NAV':'$21.84','Inception Date':'Jun 29, 2026','Primary Exchange':'NYSE'}
    fields=''.join(f'<div class="kv-row"><div class="kv-row__label">{k}</div><span class="kv-row__value">{v}</span></div>' for k,v in labels.items())
    html=f'''<h1>{ticker} ETF</h1><div id="fund-details"><div class="section-head"><h2>Fund Snapshot</h2><div class="pill">As of {meta_date}</div></div>{fields}</div>
    <div>Performance As of Nov 30, 2026</div><div id="holdings" data-as-of="As of {hold_date}" data-count="{count}">
    <div data-holdings-pill>Top 10 of {count} · As of {hold_date}</div>
    <a href="/hubfs/fund-data/holdings/{ticker}-holdings-{link_key}.csv">CSV</a>
    <a href="/hubfs/fund-data/holdings/{ticker}-holdings-{link_key}.xlsx">XLSX</a>
    </div>'''
    return BeautifulSoup(html,'html.parser')


def workbook(ticker='DISK',day='12/29/2026'):
    w=Workbook();s=w.active;s.title=ticker
    for r in [(ticker,), (day,),t.XLSX_FIELDS,(None,),
              (0.9,'KOREAN COMPANY','000660 KS',None,120,9000),
              (0.09,'PRIVATE EXPOSURE','SPV','000123456',12.25,900),
              (0.01,'CASH & CASH EQUIVALENTS',None,None,None,100)]:s.append(r)
    b=BytesIO();w.save(b);return b.getvalue()


class TemaTest(unittest.TestCase):
    def test_four_fund_snapshot_and_independent_holdings_dates(self):
        for ticker in t.TICKERS:
            p=page(ticker,meta_date='Dec 28, 2026')
            m=t.parse_meta(p,ticker,NOW).iloc[0]
            self.assertEqual(m.meta_asof,'2026/12/28')
            self.assertEqual(m.shares_outstanding,2650000)
            self.assertEqual(m.nav,21.84)
            self.assertEqual(m.aum_usd,57886748)
            d,n,links=t.holdings_manifest(p,ticker)
            self.assertEqual((d,n),(DAY,3))
            self.assertTrue(links['csv'].endswith(f'{ticker}-holdings-12292026.csv'))

    def test_csv_identity_and_units(self):
        for ticker in t.TICKERS:
            d,n,links=t.holdings_manifest(page(ticker),ticker)
            f=t.parse_holdings(CSV,ticker,d,n,links['csv'],'csv',NOW)
            self.assertEqual(f.holding_asof.tolist(),[FMT]*3)
            self.assertEqual(f.ticker.tolist(),['000660 KS','SPV',''])
            self.assertEqual(f.cusip.iloc[1],'000123456')
            self.assertAlmostEqual(f.weight_pct.sum(),100)
            self.assertEqual(f.shares_held.iloc[1],12.25)
            self.assertTrue(pd.isna(f.shares_held.iloc[2]))

    def test_wrong_date_count_or_wrong_ticker_rejects(self):
        with self.assertRaises(ValueError):t.parse_meta(page('NASA'),'DISK',NOW)
        with self.assertRaises(ValueError):t.holdings_manifest(page(link_key='12282026'),'DISK')
        d,n,links=t.holdings_manifest(page(),'DISK')
        with self.assertRaises(ValueError):t.parse_holdings(CSV.replace(b'2026-12-29',b'2026-12-28',1),'DISK',d,n,links['csv'],'csv',NOW)
        with self.assertRaises(ValueError):t.parse_holdings(CSV,'DISK',d,n+1,links['csv'],'csv',NOW)
        with self.assertRaises(ValueError):t.parse_holdings(workbook(day='12/28/2026'),'DISK',d,n,links['xlsx'],'xlsx',NOW)
        with self.assertRaises(ValueError):t.parse_holdings(workbook('NASA'),'DISK',d,n,links['xlsx'],'xlsx',NOW)
        with self.assertRaises(ValueError):t.parse_holdings(CSV.replace(b'0.9,0,',b'0.5,0,'),'DISK',d,n,links['csv'],'csv',NOW)

    def test_xlsx_fallback(self):
        calls=[]
        def get(url,**kw):
            calls.append(url)
            if url.endswith('.csv'):raise RuntimeError('not available')
            return SimpleNamespace(content=workbook())
        f=t.fetch_holdings(page(),'DISK',get)
        self.assertEqual(f.ticker.iloc[0],'000660 KS')
        self.assertEqual(f.holding_source.iloc[0],'tema_dated_holdings_xlsx')
        self.assertEqual(len(calls),2)

    def test_update_independent_meta_and_holdings(self):
        try:
            import update
        except ModuleNotFoundError:
            sys.modules['collector']=SimpleNamespace(pd=pd)
            import update
        calls=[]
        p=page()
        def get(url,**kw):
            calls.append(url)
            if url.endswith('/disk'):return SimpleNamespace(text=str(p))
            if url.endswith('.csv'):return SimpleNamespace(content=CSV)
            raise RuntimeError('unexpected')
        c=SimpleNamespace(pd=pd,parse_ticker_list=lambda _:['DISK'],http_get=get)
        with TemporaryDirectory() as folder,patch.object(update,'c',c),patch.object(update,'datetime',wraps=datetime) as clock:
            clock.now.return_value=NOW
            result,errors=update.normal_snapshots('DISK',folder,'20261229')
            self.assertEqual(result['meta']['date'],DAY)
            self.assertEqual(result['holdings']['date'],DAY)
            self.assertEqual(len(calls),2)
            self.assertEqual(errors,[])

if __name__=='__main__':
    unittest.main()
