"""Backfill verified official dates for GLD, XBI, BOTZ and PPA.

No same-day share estimate; NAV-only PPA rows explicitly retain missing metrics.
No raw issuer documents are committed. Local mode consumes previously
downloaded sources; network mode uses the same official routes.
"""
import argparse,json,time
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
import pandas as pd
import requests
import archive
import ssga_xl as ss
import four_etfs as f

def backfill(start,end,local_dir=None,now=None):
    now=now or datetime.now(f.TZ);start,end=ss.date_key(start),ss.date_key(end)
    if not start or not end or start>end:raise ValueError('Invalid date range')
    days=[d.strftime('%Y%m%d') for d in pd.date_range(pd.Timestamp(start),pd.Timestamp(end)) if ss.completed_session(d.strftime('%Y%m%d'),now)]
    if not days:raise ValueError('No completed sessions')
    local=Path(local_dir) if local_dir else None
    data={'meta':[],'holdings':[]};errors=[]
    def download(name,url):
        if local:return (local/name).read_bytes()
        r=requests.get(url,headers={'User-Agent':'Mozilla/5.0','Referer':f.PAGE['PPA'] if 'invesco.com' in url else ''},timeout=35);r.raise_for_status();return r.content
    def add(kind,t,fn):
        try:
            df=fn();col='meta_asof' if kind=='meta' else 'holding_asof'
            df=df[df[col].map(ss.date_key).isin(days)]
            if not df.empty:
                data[kind].append(df);print(kind,t,len(df),min(df[col]),max(df[col]),flush=True)
        except Exception as e:errors.append({'ticker':t,'kind':kind,'error':str(e)});print('Skip',kind,t,e,flush=True)
    for t in ('GLD','XBI'):
        add('meta',t,lambda t=t:pd.DataFrame(ss.parse_nav_history_rows(download(t.lower()+'_nav',ss.nav_url(t)),t,now,start=start,end=end)))
    add('holdings','GLD',lambda:f.parse_gld_gold(download('gld_archive',f.GLD_ARCHIVE),now,start,end))
    add('holdings','XBI',lambda:f.parse_xbi(download('xbi_hold',f.XBI_HOLD),now))
    for d in days:
        add('holdings','BOTZ',lambda d=d:f.parse_botz_csv(download('botz_'+d+'.csv',f.BOTZ_CSV.format(date=d)),d,now))
        if not local:time.sleep(.4)
    def botz_latest():
        if local and (local/'botz_verified_latest.json').exists():
            o=json.loads((local/'botz_verified_latest.json').read_text())
            if o.get('ticker')!='BOTZ' or not o.get('source_url','').startswith(f.PAGE['BOTZ']):raise ValueError('BOTZ official page snapshot identity missing')
            return f.meta('BOTZ',o['date'],'globalx_us_fund_page',o['source_url'],o['nav'],o['shares'],o['aum'],now,
                  note='Official US fund-page snapshot independently verified; displayed NAV/AUM rounded. Direct request was rate-limited.')
        if local:return f.parse_botz_br(download('botz_br',f.BOTZ_BR).decode(),now)
        def get(url,timeout=35,retries=1):
            r=requests.get(url,headers={'User-Agent':'Mozilla/5.0'},timeout=timeout);r.raise_for_status();return r
        return f.fetch_meta('BOTZ',get,now=now)
    add('meta','BOTZ',botz_latest)
    add('meta','PPA',lambda:f.parse_ppa_nav(json.loads(download('ppa_nav',f.PPA_NAV)),now,start,end))
    add('meta','PPA',lambda:f.parse_ppa_price(json.loads(download('ppa_price',f.PPA_PRICE)),now))
    add('holdings','PPA',lambda:f.parse_ppa_hold(json.loads(download('ppa_hold',f.PPA_HOLD)),now))
    coverage={}
    with TemporaryDirectory() as tmp:
        for kind,frames in data.items():
            col='meta_asof' if kind=='meta' else 'holding_asof'
            df=pd.concat(frames,ignore_index=True)
            if kind=='meta':df=df.drop_duplicates(['etf',col],keep='last')
            dates_by={t:sorted(set(g[col].map(ss.date_key))) for t,g in df.groupby('etf')}
            metrics={t:sorted(set(g.loc[g.shares_outstanding.notna(),col].map(ss.date_key))) for t,g in df.groupby('etf')} if kind=='meta' else {}
            coverage[kind]={'rows':len(df),'groups':sum(len(v) for v in dates_by.values()),'dates_by_etf':dates_by,'share_dates_by_etf':metrics,
              'missing_by_etf':{t:[d for d in days if d not in dates_by.get(t,[])] for t in sorted(f.TICKERS)}}
            for d,g in df.groupby(df[col].map(ss.date_key)):
                (Path(tmp)/archive.snapshot_filename(kind,d)).write_bytes(g.to_csv(index=False,lineterminator='\n').encode('utf-8-sig'))
        outcome=archive.import_dir(tmp,protect=True)
        if any(str(x.get('status'))=='invalid' for x in outcome):raise RuntimeError(outcome)
    archive.build_index()
    report={'start':start,'end':end,'sessions':days,'coverage':coverage,'errors':errors,
        'limitations':['GLD holding quantity is aggregate physical gold troy ounces; weight/value not inferred.',
        'XBI official daily holdings workbook provides only its printed as-of date.',
        'BOTZ verified dated holdings CSVs; historical shares not available from inspected endpoint, US fund page may be rate-limited.',
        'PPA historical NAV endpoint does not contain holdings, shares or AUM; current holdings/price endpoint ignores requested history date.'],
        'updated_at_taipei':now.isoformat(timespec='seconds')}
    (archive.DATA/f'four_etfs_backfill_{start}_{end}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Coverage',{k:(v['groups'],v['rows']) for k,v in coverage.items()},'errors',len(errors),flush=True)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--start',required=True);p.add_argument('--end',required=True);p.add_argument('--local-dir',type=Path)
    a=p.parse_args();backfill(a.start,a.end,a.local_dir)
