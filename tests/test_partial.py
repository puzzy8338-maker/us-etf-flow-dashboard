"""Offline tests for 4x refresh and per-ETF partial update protection."""
import unittest, tempfile, sys, csv, gzip, json, pathlib, importlib, types
from unittest.mock import patch
from contextlib import contextmanager
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import archive

class TestPartial(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        root=pathlib.Path(self.tmp.name)
        self.src=root/'input';self.src.mkdir()
        self.data=root/'data';self.data.mkdir()
        self.patcher=patch.object(archive,'DATA',self.data);self.patcher.start()
    def tearDown(self):
        self.patcher.stop();self.tmp.cleanup()
    def write(self,kind,rows_):
        prefix='leveraged_etf_meta' if kind=='leveraged' else 'spdr_tema_tech_etf_'+kind
        p=self.src/f'{prefix}_20261224.csv'
        keys=list(dict.fromkeys(k for r in rows_ for k in r))
        with p.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,keys);w.writeheader();w.writerows(rows_)
        return p
    def test_meta_independent_and_progressive(self):
        self.write('meta',[{'etf':'A','meta_asof':'2026-12-24','nav':'100','aum_usd':'1000','shares_outstanding':'10'}])
        archive.import_dir(self.src,protect=True);archive.build_index()
        e=json.loads((self.data/'index.json').read_text())['dates'][0]
        self.assertFalse(e['paired']);self.assertEqual(e['meta']['etfs'],1)
        # Later attempt fixes ETF B but A request fails or returns stale data.
        p=self.write('meta',[{'etf':'A','meta_asof':'2026-12-23','nav':'99','aum_usd':'990','shares_outstanding':'10'}, {'etf':'B','meta_asof':'2026-12-24','nav':'200','aum_usd':'2000','shares_outstanding':'10'}])
        rejected=archive.import_dir(self.src,protect=True)
        self.assertEqual(rejected[0]['status'],'invalid')
        self.write('meta',[{'etf':'B','meta_asof':'2026-12-24','nav':'200','aum_usd':'2000','shares_outstanding':'10'}])
        archive.import_dir(self.src,protect=True)
        data={r['etf']:r for r in archive.rows(self.data/(p.name+'.gz'))}
        self.assertEqual(data['A']['nav'],'100');self.assertEqual(data['B']['nav'],'200')
        # Complement holdings later, making date paired.
        self.write('holdings',[{'etf':'A','holding_asof':'2026-12-24','ticker':'ABC','shares_held':'10','weight_pct':'20'}])
        archive.import_dir(self.src,protect=True);archive.build_index()
        e=json.loads((self.data/'index.json').read_text())['dates'][0]
        self.assertTrue(e['paired'])
    def test_holdings_whole_groups(self):
        p=self.write('holdings',[{'etf':'A','holding_asof':'2026-12-24','ticker':'ABC','shares_held':'10','weight_pct':'20'},
            {'etf':'A','holding_asof':'2026-12-24','ticker':'DEF','shares_held':'5','weight_pct':'10'}])
        archive.import_dir(self.src,protect=True)
        self.write('holdings',[{'etf':'A','holding_asof':'2026-12-24','ticker':'ABC','shares_held':'','weight_pct':'20'},
            {'etf':'B','holding_asof':'2026-12-24','ticker':'XYZ','shares_held':'7','weight_pct':'5'}])
        archive.import_dir(self.src,protect=True)
        rs=archive.rows(self.data/(p.name+'.gz'))
        self.assertEqual(len(rs),3)
        self.assertEqual(next(r for r in rs if r['ticker']=='ABC')['shares_held'],'10')
    def test_leveraged_issuer_key(self):
        p=self.write('leveraged',[{'issuer':'FIRST','etf':'A','meta_asof':'2026-12-24','nav':'100','shares_outstanding':'10','aum_usd':'1000'}])
        archive.import_dir(self.src,protect=True)
        self.write('leveraged',[{'issuer':'SECOND','etf':'A','meta_asof':'2026-12-24','nav':'200','shares_outstanding':'10','aum_usd':'2000'}])
        archive.import_dir(self.src,protect=True)
        self.assertEqual({r['issuer'] for r in archive.rows(self.data/(p.name+'.gz'))},{'FIRST','SECOND'})
    def test_valid_date_upgrades_stale_group(self):
        p=self.write('meta',[{'etf':'A','meta_asof':'2026-12-23','nav':'100','shares_outstanding':'10','aum_usd':'1000'},
            {'etf':'B','meta_asof':'2026-12-24','nav':'200','shares_outstanding':'10','aum_usd':'2000'}])
        rejected=archive.import_dir(self.src,protect=True)
        self.assertEqual(rejected[0]['status'],'invalid')
        self.write('meta',[{'etf':'B','meta_asof':'2026-12-24','nav':'200','shares_outstanding':'10','aum_usd':'2000'}])
        archive.import_dir(self.src,protect=True)
        self.write('meta',[{'etf':'A','meta_asof':'2026-12-24','nav':'101','shares_outstanding':'','aum_usd':''}])
        archive.import_dir(self.src,protect=True)
        rs=archive.rows(self.data/(p.name+'.gz'))
        self.assertEqual({r['etf']:r['meta_asof'] for r in rs},{'A':'2026-12-24','B':'2026-12-24'})
        self.assertEqual(next(r for r in rs if r['etf']=='A')['shares_outstanding'],'')
if __name__=='__main__':unittest.main()
