"""Offline safeguards for issuer-only phase 1 history."""
import sys
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import phase1_common as p
import ssga_xl as ss
import archive

NOW=datetime(2027,1,2,10,tzinfo=ss.TAIPEI)
D='20261231'

class Phase1CommonTests(unittest.TestCase):
    def test_phase1_dates(self):
        days=p.session_dates(NOW,p.START,p.END)
        self.assertEqual(len(days),132)
        self.assertEqual((days[0],days[-1]),('20260625','20261231'))
        self.assertFalse(p.session_dates(NOW,'20260620','20260624'))
    def test_missing_valid_numbers(self):
        self.assertEqual(p.missing({'nav':10,'aum_usd':1000,'shares_outstanding':100}),[])
        self.assertEqual(p.missing({'nav':10,'aum_usd':1000,'shares_outstanding':100.5}),['shares_outstanding'])
        self.assertEqual(p.missing({'nav':float('nan'),'aum_usd':-1,'shares_outstanding':False}),list(p.METRICS))
    def test_only_same_date_missing_field(self):
        primary={'etf':'XBI','meta_asof':'2026/12/31','nav':100,'meta_source':'issuer_workbook'}
        existing={'etf':'XBI','meta_asof':'2026/12/31','nav':99,'shares_outstanding':200,
                  'meta_source':'issuer_facts'}
        row=p.merge_meta(primary,existing,D)
        self.assertEqual(row['nav'],100)
        self.assertEqual(row['shares_outstanding'],200)
        self.assertEqual(row['shares_outstanding_source'],'issuer_facts')
        self.assertEqual(p.merge_meta(primary,existing,'20261230'),primary)
        self.assertEqual(p.merge_meta(primary,dict(existing,etf='DIA'),D),primary)
        self.assertEqual(p.merge_meta(dict(primary,aum_usd=100),existing,D),dict(primary,aum_usd=100))
    def test_preserve_strict_archive_groups(self):
        with TemporaryDirectory() as root,patch.object(archive,'DATA',Path(root)):
            path=Path(root)/(archive.snapshot_filename('meta',D)+'.gz')
            archive.write_gzip(path,[dict(etf='XBI',meta_asof='2026/12/31',nav=10)])
            groups=p.load_groups([D],('meta',))
            self.assertEqual(groups['meta'][('XBI',D)][0]['nav'],'10')

if __name__=='__main__':unittest.main()
