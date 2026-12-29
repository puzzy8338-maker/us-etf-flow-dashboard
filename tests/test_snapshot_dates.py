import csv
import gzip
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import archive
import pandas as pd
# Tests exercise the real update filtering and archive logic without network.
try:
    import update
except ModuleNotFoundError:
    # This fallback is only for a minimal local environment.
    import types
    sys.modules['collector'] = types.SimpleNamespace(pd=pd)
    import update


class SnapshotDatesTest(unittest.TestCase):
    def test_future_does_not_select_snapshot(self):
        df = pd.DataFrame([
            {'etf':'XLK','meta_asof':'2026/12/28','nav':167.36},
            {'etf':'DISK','meta_asof':'2027/12/28','nav':21.70},
            {'etf':'BUG','meta_asof':'','nav':61.47},
        ])
        errors = []
        got = update.select_groups(df,'meta',errors,'20261229')
        self.assertEqual(got['etf'].tolist(), ['XLK'])
        self.assertTrue(any('future' in e and 'DISK' in e for e in errors))
        self.assertTrue(any('unverified' in e and 'BUG' in e for e in errors))

    def test_repair_only_verified_day(self):
        df = pd.DataFrame([
            {'etf':'HACK','holding_asof':'2026/12/29','weight_pct':2},
            {'etf':'XLK','holding_asof':'2026/12/28','weight_pct':3},
            {'etf':'DISK','holding_asof':'','weight_pct':4},
        ])
        got = update.select_groups(df,'holdings',[],'20261229','20261228')
        self.assertEqual(got['etf'].tolist(), ['XLK'])
        with self.assertRaises(ValueError):
            update.checked_date('20271228','20261229')

    def test_verified_recovery_then_fresh_import(self):
        fields = ['etf','meta_asof','nav','shares_outstanding','aum_usd']
        with TemporaryDirectory() as folder, TemporaryDirectory() as incoming:
            root=Path(folder)
            def write_gz(filename,rows):
                s=io.StringIO()
                w=csv.DictWriter(s,fieldnames=fields);w.writeheader();w.writerows(rows)
                (root/filename).write_bytes(gzip.compress(s.getvalue().encode()))
            exact='spdr_tema_tech_etf_meta_20261228.csv.gz'
            bad='spdr_tema_tech_etf_meta_20271228.csv.gz'
            write_gz(exact,[dict(etf='XLK',meta_asof='2026/12/24',nav=167.50,shares_outstanding=10,aum_usd=1675)])
            write_gz(bad,[dict(etf='XLK',meta_asof='2026/12/28',nav=167.36,shares_outstanding=11,aum_usd=1840.96),
                          dict(etf='DISK',meta_asof='2027/12/28',nav=21.7,shares_outstanding=10,aum_usd=217)])
            with patch.object(archive,'DATA',root), patch.object(archive,'market_today',return_value='20261229'):
                archive.build_index()
                self.assertEqual([d['date'] for d in json.loads((root/'index.json').read_text())['dates']],['20261228'])
                result=archive.recover_future_archive('20271228','20261228','20261229')
                self.assertEqual(result[0]['rows'],1)
                self.assertEqual(archive.rows(root/exact)[0]['nav'],'167.36')
                # Verified fresh data for the exact same day supersedes fallback.
                fp=Path(incoming)/exact.removesuffix('.gz')
                fp.write_text('etf,meta_asof,nav,shares_outstanding,aum_usd\nXLK,2026/12/28,167.36,12,2008.32\n')
                archive.import_dir(incoming,protect=True)
                self.assertEqual(archive.rows(root/exact)[0]['shares_outstanding'],'12')
                self.assertEqual(archive.remove_future_archive('20271228','20261229'),[bad])
                self.assertFalse((root/bad).exists())
                self.assertEqual(len(archive.rows(root/exact)),1)

    def test_archive_rejects_invalid_dates(self):
        with TemporaryDirectory() as src, TemporaryDirectory() as dst:
            p=Path(src)/'spdr_tema_tech_etf_meta_20261228.csv'
            p.write_text('etf,meta_asof,nav\nDISK,2027/12/28,21.7\n')
            with patch.object(archive,'DATA',Path(dst)), patch.object(archive,'market_today',return_value='20261229'):
                self.assertEqual(archive.import_dir(src,protect=True)[0]['status'],'invalid')
                self.assertEqual(list(Path(dst).glob('*.gz')),[])


if __name__=='__main__':
    unittest.main()
