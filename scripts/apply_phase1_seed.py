"""Apply previously downloaded, source-verified public issuer NAV history."""
import gzip,json,math
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import archive
import collector as c
import ishares_sector as ih
import ssga_xl as ss
import vendor_backup as v

def apply(path):
    payload=json.loads(gzip.decompress(Path(path).read_bytes()))
    if (payload['start'],payload['end'])!=(v.START,v.END):raise ValueError('Unexpected history range')
    now=datetime.now(ss.TAIPEI)
    days=v.session_dates(now,v.START,v.END)
    tickers=sorted(set(c.parse_ticker_list(c.DEFAULT_ETF_TICKERS)))
    known=v.load_groups(days,("meta",))
    before={t:sum(not v.missing(known['meta'].get((t,d),[{}])[0]) for d in days) for t in tickers}
    groups={};seen=set()
    for r in payload['rows']:
        t=r.get('etf');d=archive.datekey(r.get('meta_asof'))
        if t not in tickers or d not in days or (t,d) in seen:raise ValueError('Invalid or duplicate seed date/ticker')
        seen.add((t,d))
        src=r.get('meta_source')
        if src==ss.NAV_SOURCE and t in ss.HISTORY_TICKERS:
            url=ss.nav_url(t);digest=r.get('source_xlsx_sha256')
        elif src==ih.META_HISTORY and t in ih.PRODUCTS:
            url=ih.history_url(t);digest=r.get('source_xls_sha256')
            if r.get('aum_source')!=ih.AUM_ESTIMATE:raise ValueError('Estimated iShares AUM must be labeled')
        else:raise ValueError('Unknown seed source')
        if r.get('source_url')!=url or not isinstance(digest,str) or len(digest)!=64 or any(x not in '0123456789abcdef' for x in digest):
            raise ValueError('Invalid source identity/digest')
        if v.missing(r) or abs(float(r['nav'])*float(r['shares_outstanding'])-float(r['aum_usd']))>max(1,float(r['aum_usd'])*1e-5):
            raise ValueError('Invalid seed metrics')
        old=known['meta'].get((t,d),[{}])[0]
        if not any(f not in v.missing(r) for f in v.missing(old)):continue
        groups.setdefault(d,[]).append(r)
    with TemporaryDirectory() as tmp:
        for d,rows in groups.items():
            (Path(tmp)/archive.snapshot_filename('meta',d)).write_bytes(archive.csv_bytes(rows))
        outcome=archive.import_dir(tmp,protect=True)
        if any(r['status']=='invalid' for r in outcome):raise RuntimeError('Archive rejected seed batch')
    archive.build_index()
    known=v.load_groups(days,("meta",))
    after={t:sum(not v.missing(known['meta'].get((t,d),[{}])[0]) for d in days) for t in tickers}
    if any(after[t]<before[t] for t in tickers):raise RuntimeError('Seed coverage regressed')
    report={'start':v.START,'end':v.END,'completed_sessions':len(days),'tickers':len(tickers),
            'before_complete_meta':sum(before.values()),'after_complete_meta':sum(after.values()),
            'new_complete_meta':sum(after.values())-sum(before.values()),
            'ticker_complete_meta':after,'candidate_rows':len(seen),
            'source':'prior downloaded and validated official NAV History / iShares fund workbook',
            'note':'iShares AUM estimate explicitly labeled. Holdings not changed by this seed.'}
    (archive.DATA/'phase1-seed-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('Seed coverage',report,flush=True)
if __name__=='__main__':
    import sys
    apply(sys.argv[1])
