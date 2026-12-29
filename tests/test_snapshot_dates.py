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


    def test_actual_date_partitioned_files(self):
        df=pd.DataFrame([
            {'etf':'HACK','holding_asof':'2026/12/29','ticker':'A'},
            {'etf':'XLK','holding_asof':'2026/12/28','ticker':'B'},
            {'etf':'XSW','holding_asof':'2026/12/24','ticker':'C'},
            {'etf':'SMH','holding_asof':'','ticker':'D'},
        ])
        q=[]
        filtered=update.select_groups(df,'holdings',[],'20261229',quarantine=q)
        with TemporaryDirectory() as td:
            result=update.write_partitioned(filtered,'holdings',td)
            self.assertEqual(result['dates'],['20261224','20261228','20261229'])
            self.assertEqual(len(list(Path(td).glob('*.csv'))),3)
            for p in Path(td).glob('*.csv'):
                d,k,_=archive.key(p)
                self.assertEqual({archive.datekey(r['holding_asof']) for r in archive.rows(p)},{d})
        self.assertEqual(q[0]['etf'],'SMH')

    def test_migration_recovers_exact_backup_and_preserves_invalid(self):
        from normalize_archive import normalize
        with TemporaryDirectory() as td,TemporaryDirectory() as backups:
            root=Path(td)
            def make(path,rows):
                archive.write_gzip(path,rows)
            def meta(t,d,shares):
                return {'etf':t,'meta_asof':d,'nav':'20','shares_outstanding':str(shares),'aum_usd':str(shares*20),'fetched_at_taipei':'2026-12-27 00:00:00'}
            def hold(t,d):
                return {'etf':t,'holding_asof':d,'ticker':'A','weight_pct':'1','shares_held':'10'}
            a=root/'spdr_tema_tech_etf_meta_20261224.csv.gz'
            b=root/'spdr_tema_tech_etf_holdings_20261229.csv.gz'
            make(a,[meta('XLK','2026/12/23',100),meta('HACK','2026/12/24',20)])
            make(b,[hold('HACK','2026/12/29'),hold('XLK','2026/12/28'),hold('SMH','')])
            backup=Path(backups)/'spdr_tema_tech_etf_meta_20261228.csv.gz'
            make(backup,[meta('XLK','2026/12/24',101),meta('VOL','2027/12/28',102)])
            with patch.object(archive,'DATA',root),patch.object(archive,'market_today',return_value='20261229'):
                archive.build_index()
                report=normalize(recovery_date='20261224',backup_files=[backup],today='20261229')
                self.assertEqual(report['invalid_remaining'],[])
                self.assertEqual(report['after']['20261224']['meta']['etfs'],2)
                self.assertEqual({r['etf'] for r in archive.rows(a)},{'XLK','HACK'})
                self.assertEqual({r['etf'] for r in archive.rows(b)},{'HACK'})
                self.assertEqual(archive.rows(root/'unverified'/b.name)[0]['etf'],'SMH')
                self.assertEqual(archive.rows(root/'spdr_tema_tech_etf_holdings_20261228.csv.gz')[0]['etf'],'XLK')
                self.assertEqual(archive.rows(root/'spdr_tema_tech_etf_meta_20261223.csv.gz')[0]['etf'],'XLK')
                # Run twice: exact-date archives remain unchanged, and data preserved.
                again=normalize(recovery_date='20261224',backup_files=[backup],today='20261229')
                self.assertEqual(again['normalized_source_files'],0)
                self.assertEqual(again['invalid_remaining'],[])


    def test_prior_session_adjustment_and_no_blind_backfill(self):
        import date_policy
        from datetime import datetime
        t=date_policy.captured_at('2026-12-29 20:38:35')
        sessions=('20261228','20261229',('20261223','20261224','20261228'))
        self.assertEqual(date_policy.effective_date('2027/12/28',t,'DISK',sessions),('20261228','source_year_typo'))
        self.assertEqual(date_policy.effective_date('2026/12/29',t,'HACK',sessions),('20261228','next_session_before_close'))
        self.assertEqual(date_policy.effective_date('2026/12/24',t,'DIA',sessions),('20261224',''))
        self.assertEqual(date_policy.effective_date('2027/12/31',t,'XLK',sessions),('20271231',''))
        raw=[{'etf':'HACK','holding_asof':'2026/12/29','fetched_at_taipei':'2026-12-29 20:38:35','shares_held':'20'}]
        by=date_policy.adjusted_records(raw,'holdings',sessions=sessions)
        self.assertEqual(by[0]['holding_asof'],'2026/12/28')
        self.assertEqual(by[0]['source_holding_asof'],'2026/12/29')
        self.assertEqual(raw[0]['holding_asof'],'2026/12/29')
        tma=[{'etf':'DISK','holding_asof':'','fetched_at_taipei':'2026-12-29 20:37:45','ticker':'A'}]
        a=date_policy.adjusted_records(tma,'holdings',{'DISK':'2027/12/28'},sessions=sessions)
        self.assertEqual(a[0]['holding_asof'],'2026/12/28')
        self.assertEqual(a[0]['source_page_asof'],'2027/12/28')
        self.assertEqual(a[0]['source_holding_asof'],'')
        other=[{'etf':'SMH','holding_asof':'','fetched_at_taipei':'2026-12-29 20:37:45'}]
        self.assertEqual(date_policy.adjusted_records(other,'holdings',sessions=sessions)[0]['holding_asof'],'')

    def test_real_exchange_close_calendar(self):
        import importlib.util
        import date_policy
        if not importlib.util.find_spec('exchange_calendars'):
            self.skipTest('Exchange calendar installed and verified in GitHub Actions')
        t=date_policy.captured_at('2026-12-29 20:38:35')
        self.assertEqual(date_policy.session_info(t)[:2],('20261228','20261229'))
        # Christmas Eve 2026 has an early US close; Christmas Day is closed.
        t=date_policy.captured_at('2026-12-25 02:30:00')
        self.assertEqual(date_policy.session_info(t)[:2],('20261224','20261228'))
        t=date_policy.captured_at('2026-12-30 06:00:00')
        self.assertEqual(date_policy.effective_date('2026/12/29',t,'HACK'),('20261229',''))

    def test_adjusted_does_not_overwrite_native_except_user_override(self):
        with TemporaryDirectory() as td,TemporaryDirectory() as src:
            root=Path(td)
            p=root/'spdr_tema_tech_etf_meta_20261228.csv.gz'
            old={'etf':'XLK','meta_asof':'2026/12/28','nav':'167','shares_outstanding':'10','aum_usd':'1670'}
            archive.write_gzip(p,[old])
            candidate=dict(old,shares_outstanding='11',asof_adjustment='next_session_before_close',source_meta_asof='2026/12/29')
            f=Path(src)/p.name.removesuffix('.gz')
            f.write_bytes(archive.csv_bytes([candidate]))
            with patch.object(archive,'DATA',root),patch.object(archive,'market_today',return_value='20261229'):
                archive.import_dir(src,protect=True)
                self.assertEqual(archive.rows(p)[0]['shares_outstanding'],'10')
                candidate['asof_user_override']='yes'
                f.write_bytes(archive.csv_bytes([candidate]))
                archive.import_dir(src,protect=True)
                self.assertEqual(archive.rows(p)[0]['shares_outstanding'],'11')


if __name__=='__main__':
    unittest.main()
