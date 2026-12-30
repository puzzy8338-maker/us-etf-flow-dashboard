"""Offline XL contract tests; no GitHub runner HTTP required."""
from datetime import datetime
from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pandas as pd
from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import archive
import ssga_xl as xl

NOW = datetime.fromisoformat('2026-12-30T10:00:00+08:00')
PAGE = 'https://www.ssga.com/us/en/intermediary/etfs/example'
PAGE_HTML = '''<h1>State Street Sector ETF</h1>
Fund Net Cash Amount as of Dec 28 2026 Net Cash Amount $10,000.02
Fund Net Asset Value as of Dec 28 2026 NAV NAV Definition $49.88
Shares Outstanding 156.00 M Assets Under Management $7,781.08 M Most Recent NAV / NAV History'''


def workbook(ticker='XLB', rows=None):
    w = Workbook()
    s = w.active
    s.title = 'navhist'
    for r in [('Fund Name:', 'State Street Sector ETF'), ('Ticker Symbol:', ticker),
              (None,), ('Date','NAV','Shares Outstanding','Total Net Assets')]:
        s.append(r)
    if rows is None:
        rows=[('30-Dec-2026',100,50,5000), ('29-Dec-2026',49.988746,155997450,7798116971.11),
              ('28-Dec-2026',49.879562,155997450,7781084440.12),
              ('24-Dec-2026',49.698501,155997450,7752839415.29)]
    for r in rows:s.append(r)
    out=BytesIO()
    w.save(out)
    return out.getvalue()


