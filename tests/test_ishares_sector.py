"""Offline tests for official date, product, quantities and data precedence."""
import sys,unittest,json,tempfile
from datetime import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import ishares_sector as a
import archive
import pandas as pd

NOW=datetime(2026,12,31,9,tzinfo=a.TZ)
D='20261229'

def series(v):return {'value':v}

def holding_json(day=D):
    t='IXN'
    n=10
    points={'ticker':series([f'{x:04d}' for x in range(n)]),'issueName':series(['Security']*n),
            'unitsHeld':series([100]*n),'holdingPercent':series([10]*n),
            'marketValue':series([1000]*n),'isin':series(['US0000000001']*n),
            'asOfDate':series(int(day))}
    return {'productId':a.PRODUCTS[t][0],'fundName':a.PRODUCTS[t][2],'currencyCode':'USD',
        'componentsByNameMap':{'holdings':{'containersByNameMap':{'all':{'dataPointsByNameMap':points}}}}}

def wb():
    def row(vals):return '<ss:Row>'+''.join('<ss:Cell><ss:Data ss:Type="String">'+v+'</ss:Data></ss:Cell>' for v in vals)+'</ss:Row>'
    header=row(['As Of','NAV per Share','Ex-Dividends','Shares Outstanding'])
    rows=row(['Dec 29, 2026','114.123456','--','1250000'])+row(['Dec 30, 2026','115.25','--','1200000'])
    return ('<ss:Workbook xmlns:ss="'+a.NS['ss']+'"><ss:Worksheet ss:Name="Holdings"><ss:Table>'+
        row(['12/29/2026'])+row([a.PRODUCTS['IXN'][2]])+'</ss:Table></ss:Worksheet>'+
        '<ss:Worksheet ss:Name="Historical"><ss:Table>'+header+rows+'</ss:Table></ss:Worksheet></ss:Workbook>').encode()

class IsharesSectorTests(unittest.TestCase):
    def test_holdings_exact_date_and_full_weight(self):
        r=a.parse_holdings(holding_json(),'IXN',NOW,D)
        self.assertEqual(len(r),10)
        self.assertEqual(r['ticker'].iloc[0],'0000')
        self.assertEqual(r['shares_held'].sum(),1000)
        self.assertEqual(r['weight_pct'].sum(),100)
        self.assertEqual(r['source_holding_asof'].unique().tolist(),['2026/12/29'])
        with self.assertRaises(ValueError):a.parse_holdings(holding_json(),'IXN',NOW,'20261230')
        with self.assertRaises(ValueError):a.parse_holdings(holding_json('20261231'),'IXN',NOW)
        with self.assertRaises(ValueError):a.parse_holdings(holding_json(),'IYW',NOW,D)
        bad=holding_json()
        p=a.points(bad,'holdings','all');p['holdingPercent']=series([1]*10)
        with self.assertRaises(ValueError):a.parse_holdings(bad,'IXN',NOW,D)

    def test_historical_independent_date(self):
        r=a.parse_history(wb(),'IXN',NOW,'20261201','20261230')
        self.assertEqual(r.meta_asof.tolist(),['2026/12/29','2026/12/30'])
        self.assertEqual(r.shares_outstanding.tolist(),[1250000,1200000])
        self.assertAlmostEqual(r.nav.iloc[0],114.123456)
        self.assertEqual(set(r.aum_source),{a.AUM_ESTIMATE})
        with self.assertRaises(ValueError):a.parse_history(wb(),'IXC',NOW,D,D)

    def test_roster(self):
        from latest_snapshot import configured_tickers
        self.assertEqual(len(a.TICKERS),18)
        self.assertGreaterEqual(len(configured_tickers()),66)
        self.assertTrue(set(a.TICKERS).issubset(configured_tickers()))

    def test_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            old=tmp/'spdr_tema_tech_etf_meta_20261229.csv.gz'
            new=tmp/'spdr_tema_tech_etf_meta_20261229.csv'
            arow=a.parse_history(wb(),'IXN',NOW,D,D).iloc[0].to_dict()
            oldrow=dict(arow,shares_outstanding=100,meta_source='ishares_page',fetched_at_taipei='2026-12-30 01:00:00')
            archive.write_gzip(old,[oldrow]);new.write_bytes(archive.csv_bytes([arow]))
            data,accepted,_=archive.merge_same_date(old,new)
            self.assertEqual(accepted,1)
            self.assertIn(b'1250000',data)
            archive.write_gzip(old,[arow]);new.write_bytes(archive.csv_bytes([oldrow]))
            _,accepted,_=archive.merge_same_date(old,new)
            self.assertEqual(accepted,0)

if __name__=='__main__':unittest.main()
