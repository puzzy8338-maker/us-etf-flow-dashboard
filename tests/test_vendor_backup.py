import os,sys,unittest,tempfile
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import vendor_backup as v
import archive
import ssga_xl as ss

NOW=datetime(2027,1,2,10,0,tzinfo=ss.TAIPEI)
D='20261231'
class VendorTests(unittest.TestCase):
    def test_scope_and_opt_in(self):
        self.assertEqual(len(v.session_dates(NOW,v.START,v.END)),132)
        self.assertFalse(v.session_dates(NOW,'20260620','20260624'))
        self.assertEqual(v.Client(NOW,{'EQUIBLES_API_KEY':'secret'}).active,set())
        self.assertEqual(v.Client(NOW,{'ETF_BACKUP_PUBLIC_PROVIDERS':'equibles'}).active,set())
        self.assertEqual(v.Client(NOW,{'ETF_BACKUP_PUBLIC_PROVIDERS':'equibles','EQUIBLES_API_KEY':'secret'}).active,{'equibles'})
    def test_fill_no_override_and_conflict(self):
        old=dict(etf='XBI',meta_asof='2026/12/31',nav=100,meta_source='official')
        new=v.meta('XBI',D,'equibles',{'nav':101,'shares_outstanding':200},NOW)
        row=v.merge_meta(old,new,D)
        self.assertEqual(row['nav'],100)
        self.assertEqual(row['shares_outstanding'],200)
        self.assertEqual(row['shares_outstanding_source'],'backup_equibles')
        self.assertEqual(v.merge_meta(old,new,'20261230'),old)
        self.assertEqual(v.merge_meta(dict(old,aum_usd=100),new,D),dict(old,aum_usd=100))
        self.assertEqual(v.merge_meta(dict(old,asof_adjustment='next_session'),new,D),dict(old,asof_adjustment='next_session'))
    def test_official_supersedes_backup(self):
        old=v.meta('XBI',D,'equibles',{'nav':101,'shares_outstanding':200},NOW)
        new=dict(etf='XBI',meta_asof='2026/12/31',nav=100,meta_source='ssga_nav_history_xlsx')
        row=v.merge_meta(old,new,D)
        self.assertEqual(row['nav'],100)
        self.assertEqual(row['nav_source'],'ssga_nav_history_xlsx')
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/'spdr_tema_tech_etf_meta_20261231.csv.gz'
            b=Path(td)/'spdr_tema_tech_etf_meta_20261231.csv'
            archive.write_gzip(a,[old]);b.write_bytes(archive.csv_bytes([new]))
            blob,count,_=archive.merge_same_date(a,b)
            self.assertEqual(count,1);self.assertIn(b'100',blob)
    def test_partial_holdings_rejected(self):
        items=[dict(name='A',shares=10,weight=100,value=100,valueCurrency='USD')]
        self.assertEqual(len(v.full_holdings('XBI',D,'equibles',items,1,NOW)),1)
        self.assertEqual(v.full_holdings('XBI',D,'equibles',items,2,NOW),[])
        self.assertEqual(v.full_holdings('XBI',D,'equibles',[dict(items[0],weight=10)],1,NOW),[])
    def test_429_safe(self):
        c=v.Client(NOW,{'ETF_BACKUP_PUBLIC_PROVIDERS':'equibles','EQUIBLES_API_KEY':'private'})
        c.session.get=Mock(return_value=Mock(status_code=429))
        self.assertIsNone(c.get('equibles','https://api.equibles.com/'))
        self.assertIsNone(c.get('equibles','https://api.equibles.com/'))
        self.assertEqual(c.session.get.call_count,1)
        self.assertNotIn('private',str(c.errors))
    def test_equibles_date_identity(self):
        c=v.Client(NOW,{'ETF_BACKUP_PUBLIC_PROVIDERS':'equibles','EQUIBLES_API_KEY':'secret'})
        c.get=Mock(return_value={'ticker':'XBI','data':[{'date':'2026-12-31','navPerShare':100,
            'currency':'USD','sharesOutstanding':200},{'date':'2027-01-01','navPerShare':120,
            'currency':'USD','sharesOutstanding':300}], 'meta':{'hasMore':False}})
        self.assertEqual(set(c.equity_range('equibles','XBI',[D])),{D})
        self.assertEqual(c.equity_range('equibles','GLD',[D]),{})
if __name__=='__main__':unittest.main()