class XLTest(unittest.TestCase):
    def test_all_tickers(self):
        self.assertEqual(len(xl.XL_TICKERS),11)
        for t in xl.XL_TICKERS:
            row=xl.parse_nav_history(workbook(t),t,NOW)
            self.assertEqual(row['etf'],t)
            self.assertTrue(row['source_url'].endswith(f'navhist-us-en-{t.lower()}.xlsx'))
            self.assertEqual(row['meta_asof'],'2026/12/29')
            self.assertEqual(row['shares_outstanding'],155997450)
            self.assertEqual(row['nav'],49.988746)
            self.assertEqual(row['aum_usd'],7798116971.11)

    def test_identity_and_date_rejection(self):
        with self.assertRaises(ValueError):xl.parse_nav_history(workbook('XLC'),'XLB',NOW)
        with self.assertRaises(ValueError):xl.parse_nav_history(workbook(),'XLB',NOW,'20261230')
        with self.assertRaises(ValueError):xl.parse_nav_history(workbook(),'XLB',NOW,'20261225')
        row=xl.parse_nav_history(workbook(),'XLB',NOW,'20261224')
        self.assertEqual(row['meta_asof'],'2026/12/24')
        before_close=datetime.fromisoformat('2026-12-29T22:00:00+08:00')
        self.assertEqual(xl.parse_nav_history(workbook(),'XLB',before_close)['meta_asof'],'2026/12/28')

    def test_invalid_latest_conflicting_and_incomplete(self):
        data=workbook(rows=[('29-Dec-2026',10,100,1000),('29-Dec-2026',11,100,1100),
                            ('28-Dec-2026',10,None,1000),('24-Dec-2026',10,100,1000)])
        self.assertEqual(xl.parse_nav_history(data,'XLB',NOW)['meta_asof'],'2026/12/24')

    def test_fetch_order_and_cash_independent(self):
        calls=[]
        def get(url,**kw):
            calls.append(url)
            return SimpleNamespace(content=workbook()) if url.endswith('.xlsx') else SimpleNamespace(text=PAGE_HTML)
        row=xl.fetch_meta('XLB',get,PAGE,now=NOW).iloc[0]
        self.assertEqual(calls,[xl.nav_url('XLB'),PAGE])
        self.assertEqual(row.meta_source,xl.NAV_SOURCE)
        self.assertIsNone(row.net_cash_usd)
        row=xl.fetch_meta('XLB',get,PAGE,target='20261228',now=NOW).iloc[0]
        self.assertEqual(row.nav,49.879562)
        self.assertEqual(row.net_cash_usd,10000.02)
        self.assertEqual(row.net_cash_asof,'2026/12/28')

    def test_fallback_exact_only(self):
        def get(url,**kw):
            if url.endswith('.xlsx'):raise RuntimeError('unavailable')
            return SimpleNamespace(text=PAGE_HTML)
        row=xl.fetch_meta('XLB',get,PAGE,now=NOW).iloc[0]
        self.assertEqual(row.meta_source,xl.PAGE_SOURCE)
        self.assertEqual(row.shares_outstanding,156000000)
        with self.assertRaises(RuntimeError):xl.fetch_meta('XLB',get,PAGE,target='20261224',now=NOW)
        no_shares=PAGE_HTML.replace('Shares Outstanding 156.00 M','')
        with self.assertRaises(RuntimeError):
            xl.fetch_meta('XLB',lambda url,**kw: SimpleNamespace(content=b'bad',text=no_shares),PAGE,now=NOW)

    def test_archive_exact_source_wins_and_cash_can_be_added(self):
        d='20261228'
        exact=xl.parse_nav_history(workbook(),'XLB',NOW,d)
        page,cash=xl.parse_page(PAGE_HTML,'XLB',PAGE,NOW)
        page.update(cash)
        page['fetched_at_taipei']='2026-12-30T18:30:00+08:00'
        with TemporaryDirectory() as td:
            old=Path(td)/f'spdr_tema_tech_etf_meta_{d}.csv.gz'
            new=old.with_suffix('')
            archive.write_gzip(old,[exact])
            new.write_bytes(archive.csv_bytes([page]))
            result,_,_=archive.merge_same_date(old,new)
            new.write_bytes(result)
            merged=archive.rows(new)[0]
            self.assertEqual(merged['meta_source'],xl.NAV_SOURCE)
            self.assertEqual(merged['shares_outstanding'],'155997450.0')
            self.assertEqual(merged['net_cash_usd'],'10000.02')
            archive.write_gzip(old,[page])
            new.write_bytes(archive.csv_bytes([exact]))
            result,_,_=archive.merge_same_date(old,new)
            new.write_bytes(result)
            self.assertEqual(archive.rows(new)[0]['meta_source'],xl.NAV_SOURCE)

    def test_update_meta_before_independent_holdings(self):
        # Existing date tests have a minimal collector fallback; replace the
        # whole collector object here, so the integration test is offline.
        try:
            import update
        except ModuleNotFoundError:
            sys.modules['collector']=SimpleNamespace(pd=pd)
            import update
        calls=[]
        def meta(*a,**kw):
            calls.append('meta')
            return pd.DataFrame([xl.parse_nav_history(workbook(),'XLB',NOW)])
        def hold(*a,**kw):
            calls.append('holdings')
            return pd.DataFrame([dict(etf='XLB',holding_asof='2026/12/28',ticker='ABC',shares_held=1,weight_pct=100)])
        collector=SimpleNamespace(pd=pd,parse_ticker_list=lambda _:['XLB'],
                                  http_get=None,fund_page_url=lambda _:PAGE,fetch_etf_holdings=hold)
        with TemporaryDirectory() as td, patch.object(update,'c',collector), \
                patch.object(xl,'fetch_meta',side_effect=meta), patch.object(update,'datetime',wraps=datetime) as clock:
            clock.now.return_value=NOW
            info,errors=update.normal_snapshots('XLB',td,'20261229')
            self.assertEqual(calls,['meta','holdings'])
            self.assertEqual(info['meta']['date'],'20261229')
            self.assertEqual(info['holdings']['date'],'20261228')
            self.assertEqual(errors,[])


if __name__ == '__main__':
    unittest.main()
