import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import archive
import latest_snapshot as latest


class LatestSnapshotTests(unittest.TestCase):
    def test_whole_verified_groups_latest_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            idx = {}
            def put(d, kind, rows):
                p = root/(archive.snapshot_filename(kind,d)+'.gz')
                archive.write_gzip(p,rows)
                idx.setdefault(d, {'date':d})[kind] = archive.stats(p)
                return p
            def m(etf,d,**kw):
                return {'etf':etf,'meta_asof':d,'shares_outstanding':'100',**kw}
            def h(etf,d,ticker):
                return {'etf':etf,'holding_asof':d,'ticker':ticker,'shares_held':'10'}
            def l(issuer,etf,d):
                return {'issuer':issuer,'etf':etf,'meta_asof':d,'nav':'20'}
            d1,d2,d3='20261223','20261224','20261228'
            put(d3,'meta',[m('A',d3,shares_outstanding='120'),m('B',d2),m('C',d3,shares_outstanding=''),m('OLD',d3)])
            put(d2,'meta',[m('A',d2),m('B',d2),m('C',d2)])
            put(d1,'meta',[m('D',d1)])
            put(d3,'holdings',[h('A',d3,'NEW'),h('B',d3,'BAD'),h('B',d2,'MIXED')])
            put(d2,'holdings',[h('A',d2,'OLD'),h('B',d2,'X'),h('B',d2,'Y')])
            put(d1,'holdings',[h('D',d1,'Z')])
            put(d3,'leveraged',[l('I','LEV',d3)])
            put(d2,'leveraged',[l('I','LEV',d2),l('J','LEV',d2)])
            # Weekend artifact: not a completed trading session, even if dates match.
            put('20261227','meta',[m('D','20261227',shares_outstanding='999')])
            index=root/'index.json'
            index.write_text(json.dumps({'dates':list(idx.values())}))
            before = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir()}
            manifest=latest.build_latest(root,{d1,d2,d3},{'A','B','C','D'})
            self.assertEqual(manifest['date'],d3)
            self.assertEqual(manifest['version'],2)
            hist=manifest['history']
            self.assertEqual(hist['meta']['A'],[d3,d2])
            self.assertEqual(hist['meta']['B'],[d2])
            self.assertEqual(hist['meta']['C'],[d2])  # invalid financial group ignored
            self.assertEqual(hist['meta']['D'],[d1])  # weekend ignored
            self.assertEqual(hist['meta']['OLD'],[d3])  # fixed-date historical ETF
            self.assertEqual(hist['holdings']['B'],[d2]) # mixed dates excluded
            self.assertEqual(hist['leveraged']['I\0LEV'],[d3,d2])
            self.assertEqual(hist['leveraged']['J\0LEV'],[d2])
            self.assertEqual(manifest['meta']['date_counts'],{d3:1,d2:2,d1:1})
            self.assertEqual(manifest['meta']['fallback_etfs'],3)
            meta={r['etf']:r for r in archive.rows(root/'latest_meta.csv.gz')}
            self.assertEqual(meta['B']['meta_asof'],d2)
            self.assertEqual(meta['C']['meta_asof'],d2)
            self.assertEqual(meta['D']['shares_outstanding'],'100')
            self.assertNotIn('OLD',meta)
            hold=archive.rows(root/'latest_holdings.csv.gz')
            self.assertEqual({r['ticker'] for r in hold if r['etf']=='A'},{'NEW'})
            self.assertEqual({r['ticker'] for r in hold if r['etf']=='B'},{'X','Y'})
            self.assertEqual(manifest['holdings']['missing_tracked'],['C'])
            lev=archive.rows(root/'latest_leveraged.csv.gz')
            self.assertEqual([(r['issuer'],r['meta_asof']) for r in lev],[('I',d3),('J',d2)])
            for name,sha in before.items():
                self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(),sha)

if __name__ == '__main__':
    unittest.main()
